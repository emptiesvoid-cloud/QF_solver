"""Physical integration of error on clipped native triangles. No finite element solve."""

from functools import lru_cache

import diagnostic as dg
import numpy as np
from evidence import save
from mechanics import a, b, s

UNIT = dg.PLAN["measure"]["h"]
SUB = dg.PLAN["measure"]["subdivisions"]
DEEP = round(dg.PLAN["measure"]["profile_depth"] / UNIT)
IX, JY = np.indices((80, 64)).reshape(2, -1)
DX, DY = np.minimum(IX, 79 - IX), np.minimum(JY, 63 - JY)
RING = np.minimum(DX, DY)
CORNER = np.maximum(DX, DY)
CORE = (DX >= 20) & (DY >= 16)
CARDINAL = ["left", "right", "bottom", "top"]
CORNERS = ["SW", "SE", "NW", "NE"]
LIMIT = dg.PLAN["limits"]["decomposition"]


def split_unit_rect(x0, x1, y0, y1, sign, shift):
    # Distances in units of 12.5 mm. Every cut and diagonal intercept is dyadic.
    pts = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    for face, reverse in enumerate((1, -1)):

        def signed(p):
            x, y = p
            return reverse * (sign * x - y + shift)

        poly = []
        for p, q in zip(pts, pts[1:] + pts[:1]):
            l0, l1 = signed(p), signed(q)
            if l0 >= 0:
                poly.append(p)
            if l0 * l1 < 0:
                t = l0 / (l0 - l1)
                poly.append((p[0] + t * (q[0] - p[0]), p[1] + t * (q[1] - p[1])))
        for j in range(1, len(poly) - 1):
            yield face, [poly[0], poly[j], poly[j + 1]]


@lru_cache(maxsize=None)
def pattern(left, right, bottom, top, n, sign, shift):
    def rectangle(x0, x1, y0, y1):
        if right:
            x0, x1 = 1 - x1, 1 - x0
        if top:
            y0, y1 = 1 - y1, 1 - y0
        return split_unit_rect(x0, x1, y0, y1, sign, shift)

    sequence = []
    for j in range(n):
        low, high = j / n, (j + 1) / n
        cutx = left or right
        cuty = bottom or top
        assert cutx or cuty
        # The corner L is split into two disjoint rectangles.
        pieces = []
        if cutx:
            pieces.extend(rectangle(low, high, low if cuty else 0, 1))
        if cuty and (not cutx or high < 1):
            pieces.extend(rectangle(high if cutx else 0, 1, low, high))
        sequence.append(pieces)
    return sequence


def geometry(signs):
    count = 80 // dg.NX
    parent = (IX // count) * dg.NY + JY // count
    pieces, faces, groups, cell, segment = [], [], [], [], []
    for idx, (i, j, k, p) in enumerate(zip(IX, JY, RING, parent)):
        i, j, k, p = map(int, (i, j, k, p))
        sign = int(signs[p])
        shift = sign * (i % count) - (j % count) + (count if sign < 0 else 0)
        n = SUB if k < DEEP else 1
        for seq, part in enumerate(pattern(i == k, 79 - i == k, j == k, 63 - j == k, n, sign, shift)):
            seg = k * SUB + seq if k < DEEP else DEEP * SUB + k - DEEP
            for half, tri in part:
                pieces.append(tri)
                faces.append(2 * p + half)
                groups.append(len(cell))
            cell.append(idx)
            segment.append(seg)
    cell = np.array(cell)
    groups = np.array(groups)
    xy = np.array(pieces)
    e1, e2 = xy[:, 1] - xy[:, 0], xy[:, 2] - xy[:, 0]
    areas = (e1[:, 0] * e2[:, 1] - e1[:, 1] * e2[:, 0]) * UNIT**2 / 2
    assert areas.min() > 0
    xy += np.c_[IX, JY][cell[groups], None, :]
    return xy * UNIT, areas, np.array(faces), groups, cell, np.array(segment), parent


def integrate(F, tri, areas, faces, order):
    # J^-1 J90 J^-T = J90/detJ in 2D with J90(x,y)=(y,-x).
    coeff = F.S * F.tw / (2 * F.area)
    centre = F.x.mean(1)
    roots, wt = np.polynomial.legendre.leggauss(order)
    u, v = [z.ravel() for z in np.meshgrid((roots + 1) / 2, (roots + 1) / 2)]
    w = np.outer(wt, wt).ravel() * (1 - u) / 2
    v = v * (1 - u)
    N = np.c_[1 - u - v, u, v]
    E, R, P = np.empty((3, len(faces)))
    for start in range(0, len(faces), 2048):
        sl = slice(start, start + 2048)
        f = faces[sl]
        x, y = (N @ tri[sl]).transpose(2, 0, 1)
        qx = -a / s * np.cos(a * x) * np.sin(b * y)
        qy = -b / s * np.sin(a * x) * np.cos(b * y)
        ex = F.mean[f, 0, None] + coeff[f, None] * (y - centre[f, 1, None]) - qx
        ey = F.mean[f, 1, None] - coeff[f, None] * (x - centre[f, 0, None]) - qy
        err = ex**2 + ey**2
        E[sl] = areas[sl] * (err @ w)
        R[sl] = areas[sl] * ((qx * qx + qy * qy) @ w)
        P[sl] = np.sqrt(err.max(axis=1))
    return E, R, P


def ref_rectangle(x0, x1, y0, y1):
    def terms(k, u, v):
        d = (v - u) / 2
        c = (np.sin(2 * k * v) - np.sin(2 * k * u)) / (4 * k)
        return d + c, d - c

    xc, xs = terms(a, x0, x1)
    yc, ys = terms(b, y0, y1)
    return (a * a * xc * ys + b * b * xs * yc) / s**2


def regions(width):
    sides = dict(
        left=(IX < width) & (DY >= width),
        right=(79 - IX < width) & (DY >= width),
        bottom=(JY < width) & (DX >= width),
        top=(63 - JY < width) & (DX >= width),
    )
    for label, check in zip(
        CORNERS, [(IX < 40) & (JY < 32), (IX >= 40) & (JY < 32), (IX < 40) & (JY >= 32), (IX >= 40) & (JY >= 32)]
    ):
        sides[label] = (CORNER < width) & check
    band = RING < width
    assert np.array_equal(sum(mask.astype(int) for mask in sides.values()), band.astype(int))
    return dict(
        band=band,
        interior=~band,
        core=CORE,
        intermediate=~band & ~CORE,
        corners=CORNER < width,
        sides=band & (CORNER >= width),
        **sides,
    )


def quantiles(rms, area):
    indices = np.argsort(rms)
    sums = np.cumsum(area[indices])
    return rms[indices[np.searchsorted(sums, np.array([0.50, 0.90, 0.95, 0.99, 1]) * sums[-1])]]


def stats(E, R, A, peak, total):
    e, r, z = E.sum(), R.sum(), A.sum()
    assert min(e, r, z) > 0
    q = quantiles(np.sqrt(E / A), A)
    return dict(
        pieces=len(E),
        area=z,
        E=e,
        R=r,
        L2=np.sqrt(e),
        relative=np.sqrt(e / r),
        over_global2=e / dg.EXACT2,
        over_global=np.sqrt(e / dg.EXACT2),
        share=e / total,
        mse=e / z,
        rms=np.sqrt(e / z),
        p50=q[0],
        p90=q[1],
        p95=q[2],
        p99=q[3],
        maximum=q[4],
        sampled_max=peak.max(),
    )


def calculate(tag, F, folder):
    with np.load(folder / "fields.npz") as v:
        z = dict(v)
    signs = z["sigma"]
    tri, area, face, g, cell, seg, parent = geometry(signs)
    E8, R8, _ = integrate(F, tri, area, face, 8)
    E, R, P = integrate(F, tri, area, face, 12)
    total = z["total2"].sum()
    defects = {}

    def gap(label, x, y):
        err = float(np.max(np.abs(x - y) / np.abs(y)))
        defects[label] = err
        assert err <= LIMIT, (tag, label, err)

    def binmax(idx, y):
        p = np.zeros(idx.max() + 1)
        np.maximum.at(p, idx, y)
        return p

    def add(idx, *values):
        return tuple(np.bincount(idx, weights=y) for y in values)

    gap("facet_area", np.bincount(face, area), F.area)
    gap("facet_E", np.bincount(face, E), z["total2"])
    e, r, ar = add(g, E, R, area)
    coarse, coarse_r = add(g, E8, R8)
    gap("strip_E8_E12_over_total", total + np.sum(abs(e - coarse)), total)
    gap("strip_R8_R12_over_total", dg.EXACT2 + np.sum(abs(r - coarse_r)), dg.EXACT2)
    peak = binmax(g, P)
    ec, rc, ac = add(cell, e, r, ar)
    pc = binmax(cell, peak)
    gap("tile_area", ac, UNIT**2)
    gap("tile_analytic_R", rc, ref_rectangle(IX * UNIT, (IX + 1) * UNIT, JY * UNIT, (JY + 1) * UNIT))
    gap("tile_E_to_native", np.bincount(parent, ec), z["cell_total2"])
    gap("integral_E", ec.sum(), total)
    gap("integral_R", rc.sum(), dg.EXACT2)
    np.savez_compressed(
        folder / "integration.npz",
        tile=cell,
        depth_bin=seg,
        E=e,
        R=r,
        area=ar,
        max_sample=peak,
        E8=coarse,
        R8=coarse_r,
        common_E=ec,
        common_R=rc,
        common_area=ac,
        common_max=pc,
        parent=parent,
    )

    def measure(mask):
        return stats(ec[mask], rc[mask], ac[mask], pc[mask], total)

    def check_partition(label, rows):
        for metric, ref in [("E", total), ("R", dg.EXACT2), ("area", 0.8)]:
            gap(label + "_" + metric, sum(row[metric] for row in rows), ref)

    allzone = measure(np.ones_like(IX, dtype=bool))
    table = [dict(id=tag, partition="all", width_m=0, layers=0, zone="plate", **allzone)]
    zones = {}
    for family, widths in [("A", [int(k * 80 / dg.NX) for k in (1, 2, 4)]), ("B", [1, 2, 4, 8, 16])]:
        for w in widths:
            name = family + str(int(w * dg.NX / 80) if family == "A" else w)
            rows = {s0: measure(mask) for s0, mask in regions(w).items()}
            zones[name] = rows
            table.extend(
                dict(id=tag, partition=family, width_m=w * UNIT, layers=w * dg.NX / 80, zone=n, **value)
                for n, value in rows.items()
            )
            check_partition(name + "_split", [rows["band"], rows["interior"]])
            check_partition(name + "_pieces", [rows[n] for n in [*CARDINAL, *CORNERS, "core", "intermediate"]])
            check_partition(name + "_types", [rows[n] for n in ["sides", "corners", "interior"]])
    dg.csvout(folder / "regions.csv", table)
    # Disjoint profiles at fixed distance in the plane and in native mesh units.
    grid = np.r_[np.arange(DEEP * SUB) / SUB, np.arange(DEEP, 33)] * UNIT
    profile = []
    cumulative = 0.0
    widths = {}
    for k, (lo, hi) in enumerate(zip(grid[:-1], grid[1:])):
        mask = seg == k
        row = stats(e[mask], r[mask], ar[mask], peak[mask], total)
        expected = (1 - 2 * lo) * (0.8 - 2 * lo) - (1 - 2 * hi) * (0.8 - 2 * hi)
        expected_r = ref_rectangle(lo, 1 - lo, lo, 0.8 - lo) - ref_rectangle(hi, 1 - hi, hi, 0.8 - hi)
        gap("strip_area_" + str(k), row["area"], expected)
        gap("strip_ref_" + str(k), row["R"], expected_r)
        before = cumulative
        cumulative += row["share"]
        for q in (50, 80, 90):
            if before < q / 100 <= cumulative:
                widths["w" + str(q)] = dict(
                    lower_m=lo, upper_m=hi, lower_h=lo / dg.H, upper_h=hi / dg.H, before=before, after=cumulative
                )
        profile.append(dict(id=tag, lo_m=lo, hi_m=hi, lo_h=lo / dg.H, hi_h=hi / dg.H, cumulative=cumulative, **row))
    check_partition("distance", profile)
    assert len(widths) == 3
    dg.csvout(folder / "distance.csv", profile)
    cornerprofile = []
    ringprofile = []
    for label, index, rows in [("corner", CORNER, cornerprofile), ("ring", RING, ringprofile)]:
        for i in np.unique(index):
            row = measure(index == i)
            rows.append(
                dict(
                    id=tag, lo_m=i * UNIT, hi_m=(i + 1) * UNIT, lo_h=i * UNIT / dg.H, hi_h=(i + 1) * UNIT / dg.H, **row
                )
            )
        check_partition(label, rows)
        dg.csvout(folder / (label + ".csv"), rows)
    along = []
    for w in (1, 2, 4, 8, 16):
        sides = regions(w)
        subtotal = []
        for side in CARDINAL:
            axis = JY if side in ("left", "right") else IX
            for k in np.unique(axis[sides[side]]):
                info = measure(sides[side] & (axis == k))
                along.append(
                    dict(
                        id=tag,
                        side=side,
                        fixed="UZ+RX" if side in ("left", "right") else "UZ+RY",
                        width_m=w * UNIT,
                        s0_m=k * UNIT,
                        s1_m=(k + 1) * UNIT,
                        **info,
                    )
                )
                subtotal.append(info)
        check_partition("along_" + str(w), subtotal + [measure(sides["corners"]), measure(sides["interior"])])
    dg.csvout(folder / "along.csv", along)
    native = []
    for i in range(dg.NY // 2):
        select = RING // (80 // dg.NX) == i
        native.append(dict(id=tag, ring=i + 1, d0=i * dg.H, d1=(i + 1) * dg.H, **measure(select)))
    check_partition("native_rings", native)
    dg.csvout(folder / "native_rings.csv", native)
    summary = dict(
        plate=allzone,
        widths=widths,
        defects=defects,
        max_gap=max(defects.values()),
        max_quadrature_difference_over_total=np.sum(abs(e - coarse)) / total,
        max_quadrature_difference_local=np.max(abs(e - coarse) / e),
        triangles=len(face),
        fragments=len(cell),
        zones=zones,
    )
    save(folder / "regional.json", summary)
    return summary
