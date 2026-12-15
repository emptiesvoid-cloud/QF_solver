"""Replay history and check original actions without assembling a matrix."""

import sys
from pathlib import Path
from time import perf_counter

sys.path.insert(0, str(Path(__file__).resolve().parent))
import numpy as np
from analyse import one
from common import HOME, STATES, load, no_product, origin, read, regions, rotations, save
from scipy.sparse import load_npz

sys.path.insert(0, str(HOME / "input/delivery"))
from replay import pointcheck
from residuals import ONE, exact_csr, integer, real


def main(folder):
    no_product()
    folder.mkdir()
    rows = {}
    for tag in STATES:
        start = perf_counter()
        base, key, past, job = origin(tag)
        src = base / key
        case = load(base / "models" / key / "checks.json")
        dst = folder / tag
        tab, diag, F = one(tag[:-2], base, case, src, job, dst, False)
        reg = regions.calculate(tag, F, dst)
        rot = rotations.evaluate(tag, dst, F)
        p = read(src / "primary.npz")
        K = load_npz(src / "K.npz")
        action = K @ p["u"]
        np.testing.assert_array_equal(action, p["native_internal"])
        np.testing.assert_array_equal(action - p["f"], p["native_residual"])
        res = real([a - integer(b) * ONE for a, b in zip(exact_csr(K, p["u"]), p["f"])])
        np.testing.assert_array_equal(res, read(past / "residual.npz")["dyadic"])
        old = load(past / "review.json")["metrics"]
        gaps = {k: abs(v - old[k]) for k, v in tab.items() if isinstance(v, (float, int)) and k in old}
        gaps["station"] = abs(rot["station"] - old["station"])
        gaps["regions"] = max(
            abs(v - load(past / "regional.json")["zones"][z][k][m])
            for z, rs in reg["zones"].items()
            for k, sub in rs.items()
            for m, v in sub.items()
        )
        gaps["widths"] = max(abs(v - old[w + "_" + k]) for w, vals in reg["widths"].items() for k, v in vals.items())
        gaps["profiles"] = 0.0
        for n in ["distance.csv", "native_rings.csv", "term_zones.csv"]:
            assert (dst / n).read_bytes() == (past / n).read_bytes(), (tag, n)
        assert max(gaps.values()) <= 1e-9 and reg["max_gap"] <= 1e-10
        rows[tag] = dict(
            gaps=gaps, max_gap=max(gaps.values()), operator=pointcheck(past), seconds=perf_counter() - start
        )
        print(tag, rows[tag]["max_gap"], flush=True)
    no_product()
    save(folder / "review.json", dict(states=rows, public_calls=0, factorizations=0, substitutions=0))


if __name__ == "__main__":
    main(HOME / sys.argv[1])
