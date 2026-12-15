"""Vectorized Q8/Q12 load and independent field-error quadratures."""

import math
import numpy as np
from experiments.wp12_vv3d_adaptive import (
    basis,
    field_error_draft as ref,
    load_assembly_draft as geom,
    oracle,
    quadrature,
)


def quadrature_data(family, order):
    is_tet = family.startswith("TET")
    load_rule = quadrature.tetrahedron_duffy_rule(order) if is_tet else quadrature.hexahedron_rule(order)
    post_rule = ref._tetrahedron_rule(order) if is_tet else ref._hexahedron_rule(order)
    load_q = np.asarray(load_rule, dtype=float)
    post_q = np.asarray(post_rule, dtype=float)
    load_n = np.array([basis.shape_values(family, tuple(q[:3])) for q in load_q])
    post_n, post_grad = zip(*(ref._shape_data(family, tuple(q[:3])) for q in post_q))
    return load_q, load_n, post_q, np.asarray(post_n), np.asarray(post_grad)


def exact_field(x):
    lam, mu = oracle.lame()
    v = np.sin(np.pi * x)
    c = np.cos(np.pi * x)
    sx, sy, sz = v.T
    cx, cy, cz = c.T
    amplitude = oracle.AMPLITUDE_M
    w = amplitude * sx * sy * sz
    wx = amplitude * np.pi * cx * sy * sz
    wy = amplitude * np.pi * sx * cy * sz
    wz = amplitude * np.pi * sx * sy * cz
    displacement = np.zeros_like(x)
    displacement[:, 2] = w
    strain = np.zeros((len(x), 6))
    strain[:, 2], strain[:, 4], strain[:, 5] = wz, wy, wx
    stress = np.zeros_like(strain)
    stress[:, 0], stress[:, 1], stress[:, 2] = lam * wz, lam * wz, (lam + 2 * mu) * wz
    stress[:, 4], stress[:, 5] = mu * wy, mu * wx
    body = np.empty_like(x)
    body[:, 0] = -(lam + mu) * amplitude * np.pi**2 * cx * sy * cz
    body[:, 1] = -(lam + mu) * amplitude * np.pi**2 * sx * cy * cz
    body[:, 2] = (3 * mu + lam + mu) * np.pi**2 * w
    return displacement, strain, stress, body


def assemble_load(prepared, order):
    family = prepared["family"]
    q, shape, _, _, _ = quadrature_data(family, order)
    nodes = prepared["nodes_integer"]
    scale = prepared["integer_coordinate_denominator"]
    out = np.zeros((len(nodes), 3))
    for cell in prepared["connectivity_zero_based"]:
        origin, jac, det = geom._affine_cell_geometry(family, cell, nodes, scale)
        point = np.asarray(origin) + q[:, :3] @ np.asarray(jac).T
        force = exact_field(point)[3]
        local = shape.T @ (force * (q[:, 3] * det)[:, None])
        np.add.at(out, cell, local)
    if not np.all(np.isfinite(out)):
        raise ValueError("nonfinite consistent load")
    return out


def integrate_errors(prepared, displacement, order):
    family = prepared["family"]
    _, _, q, shape, gradients = quadrature_data(family, order)
    nodes = prepared["nodes_integer"]
    scale = prepared["integer_coordinate_denominator"]
    u = np.asarray(displacement, dtype=float)
    if u.shape != (len(nodes), 3) or not np.all(np.isfinite(u)):
        raise ValueError("invalid displacement")
    lam, mu = oracle.lame()
    sums = np.zeros(9)
    for cell in prepared["connectivity_zero_based"]:
        origin, jac, det = ref._cell_map(family, cell, nodes, scale)
        jac = np.asarray(jac)
        physical = np.asarray(origin) + q[:, :3] @ jac.T
        gradient = np.einsum("qnr,ra->qna", gradients, np.linalg.inv(jac))
        ulocal = u[cell]
        interp = shape @ ulocal
        grad_u = np.einsum("nc,qna->qca", ulocal, gradient)
        strain = np.column_stack(
            (
                grad_u[:, 0, 0],
                grad_u[:, 1, 1],
                grad_u[:, 2, 2],
                grad_u[:, 0, 1] + grad_u[:, 1, 0],
                grad_u[:, 1, 2] + grad_u[:, 2, 1],
                grad_u[:, 0, 2] + grad_u[:, 2, 0],
            )
        )
        trace = strain[:, :3].sum(axis=1)
        stress = np.empty_like(strain)
        stress[:, :3] = lam * trace[:, None] + 2 * mu * strain[:, :3]
        stress[:, 3:] = mu * strain[:, 3:]
        exact_u, exact_eps, exact_stress, _ = exact_field(physical)
        du, de, ds = interp - exact_u, strain - exact_eps, stress - exact_stress
        weight = q[:, 3] * det

        def strain_density(e):
            return lam * e[:, :3].sum(axis=1) ** 2 + 2 * mu * (
                np.square(e[:, :3]).sum(axis=1) + 0.5 * np.square(e[:, 3:]).sum(axis=1)
            )

        def strain_l2(e):
            return np.square(e[:, :3]).sum(axis=1) + 0.5 * np.square(e[:, 3:]).sum(axis=1)

        def stress_l2(s):
            return np.square(s[:, :3]).sum(axis=1) + 2 * np.square(s[:, 3:]).sum(axis=1)

        fields = [
            np.square(du).sum(axis=1),
            strain_density(de),
            strain_l2(de),
            stress_l2(ds),
            np.square(exact_u).sum(axis=1),
            strain_density(exact_eps),
            strain_l2(exact_eps),
            stress_l2(exact_stress),
            0.5 * (strain * stress).sum(axis=1),
        ]
        sums += np.array([np.dot(weight, a) for a in fields])
    if not np.all(np.isfinite(sums)) or np.any(sums[4:8] <= 0):
        raise ValueError("invalid reference integrals")
    return {
        "displacement_l2_m_5_2": math.sqrt(sums[0]),
        "displacement_relative_l2": math.sqrt(sums[0] / sums[4]),
        "energy_error_norm_sqrt_j": math.sqrt(sums[1]),
        "energy_error_relative": math.sqrt(sums[1] / sums[5]),
        "strain_error_l2_m_3_2": math.sqrt(sums[2]),
        "strain_error_relative": math.sqrt(sums[2] / sums[6]),
        "stress_error_l2_pa_m_3_2": math.sqrt(sums[3]),
        "stress_error_relative": math.sqrt(sums[3] / sums[7]),
        "scalar_energy_j": float(sums[8]),
        "quadrature_order": order,
    }
