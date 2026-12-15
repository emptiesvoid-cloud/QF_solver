"""First reading. Cartesian tensor interpolation and orthonormal membrane components."""

import csv
import json
import sys
from pathlib import Path
import numpy as np
from scipy.interpolate import CubicSpline
from scipy.special import roots_legendre
from threadpoolctl import threadpool_info

home, out = map(Path, sys.argv[1:])
assert all(p["num_threads"] == 1 for p in threadpool_info())
G = dict(np.load(home / "data/study/geometry.npz"))
gate = json.loads((home / "gate/gate.json").read_bytes())
E, nu, t = (gate["material"][k] for k in ("E", "nu", "t"))
L, b = 0.3048, 0.02794
k = np.pi / (2 * L)
sc = E * t * b / L
C = E * t / (1 - nu**2) * np.array([[1, nu, 0], [nu, 1, 0], [0, 0, (1 - nu) / 2]])
F = np.load(home / "gate/fields.npz")
conn = F["conn"]
X = G["X"]
D, M = F["D2"], F["BIS2"]
axes = np.eye(3)


def rigid(a, w):
    return np.column_stack((a + np.cross(w, X), np.broadcast_to(w, X.shape)))


r = rigid(L * np.array([0.25, -0.5, 1.0]), np.array([2, -1, 3]) / np.sqrt(14))


def roundtrip(v, length):
    q = v * np.array([1] * 3 + [length] * 3)
    return q / np.array([1] * 3 + [length] * 3)


V = np.stack(
    [
        D,
        M,
        D + M,
        D - M,
        *[rigid(L * a, np.zeros(3)) for a in axes],
        *[rigid(0, a) for a in axes],
        D + r,
        M + r,
        0.5 * D,
        0.5 * M,
        2 * D,
        2 * M,
        roundtrip(D, L / 2),
        roundtrip(M, L / 2),
        roundtrip(D, 2 * L),
        roundtrip(M, 2 * L),
    ],
    axis=1,
)
# A proper rotation about (1,2,-2) followed by a change of origin.
w = np.array([1, 2, -2]) / 3
W = np.cross(w, np.eye(3)).T
Q = axes + np.sin(0.71) * W + (1 - np.cos(0.71)) * (W @ W)
assert np.max(abs(Q @ Q.T - axes)) < 1e-14 and np.linalg.det(Q) > 0
offset = L * np.array([0.25, 0.125, -0.5])
VQ = (V[:, :4].reshape(245, 4, 2, 3) @ Q.T).reshape(245, 4, 6)


def dot(a, b0):
    return np.sum(a * b0, axis=-1)


def norm(a):
    return np.sqrt(dot(a, a))


def unit(a):
    return a / norm(a)[..., None]


def weights(n, h, m, kind):
    z, W0 = roots_legendre(m)
    x = (np.arange(n - 1)[:, None] + (z + 1) / 2).ravel()
    if kind == "LIN":
        j = x.astype(int)
        A = np.eye(n)[j]
        B = np.eye(n)[j + 1]
        mat = A + (x - j)[:, None] * (B - A)
        der = B - A
        nod = np.eye(n)
    else:
        fun = CubicSpline(np.arange(n), np.eye(n), bc_type="natural" if kind == "NAT" else "not-a-knot")
        mat, der, nod = fun(x), fun(x, 1), fun(np.arange(n))
    return mat, der / h, h * x, np.tile(W0 * h / 2, n - 1), nod


def tensor(A, B, V0):
    tmp = np.tensordot(A, V0, axes=(1, 0))
    return np.swapaxes(np.tensordot(B, tmp, axes=(1, 1)), 0, 1)


def tangent(s, y, J):
    a = k * s
    g = np.column_stack((np.zeros(len(s)), np.cos(a), np.sin(a))) @ J.T
    n = np.cross(J[:, 0], g)
    return (
        s[:, None, None] * J[:, 0] + y[None, :, None] * g[:, None, :],
        J[:, 0] + k * y[None, :, None] * n[:, None, :],
        np.broadcast_to(g[:, None, :], (len(s), len(y), 3)),
        n,
    )


def rotation(X0, U, J, est):
    ex = J[:, 0]
    if est == "SEC":
        z = np.gradient(U[:, 2], L / 48, axis=0, edge_order=1)
        g = (X0[:, -1] - X0[:, 0]) / b
        axial = dot(np.cross(ex, g)[:, None, :], (U[:, -1] - U[:, 0]) / b)
        return np.cross(ex, z) + axial[..., None] * ex
    x = X0 - X0.mean((0, 1))
    u = U - U.mean((0, 1))
    x = x.reshape(-1, 3)
    A = (x * x).sum() * axes - x.T @ x
    rhs = np.cross(x[:, None], u.reshape(245, -1, 3)).sum(0)
    return np.broadcast_to(np.linalg.solve(A, rhs.T).T, (49, U.shape[2], 3))


def orthogonal(a, c, us, uy, weights0, n0):
    normal = np.cross(a, c)
    area = norm(normal)
    e1 = unit(a)
    e2 = np.cross(unit(normal), e1)
    alignment = dot(unit(normal), n0)
    p = norm(a)
    q = dot(e1, c)
    h = dot(e2, c)
    assert np.min(area) > 0 and np.min(alignment) > 0 and np.min(h) > 0
    # Columns of F P^{-1} in the orthonormal tangent directions.
    f1 = us / p[..., None, None]
    f2 = (uy - q[..., None, None] * f1) / h[..., None, None]
    strain = np.stack(
        [dot(e1[..., None, :], f1), dot(e2[..., None, :], f2), dot(e1[..., None, :], f2) + dot(e2[..., None, :], f1)],
        -1,
    )
    return strain, area * weights0, dict(min_det_g=float(np.min(area**2)), orientation=float(np.min(alignment)))


def cells(u, m):
    sh = u.shape[2:]
    return u.reshape(48, m, 4, m, *sh).swapaxes(1, 2).reshape(192, m * m, *sh)


def references(m, J, shift, Y):
    X0 = (X @ J.T + shift).reshape(49, 5, 3)
    U = Y[:, :, :3].reshape(49, 5, -1, 3)
    for kind in ["LIN", "NAK", "NAT"]:
        A, As, s, wa, An = weights(49, L / 48, m, kind)
        B, By, y, wb, Bn = weights(5, b / 4, m, kind)
        y -= b / 2
        Xt, a, c, n0 = tangent(s, y, J)
        Xt += shift
        exact = unit(n0[:, None, :] - k * y[None, :, None] * J[:, 0])
        jac = np.sqrt(1 + (k * y) ** 2)
        assert np.max(abs(norm(np.cross(a, c)) - jac)) < 2e-15
        mat = wa[:, None] * wb
        IX = tensor(A, B, X0)
        xs = tensor(As, B, X0)
        xy = tensor(A, By, X0)
        Vx = tensor(As, B, U)
        Vy = tensor(A, By, U)
        nodeX = tangent(np.linspace(0, L, 49), np.linspace(-b / 2, b / 2, 5), J)[0] + shift
        DX = nodeX - tensor(An, Bn, X0)
        DU = tensor(An, Bn, U) - U
        assert abs(DX).max() / L < 1e-14
        for est in (["PHYS"] if kind == "LIN" else []) + ["RAW", "SEC", "FIT"]:
            id0 = "PHYS" if est == "PHYS" else kind + "_" + est
            ns, ny = Vx, Vy
            nodal = DU
            if est in ["SEC", "FIT"]:
                omega = rotation(X0, U, J, est)
                z = np.tensordot(A, omega, axes=(1, 0))[:, None, :, :]
                dz = np.tensordot(As, omega, axes=(1, 0))[:, None, :, :]
                ns = Vx + np.cross(dz, (Xt - IX)[:, :, None]) + np.cross(z, (a - xs)[:, :, None])
                ny = Vy + np.cross(z, (c - xy)[:, :, None])
                nodal = DU + np.cross(np.tensordot(An, omega, axes=(1, 0))[:, None], DX[:, :, None])
            p, q = (xs, xy) if est == "PHYS" else (a, c)
            strain, area, stats = orthogonal(p, q, ns, ny, mat, exact)
            stats["node_rel"] = float(np.max(np.max(abs(nodal), axis=(0, 1, 3)) / np.max(abs(U), axis=(0, 1, 3))))
            stats["X_interp_m"] = float(np.max(norm(Xt - IX)))
            yield id0, cells(strain, m), cells(area, m), stats


def product(o, Y, J):
    if J is axes:
        local = np.einsum("eij,efj->efi", G["T"][o], Y[conn].transpose(0, 2, 1, 3).reshape(192, -1, 24))
    else:
        rot = G["R"] @ J.T
        data = Y[conn]
        u = data[..., :3] + o * np.cross(data[..., 3:], (G["d"] @ J.T)[:, :, None])
        phys = np.stack([u, data[..., 3:]], -2)
        local = np.einsum("eij,enfpj->efnpi", rot, phys).reshape(192, -1, 24)
    strain = np.einsum("egij,efj->egfi", G["B"][:, :, :3], local)
    return (
        strain,
        G["w"],
        dict(
            min_det_g=float(G["w"].min() ** 2),
            orientation=float(np.linalg.det(G["R"]).min()),
            node_rel=0.0,
            X_interp_m=0.0,
        ),
    )


def work(strain, area):
    tr = strain @ C
    internal = np.sum(tr * strain, axis=-1)
    cross = dot(tr[:, :, 0], strain[:, :, 1])
    vals = np.concatenate((internal[:, :, :2], cross[:, :, None], internal[:, :, 2:]), axis=-1)
    return np.sum(vals * area[:, :, None], axis=1)


def diagnostics(strain, area):
    def avg(a):
        return np.sum(area[..., None] * a, axis=1) / np.sum(area, axis=1)[:, None]

    e = strain[:, :, :2]
    rms = np.sqrt(avg((e**2 * [1, 1, 0.5]).sum(-1)))
    return np.column_stack([area.sum(1), avg(e.reshape(192, e.shape[1], 6)), rms])


def changed(works, ref):
    scale = np.array([ref[0], ref[1], np.sqrt(ref[0] * ref[1]), ref[3], ref[4]])
    return float(np.max(abs(works - ref[:5]) / scale))


def keep(name, m, strain, area, stats):
    tag = f"{name}_{m}"
    matrix = work(strain, area)
    store[tag] = np.column_stack([matrix[:, :5], diagnostics(strain, area)])
    v = matrix.sum(0)
    D0, M0, DM, plus, minus = v[:5]
    assert D0 > 0 and M0 > 0
    diag = np.array([D0, M0])
    errpol = abs((plus - minus) / 4 - DM) / np.sqrt(D0 * M0)
    test = dict(
        reference=name,
        order=m,
        **stats,
        area_m2=area.sum(),
        DD=D0,
        MM=M0,
        DM=DM,
        plus=plus,
        minus=minus,
        polarization=errpol,
        **dict(zip(["TX", "TY", "TZ", "RX", "RY", "RZ"], v[5:11])),
        rigid_max_scaled=max(abs(v[5:11])) / sc,
        D_superposition=v[11] - D0,
        M_superposition=v[12] - M0,
        superposition_rel=max(abs(v[11:13] / diag - 1)),
        half_rel=max(abs(v[13:15] / (0.25 * diag) - 1)),
        twice_rel=max(abs(v[15:17] / (4 * diag) - 1)),
        metric_rel=max(abs(v[17:21] / np.tile(diag, 2) - 1)),
    )
    controls[tag] = test


def frame(name, m, strain, area):
    tag = f"{name}_{m}"
    controls[tag]["frame_rel"] = changed(work(strain, area).sum(0), store[tag][:, :5].sum(0))


store = {}
controls = {}
for m in [4, 8, 12]:
    for name, S, A, stats in references(m, axes, np.zeros(3), V):
        keep(name, m, S, A, stats)
    for name, S, A, stats in references(m, Q, offset, VQ):
        frame(name, m, S, A)
for o in [0, 1]:
    keep(f"K{o}", 2, *product(o, V, axes))
    frame(f"K{o}", 2, *product(o, VQ, Q)[:2])
# Coplanar limiting operator of the first facet. No new mesh.
Xplane = X[conn[0]] + G["d"][0]


def plane():
    z, _w = roots_legendre(2)
    a, c = [zz.ravel()[:, None] for zz in np.meshgrid(z, z)]
    ga = np.column_stack([-(1 - c), 1 - c, 1 + c, -(1 + c)]) / 4
    gc = np.column_stack([-(1 - a), -(1 + a), 1 + a, 1 - a]) / 4
    uv = V[conn[0], :4, :3].reshape(4, -1)
    strain, area, _ = orthogonal(
        ga @ Xplane, gc @ Xplane, (ga @ uv).reshape(4, 4, 3), (gc @ uv).reshape(4, 4, 3), 1.0, G["R"][0, 2]
    )
    base = work(strain[None], area[None])[0]
    vals = []
    for i in [0, 1]:
        y = V[conn[0], :4].copy()
        y[..., :3] += i * np.cross(y[..., 3:], np.zeros((4, 1, 3)))
        loc = y.transpose(1, 0, 2).reshape(4, 24) @ G["T"][0, 0].T
        vals.append(work((np.einsum("gij,fj->gfi", G["B"][0, :, :3], loc))[None], G["w"][0:1])[0])
    assert np.array_equal(*vals)
    return dict(
        zero_arms_identical=True, relative=changed(vals[0], base), native=vals[0].tolist(), physical=base.tolist()
    )


pl = plane()


def write_table(name, records):
    with (out / name).open("x", encoding="utf-8", newline="") as f:
        wr = csv.DictWriter(f, fieldnames=records[0].keys(), lineterminator="\n")
        wr.writeheader()
        wr.writerows(records)


write_table("CONTROLS.csv", list(controls.values()))
np.savez_compressed(out / "facets.npz", **store)


def relrow(v):
    items = ["node_rel", "polarization", "half_rel", "twice_rel", "metric_rel", "frame_rel"]
    if not v["reference"].endswith("RAW") and v["reference"] != "K0":
        items += ["rigid_max_scaled", "superposition_rel"]
    return max(v[k] for k in items)


checks = {tag: relrow(v) for tag, v in controls.items()}
convergence = {
    key[:-3]: changed(store[key][:, :5].sum(0), store[key[:-3] + "_8"][:, :5].sum(0))
    for key in store
    if key.endswith("_12")
}
peak = max(*checks.values(), *convergence.values(), pl["relative"])
report = dict(passed=bool(peak <= 1e-8), peak=peak, checks=checks, quadrature=convergence, plane=pl, rigid_scale_N_m=sc)
(out / "checks.json").write_text(json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8", newline="\n")
print(report)
assert report["passed"]
