"""B3a edge reconstruction and a priori crossed modes. Arithmetic on supplied nodal values."""

import csv
import sys
from pathlib import Path

import numpy as np
from threadpoolctl import threadpool_info

HERE = Path(__file__).resolve().parent
B1 = HERE.parent / "l02_b1"
B3A = HERE / "b3a"
sys.path[:0] = [str(HERE), str(B1), str(B3A)]
import controls
import precise
from evidence import inf, load
from mechanics import Fields, dot, nu, oracle, rule, s, sq

PLAN = load(HERE / "contract.json")
REF = PLAN["reference"]
T = 0.002
CHOICE = dict(DAM="checker", AC="constant", COL="columns")


def configure(nx):
    global NX, NY, H, IX, JY, MASKS, CORNERS
    assert nx in (40, 80)
    NX, NY, H = nx, 4 * nx // 5, 1.0 / nx
    IX, JY = np.indices((NX, NY)).reshape(2, -1)
    MASKS = dict(checker=(-1.0) ** (IX + JY), columns=(-1.0) ** IX, constant=np.ones(len(IX)))
    a = IX * (NY + 1) + JY
    CORNERS = np.stack([a, a + NY + 1, a + NY + 2, a + 1], axis=1)


configure(40)
EXACT2 = 0.8 / (4 * s)


def pool():
    data = threadpool_info()
    assert data and all(p["num_threads"] == 1 for p in data)
    return data


def csvout(p, rows):
    with p.open("x", encoding="utf8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0])
        writer.writeheader()
        writer.writerows(rows)


def state(p):
    with np.load(p / "primary.npz", allow_pickle=False) as z:
        return z["xyz"], z["conn"], z["u"][z["dofs"]]


def conn(key):
    ac = CORNERS[:, [[0, 1, 2], [0, 2, 3]]]
    bd = CORNERS[:, [[0, 1, 3], [1, 2, 3]]]
    return np.where(MASKS[CHOICE[key]][:, None, None] > 0, ac, bd).reshape(-1, 3)


def check_geometry(x, c, key):
    assert np.array_equal(c, conn(key))
    i, j = np.indices((NX + 1, NY + 1)).reshape(2, -1)
    assert inf(x - np.c_[i / NX, 0.8 * j / NY, np.zeros_like(i)]) < 1e-14


def project(e, Q, sign, area, err):
    z = sign[:, None] * Q[:, ::-1]
    denom = area @ (z * z)
    coeff = (area @ (z * e)) / denom
    part = denom @ (coeff**2)
    return dict(ax=coeff[0], ay=coeff[1], fraction=part / err, relative=np.sqrt(part / EXACT2))


def sum2(v):
    return v[0::2] + v[1::2]


def closure(total, *parts):
    assert np.all(total > 0)
    return abs(total - sum(parts)) / total


def decomposition(x, c, u, key, tag, output=None):
    check_geometry(x, c, key)
    field = Fields(x[c, :2], u[c], T)
    areas = field.area
    cell_area = sum2(areas)

    def average(z):
        return sum2(areas[:, None] * z) / cell_area[:, None]

    errs = []
    mu = np.zeros_like(field.mean)
    ref = np.zeros_like(mu)
    err, ref2, para, perp, osc, qh = [np.zeros(len(c)) for _ in range(6)]
    for r, z, wt in zip(*rule(True)):
        pos = np.array([1 - r - z, r, z]) @ field.x
        Q = oracle(pos, field.D, field.S)[3]
        q = field.shear(r, z)[0]
        e = q - Q
        errs.append((wt, e))
        mu += wt * e
        ref += wt * Q
        err += wt * sq(e)
        ref2 += wt * sq(Q)
        qh += wt * sq(q)
        para += wt * dot(e, Q) ** 2 / sq(Q)
        perp += wt * (e[:, 0] * Q[:, 1] - e[:, 1] * Q[:, 0]) ** 2 / sq(Q)
        osc += wt * sq(q - field.mean)
    mean = average(mu)
    target = average(ref)
    cellmean = mean.repeat(2, axis=0)
    total = areas * err
    E = total.sum()
    elemmean = areas * sq(mu)
    var = areas * sum(wt * sq(e - mu) for wt, e in errs)
    within = sum2(var)
    between = sum2(areas * sq(mu - cellmean))
    M = cell_area * sq(mean)
    V = sum2(areas * sum(wt * sq(e - cellmean) for wt, e in errs))
    ET = sum2(total)
    R = sum2(areas * ref2)
    assert abs(R.sum() / EXACT2 - 1) < 1e-12
    defects = dict(
        element=closure(total, elemmean, var).max(),
        cell=closure(ET, M, V).max(),
        nested=closure(ET, M, between, within).max(),
        directions=closure(err, para, perp).max(),
        full=abs(E - M.sum() - within.sum() - between.sum()) / E,
    )
    phases = {k: project(mean, target, sig, cell_area, E) for k, sig in MASKS.items()}
    sigma = MASKS[CHOICE[key]]
    groups = {}
    for axis in (0, 1):
        ids = np.arange(len(IX)).reshape(NX, NY)
        lft = np.take(ids, range(0, ids.shape[axis], 2), axis=axis).ravel()
        right = np.take(ids, range(1, ids.shape[axis], 2), axis=axis).ravel()
        W = cell_area[lft] + cell_area[right]
        g = (cell_area[lft, None] * mean[lft] + cell_area[right, None] * mean[right]) / W[:, None]
        den = ET[lft] + ET[right]
        left = cell_area[lft] * sq(mean[lft] - g) + cell_area[right] * sq(mean[right] - g)
        defects["pair_" + "xy"[axis]] = closure(den, W * sq(g), left, V[lft], V[right]).max()
        groups["xy"[axis]] = dict(
            opposed=np.mean(dot(mean[lft], mean[right]) < 0), retained=W @ sq(g) / M.sum(), total_fraction=W @ sq(g) / E
        )
    zones = {}
    edge = (IX == 0) | (IX == NX - 1) | (JY == 0) | (JY == NY - 1)
    core = (IX >= NX // 4) & (IX < 3 * NX // 4) & (JY >= NY // 4) & (JY < 3 * NY // 4)
    masks = dict(edge=edge, interior=~edge, core=core, AC=sigma > 0, BD=sigma < 0)
    for k, mask in masks.items():
        if np.any(mask):
            zones[k] = dict(
                count=mask.sum(),
                share=ET[mask].sum() / E,
                relative=np.sqrt(ET[mask].sum() / R[mask].sum()),
                mean_share=M[mask].sum() / ET[mask].sum(),
                signed=project(mean[mask], target[mask], np.ones(mask.sum()), cell_area[mask], ET[mask].sum()),
            )
    # Exact square-cell operator for these right triangular facets.
    w = u[:, 2]
    v = np.c_[u[:, 4], -u[:, 3]]
    wa, wb, wc, wd = w[CORNERS].T
    p = np.c_[wb - wa + wc - wd, wd - wa + wc - wb] / (2 * H) + v[CORNERS].mean(1)
    slope = np.c_[wb - wa + wc - wd, wd - wa + wc - wb] / (2 * H)
    vbar = v[CORNERS].mean(1)
    va, vb, vc, vd = v[CORNERS].transpose(1, 0, 2)
    mixed = ((va - vb) + (vc - vd)) / 4
    hd, hn = 4.05 * field.D / H**2 * (2 * (1 - nu) + (1 + nu) * np.array([0.5, 1.5]))
    fd, fn = hd / (hd + field.S / 4), hn / (hn + field.S / 4)
    f, k = (fd + fn) / 2, (fd - fn) / 2
    parts = dict(
        p_iso=field.S * f * p,
        p_cross=field.S * k * sigma[:, None] * p[:, ::-1],
        r_exchange=field.S * fd / 3 * mixed[:, ::-1],
        r_cross=field.S * fd / 3 * sigma[:, None] * mixed,
        target=-target,
    )

    def relnorm(z):
        return np.sqrt(cell_area @ sq(z) / EXACT2)

    def rms(z):
        return np.sqrt(sq(z).mean())

    terms = {}
    for label, y in parts.items():
        proj = project(y, target, sigma, cell_area, E)
        terms[label] = dict(ax=proj["ax"], ay=proj["ay"], norm=relnorm(y), signed_share=cell_area @ dot(y, mean) / E)

    def rotations(v):
        return np.c_[-v[:, 1], v[:, 0]]

    ri = rotations(field.internal)
    delta = rotations(field.delta)
    result = dict(
        id=tag,
        mesh=key,
        Q=np.sqrt(E / EXACT2),
        E=E,
        element_mean=elemmean.sum() / E,
        within=within.sum() / E,
        between=between.sum() / E,
        cell_mean=M.sum() / E,
        cell_variance=V.sum() / E,
        parallel=areas @ para / E,
        perp=areas @ perp / E,
        osc=np.sqrt(areas @ osc / EXACT2),
        Us=(areas @ qh) / (2 * field.S),
        defects=defects,
        closure_ok=max(defects.values()) <= 1e-10,
        biases=dict(vector=cell_area @ mean / cell_area.sum(), along=cell_area @ dot(mean, target) / EXACT2),
        phases=phases,
        groups=groups,
        zones=zones,
        terms=terms,
        operator_identity=relnorm(sum(parts.values()) - mean),
        fd=fd,
        fn=fn,
        cond=field.cond.max(),
        station=2 * np.linalg.norm(field.station) / (field.S * np.linalg.norm(field.g)),
        p_rms=rms(p),
        r_rms=rms(mixed),
        corner_rms=rms(v),
        internal_rms=rms(ri),
        delta_rms=rms(delta),
        before_delta=relnorm(average(field.S * field.g) - target),
        q_rms_percentiles=np.percentile(np.sqrt(ET / cell_area), [50, 90, 95, 99, 100]),
    )
    if output is not None:
        result["adjacency"] = list(
            controls.adjacency(tag, c, x[:, :2], [dict(ex=a, ey=b, area=t) for (a, b), t in zip(mu, areas)])
        )
        result["quadrature"] = controls.directional(field, dict(id=tag, err2=E, perp=result["perp"]))
        sample = list(precise.compare(dict(id=tag, t=T), NX, NY, field, u[c]))
        csvout(output / "decimal.csv", sample)
        result["extended"] = dict(
            precise.check(),
            points=len(sample),
            dQ=max(row["abs_dQ"] for row in sample),
            dR=max(row["abs_dRmax"] for row in sample),
        )
        np.savez_compressed(
            output / "fields.npz",
            slope=slope,
            vbar=vbar,
            cell_ref2=R,
            station=field.station,
            cond=field.cond,
            grad=field.grad,
            g=field.g,
            tw=field.tw,
            corners=u[:, 3:5],
            internal=ri,
            delta=delta,
            meanQ=field.mean,
            mean_error=mu,
            total2=total,
            element_mean2=elemmean,
            variance2=var,
            parallel2=areas * para,
            perp2=areas * perp,
            Qref_mean=target,
            cell_error=mean,
            area=cell_area,
            cell_total2=ET,
            cell_mean2=M,
            cell_between2=between,
            cell_variance2=V,
            cell_within2=within,
            p=p,
            r=mixed,
            sigma=sigma,
            **parts,
        )
        csvout(
            output / "cells.csv",
            [
                dict(
                    i=i,
                    j=j,
                    sigma=sigma[n],
                    area=cell_area[n],
                    ex=mean[n, 0],
                    ey=mean[n, 1],
                    Qx=target[n, 0],
                    Qy=target[n, 1],
                    error2=ET[n],
                    mean2=M[n],
                    between2=between[n],
                    within2=within[n],
                    variance2=V[n],
                    px=p[n, 0],
                    py=p[n, 1],
                    rx=mixed[n, 0],
                    ry=mixed[n, 1],
                )
                for n, (i, j) in enumerate(zip(IX, JY))
            ],
        )
    return result, field, dict(ET=ET, p=p, r=mixed, mean=mean, area=cell_area, R=R)
