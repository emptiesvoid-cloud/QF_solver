"""Audit an R1 packet against both primaries, preserving the original stress baseline."""

import json
from pathlib import Path
import sys
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from archive import CAPTURE, RUN, arrays, read, require, sha, crosswalk, verify_files
from reconstruction import YOUNG, push
from replay import stress_stats


def check(folder):
    verify_files()
    pins = read(folder / "contrast.json")
    require(sha(folder / "provenance.json") == pins["provenance_sha256"], "provenance")
    path = folder / "C48-R1-fixed-H.npz"
    require(sha(path) == pins["reference_sha256"], "R1 digest")
    with np.load(path, allow_pickle=False) as z:
        f, j, e = z["F"], z["J"], z["E_GL"]
        w = arrays(CAPTURE / "site-observables-step-0471.npz")
        r = arrays(RUN / "capture/state-0471.npz")
        rows, q = crosswalk(r, w["q_coordinates_m"])
        require(np.array_equal(rows, z["archive_row"]) and np.array_equal(q, z["archive_q"]), "site map")
        require(np.array_equal(f, z["H"] + np.eye(3)) and np.array_equal(j, np.linalg.det(f)), "kinematics")
        er, sr = (r[key][rows[:, None], q] for key in ("E_GL", "sigma"))
        sw = w["cauchy_stress_Pa"]
        lim = 1e-4 + 1e-10 * abs(sr)
        require(np.array_equal(lim, z["limit_Pa"]) and np.array_equal(abs(sw - sr) > lim, z["historical_mask"]), "mask")
        base = push(f, YOUNG * er, j)
        new = push(f, YOUNG * e, j)
        require(np.array_equal(base, z["control_sigma_Pa"]) and np.array_equal(new, z["sigma_Pa"]), "push")
        anchored = sr + push(f, YOUNG * (e - er), j)
        require(
            np.count_nonzero(abs(sw - sr) > lim) == 768 and np.all(abs(sw - anchored) <= lim), "anchored comparison"
        )
        idx = np.unravel_index((abs(sw - anchored) / lim).argmax(), sw.shape)
        marginal = (3255, 11, 2, 2)
        return dict(
            anchored=stress_stats(sw, anchored, lim),
            worst_index=list(map(int, idx)),
            marginal_ratios=[float(abs(sw[marginal] - v[marginal]) / lim[marginal]) for v in (sr, base, new, anchored)],
            peak_xyz=z["X_m"][idx[:2]].tolist(),
        )


if __name__ == "__main__":
    print(json.dumps(check(Path(sys.argv[1])), indent=2))
