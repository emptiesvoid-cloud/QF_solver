"""Input contract for the affine, linear-static WEDGE15 route.

This module performs no stiffness, force or recovery evaluation. Its checks
also apply to direct Python models and to models edited after construction.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from numbers import Integral, Real
from typing import TYPE_CHECKING, Any

import numpy as np

from solveur.core.dofs import SOLID_DOFS
from solveur.core.errors import InputValidationError
from solveur.elements.solid.wedge15_reference import EDGES, FACES, affine_geometry

if TYPE_CHECKING:
    from solveur.core.model import FiniteElementModel

FAMILY = "WEDGE15"


def integer(value: object, path: str, limit: int | None = None) -> int:
    """Check identity before any coercion, including NumPy scalar inputs."""
    if isinstance(value, (bool, np.bool_)) or not isinstance(value, Integral):
        raise InputValidationError(f"WEDGE15_INDEX: {path} must be an integer.")
    index = int(value)
    if index < 0 or (limit is not None and index >= limit):
        raise InputValidationError(f"WEDGE15_INDEX: {path} outside the allowed range.")
    return index


def real(value: object, path: str) -> float:
    if isinstance(value, (bool, np.bool_)) or not isinstance(value, Real):
        raise InputValidationError(f"WEDGE15_VALUE: expected a real number at {path}.")
    try:
        result = float(value)
    except (ValueError, OverflowError) as exc:
        raise InputValidationError(f"WEDGE15_RANGE: {path}.") from exc
    if not np.isfinite(result) or (isinstance(value, Integral) and abs(int(value)) > 2**53):
        raise InputValidationError(f"WEDGE15_RANGE: {path} must be finite and representable.")
    return result


def coordinates(nodes: Any) -> np.ndarray:
    """Inspect unpromoted scalars so a mixed list cannot hide bool or int loss."""
    if isinstance(nodes, np.ndarray) and nodes.dtype == np.float64:
        values = nodes
    else:
        raw = np.asarray(nodes, dtype=object)
        if raw.ndim != 2 or raw.shape[1] != 3:
            raise InputValidationError("WEDGE15_COORDINATES: expected n by 3 coordinates.")
        for item in raw.flat:
            if real(item, "coordinates") != item:
                raise InputValidationError("WEDGE15_COORDINATES: lossy conversion to binary64.")
        values = np.asarray(raw, dtype=float)
    if values.ndim != 2 or values.shape[1] != 3 or not np.isfinite(values).all():
        raise InputValidationError("WEDGE15_COORDINATES: expected finite triples.")
    return values


def connectivity(nodes: Any, limit: int | None = None) -> tuple[int, ...]:
    if not isinstance(nodes, (tuple, list, np.ndarray)) or (
        isinstance(nodes, np.ndarray) and nodes.ndim != 1
    ) or len(nodes) != 15:
        raise InputValidationError("WEDGE15_CONNECTIVITY: expected exactly 15 nodes.")
    ids = tuple(integer(n, f"nodes[{j}]", limit) for j, n in enumerate(nodes))
    if len(set(ids)) != 15:
        raise InputValidationError("WEDGE15_CONNECTIVITY: repeated node.")
    return ids


def mesh_contract(points: np.ndarray, cells: Sequence[tuple[int, ...]]) -> dict[str, int]:
    """Check complete incidences. This does not detect arbitrary geometric intersections."""
    if len(np.unique(points, axis=0)) != len(points):
        raise InputValidationError("WEDGE15_CONNECTIVITY: coincident node identities.")
    for i, raw in enumerate(cells):
        cell = connectivity(raw, len(points))
        try:
            affine_geometry(points[list(cell)])
        except (ValueError, np.linalg.LinAlgError) as exc:
            raise InputValidationError(f"Element {i}: {exc}") from exc
    return incidence(len(points), cells)


def incidence(count: int, cells: Sequence[tuple[int, ...]]) -> dict[str, int]:
    """Combinatorial checks only. These cannot admit geometry to a solver."""
    if not cells:
        raise InputValidationError("WEDGE15_CONNECTIVITY: expected at least one prism.")
    edges: dict[tuple[int, int], int] = {}
    owners: dict[int, tuple[int, int]] = {}
    corners: set[int] = set()
    elements: set[frozenset[int]] = set()
    faces: dict[frozenset[int], tuple[int, ...]] = {}
    paired: set[frozenset[int]] = set()
    for i, raw in enumerate(cells):
        cell = connectivity(raw, count)
        key = frozenset(cell[:6])
        if key in elements:
            raise InputValidationError(f"WEDGE15_CONNECTIVITY: duplicate prism {i}.")
        elements.add(key)
        corners.update(cell[:6])
        for mid, (a, b) in zip(cell[6:], EDGES):
            edge = (min(cell[a], cell[b]), max(cell[a], cell[b]))
            if edges.setdefault(edge, mid) != mid or owners.setdefault(mid, edge) != edge:
                raise InputValidationError(f"WEDGE15_INTERFACE: inconsistent midpoint on {edge}.")
        for face in FACES:
            cycle = tuple(cell[j] for j in face[:len(face) // 2])
            identity = frozenset(cycle)
            if identity in paired:
                raise InputValidationError("WEDGE15_INTERFACE: more than two cells on a face.")
            if identity not in faces:
                faces[identity] = cycle
            else:
                previous = faces[identity]
                # The reverse corner loop fixes all midpoints via the edge table.
                start = previous.index(cycle[0])
                if any(v != previous[(start - j) % len(cycle)] for j, v in enumerate(cycle)):
                    raise InputValidationError("WEDGE15_INTERFACE: faces must have opposite cycles.")
                paired.add(identity)
    if corners.intersection(owners):
        raise InputValidationError("WEDGE15_INTERFACE: midpoint used as a corner.")
    if len(corners) + len(owners) != count:
        raise InputValidationError("WEDGE15_CONNECTIVITY: unreferenced node.")
    return {"shared_tri6": sum(len(f) == 3 for f in paired),
            "shared_quad8": sum(len(f) == 4 for f in paired), "boundary_faces": len(faces) - len(paired)}


def dof(value: object) -> str:
    if isinstance(value, str) and value.upper() in SOLID_DOFS:
        return value.upper()
    return SOLID_DOFS[integer(value, "translation DOF", 3)]


def check_raw_references(
    loads: Any, constraints: Any, node_count: int,
) -> None:
    for row in loads or []:
        integer(row["node"], "loads.node", node_count)
        dof(row["dof"])
    for row in constraints or []:
        real(row.get("value", 0), "constraint.value")
        for term in row["terms"]:
            integer(term["node"], "constraint.node", node_count)
            dof(term["dof"])
            real(term["coefficient"], "constraint.coefficient")


def has_prism(model: FiniteElementModel) -> bool:
    return any(el.type.upper() == FAMILY for el in model.elements)


def require_static(model: FiniteElementModel, *, mass: bool = False) -> None:
    if not has_prism(model):
        return
    if mass or model.analysis.type != "linear_static":
        raise InputValidationError("WEDGE15_SCOPE: linear_static only, no mass or dynamic analysis.")
    if model.analysis.method != "direct" or set(model.analysis.parameters) - {"kinematics"}:
        raise InputValidationError("WEDGE15_SCOPE: direct static method with default controls only.")
    if model.analysis.parameters.get("kinematics", "small_strain") != "small_strain":
        raise InputValidationError("WEDGE15_SCOPE: small_strain only.")
    if model.verification_profile != "engineering":
        raise InputValidationError("WEDGE15_SCOPE: engineering profile only, no qualification.")
    if any(el.type != FAMILY for el in model.elements):
        raise InputValidationError("WEDGE15_SCOPE: mixed or noncanonical element families.")
    if any((model.springs, model.contacts, model.rbe2, model.rbe3, model.concentrated_masses)):
        raise InputValidationError("WEDGE15_SCOPE: discrete entities, contact and RBE are unsupported.")
    for name in {el.material for el in model.elements}:
        data = model.materials.get(name)
        if not isinstance(data, Mapping) or data.get("type") != "isotropic_3d":
            raise InputValidationError(f"WEDGE15_MATERIAL: {name!r} must be isotropic_3d.")
        if set(data) - {"type", "E", "nu", "density", "rho"}:
            raise InputValidationError(f"WEDGE15_MATERIAL: unexpected parameters in {name!r}.")
        if real(data.get("E"), "E") <= 0 or not -1 < real(data.get("nu"), "nu") < 0.5:
            raise InputValidationError("WEDGE15_MATERIAL: require E > 0 and -1 < nu < 0.5.")
        for key in ("density", "rho"):
            if key in data and real(data[key], key) < 0:
                raise InputValidationError("WEDGE15_MATERIAL: negative density.")
        if "rho" in data and "density" in data and data["rho"] != data["density"]:
            raise InputValidationError("WEDGE15_MATERIAL: conflicting density values.")


def require_model(model: FiniteElementModel) -> dict[str, int] | None:
    if not has_prism(model):
        return None
    require_static(model)
    topology = mesh_contract(coordinates(model.nodes), [el.nodes for el in model.elements])
    fixed = set()
    for bc in model.fixed_dofs:
        node = integer(bc.node, "fixed_dofs.node", model.node_count)
        for name in bc.dofs:
            fixed.add((node, dof(name)))
    for load in model.loads:
        integer(load.node, "loads.node", model.node_count)
        dof(load.dof)
        real(load.value, "loads.value")
    dependent = set()
    for constraint in model.multipoint_constraints:
        terms = constraint.terms
        if len(terms) != 2:
            raise InputValidationError("WEDGE15_SCOPE: only two-term anchored prescriptions are supported.")
        real(constraint.value, "constraint.value")
        for term in terms:
            integer(term.node, "constraint.node", model.node_count)
            dof(term.dof)
            real(term.coefficient, "constraint.coefficient")
        key = (terms[0].node, dof(terms[0].dof))
        if key in fixed or key in dependent:
            raise InputValidationError("WEDGE15_SCOPE: multiple prescriptions of a dependent DOF.")
        dependent.add(key)
        if (terms[1].node, dof(terms[1].dof)) not in fixed or [t.coefficient for t in terms] != [1, -1]:
            raise InputValidationError("WEDGE15_SCOPE: expected u_i - u_fixed = prescribed value.")
    from solveur.loads.wedge15 import validate_load

    for item in model.distributed_loads:
        validate_load(item, len(model.elements))
    return topology
