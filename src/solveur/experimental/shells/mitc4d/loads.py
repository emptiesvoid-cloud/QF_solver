"""Vertex and element loads in the global frame. No scatter, reduction or solution."""

from __future__ import annotations

from fractions import Fraction

import numpy as np

from ..contracts import ConstraintSet, GeneralizedLoad, NodalSupport, require_nodal_coverage
from ..model import Traction
from .geometry import GAUSS, frozen, length, require, shape


def wrench(x, forces, origin):
    """Resultant and moment about the supplied global origin, with free couples once."""
    f = np.asarray(forces, dtype=float).reshape(-1, 6)
    points = np.asarray(x, dtype=float)
    require(points.shape == f[:, :3].shape and np.shape(origin) == (3,), "WRENCH")
    return frozen(np.r_[f[:, :3].sum(0), (np.cross(points - origin, f[:, :3]) + f[:, 3:]).sum(0)])


def traction(x, action: Traction):
    """F constant edge rule and G constant dead load on an attested parallelogram."""
    points = np.asarray(x, dtype=float)
    value = np.asarray(action.value, dtype=float)
    require(points.shape == (4, 3) and value.shape == (3,), "TRACTION")
    f = np.zeros((4, 6))
    if action.edge is None:
        a, b = points[1] - points[0], points[3] - points[0]
        require(
            np.array_equal(a, points[2] - points[3]) and np.array_equal(b, points[2] - points[1]),
            "UNATTESTED_SURFACE_RULE",
        )
        area = length(np.cross(a, b))
        require(area > 0, "DEGENERATE")
        f[:, :3] = area * value / 4
    else:
        i = action.edge
        require(type(i) is int and 0 <= i < 4, "EDGE")
        j = (i + 1) % 4
        size = length(points[i] - points[j])
        require(size > 0, "DEGENERATE")
        f[[i, j], :3] = size * np.array([2 * value + value, value + 2 * value]) / 6
    return frozen(f)


def action_records(model, parent):
    """Describe support, sampling and physical measures alongside the chart."""
    req = model.request
    nodes = req.elements[parent].nodes
    x = np.array([req.nodes[n] for n in nodes])
    records = []
    for i, action in enumerate(req.distributed_loads):
        if action.element != parent:
            continue
        if action.edge is None:
            values, gradients = shape(GAUSS)
            tangents = gradients @ (x - x[:1])
            weights = length(np.cross(tangents[:, 0], tangents[:, 1]))
            data = dict(
                rule="constant parallelogram",
                unit="N/m^2",
                natural=GAUSS.tolist(),
                points_m=(values @ x).tolist(),
                weights_m2=weights.tolist(),
            )
        else:
            a, b = x[action.edge], x[(action.edge + 1) % 4]
            data = dict(
                rule="constant edge", unit="N/m", points_m=[((a + b) * 0.5).tolist()], weights_m=[float(length(b - a))]
            )
        records.append(dict(row=i, edge=action.edge, traction_global=action.value, **data))
    return records


def load_stream(model, scope, array):
    """The source row is part of every support, including exact cancellation."""
    req = model.request
    rows: dict[int, list[int]] = {}
    for i, force in enumerate(req.loads):
        rows.setdefault(force.node, []).append(i)
    output = []
    for node, indices in sorted(rows.items()):
        components = [Fraction() for _ in range(3)]
        for idx in indices:
            force = req.loads[idx]
            components[("UX", "UY", "UZ").index(force.dof)] += Fraction(force.value)
        values = array(f"force/{node}", [float(c) for c in components], "N", "global")
        output.append(GeneralizedLoad(scope, None, "primary", NodalSupport(node, tuple(indices)), values))
    for i, action in enumerate(req.distributed_loads):
        require(isinstance(action, Traction), "TRACTION")
        parent = action.element
        nodes = req.elements[parent].nodes
        x = np.array([req.nodes[n] for n in nodes])
        support = f"distributed_loads/{i}/" + ("surface" if action.edge is None else f"edge/{action.edge}")
        values = array(support, traction(x, action).ravel(), "N,N*m", "global")
        output.append(GeneralizedLoad(scope, parent, "primary", support, values))
    require_nodal_coverage(model, scope, output)
    return tuple(output)


def constraints(model, plan, record):
    """Describe homogeneous nodal prescriptions using index lists, never a dense basis."""
    req = model.request
    fixed = {(item.node, dof) for item in req.fixed_dofs for dof in item.dofs}
    prescribed: list[int] = []
    free: list[int] = []
    for i, addr in enumerate(plan.addresses):
        (prescribed if (addr.node, addr.dof) in fixed else free).append(i)
    require(len(prescribed) == len(fixed) and not req.trace_constraints, "PRESCRIPTIONS")
    # These are the kernel's input order and selector, before I4's solver ordering.
    return ConstraintSet(
        plan.scope,
        record("equations", []),
        record("prescribed", {"indices": prescribed, "value": 0.0}, "m,rad"),
        record("lifting", {"size": len(plan.addresses), "constant": 0.0}, "m,rad"),
        record("free_basis", {"scatter": free}),
        record("permutation", {"identity": len(free)}),
        record("dual", {"gather": free}),
        (),
    )
