"""Common physical trial spaces, dual participations and direct, compensated residuals."""

from pathlib import Path
from math import fsum
import sys
import numpy as np
from scipy.linalg import solve

sys.path.insert(0, str(Path(__file__).parent))
from common import Products, info, read, save, cube, table, source, L, P, idx, names, metric, loads, conn

home, out = map(Path, sys.argv[1:3])
root = home / "inputs"
geometry = cube(home / "study/geometry.npz")
past = cube(home / "spectral/trials.npz")
archive = read(home / "checkdata/archive.json")
data = {"environment": info(), "operators": {}, "metrics": {}}
spectral, participation, comparison, locations, angles, projected, metric_rows, grouped = [], [], [], [], [], [], [], []
mv = [Products(out, o) for o in range(2)]
cases = {(o, c): cube(root / c / f"K{o}" / "primary.npz") for o in (0, 1) for c in loads}
accepted = []
lam = []
negative = False
full = True
vectors = {}
mat = read(home / "inputs/FY/model.json")["materials"]["shell"]


def local(o, v):
    physical = np.zeros(1470)
    physical[30:] = metric(L) * v
    a = physical[idx]
    t = geometry["T"][o]
    q = (t @ a[..., None])[:, :, 0]
    k = geometry["planar"]
    e = 0.5 * np.einsum("ei,ebij,ej->eb", q, k, q)
    z = (geometry["B"] @ q[:, None, :, None])[:, :, 8, 0]
    r = (geometry["N"] @ q[:, 5::6, None])[:, :, 0]
    spin = r - z
    w = geometry["w"]

    def rms(t):
        return np.sqrt((t * t * w).sum(1) / w.sum(1))

    # Return to shared physical endpoints, then compare the midpoint director lift.
    u = q.reshape(192, 4, 6)
    tr = u[:, :, :3] @ geometry["R"]
    theta = u[:, :, 3:] @ geometry["R"]
    d = geometry["d"]
    physical_nodes = physical.reshape(-1, 6)
    restored = tr - o * np.cross(theta, d)
    assert np.max(abs(restored - physical_nodes[conn, :3])) < 1e-10
    gap = np.zeros(192)
    seen = {}
    for i, face in enumerate(conn):
        for j in range(4):
            jj = (j + 1) % 4
            edge = tuple(sorted((face[j], face[jj])))
            lift = 0.25 * o * np.cross(theta[i, jj] - theta[i, j], d[i, jj] - d[i, j])
            if edge in seen:
                ii, ref = seen[edge]
                norm = np.linalg.norm(lift - ref)
                gap[i] = max(gap[i], norm)
                gap[ii] = max(gap[ii], norm)
            seen[edge] = i, lift
    return e, rms(r), rms(spin), rms(z), gap


def direct(S, V):
    csr = S.tocsr()
    y = np.zeros_like(V)
    for i in range(1440):
        s = slice(csr.indptr[i], csr.indptr[i + 1])
        block = csr.data[s, None] * V[csr.indices[s], :]
        y[i] = [fsum(a) for a in block.T]
    return y


def cosines(A, B):
    return np.clip(np.linalg.svd(A.T @ B, compute_uv=False), 0, 1)


def basis(V, tol=1e-9):
    u, s, _ = np.linalg.svd(V, full_matrices=False)
    return u[:, s > s[0] * tol] if len(s) else u, s


def group_ids(values, res):
    ids = []
    for i, w in enumerate(values):
        step = i and abs(w - values[i - 1]) > max(0.05 * max(w, values[i - 1]), res[i] + res[i - 1])
        ids.append((ids[-1] if i else 1) + int(step))
    return ids


for o in (0, 1):
    S = source(root, o)
    norm = float(abs(S).sum(axis=1).max())
    run = read(home / "spectrum" / f"run{o}.json")
    pairs = cube(home / "spectrum" / f"pairs{o}.npz")
    V, values = pairs["vectors"], pairs["values"]
    W = direct(S, V)
    # Also log compensated sparse row actions with the operands of each call.
    with (out / f"compensated{o}.jsonl").open("x", encoding="utf-8", newline="\n") as f:
        import hashlib
        import json

        for j, (v, w) in enumerate(zip(V.T, W.T)):
            f.write(json.dumps([j + 1, *[hashlib.sha256(a.tobytes()).hexdigest() for a in (v, w)]]) + "\n")
    res = np.linalg.norm(W - V * values, axis=0)
    alt = mv[o].apply(S, V, "check direct")
    r0 = np.linalg.norm(alt - V * values, axis=0)
    orth = np.linalg.norm(V.T @ V - np.eye(len(values)))
    ok = (values > 0) & (np.maximum(res, r0) <= 1e-6 * abs(values) * np.linalg.norm(V, axis=0)) & (orth <= 1e-9)
    full = full and int(ok.sum()) == 12
    negative = negative or any((v @ w) < -1e-10 * norm for v, w in zip(V.T, W.T))
    groups = group_ids(values, res)
    old = np.column_stack([past[f"K{o}_Ritz{j}"] for j in (0, 1)])
    angle = cosines(old, V[:, ok][:, :2])
    data["operators"][str(o)] = dict(
        accepted=int(ok.sum()),
        old_cosines=angle,
        inverses=run["inverse"],
        triangular=run["triangular"],
        orthogonality=orth,
        norm=norm,
    )
    accepted.append(V[:, ok])
    lam.append(values[ok])
    for i, (v, eigval, valid) in enumerate(zip(V.T, values, ok)):
        row = dict(
            operator=o,
            j=i + 1,
            group=groups[i],
            lambda_Npm=eigval,
            absolute_Npm=res[i],
            relative=res[i] / abs(eigval),
            scipy_relative=r0[i] / abs(eigval),
            over_P_per_L=res[i] * L / P,
            over_inf=eigval / norm,
            next_gap_Npm=values[i + 1] - eigval if i + 1 < len(values) else None,
            accepted=bool(valid),
        )
        spectral.append(row)
        if not valid:
            continue
        energy, normal, spin, gap, lift = local(o, v)
        tot = energy.sum()
        assert abs(2 * tot / eigval - 1) < 1e-6
        row.update(
            **dict(zip(names, energy.sum(0) / tot)),
            energy_closure=abs(2 * tot / eigval - 1),
            first_quarter=energy[:48].sum() / tot,
            foot=energy[:4].sum() / tot,
            tip=energy[-4:].sum() / tot,
            max_lift=lift.max(),
        )
        for e in range(192):
            locations.append(
                dict(
                    operator=o,
                    j=i + 1,
                    element=e,
                    band=e // 4,
                    quarter=e // 48 + 1,
                    normal_rms=normal[e],
                    spin_rms=spin[e],
                    drill_rms=gap[e],
                    lift=lift[e],
                    **dict(zip(names, energy[e])),
                )
            )
        for c in loads:
            x = cases[o, c]
            b = metric(L) * x["f"][30:]
            q = x["u"][30:] / metric(L)
            p = v @ b
            C = b @ q
            participation.append(
                dict(
                    operator=o,
                    j=i + 1,
                    group=groups[i],
                    load=c,
                    p_N=p,
                    Cj_J=p * p / eigval,
                    share=p * p / eigval / C,
                    euclidean=v @ q / np.linalg.norm(q),
                    energy_projection_J=(W[:, i] @ q) ** 2 / eigval,
                )
            )
    for group in sorted(set(groups)):
        for c in loads:
            rows = [r for r in participation if r["operator"] == o and r["group"] == group and r["load"] == c]
            if rows:
                grouped.append(
                    dict(
                        operator=o,
                        group=group,
                        load=c,
                        count=len(rows),
                        first=rows[0]["j"],
                        last=rows[-1]["j"],
                        Cj_J=sum(v["Cj_J"] for v in rows),
                        share=sum(v["share"] for v in rows),
                    )
                )
stable = True
if all(v.shape[1] for v in accepted):
    for mult in (1.0, 0.5, 2.0):
        a = mult * L
        d = metric(a)
        Cmaps = [metric(L)[:, None] * v / d[:, None] for v in accepted]
        results = {}
        for family, size in (("pair", 2), ("all", 12)):
            raw = [v[:, :size] for v in Cmaps]
            V, sing = basis(np.column_stack(raw))
            vectors[f"V{mult}_{family}"] = V
            cn = cosines(*[basis(w)[0] for w in raw])
            angles.append(
                dict(
                    metric=mult,
                    space=family,
                    rank=V.shape[1],
                    smallest_singular=sing[-1],
                    largest_singular=sing[0],
                    **{f"angle{j + 1}_deg": np.degrees(np.arccos(c0)) for j, c0 in enumerate(cn)},
                )
            )
            for o in (0, 1):
                S = source(root, o, a)
                scale = float(abs(S).sum(axis=1).max())
                Y = mv[o].apply(S, V, f"V {mult} {family}")
                G0 = V.T @ Y
                G = (G0 + G0.T) / 2
                eig = np.linalg.eigvalsh(G)
                if eig[0] <= 0:
                    negative = negative or eig[0] < -1e-10 * scale
                    stable = False
                    continue
                W = basis(raw[o])[0]
                SY = mv[o].apply(S, W, f"own {mult} {family}")
                M = W.T @ SY
                M = (M + M.T) / 2
                vals, Q = np.linalg.eigh(M)
                for i, (eigval, v) in enumerate(zip(vals, Q.T)):
                    direction = W @ v
                    err = np.linalg.norm(SY @ v - eigval * direction) / abs(eigval)
                    y = direction * d / metric(L)
                    energy = local(o, y)[0].sum(0)
                    metric_rows.append(
                        dict(
                            operator=o,
                            metric=mult,
                            space=family,
                            j=i + 1,
                            restricted_Npm=eigval,
                            relative_to_inf=eigval / scale,
                            full_residual=err,
                            weak=bool(eigval / scale <= 1e-8),
                            **dict(zip(names, energy / energy.sum())),
                        )
                    )
                    if family == "pair" and eigval / scale > 1e-8:
                        stable = False
                for c in loads:
                    x = cases[o, c]
                    b = x["f"][30:] * d
                    q = x["u"][30:] / d
                    C = q @ b
                    g = V.T @ b
                    work = g @ solve(G, g, assume_a="pos")
                    t = Y.T @ q
                    energy = t @ solve(G, t, assume_a="pos")
                    own = W.T @ b
                    ownC = own @ solve(M, own, assume_a="pos")
                    count = min(len(lam[o]), size)
                    modal = np.sum(((accepted[o][:, :count].T @ (metric(L) * x["f"][30:])) ** 2) / lam[o][:count])
                    assert abs(ownC - modal) < 1e-6 * C
                    row = dict(
                        metric=mult,
                        space=family,
                        rank=V.shape[1],
                        load=c,
                        operator=o,
                        archived_C=C,
                        restricted_C=work,
                        share=work / C,
                        own_C=ownC,
                        modal_C=modal,
                        euclidean=np.linalg.norm(V.T @ q) / np.linalg.norm(q),
                        energy_norm2_J=energy,
                        energy_fraction=energy / (x["u"] @ x["native_internal"]),
                        projected_residual_N=np.linalg.norm(t - g),
                        G_min=eig[0],
                        G_max=eig[-1],
                    )
                    projected.append(row)
                    results[o, c] = row
            for c in loads:
                if all((o, c) in results for o in (0, 1)):
                    dd = results[1, c]["restricted_C"] - results[0, c]["restricted_C"]
                    total = archive["directions"][c]["delta"]
                    comparison.append(
                        dict(metric=mult, space=family, load=c, delta_V=dd, delta=total, ratio=dd / total)
                    )
                    for o in (0, 1):
                        results[o, c].update(delta_V=dd, delta_C=total, delta_share=dd / total)
ratios = {c: [v["ratio"] for v in comparison if v["load"] == c and v["space"] == "all"] for c in loads}
complete = bool(full and all(len(z) == 3 for z in ratios.values()))
robust = complete and stable and all(np.ptp(x) <= 1e-6 for x in ratios.values())
if negative:
    gate = "A4"
elif robust and all(min(x) >= 0.5 for x in ratios.values()):
    gate = "A1"
elif complete and all(max(map(abs, x)) <= 0.1 for x in ratios.values()):
    gate = "A2"
else:
    gate = "A3"
data.update(
    gate=gate,
    allow_B=gate in ("A2", "A3"),
    ratios=ratios,
    full=full,
    negative=negative,
    robust=robust,
    positive=all(o["certificate"]["certified"] for o in archive["operators"].values()),
    ordinary=[m.n + len(cube(home / "spectrum" / f"pairs{o}.npz")["values"]) for o, m in enumerate(mv)],
)
for name, rows in (
    ("SPECTRAL_RESULTS", spectral),
    ("LOAD_PARTICIPATION", participation),
    ("GROUPS", grouped),
    ("LOCALIZATION", locations),
    ("PROJECTED_COMPLIANCE", projected),
    ("ANGLES", angles),
    ("METRICS", metric_rows),
    ("DELTA", comparison),
):
    table(out / (name + ".csv"), rows)
np.savez_compressed(out / "spaces.npz", **vectors)
save(out / "gate.json", data)
print(gate, ratios, flush=True)
