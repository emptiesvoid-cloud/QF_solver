"""Generate the exact-grid model and the extended-precision scalar oracle."""

import csv
from collections import Counter, defaultdict
from decimal import Decimal as D, localcontext
from fractions import Fraction as Q
from itertools import combinations, permutations, product
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
EDGES = ((0, 1), (1, 2), (2, 0), (0, 3), (1, 3), (2, 3))
A, Y, T = D("0.1"), D("2.1e9"), D("65863350")
LEVELS = (D(".25"), D(".50"), D(".75"), D("1"))


def determinant(rows):
    a, b, c = rows
    return (a[0] * (b[1] * c[2] - b[2] * c[1])
            + a[1] * (b[2] * c[0] - b[0] * c[2])
            + a[2] * (b[0] * c[1] - b[1] * c[0]))


def minus(a, b):
    return tuple(i - j for i, j in zip(a, b, strict=True))


def shape_gradients(bary):
    gradients = ((-1, -1, -1), (1, 0, 0), (0, 1, 0), (0, 0, 1))
    return [tuple((4 * l - 1) * g for g in grad) for l, grad in zip(bary, gradients)] + [
        tuple(4 * (bary[i] * gradients[j][a] + bary[j] * gradients[i][a])
              for a in range(3)) for i, j in EDGES
    ]


def make_model():
    grid = list(product(range(3), repeat=3))
    cells = []
    faces = defaultdict(list)
    jacobians = []
    for order in permutations(range(3)):
        e = [0, 0, 0]
        e[order[0]] = 2
        f = e.copy()
        f[order[1]] = 2
        corners = [(0, 0, 0), tuple(e), tuple(f), (2, 2, 2)]
        if determinant(corners[1:]) < 0:
            corners[1], corners[2] = corners[2], corners[1]
        mids = [tuple((a + b) // 2 for a, b in zip(corners[i], corners[j])) for i, j in EDGES]
        edge_map = {frozenset((i, j)): grid.index(mid) for (i, j), mid in zip(EDGES, mids)}
        coords = corners + mids
        cells.append([grid.index(point) for point in coords])
        affine_jacobian = tuple(minus(point, corners[0]) for point in corners[1:])
        for i in range(4):
            grads = shape_gradients([int(i == j) for j in range(4)])
            jacobian = tuple(tuple(sum(g[r] * x[c] for g, x in zip(grads, coords))
                                   for c in range(3)) for r in range(3))
            assert jacobian == affine_jacobian and determinant(jacobian) == 8
        jacobians.append(str(Q(determinant(affine_jacobian), 20**3)))
        for i, j, k in combinations(range(4), 3):
            tri = [grid.index(corners[a]) for a in (i, j, k)]
            tri += [edge_map[frozenset(pair)] for pair in ((i, j), (j, k), (k, i))]
            faces[tuple(sorted(tri[:3]))].append(tri)
    assert len(cells) == 6 and len(set(sum(cells, []))) == 27
    assert Counter(map(len, faces.values())) == {1: 12, 2: 6}
    for members in faces.values():
        assert all(set(tri) == set(members[0]) for tri in members)
    for axis in range(3):
        for side in (0, 2):
            assert sum(all(grid[n][axis] == side for n in group[0]) for group in faces.values()) == 2
    axes = ["UX", "UY", "UZ"]
    fixed = [{"node": i, "dofs": [dof for d, dof in enumerate(axes) if not node[d]]}
             for i, node in enumerate(grid) if 0 in node]
    assert sum(len(row["dofs"]) for row in fixed) == 27
    face_weights = {}
    for side in (0, 2):
        weights = defaultdict(Q)
        for members in faces.values():
            tri = members[0]
            if not all(grid[i][0] == side for i in tri):
                continue
            assert len(members) == 1
            a, b, c = [grid[i] for i in tri[:3]]
            _, y1, z1 = minus(b, a)
            _, y2, z2 = minus(c, a)
            area = Q(abs(y1 * z2 - y2 * z1), 2 * 20**2)
            assert area == Q(1, 200)
            integral = [Q(0)] * 6
            for corner in range(3):
                i, j, k = [Q(2, 3) if n == corner else Q(1, 6) for n in range(3)]
                shape = [i*(2*i-1), j*(2*j-1), k*(2*k-1), 4*i*j, 4*j*k, 4*k*i]
                integral = [v + area * p / 3 for v, p in zip(integral, shape)]
            assert integral == [Q(0)] * 3 + [area / 3] * 3
            for node, value in zip(tri, integral):
                weights[node] += value
        assert sum(weights.values()) == Q(1, 100)
        for axis in (1, 2):
            assert sum(v * grid[i][axis] / 20 for i, v in weights.items()) == Q(1, 2000)
        face_weights[side] = dict(sorted(weights.items()))
    model = {
        "schema_version": 1, "units": {"system": "SI"}, "verification_profile": "engineering",
        "analysis": {"type": "nonlinear_static", "method": "newton_raphson",
                     "parameters": {"kinematics": "total_lagrangian", "load_steps": 4,
                                    "load_path": [0.25, 0.50, 0.75, 1.0],
                                    "tolerance": 1e-9, "max_iterations": 30,
                                    "checkpoint_path": "native/accepted.npz",
                                    "checkpoint_interval": 1, "checkpoint_keep_steps": True}},
        "nodes": [[v / 20 for v in node] for node in grid],
        "elements": [{"type": "TET10", "nodes": cell, "material": "cube"} for cell in cells],
        "materials": {"cube": {"type": "isotropic_3d", "E": float(Y), "nu": 0.0}},
        "fixed_dofs": fixed,
        "loads": [{"node": i, "dof": "UX", "value": float(T * v.numerator / v.denominator)}
                  for i, v in face_weights[2].items() if v],
    }
    return model, {
        "elements": 6, "nodes": 27, "dofs": 81, "free_dofs": 54,
        "grid_unit_m": "1/20", "cell_reference_det_jacobian_m3": jacobians,
        "interior_tri6_faces": 6, "exterior_tri6_faces": 12,
        "boundary_tri6": [members[0] for members in faces.values() if len(members) == 1],
        "axial_face_weights_m2": {
            str(side): {i: str(v) for i, v in weights.items()} for side, weights in face_weights.items()
        },
    }


def oracle(p):
    with localcontext() as ctx:
        ctx.prec = 85
        t = p * T
        lo, hi = D(1), D("1.1")
        for _ in range(250):
            m = (lo + hi) / 2
            if Y * m * (m*m - 1) / 2 < t:
                lo = m
            else:
                hi = m
        stretch = (lo + hi) / 2
        strain = (stretch*stretch - 1) / 2
        pk2 = Y * strain
        energy = A**3 * Y * strain**2 / 2
        work = A**3 * Y / 2 * (stretch**4 / 4 - stretch**2 / 2 + D(1)/4)
        return dict(p=p, traction_pa=t, stretch=stretch, ux_m=A * (stretch - 1), E_GL_xx=strain,
                    PK2_xx_pa=pk2, PK1_xx_pa=stretch*pk2, Cauchy_xx_pa=stretch*pk2,
                    reaction_x_n=-t * A**2, energy_j=energy, continuous_work_j=work)


def write_json(path, data):
    path.write_text(json.dumps(data, indent=2, allow_nan=False, sort_keys=True) + "\n", encoding="utf-8")


if __name__ == "__main__":
    model, geometry = make_model()
    write_json(HERE / "MODEL.json", model)
    write_json(HERE / "GEOMETRY.json", geometry)
    geometric = dict(model)
    geometric["analysis"] = {
        "type": "geometric_nonlinear_static", "method": "newton_raphson",
        "parameters": {key: value for key, value in model["analysis"]["parameters"].items()
                       if key not in {"load_path", "load_steps", "kinematics"}},
    }
    geometric["analysis"]["parameters"]["load_increments"] = 4
    write_json(HERE / "REFUSED_GEOMETRIC_MODEL.json", geometric)
    rows = [oracle(p) for p in LEVELS]
    with (HERE / "ANALYTICAL_REFERENCE.csv").open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=rows[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
