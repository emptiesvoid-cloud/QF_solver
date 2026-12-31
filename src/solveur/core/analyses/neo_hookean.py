"""Bounded static neo-Hookean route using the reviewed element kernels."""

from __future__ import annotations

from numbers import Real
from typing import Any

import math
import json

import numpy as np

from solveur.core.dofs import TRANSLATION_DOFS
from solveur.core.errors import InputValidationError, MeshValidationError, NumericalConvergenceError
from solveur.core.model import FiniteElementModel
from solveur.core.results import SolveResult
from solveur.elements.solid import hex8_neo_hookean, tet4_neo_hookean
from solveur.elements.solid.tet4 import Tet4Element
from solveur.materials.finite_strain_elastic import CompressibleNeoHookean
from solveur.mesh.validation import MeshValidator


def _integer_option(parameters: dict[str, Any], key: str, default: int, maximum: int) -> int:
    value = parameters.get(key, default)
    if type(value) is not int or not 1 <= value <= maximum:
        raise InputValidationError(f"{key} must be an integer in [1, {maximum}].")
    return value


def validate_neo(model: FiniteElementModel) -> None:
    """Check the supported route and resource bounds without assembling an element."""
    if (model.units != {"system": "SI"} or model.verification_profile != "engineering"
            or type(model.schema_version) is not int or model.schema_version != 1):
        raise InputValidationError("Experimental Neo-Hookean route requires SI, engineering and schema 1.")
    if model.analysis.type != "nonlinear_static" or model.analysis.method != "newton_raphson":
        raise InputValidationError("Neo-Hookean route requires nonlinear_static/newton_raphson.")
    if any((model.distributed_loads, model.springs, model.concentrated_masses,
            model.multipoint_constraints, model.rbe2, model.rbe3, model.contacts)):
        raise InputValidationError("Neo-Hookean route supports only nodal dead loads and fixed translations.")
    families = {element.type for element in model.elements}
    if len(families) != 1 or not families <= {"TET4", "HEX8"}:
        raise InputValidationError("Neo-Hookean route requires one TET4 or HEX8 family.")
    if not 4 <= model.node_count <= 64:
        raise InputValidationError("Neo-Hookean route is limited to 64 nodes.")
    if not np.isfinite(model.nodes).all():
        raise InputValidationError("Neo-Hookean coordinates must be finite.")
    count = 4 if "TET4" in families else 8
    used: set[int] = set()
    cells: set[tuple[int, ...]] = set()
    material_names = {element.material for element in model.elements}
    if len(material_names) != 1:
        raise InputValidationError("Neo-Hookean route requires one homogeneous material.")
    for element in model.elements:
        nodes = element.nodes
        if (len(nodes) != count or any(type(n) is not int or not 0 <= n < model.node_count for n in nodes)
                or len(set(nodes)) != count or tuple(sorted(nodes)) in cells):
            raise InputValidationError("Invalid Neo-Hookean connectivity.")
        points = model.nodes[list(nodes)]
        with np.errstate(over="ignore", invalid="ignore"):
            edges = points[[1, 2, 3] if count == 4 else [1, 3, 4]] - points[0]
        if not np.isfinite(edges).all() or np.max(np.abs(edges)) == 0:
            raise InputValidationError("Unresolved Neo-Hookean geometry.")
        basis = edges / np.max(np.abs(edges))
        if np.linalg.det(basis) <= 0 or np.linalg.cond(basis) > 1e5:
            raise InputValidationError("Inverted or unresolved Neo-Hookean reference basis.")
        if count == 8:
            # Require a parallelepiped in the supplied binary64 coordinates.
            from fractions import Fraction

            xyz = [[Fraction(float(v)) for v in point] for point in points]
            for i, j, k in ((2, 1, 3), (5, 1, 4), (7, 3, 4), (6, 2, 4)):
                if any(xyz[i][d]+xyz[0][d] != xyz[j][d]+xyz[k][d] for d in range(3)):
                    raise InputValidationError("Only affine reference HEX8 cells are admitted.")
        used.update(nodes)
        cells.add(tuple(sorted(nodes)))
    if len(used) != model.node_count:
        raise InputValidationError("Neo-Hookean nodes must belong to the mesh.")
    material = model.materials.get(next(iter(material_names)))
    if not isinstance(material, dict) or material.get("type") != "compressible_neo_hookean":
        raise InputValidationError("Neo-Hookean route requires compressible_neo_hookean.")
    if len(model.materials) != 1 or set(material) != {"type", "bulk_modulus", "mu"}:
        raise InputValidationError("Expected one Neo-Hookean law with mu and bulk_modulus only.")
    try:
        if any(isinstance(material.get(key), (bool, np.bool_)) or not isinstance(material.get(key), Real)
               or not np.isfinite(float(material[key])) for key in ("bulk_modulus", "mu")):
            raise ValueError("Neo-Hookean moduli must be finite real numbers.")
        law = CompressibleNeoHookean(bulk_modulus=float(material["bulk_modulus"]), mu=float(material["mu"]))
    except (KeyError, TypeError, ValueError, ArithmeticError) as error:
        raise InputValidationError(f"Invalid compressible Neo-Hookean material: {error}") from error
    if not 0.5 <= law.bulk_modulus / law.mu <= 5:
        raise InputValidationError("Neo-Hookean bulk/shear ratio must be in [0.5, 5].")
    if not model.fixed_dofs:
        raise InputValidationError("Neo-Hookean route requires fixed translations.")
    for condition in model.fixed_dofs:
        if (type(condition.node) is not int or not 0 <= condition.node < model.node_count
                or not condition.dofs or any(d not in TRANSLATION_DOFS for d in condition.dofs)):
            raise InputValidationError("Invalid Neo-Hookean fixed translation.")
    for load in model.loads:
        if (type(load.node) is not int or not 0 <= load.node < model.node_count
                or load.dof not in TRANSLATION_DOFS or isinstance(load.value, (bool, np.bool_))
                or not isinstance(load.value, Real)
                or not np.isfinite(load.value)):
            raise InputValidationError("Invalid Neo-Hookean nodal dead load.")
    parameters = model.analysis.parameters
    unknown = set(parameters) - {"load_increments", "max_iterations"}
    if unknown:
        raise InputValidationError("Unsupported Neo-Hookean controls: " + ", ".join(sorted(unknown)))
    _integer_option(parameters, "load_increments", 10, 100)
    _integer_option(parameters, "max_iterations", 12, 32)


def _von_mises(dev: np.ndarray) -> float:
    return math.sqrt(1.5) * math.hypot(*dev.ravel())


def _recover_element(
    index: int, family: str, state: Any, coordinates: np.ndarray,
) -> dict[str, Any]:
    """Recover reference-point measures from the kernel's unmodified operators."""
    if family == "TET4":
        weights = np.array([Tet4Element.signed_volume(coordinates)])
    else:
        weights = state.weights
    points = []
    for q, (weight, f, p, s) in enumerate(zip(
        weights, state.deformation, state.first_piola, state.second_piola, strict=True
    )):
        j = float(np.linalg.det(f))
        green = 0.5 * (f.T @ f - np.eye(3))
        cauchy = p @ f.T / j
        points.append({
            "index": q, "weight": float(weight), "det_f": j,
            "deformation_gradient": f.tolist(), "first_piola_stress": p.tolist(),
            "second_piola_stress": s.tolist(), "green_lagrange_strain": green.tolist(),
            "cauchy_stress": cauchy.tolist(),
        })
    normalized = weights / np.sum(weights)
    mean_s = sum(w * np.asarray(point["cauchy_stress"]) for w, point in zip(normalized, points, strict=True))
    mean_e = sum(w * np.asarray(point["green_lagrange_strain"]) for w, point in zip(normalized, points, strict=True))
    # Engineering shear in the serialized strain vector, physical shear in stress.
    stress = [mean_s[0, 0], mean_s[1, 1], mean_s[2, 2], mean_s[0, 1], mean_s[1, 2], mean_s[2, 0]]
    strain = [mean_e[0, 0], mean_e[1, 1], mean_e[2, 2], 2*mean_e[0, 1], 2*mean_e[1, 2], 2*mean_e[2, 0]]
    dev = mean_s - np.trace(mean_s) / 3 * np.eye(3)
    return {
        "element": index, "type": family + "_NEO_HOOKEAN", "maturity": "EXPERIMENTAL",
        "energy": float(state.energy), "integration_points": points,
        "stress": list(map(float, stress)), "strain": list(map(float, strain)),
        "principal_stress": np.linalg.eigvalsh(mean_s).tolist(),
        "principal_strain": np.linalg.eigvalsh(mean_e).tolist(),
        "stress_trace": float(np.trace(mean_s)), "strain_trace": float(np.trace(mean_e)),
        "hydrostatic_pressure": float(-np.trace(mean_s) / 3),
        "von_mises": _von_mises(dev),
    }


def solve_neo(model: FiniteElementModel) -> SolveResult:
    """Solve bounded dead-load increments, committing only converged states."""
    validate_neo(model)
    report = MeshValidator().validate(model)
    if report.status == "FAIL":
        raise MeshValidationError("; ".join(report.errors))
    dofs = model.dof_manager()
    family = model.elements[0].type
    kernel = tet4_neo_hookean if family == "TET4" else hex8_neo_hookean
    cells = np.asarray([element.nodes for element in model.elements], dtype=np.intp)
    material = model.materials[model.elements[0].material]
    law = CompressibleNeoHookean(bulk_modulus=float(material["bulk_modulus"]), mu=float(material["mu"]))
    fixed = np.zeros(model.nodes.shape, dtype=bool)
    dead = np.zeros_like(model.nodes)
    for condition in model.fixed_dofs:
        for dof in condition.dofs:
            fixed[condition.node, TRANSLATION_DOFS.index(dof)] = True
    loads: dict[tuple[int, int], list[float]] = {}
    for load in model.loads:
        loads.setdefault((load.node, TRANSLATION_DOFS.index(load.dof)), []).append(float(load.value))
    try:
        for location, values in loads.items():
            dead[location] = math.fsum(values)
    except OverflowError as exc:
        raise InputValidationError("Unrepresentable Neo-Hookean load sum.") from exc
    if not np.isfinite(dead).all():
        raise InputValidationError("Accumulated Neo-Hookean loads must be finite.")
    increments = _integer_option(model.analysis.parameters, "load_increments", 10, 100)
    max_steps = _integer_option(model.analysis.parameters, "max_iterations", 12, 32)
    accepted = np.zeros_like(model.nodes)
    trace: list[dict[str, Any]] = []
    state = None
    previous_load = np.zeros_like(dead)
    external_work = 0.0
    if not fixed.any():
        raise InputValidationError("Neo-Hookean route requires fixed translations.")
    for step in range(1, increments + 1):
        target = dead * (step / increments)
        previous_displacement = accepted.copy()
        try:
            if fixed.all():
                state = kernel.assemble(model.nodes, cells, accepted, law)
                history = np.array([[0.0, 0.0]])
            else:
                candidate, state, history = kernel.increment(
                    model.nodes, cells, law, accepted.copy(), fixed, np.zeros_like(accepted), np.where(fixed, 0., target),
                    max_steps=max_steps,
                )
            stretches = np.linalg.svd(state.deformation, compute_uv=False)
            if not np.isfinite(stretches).all() or np.min(stretches) < 0.8 or np.max(stretches) > 1.2:
                raise ValueError("Outside experimental principal stretch interval [0.8, 1.2].")
            if not fixed.all():
                free_force = state.force[~fixed]
                free_target = target[~fixed]
                scale = max(float(np.max(np.abs(free_force))), float(np.max(np.abs(free_target))))
                residual_norm = float(np.max(np.abs(free_force - free_target)))
                if not math.isfinite(residual_norm) or (scale and residual_norm / scale > 1e-11):
                    raise ValueError("Free residual exceeds the free-load scale.")
            else:
                candidate = accepted
            work = float(np.sum((0.5 * previous_load + 0.5 * target) * (candidate - previous_displacement)))
            if not math.isfinite(external_work + work):
                raise ValueError("Unrepresentable work integral.")
            accepted = candidate
        except (ValueError, ArithmeticError, np.linalg.LinAlgError) as error:
            raise NumericalConvergenceError(
                f"Neo-Hookean increment {step}/{increments} rejected, "
                f"last accepted factor {(step-1)/increments:.17g}: {error}",
                diagnostics={"accepted_displacement": accepted.tolist(),
                             "accepted_factor": (step-1)/increments,
                             "trace": trace, "rejected_trace": list(getattr(error, "trace", ()))},
            ) from error
        external_work += work
        previous_load = target
        trace.append({"step": step, "load_factor": step / increments, "iterations": history.tolist(),
                      "strain_energy": float(state.energy), "external_work_trapezoidal": external_work})
    assert state is not None
    # Recover each element with the same kernel and reference data used in assembly.
    elements: list[dict[str, Any]] = []
    contributions: list[list[dict[str, Any]]] = [[] for _ in model.nodes]
    for index, nodes in enumerate(cells):
        local_x, local_u = model.nodes[nodes], accepted[nodes]
        local_state = kernel.assemble(local_x, np.arange(len(nodes), dtype=np.intp)[None, :], local_u, law)
        row = _recover_element(index, family, local_state, local_x)
        elements.append(row)
        for node in nodes:
            contributions[int(node)].append(row)
    nodal: list[dict[str, Any]] = []
    for node, rows in enumerate(contributions):
        result: dict[str, Any] = {"node": node, "method": "element_average", "contributing_element_count": len(rows)}
        for key in ("stress", "strain"):
            values = np.mean([row[key] for row in rows], axis=0)
            result[key] = values.tolist()
            xx, yy, zz, xy, yz, zx = values
            if key == "strain":
                xy, yz, zx = xy/2, yz/2, zx/2
            tensor = np.array([[xx, xy, zx], [xy, yy, yz], [zx, yz, zz]])
            result["principal_" + key] = np.linalg.eigvalsh(tensor).tolist()
            result[key + "_trace"] = float(np.trace(tensor))
            if key == "stress":
                pressure = float(-np.trace(tensor) / 3)
                result["hydrostatic_pressure"] = pressure
                result["von_mises"] = _von_mises(tensor + pressure*np.eye(3))
        nodal.append(result)
    displacement = np.zeros(dofs.ndof)
    for node in range(model.node_count):
        for component, name in enumerate(TRANSLATION_DOFS):
            displacement[dofs.index(node, name)] = accepted[node, component]
    residual = state.force - dead
    diagnostics = {
        "constitutive_law": "compressible_neo_hookean", "material": {
            "type": material["type"], "bulk_modulus": law.bulk_modulus, "mu": law.mu},
        "units": {"stress": "Pa", "strain": "1", "force": "N", "displacement": "m", "energy": "J",
                  "weight": "m^3", "first_piola_stress": "Pa", "second_piola_stress": "Pa"},
        "measures": {"stress": "Cauchy", "strain": "Green-Lagrange, engineering shear",
                     "order": "xx yy zz xy yz zx", "cell": "reference volume mean",
                     "node": "unweighted cell tensor mean for display only"},
        "scope": family.lower() + "-compressible-neo-hookean", "maturity": "EXPERIMENTAL",
        "load_increments": increments, "trace": trace, "strain_energy": float(state.energy),
        "external_work_trapezoidal": external_work,
        "work_balance_trapezoidal": external_work - float(state.energy),
        "free_residual_inf": float(np.max(np.abs(residual[~fixed]))) if not fixed.all() else 0.0,
        "reactions": np.where(fixed, residual, 0.0).tolist(),
        "internal_force": state.force.tolist(), "converged": True,
    }
    try:
        json.dumps((elements, nodal, diagnostics, displacement.tolist()), allow_nan=False)
    except (ValueError, TypeError) as exc:
        raise NumericalConvergenceError("Nonfinite Neo-Hookean output.") from exc
    return SolveResult(
        status="PASS", displacements=displacement, dofs=dofs, mesh_report=report,
        node_count=model.node_count, element_count=len(elements), analysis="nonlinear_static",
        method="newton_raphson", message="Compressible neo-Hookean dead-load equilibrium converged.",
        solver=diagnostics, element_results=elements, nodal_results=nodal,
    )
