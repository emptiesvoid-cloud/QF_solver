"""Independent read-only algebraic audit of L02-B1 primary states.

Usage: python -I -B crosscheck.py CAMPAIGN OUTPUT_JSON
No QF imports, no FE solve. Missing states are listed as incomplete.
"""

import json
import sys
from pathlib import Path

import numpy as np
from scipy.sparse import load_npz

E, NU, KAPPA = 70e9, 0.30, 5 / 6
A, B, Q0, LC = 1.0, 0.8, -1.0, 1.0
DIRECTION = np.array([1.0, 1.0, 2.0])
SIGNS = np.array([[-1.0, -1.0], [1.0, -1.0], [1.0, 1.0], [-1.0, 1.0]])
C = np.array([[1.0, NU, 0.0], [NU, 1.0, 0.0], [0.0, 0.0, (1 - NU) / 2]])
C /= 1 - NU**2
G = E / (2 * (1 + NU))


def inf(x):
    return float(np.max(np.abs(x), initial=0.0))


def ratio(a, b):
    # A nonzero discrepancy against an identically zero reference remains visible.
    return float(a / b) if b else (0.0 if a == 0 else None)


def rel(a, b):
    return ratio(inf(a - b), max(inf(a), inf(b)))


def frame_geometry(x, family):
    p = x
    e1 = p[:, 1] - p[:, 0]
    normal = np.cross(p[:, 2] - p[:, 0], p[:, 3] - p[:, 1]) if family == "MITC4" else np.cross(e1, p[:, 2] - p[:, 0])
    e1 = e1 / np.linalg.norm(e1, axis=1)[:, None]
    e3 = normal / np.linalg.norm(normal, axis=1)[:, None]
    e2 = np.cross(e3, e1)
    frame = np.stack((e1, e2, e3), axis=1)
    xy = np.einsum("eij,enj->eni", frame, p - p.mean(axis=1)[:, None])[:, :, :2]
    return frame, xy


def local_u(u, frame):
    out = np.empty_like(u, dtype=float)
    out[:, :, :3] = np.einsum("eij,enj->eni", frame, u[:, :, :3])
    out[:, :, 3:] = np.einsum("eij,enj->eni", frame, u[:, :, 3:])
    return out


def shape(family, r, s):
    if family == "MITC3":
        return np.array([1 - r - s, r, s]), np.array([[-1.0, -1.0], [1.0, 0.0], [0.0, 1.0]])
    n = (1 + SIGNS[:, 0] * r) * (1 + SIGNS[:, 1] * s) / 4
    d = np.column_stack((SIGNS[:, 0] * (1 + SIGNS[:, 1] * s), SIGNS[:, 1] * (1 + SIGNS[:, 0] * r))) / 4
    return n, d


def geometry(xy, family, r, s):
    n, d = shape(family, r, s)
    j = np.einsum("na,eni->eai", d, xy)
    det = np.linalg.det(j)
    if np.any(det <= 0):
        raise ValueError("Nonpositive element Jacobian")
    inv = np.linalg.inv(j)
    grad = np.einsum("na,eia->eni", d, inv)
    return n, d, j, inv, grad, det


def rotation_shapes(r, s):
    n, d = shape("MITC3", r, s)
    b = 27 * r * s * (1 - r - s)
    db = 27 * np.array([s * (1 - 2 * r - s), r * (1 - r - 2 * s)])
    return np.r_[n - b / 3, b], np.vstack((d - db / 3, db))


def cov_shear(xy, family, r, s, u, bubble=None):
    n, d = shape(family, r, s)
    j = np.einsum("na,eni->eai", d, xy)
    w = np.einsum("na,enh->eah", d, u[:, :, 2, :])
    if family == "MITC3":
        rn, _ = rotation_shapes(r, s)
        rot = np.einsum("n,enir->eir", rn[:3], u[:, :, 3:5, :])
        if bubble is not None:
            rot += rn[3] * bubble
    else:
        rot = np.einsum("n,enir->eir", n, u[:, :, 3:5, :])
    return w - j[:, :, 1, None] * rot[:, None, 0, :] + j[:, :, 0, None] * rot[:, None, 1, :]


def strains(xy, family, r, s, u, bubble=None, ties=None):
    # u has element, node, component, channel axes. Bubble stores RX,RY by channel.
    n, d, j, inv, grad, det = geometry(xy, family, r, s)
    du = np.einsum("eni,enhc->eihc", grad, u)
    eps = np.stack((du[:, 0, 0], du[:, 1, 1], du[:, 1, 0] + du[:, 0, 1]), axis=1)
    if family == "MITC3":
        _, rd = rotation_shapes(r, s)
        rg = np.einsum("na,eia->eni", rd, inv)
        rotations = np.concatenate((u[:, :, 3:5, :], bubble[:, None, :, :]), axis=1)
        dr = np.einsum("eni,enrh->eirh", rg, rotations)
    else:
        dr = du[:, :, 3:5, :]
    curv = np.stack((dr[:, 0, 1], -dr[:, 1, 0], dr[:, 1, 1] - dr[:, 0, 0]), axis=1)
    drill = np.einsum("n,enh->eh", n, u[:, :, 5, :]) - (du[:, 0, 1] - du[:, 1, 0]) / 2
    if ties is None:
        ties = shear_ties(xy, family, u, bubble)
    if family == "MITC3":
        cr, cs, twist = ties
        cov = np.stack((cr + twist * (3 * s - 1) / 3, cs + twist * (1 - 3 * r) / 3), axis=1)
    else:
        bottom, top, left, right = ties
        cov = np.stack(((1 - s) * bottom / 2 + (1 + s) * top / 2, (1 - r) * left / 2 + (1 + r) * right / 2), axis=1)
    shear = np.einsum("eij,ejh->eih", inv, cov)
    return eps, curv, shear, drill, det


def shear_ties(xy, family, u, bubble):
    def cov(r, s):
        return cov_shear(xy, family, r, s, u, bubble)

    if family == "MITC4":
        return (cov(0, -1)[:, 0], cov(0, 1)[:, 0], cov(-1, 0)[:, 1], cov(1, 0)[:, 1])
    a, b, c = cov(1 / 6, 2 / 3), cov(2 / 3, 1 / 6), cov(1 / 6, 1 / 6)
    d, e = cov(1 / 3 + 1e-4, 1 / 3 - 2e-4), cov(1 / 3 - 2e-4, 1 / 3 + 1e-4)
    f = cov(1 / 3 + 1e-4, 1 / 3 + 1e-4)
    cr = (2 / 3) * (b[:, 0] - b[:, 1] / 2) + (c[:, 0] + c[:, 1]) / 3
    cs = (2 / 3) * (a[:, 1] - a[:, 0] / 2) + (c[:, 0] + c[:, 1]) / 3
    twist = (f[:, 0] - d[:, 0]) - (f[:, 1] - e[:, 1])
    return cr, cs, twist


def recover_bubble(xy, u, t):
    """Minimize the expanded element energy over its two internal rotations."""
    ne = len(xy)
    expanded = np.zeros((ne, 3, 6, 3))
    expanded[:, :, :, 0] = u[:, :, :, 0]
    bubble_basis = np.zeros((ne, 2, 3))
    bubble_basis[:, 0, 1] = 1
    bubble_basis[:, 1, 2] = 1
    ties = shear_ties(xy, "MITC3", expanded, bubble_basis)
    a, b = 0.059715871789770, 0.470142064105115
    c, d = 0.797426985353087, 0.101286507323456
    rule = [
        (1 / 3, 1 / 3, 0.1125),
        (a, b, 0.066197076394253),
        (b, a, 0.066197076394253),
        (b, b, 0.066197076394253),
        (c, d, 0.062969590272414),
        (d, c, 0.062969590272414),
        (d, d, 0.062969590272414),
    ]
    kii = np.zeros((ne, 2, 2))
    kiu = np.zeros((ne, 2))
    bend = E * t**3 / 12 * C
    shear = KAPPA * G * t
    for r, s, w in rule:
        _, curv, gam, _, det = strains(xy, "MITC3", r, s, expanded, bubble_basis, ties)
        h = (np.einsum("eik,ij,ejl->ekl", curv, bend, curv) + shear * np.einsum("eik,eil->ekl", gam, gam)) * (det * w)[
            :, None, None
        ]
        kii += h[:, 1:, 1:]
        kiu += h[:, 1:, 0]
    return -np.linalg.solve(kii, kiu[:, :, None])[:, :, 0, None]


def constitutive(eps, curv, gam, drill, t):
    n = np.einsum("ij,ejh->eih", E * t * C, eps)
    m = np.einsum("ij,ejh->eih", E * t**3 / 12 * C, curv)
    q = KAPPA * G * t * gam
    energy = (
        np.stack(
            (np.sum(n * eps, axis=1), np.sum(m * curv, axis=1), np.sum(q * gam, axis=1), 1e-4 * E * t * drill**2),
            axis=1,
        )
        / 2
    )
    return n, m, q, energy


def global_tensor(local, frame):
    # Local symmetric tensor [11,22,12] in the global XY frame.
    a, b, c = local.T
    x, y = frame[:, 0, :2], frame[:, 1, :2]
    return np.column_stack(
        (
            a * x[:, 0] ** 2 + b * y[:, 0] ** 2 + 2 * c * x[:, 0] * y[:, 0],
            a * x[:, 1] ** 2 + b * y[:, 1] ** 2 + 2 * c * x[:, 1] * y[:, 1],
            a * x[:, 0] * x[:, 1] + b * y[:, 0] * y[:, 1] + c * (x[:, 0] * y[:, 1] + y[:, 0] * x[:, 1]),
        )
    )


def global_vector(local, frame):
    return np.einsum("ei,eij->ej", local, frame[:, :2, :2])


def analytical(pos, t):
    kx, ky = np.pi / A, np.pi / B
    ss = kx**2 + ky**2
    D, S = E * t**3 / (12 * (1 - NU**2)), KAPPA * G * t
    b = Q0 / (D * ss**2)
    W = b + Q0 / (S * ss)
    x, y = pos[:, 0], pos[:, 1]
    sx, cx, sy, cy = np.sin(kx * x), np.cos(kx * x), np.sin(ky * y), np.cos(ky * y)
    phi = sx * sy
    return dict(
        w=W * phi,
        rot=np.column_stack((b * ky * sx * cy, -b * kx * cx * sy)),
        M=np.column_stack(
            (
                D * b * (kx**2 + NU * ky**2) * phi,
                D * b * (ky**2 + NU * kx**2) * phi,
                -D * b * (1 - NU) * kx * ky * cx * cy,
            )
        ),
        Q=Q0 / ss * np.column_stack((kx * cx * sy, ky * sx * cy)),
        q=Q0 * phi,
        center=W,
        work=Q0 * W * A * B / 4,
        D=D,
        S=S,
        bend_energy=Q0 * b * A * B / 8,
        shear_energy=Q0**2 * A * B / (8 * S * ss),
    )


def quadrature(family, order):
    z, w = np.polynomial.legendre.leggauss(order)
    if family == "MITC4":
        for i, r in enumerate(z):
            for j, s in enumerate(z):
                yield r, s, w[i] * w[j]
    else:
        z, w = (z + 1) / 2, w / 2
        for i, r in enumerate(z):
            for j, h in enumerate(z):
                yield r, (1 - r) * h, w[i] * w[j] * (1 - r)


def field_audit(xyz, conn, un, family, kind, t, native):
    p = xyz[conn]
    frame, xy = frame_geometry(p, family)
    if inf(frame[:, 2] - [0.0, 0.0, 1.0]) > 1e-10:
        raise ValueError("Expected positively oriented planar XY facets")
    ul = local_u(un[conn], frame)[:, :, :, None]
    bubble = recover_bubble(xy, ul, t) if family == "MITC3" else None
    ties = shear_ties(xy, family, ul, bubble)

    def evaluate(r, s):
        n = shape(family, r, s)[0]
        eps, curv, gam, drill, det = strains(xy, family, r, s, ul, bubble, ties)
        nn, mm, qq, en = constitutive(eps, curv, gam, drill, t)
        pos = np.einsum("n,eni->ei", n, p)
        vals = np.einsum("n,eni->ei", n, un[conn])
        rot = vals[:, 3:5].copy()
        if family == "MITC3":
            rn = rotation_shapes(r, s)[0]
            rr = np.einsum("n,eni->ei", rn[:3], ul[:, :, 3:5, 0]) + rn[3] * bubble[:, :, 0]
            rot = global_vector(rr, frame)
        return pos, vals[:, 2], rot, nn[:, :, 0], mm[:, :, 0], qq[:, :, 0], en[:, :, 0], det

    rc, sc = (0.0, 0.0) if family == "MITC4" else (1 / 3, 1 / 3)
    pos, _, _, nn, mm, qq, _, _ = evaluate(rc, sc)
    sample = dict(N=nn, M=mm, Q=qq, frame=frame, points=pos)
    native_check = None
    if native is not None:
        native_check = {k: rel(v, native[k]) for k, v in sample.items()}
    errors, norms, energies = {}, {}, np.zeros(4)
    area = work_integral = 0.0
    if kind == "plate":
        keys = ("w", "rot", "M", "Q", "N")
    else:
        keys = ("w", "rot", "M", "Q", "N")
    for k in keys:
        errors[k] = norms[k] = 0.0
    ex = E * t * C @ np.array([1e-6, -2e-7, 5e-7])
    for r, s, weight in quadrature(family, 12):
        pos, w, rot, nn, mm, qq, en, det = evaluate(r, s)
        weights = weight * det
        area += weights.sum()
        energies += np.einsum("e,ei->i", weights, en)
        mglobal, qglobal, nglobal = global_tensor(mm, frame), global_vector(qq, frame), global_tensor(nn, frame)
        if kind == "plate":
            ref = analytical(pos, t)
            work_integral += np.sum(weights * ref["q"] * w)
            targets = dict(w=ref["w"], rot=ref["rot"], M=ref["M"], Q=ref["Q"], N=np.zeros_like(nn))
        else:
            x = pos[:, 0]
            targets = dict(
                w=np.zeros_like(x),
                rot=np.zeros((len(x), 2)),
                M=np.zeros_like(mm),
                Q=np.zeros_like(qq),
                N=np.broadcast_to(ex, nn.shape),
            )
        vals = dict(w=w, rot=rot, M=mglobal, Q=qglobal, N=nglobal)
        for k in keys:
            v, target = vals[k], targets[k]
            factors = DIRECTION if k in ("M", "N") else 1.0
            a = (v - target) ** 2 * factors
            b = target**2 * factors
            if a.ndim > 1:
                a, b = a.sum(axis=1), b.sum(axis=1)
            errors[k] += float(weights @ a)
            norms[k] += float(weights @ b)
    relative = {k: ratio(np.sqrt(errors[k]), np.sqrt(norms[k])) for k in keys}
    return dict(
        area=area,
        energies=energies.tolist(),
        total_energy=float(energies.sum()),
        squared_error=errors,
        squared_reference=norms,
        relative_L2=relative,
        absolute_L2={k: float(np.sqrt(v)) for k, v in errors.items()},
        continuous_load_work=work_integral if kind == "plate" else None,
        native_sample_relative=native_check,
        sample=sample,
    )


def consistent_load(xyz, conn, family, kind, t):
    load = np.zeros((len(xyz), 6))
    if kind == "patch":
        # Each exterior edge has constant N n traction. Integrate its linear shape.
        nn = E * t * C @ np.array([1e-6, -2e-7, 5e-7])
        tensor = np.array([[nn[0], nn[2]], [nn[2], nn[1]]])
        edges = {}
        for cell in conn:
            for i, j in zip(cell, np.roll(cell, -1)):
                key = tuple(sorted((int(i), int(j))))
                if key in edges:
                    edges[key] = None
                else:
                    edges[key] = (int(i), int(j))
        for edge in edges.values():
            if edge is None:
                continue
            i, j = edge
            delta = xyz[j, :2] - xyz[i, :2]
            traction = tensor @ np.array([delta[1], -delta[0]])
            load[i, :2] += traction / 2
            load[j, :2] += traction / 2
        return load
    p = xyz[conn]
    for r, s, w in quadrature(family, 8):
        n, d = shape(family, r, s)
        pos = np.einsum("n,eni->ei", n, p)
        jac = np.einsum("na,eni->eai", d, p[:, :, :2])
        det = np.linalg.det(jac)
        if np.any(det <= 0):
            raise ValueError("Nonpositive global XY Jacobian")
        q = Q0 * np.sin(np.pi * pos[:, 0] / A) * np.sin(np.pi * pos[:, 1] / B)
        for i in range(len(n)):
            np.add.at(load[:, 2], conn[:, i], w * det * q * n[i])
    return load


def center_value(xyz, conn, un, family):
    target = np.array([A / 2, B / 2])
    hits = np.flatnonzero(np.max(np.abs(xyz[:, :2] - target), axis=1) < 1e-13)
    if len(hits):
        return float(un[hits[0], 2])
    for cell in conn:
        p = xyz[cell, :2]
        if np.any(target < p.min(axis=0) - 1e-13) or np.any(target > p.max(axis=0) + 1e-13):
            continue
        r = s = 1 / 3 if family == "MITC3" else 0.0
        for _ in range(12):
            n, d = shape(family, r, s)
            delta = np.linalg.solve((d.T @ p).T, target - n @ p)
            r, s = r + delta[0], s + delta[1]
            if inf(delta) < 1e-13:
                break
        inside = (
            (r >= -1e-12 and s >= -1e-12 and r + s <= 1 + 1e-12)
            if family == "MITC3"
            else abs(r) <= 1 + 1e-12 and abs(s) <= 1 + 1e-12
        )
        n, _ = shape(family, r, s)
        if inside and inf(n @ p - target) < 1e-12:
            return float(n @ un[cell, 2])
    raise ValueError("Center is outside mesh")


def expected_fixed(xyz, kind):
    fixed = np.zeros((len(xyz), 6), dtype=bool)
    x, y = xyz[:, 0], xyz[:, 1]
    xb = (np.abs(x) < 1e-12) | (np.abs(x - A) < 1e-12)
    yb = (np.abs(y) < 1e-12) | (np.abs(y - B) < 1e-12)
    if kind == "plate":
        fixed[xb | yb, 2] = True
        fixed[xb, 3] = True
        fixed[yb, 4] = True
    else:
        fixed[:, 2:5] = True
    origin = (np.abs(x) < 1e-12) & (np.abs(y) < 1e-12)
    other = (np.abs(x - A) < 1e-12) & (np.abs(y) < 1e-12)
    fixed[origin, :2] = True
    fixed[other, 1] = True
    return fixed


def wrench(xyz, nodal):
    return np.concatenate(
        (nodal[:, :3].sum(axis=0), np.cross(xyz, nodal[:, :3]).sum(axis=0) + nodal[:, 3:].sum(axis=0))
    )


def audit_case(path, case):
    primary = path / "primary.npz"
    matrix = path / "K.npz"
    if not primary.is_file() or not matrix.is_file():
        return dict(status="INCOMPLETE", missing=[p.name for p in (primary, matrix) if not p.is_file()])
    with np.load(primary, allow_pickle=False) as data:
        xyz, conn, dofs = data["xyz"], data["conn"], data["dofs"]
        u, f, reactions = (data[k].reshape(-1) for k in ("u", "f", "reactions"))
        fixed, free = (data[k].reshape(-1) for k in ("fixed", "free"))
    K = load_npz(matrix).tocsr()
    family, kind, t = case["family"], case["kind"], float(case["t"])
    if family not in ("MITC3", "MITC4") or kind not in ("patch", "plate"):
        raise ValueError("Unrecognized family or case kind")
    nn = len(xyz)
    if (
        xyz.shape != (nn, 3)
        or dofs.shape != (nn, 6)
        or conn.ndim != 2
        or conn.shape[1] != (3 if family == "MITC3" else 4)
        or np.any(conn < 0)
        or np.any(conn >= nn)
    ):
        raise ValueError("Invalid geometry or connectivity shape")
    if (
        not np.array_equal(np.sort(dofs.ravel()), np.arange(6 * nn))
        or K.shape != (6 * nn, 6 * nn)
        or any(v.shape != (6 * nn,) for v in (u, f, reactions))
    ):
        raise ValueError("Invalid DOF permutation or native matrix/vector size")
    if not np.array_equal(np.sort(np.r_[fixed, free]), np.arange(6 * nn)):
        raise ValueError("Fixed/free indices do not partition native DOFs")
    if any(not np.all(np.isfinite(v)) for v in (xyz, u, f, reactions, K.data)):
        raise ValueError("Nonfinite primary state")
    if inf(xyz[:, 2]) > 1e-12:
        raise ValueError("Expected planar XY geometry")
    un, fn, rn = u[dofs], f[dofs], reactions[dofs]
    prescribed = expected_fixed(xyz, kind)
    actual_fixed = np.zeros(6 * nn, dtype=bool)
    actual_fixed[fixed] = True
    support_match = np.array_equal(actual_fixed[dofs], prescribed)
    ku = K @ u
    residual = ku - f
    expected_reaction = np.zeros_like(residual)
    expected_reaction[fixed] = residual[fixed]
    # Scale rotations as moments divided by the characteristic length.
    scale = np.ones(6 * nn)
    scale[dofs[:, 3:].ravel()] = 1 / LC
    rfree = ratio(inf((residual * scale)[free]), max(inf((ku * scale)[free]), inf((f * scale)[free])))
    ref_load = consistent_load(xyz, conn, family, kind, t)
    if kind == "plate":
        f0 = abs(4 * Q0 * A * B / np.pi**2)
    else:
        f0 = float(np.linalg.norm(ref_load[:, :3], axis=1).sum())
    applied_wrench, support_wrench = wrench(xyz, fn), wrench(xyz, rn)
    imbalance = applied_wrench + support_wrench
    work = float(f @ u)
    native = None
    fp = path / "native-fields.npz"
    if fp.is_file():
        with np.load(fp, allow_pickle=False) as data:
            native = {k: data[k] for k in ("N", "M", "Q", "frame", "points")}
    fields = field_audit(xyz, conn, un, family, kind, t, native)
    fields.pop("sample")
    energy = fields["total_energy"]
    skew = K - K.T
    matrix_symmetry = ratio(inf(skew.data), inf(K.data))
    geometry_info = dict(
        nodes=nn,
        elements=len(conn),
        bounds_min=xyz.min(axis=0).tolist(),
        bounds_max=xyz.max(axis=0).tolist(),
        expected_elements=int(case["nx"]) * int(case["ny"]) * (2 if family == "MITC3" else 1),
    )
    result = dict(
        status="CHECKED",
        geometry=geometry_info,
        matrix_symmetry_relative=matrix_symmetry,
        support_match=bool(support_match),
        fixed_count=int(len(fixed)),
        free_count=int(len(free)),
        rz_fixed_count=int(np.count_nonzero(actual_fixed[dofs[:, 5]])),
        fixed_u_inf=inf(u[fixed]),
        free_residual_relative=rfree,
        reaction_relative=rel(reactions * scale, expected_reaction * scale),
        load_relative_inf=rel(fn, ref_load),
        load_scale_N=f0,
        force_balance_relative=ratio(inf(imbalance[:3]), f0),
        moment_balance_relative=ratio(inf(imbalance[3:]), LC * f0),
        applied_wrench=applied_wrench.tolist(),
        support_wrench=support_wrench.tolist(),
        work=work,
        energy_identity_relative=ratio(abs(work - 2 * energy), max(abs(work), abs(2 * energy))),
        fields=fields,
    )
    if kind == "plate":
        center = center_value(xyz, conn, un, family)
        ref = analytical(np.array([[A / 2, B / 2, 0.0]]), t)
        result.update(
            center=center,
            exact_center=ref["center"],
            center_relative=ratio(abs(center - ref["center"]), abs(ref["center"])),
            exact_work=ref["work"],
            work_relative=ratio(abs(work - ref["work"]), abs(ref["work"])),
            exact_energy_components=[ref["bend_energy"], ref["shear_energy"]],
        )
    else:
        target = np.zeros_like(un)
        x, y = xyz[:, 0], xyz[:, 1]
        target[:, 0] = 1e-6 * x + 5e-7 * y
        target[:, 1] = -2e-7 * y
        target[:, 5] = -5e-7 / 2
        result.update(
            patch_u_relative=rel(un[:, :2], target[:, :2]),
            patch_rz_relative=rel(un[:, 5], target[:, 5]),
            patch_w_rx_ry_inf=inf(un[:, 2:5]),
            patch_exact_energy=float(
                A * B / 2 * (np.array([1e-6, -2e-7, 5e-7]) @ (E * t * C @ np.array([1e-6, -2e-7, 5e-7])))
            ),
        )
    return result


def main():
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    campaign, output = map(Path, sys.argv[1:])
    if output.resolve().is_relative_to(campaign.resolve()):
        raise SystemExit("Output must be outside the read-only campaign")
    manifest = json.loads((campaign / "manifest.json").read_text(encoding="utf-8-sig"))
    report = {"method": "Independent primary-state audit; no solve or qualification claim", "cases": {}}
    for case in manifest["cases"]:
        name = case["id"]
        try:
            if Path(name).name != name or name in (".", ".."):
                raise ValueError("Invalid case ID")
            report["cases"][name] = audit_case(campaign / name, case)
        except (ValueError, KeyError, OSError, ArithmeticError, np.linalg.LinAlgError) as exc:
            report["cases"][name] = dict(status="ERROR", detail=str(exc))
    report["complete"] = all(x["status"] == "CHECKED" for x in report["cases"].values())
    output.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
