"""Direct FPG5 checks and separate P2 gradient transfer to Basix sites."""

import sys
import json
from pathlib import Path
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from run import HERE, IMAGE
from archive import verify_files, geometry, read_step, sha, read, arrays, require, crosswalk
from reconstruction import rational_fields, binary64, YOUNG, push, p2_derivatives, DL, transpose
from replay import maximum, stress_stats

B = np.vstack((np.full(4, 0.25), (np.eye(4) / 3 + 1 / 6)[[2, 1, 0, 3]]))


def tensor(a):
    return a[..., np.array([[0, 3, 4], [3, 1, 5], [4, 5, 2]])]


def metrics(a, b, lim):
    result = stress_stats(a, b, lim)
    bad = abs(a - b) > lim
    result["counts"] = bad.sum(axis=(0, 1)).tolist()
    result["worst"] = list(map(int, np.unravel_index((abs(a - b) / lim).argmax(), a.shape)))
    return result


def analyze(folder, full):
    spec = read(folder / "manifest.json")
    require(spec["full"] == full and IMAGE in spec["cmd"], "manifest")
    if spec["runner"] != sha(HERE / "run.py"):
        require(
            spec["runner"]
            == "808d47bac9f5aa94c35abfd4dc896aead8571f78d68998bb85f5a45d5aee5a1f"
            == sha(folder.parent / "source/run.py"),
            "original capture runner",
        )
    for name, pin in spec["files"].items():
        require(sha(folder / "input" / name) == pin, "input hash")
    require(spec["files"]["fixed.comm"] == sha(HERE / "fixed.comm"), "command")
    ct, m, j, _ = verify_files()
    x, cells, clamp, _, _, _, pts, bary, xyz, wt = geometry(ct, m)
    w, r, receipt = read_step(471, j[471], bary, xyz, wt, clamp)
    data = folder / "work/fields.npz"
    z = arrays(data)
    if not full:
        cells = cells[[4582]]
    require(np.array_equal(z["u"], r["u"] if full else r["u"][cells[0]]), "state")
    sites = B @ x[cells[:, :4]]
    err = maximum(z["xyz"] - sites)
    require(err <= 2e-12, "FPG5 physical coordinates")
    a = tensor(z["parts"])
    h = np.stack([a[i, ..., i, :] for i in range(3)], axis=-2) * (2 - np.eye(3))
    f = np.eye(3) + h
    g = tensor(z["green"])
    s = tensor(z["sig"])
    fr, er, jr, sr = rational_fields(x, r["u"], cells, B[:, 1:])
    limit = 1e-4 + 1e-10 * abs(sr)
    expected = push(f, YOUNG * g, np.linalg.det(f))
    out = dict(
        fields_sha256=sha(data),
        manifest_sha256=sha(folder / "manifest.json"),
        sites=len(cells) * 5,
        xyz_max_m=err,
        H_max=maximum(f - fr),
        green_max=maximum(g - er),
        green_from_H_max=maximum(g - (h + transpose(h) + transpose(h) @ h) / 2),
        J_min=float(np.linalg.det(f).min()),
        PK2_max_Pa=maximum(s - YOUNG * er),
        Cauchy_closure=metrics(s, expected, limit),
        native_vs_rational=metrics(s, sr, limit),
        native_vs_qf_formula=metrics(s, binary64(x, r["u"], cells, B)[-1], limit),
    )
    if not full:
        return out
    # In a P2 map D_xi u is affine. Recover it from H_A D_xi X at the four
    # off-centre points. The fifth (centroid) is held out for validation.
    xe = x[cells] - x[cells[:, :1]]

    def dx(b):
        return transpose(transpose(p2_derivatives(b) @ DL) @ xe[:, None])

    du = h @ dx(B)
    out["centroid_du_error"] = maximum(du[:, 0] - du[:, 1:].mean(axis=1))
    transfer = bary @ np.linalg.inv(B[1:])
    ht = np.einsum("pq,eqij->epij", transfer, du[:, 1:]) @ np.linalg.inv(dx(bary))
    ft = ht + np.eye(3)
    et = (ht + transpose(ht) + transpose(ht) @ ht) / 2
    st = push(ft, YOUNG * et, np.linalg.det(ft))
    rows, q = crosswalk(r, w["q_coordinates_m"])
    ref = r["sigma"][rows[:, None], q]
    lim = 1e-4 + 1e-10 * abs(ref)
    r1path = folder.parent / "replay/C48-R1-fixed-H.npz"
    require(sha(r1path) == "b53c1eb29e999f44e50a0151d16623e5d0c1623ea2332b02c8e1211f6c202979", "R1")
    with np.load(r1path) as rf:
        r1 = rf["sigma_Pa"]
    oracle = Path("E:/qf_c48_cauchy_replay_030/diagnostic/diagnostic-fields.npz")
    require(sha(oracle) == "3e2e9b4f61b28a13328840ac49a8c7cd4114f9efeecd15a3d5334a4f61f23847", "oracle")
    with np.load(oracle) as z0:
        rat = z0["rational_sigma_Pa"]
    native = w["cauchy_stress_Pa"]
    mask = abs(native - ref) > lim
    out["native_site_matches"] = int((abs(sites[:, :, None] - xyz[:, None]).max(axis=-1) <= 2e-12).sum())
    out["H_transfer_vs_v8"] = maximum(ft - w["deformation_gradient"])
    out["overlap_historical"] = int((mask & (abs(st - ref) > lim)).sum())
    fields = dict(transfer=st, v8=native, rational=rat, R1=r1, archive=ref)
    out["basix"] = {
        a + "_vs_" + b: metrics(fields[a], fields[b], lim) for i, a in enumerate(fields) for b in list(fields)[i + 1 :]
    }
    return out


def gate(folder):
    t = analyze(folder, False)
    require(
        t["H_max"] < 1e-12
        and t["green_max"] < 1e-12
        and t["J_min"] > 0
        and t["native_vs_rational"]["outside_components"] == t["Cauchy_closure"]["outside_components"] == 0,
        "element gate",
    )
    return t


if __name__ == "__main__":
    path = Path(sys.argv[1])
    print(json.dumps(gate(path) if sys.argv[2] == "element" else analyze(path, True), indent=2, allow_nan=False))
