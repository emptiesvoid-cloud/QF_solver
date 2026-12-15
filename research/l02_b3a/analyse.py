"""L02-B3a. Fixed archived states only, no product import or global system."""

import csv
import hashlib
import json
import platform
import sys
from pathlib import Path

import numpy as np
from threadpoolctl import threadpool_info

here = Path(__file__).resolve().parent
sys.path.insert(0, str(here))
import precise  # noqa: E402
from mechanics import Fields, check_grid, dot, mv, oracle, rule, s, sq  # noqa: E402

ref, work = map(Path, sys.argv[1:])
root = work / "input" / "campaign"
out = work / "results"
out.mkdir(exist_ok=True)


def load(p):
    return json.loads(p.read_text(encoding="utf8"))


def save(name, obj):
    (out / name).write_text(json.dumps(obj, indent=2, allow_nan=False), encoding="utf8")


def sha(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def table(name, rows):
    with (out / (name + ".csv")).open("w", newline="", encoding="utf8") as f:
        wr = csv.DictWriter(f, fieldnames=rows[0])
        wr.writeheader()
        wr.writerows(rows)


def norm(x):
    return np.sqrt(sq(x))


def defect(total, *terms):
    assert np.all(total > 0)
    return abs(total - sum(terms)) / total


def one(c, el, macro, hp, regions):
    key, nx, ny, t = [c[k] for k in ("id", "nx", "ny", "t")]
    f = root / key
    data = dict(np.load(f / "primary.npz", allow_pickle=False))
    xyz, con, dofs = [data[k] for k in ("xyz", "conn", "dofs")]
    nodal = data["u"][dofs]
    with np.load(root / "models" / key / "preflight.npz") as pre:
        assert all(np.array_equal(pre[k], data[k]) for k in ["dofs", "xyz", "conn", "fixed"])
        assert np.max(abs(data["f"][dofs] - pre["f12"])) / np.max(abs(pre["f12"])) <= 1e-12
    assert np.max(abs(xyz[:, 2])) == np.max(abs(nodal[:, [0, 1, 5]])) == 0
    tri = c["family"] == "MITC3"
    check_grid(xyz[:, :2], con, nx, ny, tri)
    u = nodal[con]
    F = Fields(xyz[con, :2], u, t)
    A = F.area
    m = 1 + tri
    n = len(A)
    assert abs(A.sum() - 0.8) < 1e-13
    rec = load(f / "metrics.json")
    assert sha(f / "primary.npz") == rec["state_sha256"]
    native = dict(np.load(f / "native-fields.npz", allow_pickle=False))
    R = native["frame"][:, :2, :2]
    assert np.array_equal(native["indices"], np.arange(n))
    assert np.max(abs(native["frame"][:, 2] - [0, 0, 1])) < 1e-13
    assert np.max(abs(np.linalg.det(R) - 1)) < 1e-13
    assert np.max(abs(native["natural"] - (1 / 3 if tri else 0))) < 1e-13
    center = 1 / 3 if tri else 0.5
    x0, w0, v0, M0, (q0, *_) = F.all(center, center)
    assert np.max(abs(x0 - native["points"][:, :2])) < 1e-13
    nq = mv(R.transpose(0, 2, 1), native["Q"])
    assert np.max(abs(nq - mv(R.transpose(0, 2, 1), native["gamma"]) * F.S)) < 1e-12
    internal_gap = cond = station = None
    if tri:
        with np.load(f / "recovered.npz") as prev:
            rr = prev["internal_rotation"]
        internal_gap = np.linalg.norm(rr - np.c_[-F.internal[:, 1], F.internal[:, 0]]) / np.linalg.norm(rr)
        cond = F.cond.max()
        station = 2 * np.linalg.norm(F.station) / (F.S * np.linalg.norm(F.g))
    prec = list(precise.compare(c, nx, ny, F, u))
    hp.extend(prec)
    err, ref2, perp, osc, qh2, parallel, bubble, grad2, rot2, compatible = [np.zeros(n) for _ in range(10)]
    acc = np.zeros((3, 2))
    dev = []
    mean = np.zeros((n, 2))
    qex = np.zeros_like(mean)
    ratios = []
    for r, z, wt in zip(*rule(tri)):
        x, w, v, M, (q, g, theta, db) = F.all(r, z)
        W, V, P, Q = oracle(x, F.D, F.S)
        for k, (h, p) in enumerate([(w, W), (v, V), (M, P)]):
            weights = [1, 1, 2] if k == 2 else 1
            acc[k] += wt * np.array(
                [
                    np.sum(A * (np.sum((h - p) ** 2 * weights, axis=1) if k else (h - p) ** 2)),
                    np.sum(A * (np.sum(p * p * weights, axis=1) if k else p * p)),
                ]
            )
        e = q - Q
        dev.append((wt, e))
        mean += wt * e
        qex += wt * Q
        err += wt * sq(e)
        ref2 += wt * sq(Q)
        perp += wt * (e[:, 0] * Q[:, 1] - e[:, 1] * Q[:, 0]) ** 2 / sq(Q)
        parallel += wt * dot(e, Q)
        osc += wt * sq(q - q0)
        qh2 += wt * sq(q)
        grad2 += wt * sq(F.S * g)
        rot2 += wt * sq(F.S * theta)
        bubble += wt * sq(F.S * db)
        compatible += wt * sq(F.S * (g + v) - Q)
        ratios.append((norm(g) + norm(theta) + norm(db)) * F.S / norm(q))
    var = sum(wt * sq(e - mean) for wt, e in dev)
    T = A * err
    B = A * sq(mean)
    V = A * var
    df = defect(T, B, V)

    def group(y):
        return y.reshape(nx * ny, m, *y.shape[1:]).sum(1)

    area = group(A)

    def avg(y):
        return group(A[:, None] * y) / area[:, None]

    mu = avg(mean)
    Qbar = avg(qex)
    ET, EV = group(T), group(V)
    EQ = group(A * ref2)
    D2 = area * sq(mu)
    rep = mu.repeat(m, axis=0)
    Dvar = group(A * sum(wt * sq(e - rep) for wt, e in dev))
    pair = group(A * sq(mean - rep)) if tri else np.zeros_like(ET)
    dm = defect(ET, D2, Dvar)
    nest = defect(ET, D2, pair, EV)
    assert max(df.max(), dm.max(), nest.max()) <= 1e-10
    qnorm = np.sqrt(EQ.sum())
    assert abs(qnorm - np.sqrt(0.8 / (4 * s))) < 1e-14
    total = T.sum()
    rel = np.sqrt(total) / qnorm
    gap = abs(rel - rec["errors"]["Q"])
    assert gap <= 1e-9, (key, gap)
    other = np.sqrt(acc[:, 0] / acc[:, 1])
    othergap = max(abs(v - rec["errors"][k]) for v, k in zip(other, ["w", "rot", "M"]))
    assert othergap < 1e-9
    i, j = np.indices((nx, ny)).reshape(2, -1)
    even = (i + j) % 2 == 0
    sign = np.where(even, 1, -1)
    edge = (i == 0) | (j == 0) | (i == nx - 1) | (j == ny - 1)
    core = (abs((i + 0.5) / nx - 0.5) <= 0.25) & (abs((j + 0.5) / ny - 0.5) <= 0.25)
    # Error projection on the parity-modulated interchange of the exact components.
    Z = sign[:, None] * Qbar[:, ::-1]
    amp = area @ dot(mu, Z) / (area @ sq(Z))
    part = amp**2 * (area @ sq(Z)) / total
    ampX = area @ (mu[:, 0] * Z[:, 0]) / (area @ (Z[:, 0] ** 2))
    ampY = area @ (mu[:, 1] * Z[:, 1]) / (area @ (Z[:, 1] ** 2))
    partXY = area @ sq(Z * np.array([ampX, ampY])) / total
    for label, mask in [
        ("AC_even", even),
        ("BD_odd", ~even),
        ("edge", edge),
        ("interior", ~edge),
        ("core", core),
    ]:

        def integ(y):
            return area[mask] @ y[mask]

        regions.append(
            dict(
                id=key,
                zone=label,
                cells=mask.sum(),
                area=area[mask].sum(),
                fraction=ET[mask].sum() / total,
                relative=np.sqrt(ET[mask].sum() / EQ[mask].sum()),
                rms=np.sqrt(ET[mask].sum() / area[mask].sum()),
                mean_share=D2[mask].sum() / ET[mask].sum(),
                ex_on_Qy=integ(mu[:, 0] * Qbar[:, 1]) / integ(Qbar[:, 1] ** 2),
                ey_on_Qx=integ(mu[:, 1] * Qbar[:, 0]) / integ(Qbar[:, 0] ** 2),
                along_Q=integ(dot(mu, Qbar)) / integ(sq(Qbar)),
            )
        )
    cos = np.full(len(area), np.nan)
    if tri:
        p, h = mean[::2], mean[1::2]
        cos = dot(p, h) / norm(p) / norm(h)
    for k in range(n):
        cell = k // m
        el.append(
            dict(
                id=key,
                element=k,
                i=i[cell],
                j=j[cell],
                half=k % m,
                area=A[k],
                x=x0[k, 0],
                y=x0[k, 1],
                Qx=q0[k, 0],
                Qy=q0[k, 1],
                ref_mean_x=qex[k, 0],
                ref_mean_y=qex[k, 1],
                ex=mean[k, 0],
                ey=mean[k, 1],
                total=T[k],
                mean2=B[k],
                variance=V[k],
                defect=df[k],
                exact2=A[k] * ref2[k],
                perp2=A[k] * perp[k],
                raw_variance=A[k] * osc[k],
                RX_internal=-F.internal[k, 1] if tri else None,
                RY_internal=F.internal[k, 0] if tri else None,
                RX_delta=-F.delta[k, 1] if tri else None,
                RY_delta=F.delta[k, 0] if tri else None,
                native_gap=norm(nq[k] - q0[k]),
            )
        )
    for cell in range(len(area)):
        macro.append(
            dict(
                id=key,
                i=i[cell],
                j=j[cell],
                sign=sign[cell],
                edge=int(edge[cell]),
                area=area[cell],
                ex=mu[cell, 0],
                ey=mu[cell, 1],
                ref_mean_x=Qbar[cell, 0],
                ref_mean_y=Qbar[cell, 1],
                total=ET[cell],
                mean2=D2[cell],
                variance=Dvar[cell],
                within=EV[cell],
                between=pair[cell],
                defect=dm[cell],
                nested_defect=nest[cell],
                cos_pair=cos[cell] if tri else None,
                exact2=EQ[cell],
            )
        )
    us = A @ qh2 / (2 * F.S)
    ratio = np.array(ratios)
    return dict(
        id=key,
        nx=nx,
        ny=ny,
        t_mm=round(t * 1000),
        family=c["family"],
        N=c["level"],
        elements=n,
        Q_relative=rel,
        Q_B1=rec["errors"]["Q"],
        gap=gap,
        Q_abs=np.sqrt(total),
        Q_exact=qnorm,
        w=other[0],
        rot=other[1],
        M=other[2],
        other_gap=othergap,
        err2=total,
        elem_mean=B.sum() / total,
        within=V.sum() / total,
        macro_mean=D2.sum() / total,
        between=pair.sum() / total,
        macro_var=Dvar.sum() / total,
        opposite=np.mean(cos < 0) if tri else None,
        cos_median=np.median(cos) if tri else None,
        perp=A @ perp / total,
        parallel_bias=A @ parallel / qnorm**2,
        raw_osc_rel=np.sqrt(A @ osc) / qnorm,
        edge_share=ET[edge].sum() / total,
        interior=np.sqrt(ET[~edge].sum() / EQ[~edge].sum()),
        core=np.sqrt(ET[core].sum() / EQ[core].sum()),
        amp=amp,
        part=part,
        ampX=ampX,
        ampY=ampY,
        partXY=partXY,
        grad_rel=np.sqrt(A @ grad2) / qnorm,
        rotation_rel=np.sqrt(A @ rot2) / qnorm,
        bubble_rel=np.sqrt(A @ bubble) / qnorm,
        cancellation=(np.sqrt(A @ grad2) + np.sqrt(A @ rot2) + np.sqrt(A @ bubble)) / np.sqrt(A @ qh2),
        cancel_p50=np.median(ratio),
        cancel_p99=np.percentile(ratio, 99),
        cancel_max=ratio.max(),
        compatible_error_rel=np.sqrt(A @ compatible) / qnorm,
        native_gap=np.sqrt(A @ sq(q0 - nq)) / qnorm,
        native_center_error=np.sqrt(A @ sq(nq - oracle(x0, F.D, F.S)[3])) / qnorm,
        cond=cond,
        station=station,
        internal_gap=internal_gap,
        Us=us,
        Us_gap=abs(us / rec["integrations"]["operator"]["energies"]["Us"] - 1),
        defect_el=df.max(),
        defect_cell=dm.max(),
        defect_nested=nest.max(),
        hp_abs=max(row["abs_dQ"] for row in prec),
        hp_rms_rel=np.linalg.norm([p["abs_dQ"] for p in prec])
        / np.linalg.norm([[p["Qx64"], p["Qy64"]] for p in prec]),
        primary_sha256=rec["state_sha256"],
    )


if __name__ == "__main__":
    checks = precise.check()
    inventory = load(work / "input/SHA256.json")["files"]
    assert len(inventory) == 837 and {
        p.relative_to(work / "input").as_posix() for p in (work / "input").rglob("*") if p.is_file()
    } == set(inventory) | {"SHA256.json"}
    bundle = ref / "research/l02_b1/evidence.tar.xz"
    assert sha(bundle) == load(here / "plan.json")["archive"]
    checks.update(
        archive=sha(bundle),
        inventory_sha256=sha(work / "input/SHA256.json"),
        members=len(inventory),
        numpy=np.__version__,
        python=sys.version,
        os=platform.platform(),
        longdouble_bits=int(np.finfo(np.longdouble).nmant + 1),
    )
    els, cells, hp, regions, summary = [], [], [], [], []
    for c in load(ref / "research/l02_b1/contract.json")["cases"]:
        if c["kind"] != "plate" or c["distorted"]:
            continue
        row = one(c, els, cells, hp, regions)
        summary.append(row)
        print(
            row["id"],
            *(
                round(row[k], 6)
                for k in ["Q_relative", "macro_mean", "between", "within", "ampX", "ampY", "partXY"]
            ),
            flush=True,
        )
    assert (len(summary), len(els), len(cells), len(hp)) == (18, 15120, 10080, 648)
    checks.update(blas=threadpool_info(), input_count=len(summary))
    assert checks["blas"] and all(i["num_threads"] == 1 for i in checks["blas"])
    save("checks.json", checks)
    for name, rows in [
        ("states", summary),
        ("elements", els),
        ("macrocells", cells),
        ("precision", hp),
        ("zones", regions),
    ]:
        table(name, rows)
