"""Independent manufactured 3D pure bending reference and HEX20 geometry."""

from fractions import Fraction as Q
from itertools import product

import numpy as np
from numpy.polynomial.legendre import leggauss

L, H, B = Q(6, 5), Q(6, 25), Q(1, 5)
E, NU, KAPPA = Q(70_000_000_000), Q(3, 10), Q(1, 10_000)
I = B * H**3 / 12
MOMENT = E * KAPPA * I
ENERGY = E * KAPPA**2 * I * L / 2
TIP = KAPPA * L**2 / 2
STRESS = E * KAPPA * H / 2
REACTION_SCALE = E * KAPPA * B * H**2 / 4
WARP = Q(4, 25)
LEVELS = ((4, 2, 2), (8, 4, 4), (12, 6, 6))
# Explicit Gmsh type 17 node positions on the half grid.
LOCAL = (
    (0, 0, 0), (2, 0, 0), (2, 2, 0), (0, 2, 0),
    (0, 0, 2), (2, 0, 2), (2, 2, 2), (0, 2, 2),
    (1, 0, 0), (0, 1, 0), (0, 0, 1), (2, 1, 0),
    (2, 0, 1), (1, 2, 0), (2, 2, 1), (0, 2, 1),
    (1, 0, 2), (0, 1, 2), (2, 1, 2), (1, 2, 2),
)
DOFS = ("UX", "UY", "UZ")


def displacement(xyz):
    x, y, z = np.asarray(xyz, dtype=float).T
    nu, k = float(NU), float(KAPPA)
    return np.stack((-k * x * y, k / 2 * (x*x + nu * (y*y - z*z)), nu * k * y * z), axis=-1)


def stress(xyz):
    xyz = np.asarray(xyz, dtype=float)
    values = np.zeros((*xyz.shape[:-1], 6))
    values[..., 0] = -float(E * KAPPA) * xyz[..., 1]
    return values


def shape(point):
    """Serendipity interpolant and derivative, expressed on [0,1]^3."""
    q = np.asarray(point)
    values, gradients = [], []
    for offsets in LOCAL:
        signs = 2 * (np.asarray(offsets) == 2) - 1
        factors = np.where(signs == 1, q, 1 - q)
        half = next((i for i, index in enumerate(offsets) if index == 1), None)
        if half is None:
            factor = 2 * factors.sum() - 5
            values.append(np.prod(factors) * factor)
            gradients.append([
                signs[i] * np.prod(np.delete(factors, i)) * factor + 2 * signs[i] * np.prod(factors)
                for i in range(3)
            ])
        else:
            factors[half] = 4 * q[half] * (1 - q[half])
            slopes = signs.copy().astype(float)
            slopes[half] = 4 * (1 - 2*q[half])
            values.append(np.prod(factors))
            gradients.append([slopes[i] * np.prod(np.delete(factors, i)) for i in range(3)])
    return np.array(values), np.array(gradients)


def quadrature(order):
    x, w = leggauss(order)
    for indices in product(range(order), repeat=3):
        q = tuple((1 + x[i]) / 2 for i in indices)
        yield *shape(q), float(np.prod([w[i] / 2 for i in indices]))


def integrated_interpolation_error(nodes, cells, order):
    """Independent elastic energy norm of the exact field minus its nodal interpolant."""
    coords = nodes[cells]
    nodal = displacement(nodes)[cells]
    mu = float(E / (2 * (1 + NU)))
    lame = float(E * NU / ((1 + NU) * (1 - 2 * NU)))
    integral = 0.0
    for basis, gradient, weight in quadrature(order):
        jac = coords.transpose(0, 2, 1) @ gradient
        grad_u = nodal.transpose(0, 2, 1) @ gradient @ np.linalg.inv(jac)
        strain = (grad_u + grad_u.transpose(0, 2, 1)) / 2
        y = (basis @ coords)[:, 1]
        exact = np.column_stack((-y, float(NU) * y, float(NU) * y)) * float(KAPPA)
        strain[:, range(3), range(3)] -= exact
        work = 2 * mu * np.sum(strain**2, axis=(1, 2)) + lame * np.trace(strain, axis1=1, axis2=2)**2
        integral += weight * np.sum(work * np.linalg.det(jac))
    return float(np.sqrt(integral / float(2 * ENERGY)))


def face_vector(keys, shape_cells, *, right):
    """Exact integral of QUAD8 shape times linear axial traction over an end."""
    nx, ny, nz = shape_cells
    face_x = 2 * nx if right else 0
    a, b = H / ny, B / nz
    indexing = {key: i for i, key in enumerate(keys)}
    values = {}
    sign = -1 if right else 1
    for j, k in product(range(ny), range(nz)):
        yc = -H / 2 + (j + Q(1, 2)) * a
        for r, s in product(range(3), repeat=2):
            if r == s == 1:
                continue
            if r != 1 and s != 1:
                zeroth, first = -Q(1, 3), Q(r - 1, 9)
            elif r == 1:
                zeroth, first = Q(4, 3), Q(0)
            else:
                zeroth, first = Q(4, 3), Q(4 * (r - 1), 9)
            value = sign * E * KAPPA * a * b / 4 * (yc * zeroth + a / 2 * first)
            index = indexing[(face_x, 2*j + r, 2*k + s)]
            values[index] = values.get(index, Q(0)) + value

    def ordinate(index, axis, span, count):
        return span * (Q(keys[index][axis], 2*count) - Q(1, 2))

    assert sum(values.values()) == 0
    assert sum(ordinate(i, 2, B, nz) * f for i, f in values.items()) == 0
    assert sum(-ordinate(i, 1, H, ny) * f for i, f in values.items()) == (MOMENT if right else -MOMENT)
    return values


def build(level, distorted):
    nx, ny, nz = counts = LEVELS[level - 1]
    cells = [
        tuple(tuple(2 * base + offset for base, offset in zip(cell, local, strict=True)) for local in LOCAL)
        for cell in product(*(range(n) for n in counts))
    ]
    keys = sorted(set(key for cell in cells for key in cell))
    indices = {key: i for i, key in enumerate(keys)}
    connectivity = [[indices[key] for key in cell] for cell in cells]
    nodes = []
    for a, b, c in keys:
        x = L * Q(a, 2*nx)
        # Only midpoints of x-parallel edges move, and all external faces stay fixed.
        if distorted and a % 2 and 0 < b < 2*ny and 0 < c < 2*nz:
            x += (-1)**(a//2 + b//2 + c//2) * WARP * L / nx
        nodes.append([float(x), float(H * (Q(b, 2*ny) - Q(1, 2))),
                      float(B * (Q(c, 2*nz) - Q(1, 2)))])
    fixed = {indices[key]: ["UX"] for key in keys if key[0] == 0}
    fixed[indices[0, ny, nz]].extend(("UY", "UZ"))
    fixed[indices[0, 2*ny, nz]].append("UZ")
    right = face_vector(keys, counts, right=True)
    left = face_vector(keys, counts, right=False)
    model = {
        "units": {"system": "SI"},
        "analysis": {"type": "linear_static", "method": "direct"},
        "verification_profile": "engineering",
        "nodes": nodes,
        "elements": [{"type": "HEX20", "nodes": cell, "material": "beam"} for cell in connectivity],
        "materials": {"beam": {"type": "isotropic_3d", "E": float(E), "nu": float(NU)}},
        "fixed_dofs": [{"node": i, "dofs": dofs} for i, dofs in sorted(fixed.items())],
        "loads": [{"node": i, "dof": "UX", "value": float(f)} for i, f in sorted(right.items()) if f],
    }
    reference = {
        "tip_node": indices[2*nx, ny, nz],
        "tip_uy_m": float(TIP),
        "internal_energy_J": float(ENERGY),
        "loaded_moment_z_Nm": float(MOMENT),
        "support_moment_z_Nm": -float(MOMENT),
        "peak_stress_Pa": float(STRESS),
        "traction_l1_scale_N": float(REACTION_SCALE),
        "left_reactions_N": {str(i): str(f) for i, f in sorted(left.items())},
        "right_loads_N": {str(i): str(f) for i, f in sorted(right.items())},
    }
    return model, reference
