"""Field propagation at fixed connectivity with the B3c affine operators and quadratures."""

import math
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import numpy as np
import oracle as analytic
from common import FINE, HOME, dg, inf, load, no_product, origin, read, regions, rotations, save
from mechanics import Fields, rule
from post import Recovery, integrate


def qnorm(fields):
    a = fields[0].area
    total = 0.0
    for r, s, w in zip(*rule(True)):
        q = sum(f.shear(r, s)[0] for f in fields)
        total += w * np.sum(a * np.sum(q * q, axis=1))
    return math.sqrt(total)


def build(x, tri, p, array):
    u = np.zeros_like(p["u"])
    u[p["free"]] = array
    return Fields(x[tri, :2], u[p["dofs"]][tri], dg.T)


def pieces(F, delta, rounded_field, sign):
    tri, area, face, g, tile, seg, parent = regions.geometry(sign)
    roots, wt = np.polynomial.legendre.leggauss(12)
    u, v = [z.ravel() for z in np.meshgrid((roots + 1) / 2, (roots + 1) / 2)]
    w = np.outer(wt, wt).ravel() * (1 - u) / 2
    v = v * (1 - u)
    N = np.c_[1 - u - v, u, v]
    values = np.empty((6, len(face)))
    centre = F.x.mean(1)

    def sample(field, ix, rx, ry):
        factor = (field.S * field.tw / (2 * field.area))[ix, None]
        return field.mean[ix, 0, None] + factor * ry, field.mean[ix, 1, None] - factor * rx

    for start in range(0, len(face), 2048):
        sl = slice(start, start + 2048)
        f = face[sl]
        x, y = (N @ tri[sl]).transpose(2, 0, 1)
        rx, ry = x - centre[f, 0, None], y - centre[f, 1, None]
        qx, qy = sample(F, f, rx, ry)
        kx, ky = sample(delta, f, rx, ry)
        zx, zy = sample(rounded_field, f, rx, ry)
        ex = qx + regions.a / regions.s * np.cos(regions.a * x) * np.sin(regions.b * y)
        ey = qy + regions.b / regions.s * np.sin(regions.a * x) * np.cos(regions.b * y)
        values[:, sl] = area[sl] * np.stack(
            [
                (ex * ex + ey * ey) @ w,
                (2 * (ex * kx + ey * ky)) @ w,
                (kx * kx + ky * ky) @ w,
                ((ex + kx) ** 2 + (ey + ky) ** 2) @ w,
                ((zx - qx - kx) ** 2 + (zy - qy - ky) ** 2) @ w,
                ((zx - qx) ** 2 + (zy - qy) ** 2) @ w,
            ]
        )
    tile_values = np.array([np.bincount(tile[g], weights=z, minlength=5120) for z in values])
    slab = np.array([np.bincount(seg[g], weights=z) for z in values])
    return tile_values, slab


def identity(v):
    E0, inter, dd, ref, gap, native = v
    return dict(
        E0=E0,
        twice_inner=inter,
        delta2=dd,
        Eref=ref,
        closure=abs(ref - E0 - inter - dd) / ref,
        linear_pointgap=math.sqrt(max(0, gap) / dg.EXACT2),
        linear_gap_over_delta=math.sqrt(max(0, gap) / dd),
        observed_delta_relative=math.sqrt(native / dg.EXACT2),
        eta_Q=math.sqrt(dd / dg.EXACT2),
        rho=math.sqrt(dd / E0),
    )


def main(tag):
    no_product()
    start = time.perf_counter()
    dg.configure(80)
    root, key, prior, _ = origin(tag)
    dest = HOME / "fields" / tag
    dest.mkdir(exist_ok=False, parents=True)
    p = read(root / key / "primary.npz")
    z = read(HOME / "solves" / tag / "solution.npz")
    x, c = p["xyz"], p["conn"]
    terms = z["terms"]
    native = build(x, c, p, terms[0])
    shift = build(x, c, p, z["delta"])
    rr = p["u"].copy()
    rr[p["free"]] = z["rounded"]
    assert np.array_equal(rr[p["fixed"]], p["u"][p["fixed"]])
    u = rr[p["dofs"]]
    diag, F, _ = dg.decomposition(x, c, u, tag[:-2], tag, dest)
    reg = regions.calculate(tag, F, dest)
    rst = rotations.evaluate(tag, dest, F)
    case = load(root / "models" / key / "checks.json")
    R = Recovery(x, c, u, dg.T)
    energies, components = integrate(R, case, 12)
    ex = analytic.constants(dg.T)
    centre = R.center((0.5, 0.4))[0]["value"]
    work = math.fsum(p["rhs"] * z["rounded"])
    errors = dict(centre=abs(centre / ex["W"] - 1), work=abs(work / ex["work"] - 1), **energies["relative"])
    D = Recovery(x, c, (rr - p["u"])[p["dofs"]], dg.T)
    # Independent covariant matrix reconstruction of the propagated change.
    kb = 0.0
    for r, s, w in analytic.rule(True, 12):
        left = shift.shear(r, s)[0]
        right = D.evaluate(r, s)["Q"]
        kb += w * np.sum((2 * F.area) * np.sum((left - right) ** 2, axis=1))
    path = load(HOME / "solves" / tag / "summary.json")
    G = [
        dict(step=i, delta_Q_relative=qnorm([build(x, c, p, t)]) / math.sqrt(dg.EXACT2))
        for i, t in enumerate(terms[1:], 1)
    ]
    cells, slabs = pieces(native, shift, F, dg.MASKS[dg.CHOICE[tag[:-2]]])
    whole = identity(cells.sum(1))
    assert whole["closure"] <= 1e-10
    assert abs(whole["Eref"] / reg["plate"]["E"] - 1) <= 1e-9
    assert abs(whole["E0"] / load(prior / "regional.json")["plate"]["E"] - 1) <= 1e-10
    assert math.sqrt(kb / dg.EXACT2) <= 1e-8
    rrags = [dict(partition="all", zone="plate", **whole)]
    for label in ("A1", "A2", "A4", "B1", "B2", "B4", "B8", "B16"):
        for n, m in regions.regions(int(label[1:])).items():
            if np.any(m):
                row = identity(cells[:, m].sum(1))
                assert row["closure"] <= 1e-10
                rrags.append(dict(partition=label, zone=n, **row))
    dg.csvout(dest / "quadratic.csv", rrags)
    dg.csvout(dest / "steps_Q.csv", G)
    assert inf(np.array([areas["E"] for areas in reg["zones"]["B2"].values()])) > 0
    historic = load(prior / "review.json")["metrics"]
    compare = dict(
        Q=diag["Q"],
        checker=diag["phases"]["checker"]["fraction"],
        checker_relative=diag["phases"]["checker"]["relative"],
        Q_initial=historic["err_Q"],
        Q_interior25=reg["zones"]["B2"]["interior"]["relative"],
        Q_interior50=reg["zones"]["B4"]["interior"]["relative"],
        Q_core=reg["zones"]["B2"]["core"]["relative"],
        band_part=reg["zones"]["A1"]["band"]["share"],
        station=rst["station"],
        p_rms=diag["p_rms"],
        r_rms=diag["r_rms"],
        delta_rms=diag["delta_rms"],
        corner_rms=diag["corner_rms"],
        internal_rms=diag["internal_rms"],
        within=diag["within"],
        between=diag["between"],
        cell_mean=diag["cell_mean"],
        perp=diag["perp"],
        energy_Q_delta=whole["delta2"] / F.S,
        energy_Q_over_K=whole["delta2"] / (F.S * path["energy"]),
        strain_bound_observed=math.sqrt(F.S * path["energy"] / dg.EXACT2) if path["energy"] > 0 else None,
    )
    np.savez_compressed(
        dest / "propagation.npz",
        cell=cells,
        depth=slabs,
        mean_delta=shift.mean,
        mean0=native.mean,
        mean_ref=F.mean,
        tw_delta=shift.tw,
        xyz=x,
        conn=c,
        corner_delta=(rr - p["u"])[p["dofs"]],
        corner_delta_split=build_corner(p, z["delta"]),
        internal_delta=shift.internal,
        internal0=native.internal,
        internal_ref=F.internal,
    )
    save(
        dest / "comparison.json",
        dict(
            tag=tag,
            metrics=compare,
            center_m=centre,
            work=work,
            errors=errors,
            quadratic=whole,
            quadrature_closure=reg["max_gap"],
            energies=energies["energies"],
            widths=reg["widths"],
            correction_q=G,
            seconds=time.perf_counter() - start,
            independent_operator_gap=math.sqrt(kb / dg.EXACT2),
            groups=diag["groups"],
            phase=diag["phases"],
            reproduction=abs(diag["Q"] - errors["Q"]),
            initial_dyadic=path["rows"][0]["B1"],
        ),
    )
    no_product()
    print(tag, "propagation", whole, compare, flush=True)


def build_corner(p, shift):
    v = np.zeros_like(p["u"])
    v[p["free"]] = shift
    return v[p["dofs"]]


if __name__ == "__main__":
    assert sys.argv[1] in FINE
    main(sys.argv[1])
