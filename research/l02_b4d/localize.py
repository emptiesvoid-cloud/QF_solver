"""Post-gate explanation inside the two already selected physical trial spaces."""

import sys
from pathlib import Path
import csv
import numpy as np
from scipy.linalg import solve

sys.path.insert(0, str(Path(__file__).parent))
from common import Products, source, metric, info, cube, table, save, read, loads, L, idx, names

home, out = map(Path, sys.argv[1:3])
assert read(home / "analysis/gate.json")["gate"] == "A1" and read(home / "review/review.json")["passed"]
root = home / "inputs"
geo = cube(home / "study/geometry.npz")
V = [cube(home / "spectrum" / f"pairs{o}.npz")["vectors"] for o in (0, 1)]
M = [source(root, o) for o in (0, 1)]
mv = [Products(out, o) for o in (0, 1)]
with (home / "analysis/PROJECTED_COMPLIANCE.csv").open() as f:
    primary = {(r["space"], r["load"], int(r["operator"])): r for r in csv.DictReader(f) if float(r["metric"]) == 1}
with (home / "analysis/LOCALIZATION.csv").open() as f:
    fields = list(csv.DictReader(f))
rows = []
dirs = []
regions = []
cross = []
ref = []
ordered = {}
arrays = {}
K = geo["planar"]
T = geo["T"]
d = metric(L)


def physical(x):
    v = np.zeros(1470)
    v[30:] = d * x
    return v[idx]


def bilinear(x, y, o):
    a = T[o] @ physical(x)[..., None]
    b = T[o] @ physical(y)[..., None]
    return np.einsum("ei,ebij,ej->eb", a[:, :, 0], K, b[:, :, 0], optimize=True)


def report_bands(a):
    for k, i, j in (
        [("all", 0, 192), ("foot", 0, 4), ("tip", 188, 192)]
        + [(f"Q{q + 1}", 48 * q, 48 * q + 48) for q in range(4)]
        + [(f"band{q:02}", 4 * q, 4 * q + 4) for q in range(48)]
    ):
        yield k, a[i:j].sum(0)


def ortho(x):
    return np.linalg.qr(x, mode="reduced")[0]


def response(X, SX, b):
    g = X.T @ b
    G = X.T @ SX
    y = solve((G + G.T) / 2, g, assume_a="pos")
    return X @ y, SX @ y, float(g @ y), np.linalg.norm(g)


for name, n in (("pair", 2), ("all", 12)):
    U = [v[:, :n] for v in V]
    R, s, H = np.linalg.svd(U[0].T @ U[1], full_matrices=False)
    A, B = U[0] @ R, U[1] @ H.T
    means = (A + B) / np.linalg.norm(A + B, axis=0)
    diff = (B - A) / np.linalg.norm(B - A, axis=0)
    joint = ortho(np.column_stack((means, diff)))
    assert np.linalg.norm(means.T @ diff) < 1e-8
    for o in (0, 1):
        bases = {"own": U[o], "mean": ortho(means), "difference": ortho(diff), "union": joint}
        y = {k: mv[o].apply(M[o], X, name + " " + k) for k, X in bases.items()}
        for k in ("mean", "difference"):
            for j, (x, sx) in enumerate(zip(bases[k].T, y[k].T)):
                energy = bilinear(x, x, o).sum(0)
                dirs.append(
                    dict(
                        space=name,
                        operator=o,
                        kind=k,
                        j=j + 1,
                        angle_deg=np.degrees(np.arccos(s[j])),
                        quotient=x @ sx,
                        **dict(zip(names, energy / energy.sum())),
                    )
                )
        for c in loads:
            state = cube(root / c / f"K{o}" / "primary.npz")
            b = state["f"][30:] * d
            C = b @ (state["u"][30:] / d)
            results = {k: response(X, y[k], b) for k, X in bases.items()}
            x, sx, CV, _ = results["union"]
            z, sz, CU, _ = results["own"]
            h = x - z
            sh = sx - sz
            own_gap = abs(CU - float(primary[name, c, o]["own_C"])) / C
            union_gap = abs(CV - float(primary[name, c, o]["restricted_C"])) / C
            assert max(own_gap, union_gap, abs(h @ sz) / C, abs(h @ sh - (CV - CU)) / C) < 1e-7
            ordered[name, c, o] = x
            arrays[f"{name}_{c}_{o}_union"] = x
            arrays[f"{name}_{c}_{o}_complement"] = h
            results["energy_complement"] = (h, sh, h @ sh, None)
            for tag, (v, w, value, p) in results.items():
                parts = bilinear(v, v, o)
                assert abs(parts.sum() - value) < 1e-7 * C
                rows.append(
                    dict(
                        space=name,
                        load=c,
                        operator=o,
                        restriction=tag,
                        C_J=value,
                        C_fraction=value / C,
                        of_union=value / CV,
                        norm_b_projected=p,
                        work_J=b @ v,
                        quotient=v @ w / (v @ v),
                        own_cross_J=z @ w,
                        union_crosscheck=union_gap,
                        **dict(zip(names, parts.sum(0) / value)),
                    )
                )
                for region, part in report_bands(parts):
                    regions.append(
                        dict(
                            space=name,
                            load=c,
                            operator=o,
                            restriction=tag,
                            region=region,
                            C_J=part.sum(),
                            fraction=part.sum() / value,
                            **dict(zip(names, part)),
                        )
                    )
    for c in loads:
        x0 = ordered[name, c, 0]
        x1 = ordered[name, c, 1]
        A = bilinear(x1, x0, 0) - bilinear(x1, x0, 1)
        main = primary[name, c, 1]
        base = float(main["delta_C"])
        dv = float(main["delta_V"])
        assert abs(A.sum() - dv) / base < 1e-7
        for region, part in list(report_bands(A)) + [(f"e{i}", x) for i, x in enumerate(A)]:
            cross.append(
                dict(
                    space=name,
                    load=c,
                    region=region,
                    delta_V_J=part.sum(),
                    over_V=part.sum() / dv,
                    over_delta=part.sum() / base,
                    **dict(zip(names, part)),
                )
            )
        r = {}
        for tag in results:
            selected = [v for v in rows if v["load"] == c and v["space"] == name and v["restriction"] == tag]
            r[tag] = selected[1]["C_J"] - selected[0]["C_J"]
        ref.append(
            dict(
                space=name,
                load=c,
                delta=base,
                cross_gap=abs(A.sum() - dv) / base,
                **r,
                **{k + "_ratio": v / base for k, v in r.items()},
            )
        )

modal = []
for o in (0, 1):
    for j in range(1, 13):
        selected = [v for v in fields if int(v["operator"]) == o and int(v["j"]) == j]
        e = np.array([[float(v[k]) for k in names] for v in selected])
        for region, part in report_bands(e):
            modal.append(dict(operator=o, j=j, region=region, fraction=part.sum() / e.sum(), **dict(zip(names, part))))
for name, records in (
    ("SUBSPACE_SPLIT", rows),
    ("SUBSPACE_BLOCKS", cross),
    ("SPLIT_REGIONS", regions),
    ("PRINCIPAL_DIRECTIONS", dirs),
    ("MODAL_REGIONS", modal),
    ("SIGNED_SPLIT", ref),
):
    table(out / (name + ".csv"), records)
np.savez_compressed(out / "projected_vectors.npz", **arrays)
save(
    out / "local.json",
    dict(environment=info(), products=[v.n for v in mv], max_gap=max(v["union_crosscheck"] for v in rows)),
)
print([v.n for v in mv], "ordinary actions and restricted work verified")
