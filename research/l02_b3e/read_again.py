"""Separate numerical route. Direct condensation in facet frames, no product import or solve."""

import sys
import math
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from bench import H, DATA, TAGS, T, C, common, load, load_npz, inf, crosscheck as cc, np, get, save, regions
from readback import compensated


def corners(xy, frame, u):
    local = cc.local_u(u, frame)[..., None]
    bubble = cc.recover_bubble(xy, local, T)
    ties = cc.shear_ties(xy, "MITC3", local, bubble)
    vals = []
    for r, s in ((0.0, 0.0), (1.0, 0.0), (0.0, 1.0)):
        ep, k, g, d, det = cc.strains(xy, "MITC3", r, s, local, bubble, ties)
        Q = cc.constitutive(ep, k, g, d, T)[2][:, :, 0]
        vals.append(cc.global_vector(Q, frame))
    return np.stack(vals, axis=1), cc.global_vector(bubble[:, :, 0], frame)


def zone_masks(centroid, h):
    x, y = centroid.T
    dx = np.minimum(x, 1.0 - x)
    dy = np.minimum(y, 0.8 - y)
    r = np.minimum(dx, dy)
    w = 0.025
    return dict(
        plate=r > 0,
        ring1=r < h,
        ring2=(r >= h) & (r < 2 * h),
        band25=r < w,
        inside25=r >= w,
        inside50=r >= 2 * w,
        core=(dx >= 0.25) & (dy >= 0.2),
        left=(x < w) & (dy >= w),
        right=(x > 1 - w) & (dy >= w),
        bottom=(y < w) & (dx >= w),
        top=(y > 0.8 - w) & (dx >= w),
        SW=(x < w) & (y < w),
        SE=(x > 1 - w) & (y < w),
        NW=(x < w) & (y > 0.8 - w),
        NE=(x > 1 - w) & (y > 0.8 - w),
    )


def widths(tag, p, corner, measure):
    # Shared B3c clipping. Independent element-to-fragment barycentric evaluation.
    nx = int(tag[-2:])
    ii, jj = np.indices((nx, nx * 4 // 5)).reshape(2, -1)
    signs = np.where(((ii + jj) % 2 == 1) & tag.startswith("DAM"), -1.0, 1.0)
    tri, area, ids, group, cell, depth, parent = regions.geometry(signs)
    x = p["xyz"][p["conn"], :2]
    inv = np.linalg.inv(x[:, 1:] - x[:, :1])
    rs = (tri - x[ids, :1]) @ inv[ids]
    N = np.concatenate((1 - rs.sum(2, keepdims=True), rs), axis=2)
    assert np.min(N) > -1e-12
    vertex = N @ corner[ids]
    total = np.zeros(len(area))
    for r, s, w in cc.quadrature("MITC3", 12):
        basis = np.array([1 - r - s, r, s])
        z = basis @ tri
        Q = cc.analytical(z, T)["Q"]
        total += 2 * w * np.sum((basis @ vertex - Q) ** 2, axis=1) * area
    bins = np.bincount(depth[group], weights=total)
    g = np.r_[np.arange(128) / 16, np.arange(8, 33)] * 0.0125
    assert len(bins) == len(g) - 1
    cum = np.cumsum(bins) / bins.sum()
    result = {}
    for pct in (50, 80, 90):
        a = int(np.searchsorted(cum, pct * 0.01))
        key = "w" + str(pct)
        w = measure["widths"][key]
        assert np.allclose(g[a : a + 2], [w["lower_m"], w["upper_m"]], atol=1e-15, rtol=0)
        result[key] = g[a : a + 2]
    return result, bins


def run(tag, source, target):
    common.no_product()
    p, K, old, prior = get(tag)
    dest = source / tag
    q = common.read(DATA / tag / "primary.npz")
    A = load_npz(DATA / tag / "K.npz")
    assert (K != A).nnz == 0
    check = load(dest / "summary.json")
    measure = load(dest / "measurement.json")
    m = common.read(H / "preflight01/models" / tag / "prescription.npz")
    x, c, d = p["xyz"], p["conn"], p["dofs"]
    # Rebuild the constrained set from geometry, independently of the affine reduction.
    geometric = cc.expected_fixed(x, "plate")
    assert np.array_equal(np.sort(d[geometric]), np.sort(p["fixed"]))
    geometric[geometric[:, 2], 3:5] = True
    assert np.array_equal(np.sort(d[~geometric]), q["free"])
    u = q["u"]
    acc = compensated(A, q["f"], u[None, :])
    assert np.array_equal(-acc, common.read(dest / "actions.npz")["dyadic"])
    js = q["free"]
    act = A @ u
    B1 = inf((act - q["f"])[js]) / max(inf(act[js]), inf(q["f"][js]))
    assert B1 == check["TRACE"]["residual"]
    work = math.fsum((u * q["f"]).tolist())
    reaction_work = math.fsum((u[geometric_indices(d, geometric)] * (-acc)[geometric_indices(d, geometric)]).tolist())
    full = math.fsum((act * u).tolist())
    assert abs(full - work - reaction_work) / C["work"] < 1e-8
    native = common.read(DATA / tag / "native-fields.npz")
    fields = cc.field_audit(x, c, u[d], "MITC3", "plate", T, native)
    gaps = {key: abs(fields["relative_L2"][key] - measure["errors"][key]) for key in ("w", "rot", "M", "Q")}
    gaps["energy"] = (
        max(
            abs(a - measure["integrations"]["12"]["energies"][key])
            for a, key in zip(fields["energies"], ("Um", "Ub", "Us", "Ud"))
        )
        / C["U"]
    )
    gaps["work"] = abs(fields["continuous_load_work"] - work) / C["work"]
    gaps["center"] = abs(u[d[np.argmin(np.sum((x[:, :2] - [0.5, 0.4]) ** 2, axis=1)), 2]] - measure["center"]) / abs(
        C["W"]
    )
    frame, xy = cc.frame_geometry(x[c], "MITC3")
    variants = [m["interpolant"], p["u"], u]
    values = [corners(xy, frame, v[d][c]) for v in variants]
    Qs = [a for a, _ in values]
    z = common.read(dest / "triangle.npz")
    gaps["bubble"] = np.linalg.norm(z["internal"] - values[2][1]) / np.linalg.norm(z["internal"])
    tags = ["I_MIXTE", "I_TRACE", "MIXTE_TRACE"]
    pairs = [(0, 1), (0, 2), (1, 2)]
    J = x[c[:, 1:], :2] - x[c[:, 0:1], :2]
    area = 0.5 * np.linalg.det(J)
    joint = np.zeros((len(c), 3, 4))
    avg = np.zeros((len(c), 2))
    exact = avg.copy()
    ref2 = np.zeros(len(c))
    for r, s, w in cc.quadrature("MITC3", 12):
        N = np.array([1 - r - s, r, s])
        pos = N @ x[c]
        Q = cc.analytical(pos, T)["Q"]
        e = [N @ v - Q for v in Qs]
        avg += 2 * w * e[-1]
        exact += 2 * w * Q
        ref2 += 2 * w * area * np.sum(Q**2, axis=1)
        for k, (i, j) in enumerate(pairs):
            du = e[j] - e[i]
            joint[:, k] += (
                2
                * w
                * area[:, None]
                * np.column_stack([np.sum(a, axis=1) for a in (e[i] ** 2, du**2, 2 * e[i] * du, e[j] ** 2)])
            )
    nx = int(tag[-2:])
    masks = zone_masks(x[c, :2].mean(1), 1 / nx)
    rows = []
    for i, name in enumerate(tags):
        location = H / "imposed01" / tag if i == 0 else dest
        for row in load(location / (name + ".json")):
            zone = row["zone"]
            mask = masks[zone]
            y = joint[mask, i].sum(0)
            a = np.array([row[k] for k in ("start2", "increment2", "twice_inner", "final2")])
            gap = inf(y - a) / ref2[mask].sum()
            closure = abs(math.fsum([*y[:3], -y[3]])) / y[3]
            rows.append(dict(pair=name, zone=zone, quadratic=y, gap=gap, closure=closure))
    gaps["quadratic"] = max(r["gap"] for r in rows)
    max_close = max(r["closure"] for r in rows)
    assert max_close < 1.0e-10

    def cell(a):
        return a.reshape(-1, 2, *a.shape[1:]).sum(1)

    area2 = cell(area)
    a = cell(area[:, None] * avg) / area2[:, None]
    b = cell(area[:, None] * exact) / area2[:, None]
    E = joint[:, 2, 3].sum()
    ii, jj = np.indices((nx, nx * 4 // 5)).reshape(2, -1)
    projections = {}
    for name, sig in (("constant", np.ones(len(ii))), ("checker", (-1.0) ** (ii + jj)), ("columns", (-1.0) ** ii)):
        z = b[:, ::-1] * sig[:, None]
        amps = np.sum((area2[:, None] * z) * a, axis=0) / np.sum(area2[:, None] * z * z, axis=0)
        f = np.sum(area2[:, None] * (z * amps) ** 2) / E
        projections[name] = dict(fraction=f, amplitudes=amps)
        gaps[name] = abs(measure["diag"]["phases"][name]["fraction"] - f)
    W, bins = widths(tag, p, Qs[2], measure)
    gaps["width_integral"] = abs(bins.sum() - E) / dg_exact()
    gaps["within"] = abs((E - area @ np.sum(avg**2, axis=1)) / E - measure["diag"]["within"])
    gaps["between"] = abs(
        (area @ np.sum((avg - np.repeat(a, 2, axis=0)) ** 2, axis=1)) / E - measure["diag"]["between"]
    )
    assert max(gaps.values()) <= 1.0e-9, (tag, gaps)
    info = dict(
        tag=tag,
        B1=B1,
        gaps=gaps,
        max_closure=max_close,
        projections=projections,
        widths=W,
        force_work=work,
        reaction_work=reaction_work,
        uKu=full,
        local_frame=fields,
        dyadic_equals_fma=True,
        decomposition=rows,
        bins=bins,
    )
    save(target / (tag + ".json"), info)
    print(tag, "independent", max(gaps.values()), max_close, flush=True)
    common.no_product()


def geometric_indices(ids, mask):
    return ids[mask]


def dg_exact():
    return 0.2 / (np.pi**2 + (np.pi / 0.8) ** 2)


if __name__ == "__main__":
    src, dest = [H / n for n in sys.argv[1:]]
    dest.mkdir()
    for tag in TAGS:
        run(tag, src, dest)
