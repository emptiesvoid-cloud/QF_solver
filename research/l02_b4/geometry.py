"""SI geometry and geometric oracle, independent of the product."""

import csv
import math
from decimal import Decimal
from collections import Counter
import numpy as np

inch = Decimal("0.0254")
pound = Decimal("0.45359237") * Decimal("9.80665")
L = float(12 * inch)
B = float(Decimal("1.1") * inch)
T = float(Decimal(".32") * inch)
E = float(29000000 * pound / (inch**2))
P = float(pound)
DIRECTIONS = {"FY": 1, "FZ": 2}
NAMES = ["UX", "UY", "UZ", "RX", "RY", "RZ"]


def table(path, rows):
    with path.open("x", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=rows[0].keys(), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def mesh(c):
    nx, ny = c["nx"], c["ny"]
    points = []
    for i in range(nx + 1):
        angle = i * math.pi / (2 * nx)
        dy, dz = (math.cos(angle), math.sin(angle)) if i != nx else (0.0, 1.0)
        for j in range(ny + 1):
            s = B * (j / ny - 0.5)
            points.append([L * (i / nx), s * dy, s * dz])
    cells = []
    quads = []
    for i in range(nx):
        for j in range(ny):
            a = i * (ny + 1) + j
            b, d = a + ny + 1, a + 1
            q = [a, b, b + 1, d]
            quads.append(q)
            if c["family"] == "MITC4":
                cells.append(q)
            elif (i + j) % 2 == 0:
                cells.extend([[a, b, b + 1], [a, b + 1, d]])
            else:
                cells.extend([[a, b, d], [b, b + 1, d]])
    return np.array(points), np.array(cells), np.array(quads)


def create(c, x, conn):
    ny = c["ny"]
    vector = np.zeros(3)
    vector[DIRECTIONS[c["load"]]] = P / B
    loads = []
    for e, face in enumerate(conn):
        for edge, (i, j) in enumerate(zip(face, np.roll(face, -1))):
            if x[i, 0] == x[j, 0] == L:
                assert j == i + 1
                loads.append(
                    dict(type="edge_traction", coordinate_system="global", value=vector.tolist(), element=e, edge=edge)
                )
    assert len(loads) == ny
    return dict(
        schema_version=1,
        units={"system": "SI"},
        verification_profile="engineering",
        analysis={"type": "linear_static", "method": "direct", "parameters": {}},
        nodes=x.tolist(),
        elements=[dict(type=c["family"], material="shell", nodes=k.tolist()) for k in conn],
        materials={"shell": dict(type="shell_isotropic", E=E, nu=0.22, t=T, density=1.0)},
        fixed_dofs=[dict(node=i, dofs=NAMES) for i in range(ny + 1)],
        loads=[],
        distributed_loads=loads,
        springs=[],
        concentrated_masses=[],
        multipoint_constraints=[],
        rbe2=[],
        rbe3=[],
        contacts=[],
    )


def force_oracle(c, x):
    end = np.flatnonzero(x[:, 0] == L)
    axis = DIRECTIONS[c["load"]]
    result = np.zeros((len(x), 6))
    # Gauss-Legendre on the entire actual end, one line segment at a time.
    samples, weights = np.polynomial.legendre.leggauss(4)
    for i, j in zip(end[:-1], end[1:]):
        jac = np.linalg.norm(x[j] - x[i]) * 0.5
        for xi, w in zip(samples, weights):
            result[[i, j], axis] += w * jac * (P / B) * np.array([1 - xi, 1 + xi]) * 0.5
    wrench = np.zeros(6)
    wrench[axis] = P
    wrench[3:] = np.cross([L, 0, 0], wrench[:3])
    assert np.linalg.norm(result[:, :3].sum(0) - wrench[:3]) / P < 1e-10
    assert np.linalg.norm(np.cross(x, result[:, :3]).sum(0) - wrench[3:]) / (L * P) < 1e-10
    return result, wrench


def unit(v):
    size = np.linalg.norm(v)
    assert size > 0
    return v / size


def angle(a, b):
    return math.degrees(math.atan2(np.linalg.norm(np.cross(a, b)), a @ b))


def frame(p):
    t = p[1] - p[0]
    normal = unit(
        np.cross(t, p[2] - p[0])
        if len(p) == 3
        else np.cross((p[1] + p[2]) - (p[0] + p[3]), (p[2] + p[3]) - (p[0] + p[1]))
    )
    axis = unit(t - normal * (normal @ t))
    return np.stack((axis, np.cross(normal, axis), normal))


def quality(e, p, ny, nx):
    f = frame(p)
    edges = np.roll(p, -1, axis=0) - p
    lengths = np.linalg.norm(edges, axis=1)
    g = 1 / math.sqrt(3)
    samples = [(i, j) for i in (-1, 0, 1) for j in (-1, 0, 1)] + [(i, j) for i in (-g, g) for j in (-g, g)]
    scale = lengths.max()
    d = (p - p.mean(0)) @ f[2]
    na = unit(np.cross(p[1] - p[0], p[2] - p[0]))
    nb = unit(np.cross(p[2] - p[0], p[3] - p[0]))
    nc = unit(np.cross(p[1] - p[0], p[3] - p[0]))
    nd = unit(np.cross(p[2] - p[1], p[3] - p[1]))
    dist = abs((p[3] - p[0]) @ na)
    dets = []
    measures = []
    qualities = []
    cosines = []
    director = []
    for r, s in samples:
        tx = (-(1 - s) * p[0] + (1 - s) * p[1] + (1 + s) * p[2] - (1 + s) * p[3]) / 4
        ts = (-(1 - r) * p[0] - (1 + r) * p[1] + (1 + r) * p[2] + (1 - r) * p[3]) / 4
        area = np.cross(tx, ts)
        dets.append(area @ f[2])
        measures.append(np.linalg.norm(area))
        director.append(angle(unit(area), f[2]))
        qualities.append(np.linalg.cond(np.column_stack((tx, ts))))
        theta = math.pi * (e // ny + (r + 1) / 2) / (2 * nx)
        width = B * ((e % ny + (s + 1) / 2) / ny - 0.5)
        expected = unit(np.array([-width * math.pi / (2 * L), -math.sin(theta), math.cos(theta)]))
        cosines.append(unit(area) @ expected)
    assert min(dets) > 1e-14 and min(cosines) > 0 and max(abs(d)) > 0
    return dict(
        quad=e,
        i=e // ny,
        j=e % ny,
        **{f"d{k}_m": dk for k, dk in enumerate(d)},
        max_abs_m=max(abs(d)),
        max_distance_over_long_edge=max(abs(d)) / scale,
        fourth_from_ABC_m=dist,
        fourth_over_long_edge=dist / scale,
        native_planarity_ratio=dist / max(1.0, scale),
        AC_deg=angle(na, nb),
        BD_deg=angle(nc, nd),
        transverse_turn_deg=angle(unit(p[3] - p[0]), unit(p[2] - p[1])),
        normal_max_to_center_deg=max(director),
        projected_det_min_m2=min(dets),
        projected_det_max_m2=max(dets),
        jac3_min_m2=min(measures),
        jac3_max_m2=max(measures),
        min_orientation_cosine=min(cosines),
        max_cond_J=max(qualities),
        aspect=scale / min(lengths),
    )


def inspect(x, conn, c):
    use = Counter((int(a), int(b)) for face in conn for a, b in zip(face, np.roll(face, -1)))
    assert max(use.values()) == 1 and sum((b, a) not in use for a, b in use) == 2 * (c["nx"] + c["ny"])
    frames = []
    parents = [[] for _ in x]
    triangle_j = []
    for e, face in enumerate(conn):
        p = x[face]
        F = frame(p)
        frames.append(F)
        theta = math.pi * p[:, 0].mean() / (2 * L)
        assert F[2] @ np.array([0.0, -math.sin(theta), math.cos(theta)]) > 0
        if len(face) == 3:
            triangle_j.append(float(np.cross(p[1] - p[0], p[2] - p[0]) @ F[2]))
            assert triangle_j[-1] > 1e-14
        for k in face:
            parents[k].append(e)
    frames = np.array(frames)
    defined = []
    for k, ids in enumerate(parents):
        normals = frames[ids, 2]
        normal = min(normals, key=tuple)
        relative = x[conn[ids]] - x[k]
        heights = np.max(abs(relative @ normal), axis=1)
        lengths = np.max(np.linalg.norm(relative, axis=2), axis=1)
        assert min(normals @ normal) > 0
        defined.append(max(np.linalg.norm(normals - normal, axis=1)) <= 1e-10 and np.all(heights <= 1e-10 * lengths))
    return frames, np.array(defined), min(triangle_j, default=None)
