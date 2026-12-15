"""SI analytical Reissner-Mindlin and plane-stress references. No solver imports."""

import numpy as np

A, B, E, NU, K, Q0, LC = 1.0, 0.8, 70e9, 0.30, 5 / 6, -1.0, 1.0
G = E / (2 * (1 + NU))
AL, BE = np.pi / A, np.pi / B
S2 = AL**2 + BE**2
FZ = 4 * Q0 * A * B / np.pi**2
WRENCH = np.array([0.0, 0.0, FZ, B * FZ / 2, -A * FZ / 2, 0.0])
EPS = np.array([1e-6, -2e-7, 5e-7])
C = np.array([[1.0, NU, 0.0], [NU, 1.0, 0.0], [0.0, 0.0, (1 - NU) / 2]])
TENSOR = np.array([1.0, 1.0, 2.0])


def constants(t):
    ext = E * t / (1 - NU**2)
    d = ext * t**2 / 12
    shear = K * G * t
    bend = Q0 / (d * S2**2)
    sw = Q0 / (shear * S2)
    w = bend + sw
    ub = Q0 * bend * A * B / 8
    us = Q0 * sw * A * B / 8
    return dict(
        ext=ext,
        D=d,
        S=shear,
        B=bend,
        W=w,
        Ub=ub,
        Us=us,
        U=ub + us,
        work=Q0 * w * A * B / 4,
        shear_share=us / (ub + us),
        force=FZ,
        moment_x=WRENCH[3],
        moment_y=WRENCH[4],
    )


def surface(xy):
    return Q0 * np.sin(AL * xy[..., 0]) * np.sin(BE * xy[..., 1])


def wave(xy, t):
    c = constants(t)
    h = c["B"]
    d = c["D"]
    x, y = xy[..., 0], xy[..., 1]
    sx, sy, cx, cy = np.sin(AL * x), np.sin(BE * y), np.cos(AL * x), np.cos(BE * y)
    phi = sx * sy
    return {
        "w": c["W"] * phi,
        "rot": np.stack((h * BE * sx * cy, -h * AL * cx * sy), axis=-1),
        "M": d
        * h
        * np.stack(((AL**2 + NU * BE**2) * phi, (BE**2 + NU * AL**2) * phi, -(1 - NU) * AL * BE * cx * cy), axis=-1),
        "Q": (Q0 / S2) * np.stack((AL * cx * sy, BE * sx * cy), axis=-1),
        "N": np.zeros((*x.shape, 3)),
    }


def patch(t):
    n = constants(t)["ext"] * C @ EPS
    energy = 0.5 * A * B * (EPS @ n)
    return dict(N=n, U=energy, work=2 * energy, RZ=-EPS[2] / 2)


def patch_u(xy):
    return np.stack((EPS[0] * xy[..., 0] + EPS[2] * xy[..., 1], EPS[1] * xy[..., 1]), axis=-1)


def check_oracle(t):
    """Complex differentiation, not differences of FE results, with interior and boundary probes."""
    c = constants(t)
    pts = np.array([[0.173, 0.316], [0.406, 0.24], [0.712, 0.619], [0.91, 0.56]])
    v = wave(pts, t)
    step = 1e-20
    dx, dy = [{key: val.imag / step for key, val in wave(pts + 1j * step * axis, t).items()} for axis in np.eye(2)]
    curv = np.column_stack((dx["rot"][:, 1], -dy["rot"][:, 0], dy["rot"][:, 1] - dx["rot"][:, 0]))
    shear = np.column_stack((dx["w"] + v["rot"][:, 1], dy["w"] - v["rot"][:, 0]))
    div_m = np.column_stack((dx["M"][:, 0] + dy["M"][:, 2], dx["M"][:, 2] + dy["M"][:, 1]))
    bx = wave(np.array([[0, 0.32], [A, 0.61]]), t)
    by = wave(np.array([[0.22, 0], [0.57, B]]), t)

    def inf(x):
        return float(np.max(np.abs(x)))

    errs = dict(
        transverse=inf(dx["Q"][:, 0] + dy["Q"][:, 1] + surface(pts)) / abs(Q0),
        moment=inf(div_m - v["Q"]) / inf(v["Q"]),
        constitutive_M=inf(c["D"] * curv @ C - v["M"]) / inf(v["M"]),
        constitutive_Q=inf(c["S"] * shear - v["Q"]) / inf(v["Q"]),
        boundary_w=max(inf(bx["w"]), inf(by["w"])) / abs(c["W"]),
        boundary_rot=max(inf(bx["rot"][:, 0]), inf(by["rot"][:, 1])) / (abs(c["B"]) * max(AL, BE)),
        free_normal_M=max(inf(bx["M"][:, 0]), inf(by["M"][:, 1])) / inf(v["M"]),
        work=abs(c["work"] - 2 * c["U"]) / abs(c["work"]),
    )
    # Dimension vector = exponent of newton, exponent of metre.
    length = np.array([0, 1])
    pressure = np.array([1, -2])
    s = -2 * length
    d = pressure + 3 * length
    sh = pressure + length
    w = pressure - d - 2 * s
    dims = dict(
        D=d,
        S=sh,
        B=w,
        shear_w=pressure - sh - s,
        rotation=w - length,
        moment_resultant=d + w + s,
        shear_resultant=pressure - length - s,
        work=pressure + w + 2 * length,
    )
    expected = dict(
        D=[1, 1],
        S=[1, -1],
        B=[0, 1],
        shear_w=[0, 1],
        rotation=[0, 0],
        moment_resultant=[1, 0],
        shear_resultant=[1, -1],
        work=[1, 1],
    )
    assert {k: x.tolist() for k, x in dims.items()} == expected
    # Subtracting nearly equal derivatives in gamma loses ~5 digits at t=2 mm.
    assert errs["constitutive_Q"] < 1e-9 and all(z < 1e-12 for k, z in errs.items() if k != "constitutive_Q")
    return dict(constants=c, dimension_N_m=expected, relative_errors=errs)


def shape(tri, r, s):
    if tri:
        return np.array([1 - r - s, r, s]), np.array([[-1.0, -1.0], [1.0, 0.0], [0.0, 1.0]])
    u = np.array([-1.0, 1.0, 1.0, -1.0])
    v = np.array([-1.0, -1.0, 1.0, 1.0])
    return (1 + r * u) * (1 + s * v) / 4, np.column_stack((u * (1 + s * v), v * (1 + r * u))) / 4


def rule(tri, degree):
    if degree == "operator" and tri:
        yield 1 / 3, 1 / 3, 0.1125
        for a, b, w in (
            (0.059715871789770, 0.470142064105115, 0.066197076394253),
            (0.797426985353087, 0.101286507323456, 0.062969590272414),
        ):
            for r, s in ((a, b), (b, a), (b, b)):
                yield r, s, w
        return
    nodes, weights = np.polynomial.legendre.leggauss(2 if degree == "operator" else degree)
    for x, wx in zip(nodes, weights):
        for y, wy in zip(nodes, weights):
            if tri:
                r = (1 + x) / 2
                yield r, (1 - r) * (1 + y) / 2, wx * wy * (1 - r) / 4
            else:
                yield x, y, wx * wy


def wrench(xyz, f):
    return np.r_[f[:, :3].sum(0), (np.cross(xyz, f[:, :3]) + f[:, 3:]).sum(0)]


def edge_loads(xyz, nx, ny, t, degree):
    """Counterclockwise trace, exact edge normals, P1 nodal traces."""
    v = patch(t)["N"]
    n = np.array([[v[0], v[2]], [v[2], v[1]]])
    grid = np.arange(len(xyz)).reshape(nx + 1, ny + 1)
    ids = np.r_[grid[:-1, 0], grid[-1, :-1], grid[:0:-1, -1], grid[0, :0:-1]]
    ends = np.roll(ids, -1)
    d = xyz[ends, :2] - xyz[ids, :2]
    traction = np.column_stack((d[:, 1], -d[:, 0])) @ n.T
    result = np.zeros((len(xyz), 6))
    for xi, w in zip(*np.polynomial.legendre.leggauss(degree)):
        result[ids, :2] += traction * (1 - xi) * w / 4
        result[ends, :2] += traction * (1 + xi) * w / 4
    return result


def plate_loads(xyz, conn, degree):
    tri = conn.shape[1] == 3
    coords = xyz[conn, :2]
    fe = np.zeros(conn.shape)
    for r, s, w in rule(tri, degree):
        n, dn = shape(tri, r, s)
        jac = dn.T @ coords
        det = np.linalg.det(jac)
        assert det.min() > 0
        q = surface(n @ coords)
        fe += (w * det * q)[:, None] * n
    result = np.zeros((len(xyz), 6))
    np.add.at(result[:, 2], conn, fe)
    return result, fe
