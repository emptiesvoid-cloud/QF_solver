"""Generic finite element model entities."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
import logging
from typing import Any

import numpy as np

from solveur.contact.entities import FrictionlessContact
from solveur.core.analyses.settings import AnalysisSettings
from solveur.core.constraints import ConstraintTerm, LinearConstraint
from solveur.core.dofs import DOF_ORDER, DofManager, normalize_dof_name
from solveur.core.errors import InputValidationError
from solveur.core.rbe import Rbe2Definition, Rbe3Definition, rbe2_constraints, rbe3_constraints
from solveur.elements.registry import ElementRegistry
from solveur.elements.discrete import ConcentratedMass, RotatingDisk, SpringDefinition, _finite_numeric_array
from solveur.loads.entities import DistributedLoad, parse_distributed_loads
from solveur.experimental.shells.catalog import RESERVED_TYPES
from solveur.mesh import wedge15


@dataclass(frozen=True)
class ElementDefinition:
    """Connectivity and material reference for one finite element."""

    type: str
    nodes: tuple[int, ...]
    material: str

    def __post_init__(self) -> None:
        if str(self.type).upper() == wedge15.FAMILY:
            object.__setattr__(self, "type", wedge15.FAMILY)
            object.__setattr__(self, "nodes", wedge15.connectivity(self.nodes))
        if any(isinstance(i, bool) or not isinstance(i, (int, np.integer)) for i in self.nodes):
            raise InputValidationError("Element connectivity must contain integer node indices.")
        object.__setattr__(self, "nodes", tuple(int(i) for i in self.nodes))
        if str(self.type).upper() in RESERVED_TYPES:
            raise InputValidationError("Experimental shell identities require the experimental model API.")


@dataclass(frozen=True)
class BoundaryCondition:
    """A set of fixed named dofs on one node."""

    node: int
    dofs: tuple[str, ...]


@dataclass(frozen=True)
class NodalLoad:
    """A scalar nodal load applied to one named dof."""

    node: int
    dof: str
    value: float


@dataclass
class FiniteElementModel:
    """Input model independent from CLI, JSON and solver implementation."""

    nodes: np.ndarray
    elements: list[ElementDefinition]
    materials: dict[str, dict[str, Any]]
    fixed_dofs: list[BoundaryCondition] = field(default_factory=list)
    loads: list[NodalLoad] = field(default_factory=list)
    distributed_loads: list[DistributedLoad] = field(default_factory=list)
    springs: list[SpringDefinition] = field(default_factory=list)
    concentrated_masses: list[ConcentratedMass | RotatingDisk] = field(default_factory=list)
    multipoint_constraints: list[LinearConstraint] = field(default_factory=list)
    rbe2: list[Rbe2Definition] = field(default_factory=list)
    rbe3: list[Rbe3Definition] = field(default_factory=list)
    contacts: list[FrictionlessContact] = field(default_factory=list)
    analysis: AnalysisSettings = field(default_factory=AnalysisSettings)
    schema_version: int = 1
    units: dict[str, str] = field(default_factory=lambda: {"system": "SI"})
    verification_profile: str = "engineering"

    def __post_init__(self) -> None:
        if uses_neo(self.materials):
            if self.units != {"system": "SI"}:
                raise InputValidationError("Only SI units are supported for Neo-Hookean solids.")
            if type(self.schema_version) is not int or self.schema_version != 1:
                raise InputValidationError("Expected integer schema version 1.")
            _check_reference_nodes(self.nodes)
        prism = wedge15.has_prism(self)
        self.nodes = wedge15.coordinates(self.nodes) if prism else np.asarray(self.nodes, dtype=float)
        if self.nodes.ndim != 2 or self.nodes.shape[1] != 3:
            raise ValueError("nodes must have shape (n, 3).")
        if not isinstance(self.analysis, AnalysisSettings):
            self.analysis = AnalysisSettings.from_raw(self.analysis)
        self.analysis.validate()
        self.schema_version = int(self.schema_version or 1)
        self.units = dict(self.units or {"system": "SI"})
        self.verification_profile = str(self.verification_profile or "engineering").lower()
        if prism:
            wedge15.require_model(self)

    @property
    def node_count(self) -> int:
        return int(self.nodes.shape[0])

    def dof_manager(self) -> DofManager:
        requirements: dict[int, set[str]] = {node: set() for node in range(self.node_count)}
        for element in self.elements:
            spec = ElementRegistry.get(element.type)
            if element.type == wedge15.FAMILY:
                wedge15.connectivity(element.nodes, self.node_count)
            for node in element.nodes:
                requirements[int(node)].update(spec.dofs)
        for spring in self.springs:
            requirements[spring.node_a].update(spring.active_dofs())
            if spring.node_b is not None:
                requirements[spring.node_b].update(spring.active_dofs())
        for mass in self.concentrated_masses:
            requirements[mass.node].update(mass.active_dofs())
        for contact in self.contacts:
            for node in contact.slave_nodes:
                requirements[node].update(("UX", "UY", "UZ"))
            for node in contact.referenced_master_nodes:
                requirements[node].update(("UX", "UY", "UZ"))
        for constraint in self.linear_constraints():
            for term in constraint.terms:
                requirements[term.node].add(normalize_dof_name(term.dof))
        return DofManager.from_node_requirements(requirements)

    def linear_constraints(self) -> list[LinearConstraint]:
        """Return direct MPCs and generated RBE relations in a single solver form."""
        constraints = list(self.multipoint_constraints)
        for definition in self.rbe2:
            constraints.extend(rbe2_constraints(self.nodes, definition))
        for definition in self.rbe3:
            constraints.extend(rbe3_constraints(self.nodes, definition))
        return constraints

    @classmethod
    def from_raw(
        cls,
        *,
        nodes: list[list[float]],
        elements: list[dict[str, Any]],
        materials: dict[str, dict[str, Any]],
        fixed_dofs: list[dict[str, Any]] | None = None,
        loads: list[dict[str, Any]] | None = None,
        distributed_loads: list[dict[str, Any]] | None = None,
        springs: list[dict[str, Any]] | None = None,
        concentrated_masses: list[dict[str, Any]] | None = None,
        multipoint_constraints: list[dict[str, Any]] | None = None,
        rbe2: list[dict[str, Any]] | None = None,
        rbe3: list[dict[str, Any]] | None = None,
        contacts: list[dict[str, Any]] | None = None,
        analysis: str | dict[str, Any] | None = "linear_static",
        schema_version: int = 1,
        units: dict[str, str] | None = None,
        verification_profile: str = "engineering",
    ) -> "FiniteElementModel":
        """Build a model from raw entities using finite numeric nodal loads.

        Nodal-load values must be finite integer/float scalars (including NumPy
        numeric scalars); booleans and strings are rejected rather than coerced,
        matching the strict JSON model-input contract.
        """
        if uses_neo(materials):
            if units is not None and units != {"system": "SI"}:
                raise InputValidationError("Only SI units are supported for Neo-Hookean solids.")
            if isinstance(analysis, Mapping):
                params = analysis.get("parameters", {})
                if not isinstance(params, Mapping) or set(params).intersection(analysis):
                    raise InputValidationError("Declare each Neo-Hookean parameter once.")
            for item in elements:
                if (set(item) != {"nodes", "type", "material"}
                        or any(type(n) is not int for n in item["nodes"])):
                    raise InputValidationError("Expected integer connectivity without extra element options.")
            for item in loads or []:
                if (set(item) != {"node", "dof", "value"} or type(item["node"]) is not int
                        or not isinstance(item["dof"], str)):
                    raise InputValidationError("Invalid Neo-Hookean load declaration.")
            _check_reference_nodes(nodes)
        # As in v1, only "type" selects the element. Keep historical raw
        # metadata legal, but make an ineffective experimental hint visible.
        if not isinstance(elements, (list, tuple)):
            elements = list(elements)
        prism = any(str(item["type"]).upper() == wedge15.FAMILY for item in elements)
        if prism:
            if any(str(item["type"]).upper() != wedge15.FAMILY for item in elements):
                raise InputValidationError("WEDGE15_SCOPE: mixed element families.")
            if any(set(item) - {"nodes", "type", "material"} for item in elements):
                raise InputValidationError("WEDGE15_SCOPE: unexpected element options.")
            if any((springs, concentrated_masses, rbe2, rbe3, contacts)):
                raise InputValidationError("WEDGE15_SCOPE: discrete entities, contact and RBE are unsupported.")
            nodes = wedge15.coordinates(nodes).tolist()
            wedge15.check_raw_references(loads, multipoint_constraints, len(nodes))
        parsed_elements = []
        for index, item in enumerate(elements):
            kind = str(item["type"]).upper()
            if kind in ("MITC3", "MITC4"):
                family = item.get("formulation")
                variant = item.get("stabilization")
                if (isinstance(family, str) and family.upper() in RESERVED_TYPES) or (
                    isinstance(variant, str) and variant.upper() in ("N", "D")
                ):
                    # A Python warning may become a new input error under -W error.
                    logging.getLogger(__name__).warning(
                        "elements[%d]: explicit legacy type %s. Raw metadata cannot select experimental shells. "
                        "Use experimental_model_from_dict for an experimental request.",
                        index,
                        kind,
                    )
            parsed_elements.append(
                ElementDefinition(
                    type=kind,
                    nodes=(wedge15.connectivity(item["nodes"], len(nodes)) if prism
                           else tuple(item["nodes"])),
                    material=str(item["material"]),
                )
            )
        if fixed_dofs is not None and not isinstance(fixed_dofs, list):
            raise InputValidationError("fixed_dofs must be a list.")
        parsed_fixed = []
        for index, item in enumerate(fixed_dofs or []):
            path = f"fixed_dofs[{index}]"
            if not isinstance(item, Mapping):
                raise InputValidationError(f"{path} must be an object.")
            unsupported = set(item) - {"node", "dofs"}
            if unsupported:
                raise InputValidationError(
                    f"fixed_dofs[{index}] contains unsupported fields {sorted(unsupported, key=str)}; "
                    "fixed_dofs impose zero displacement only."
                )
            node = item.get("node")
            if isinstance(node, bool) or not isinstance(node, (int, np.integer)) or not 0 <= node < len(nodes):
                raise InputValidationError(f"{path}.node must be an integer node index within the mesh.")
            dofs = item.get("dofs")
            if not isinstance(dofs, list) or not dofs:
                raise InputValidationError(f"{path}.dofs must be a non-empty list.")
            names = []
            for dof in dofs:
                if isinstance(dof, str) and dof.upper() in DOF_ORDER:
                    names.append(dof.upper())
                elif isinstance(dof, (int, np.integer)) and not isinstance(dof, bool) and 0 <= dof < len(DOF_ORDER):
                    names.append(DOF_ORDER[int(dof)])
                else:
                    raise InputValidationError(f"{path}.dofs contains an invalid degree of freedom.")
            parsed_fixed.append(BoundaryCondition(node=int(node), dofs=tuple(names)))
        parsed_loads: list[NodalLoad] = []
        for index, item in enumerate(loads or []):
            raw_value = item.get("value")
            if isinstance(raw_value, (bool, np.bool_)) or not isinstance(
                raw_value, (int, float, np.integer, np.floating)
            ):
                raise InputValidationError(f"loads[{index}].value must be a finite numeric scalar.")
            try:
                value = float(raw_value)
            except (TypeError, ValueError, OverflowError) as exc:
                raise InputValidationError(
                    f"loads[{index}].value must be a finite numeric scalar."
                ) from exc
            if not np.isfinite(value):
                raise InputValidationError(f"loads[{index}].value must be a finite numeric scalar.")
            parsed_loads.append(
                NodalLoad(
                    node=int(item["node"]),
                    dof=normalize_dof_name(item["dof"]),
                    value=value,
                )
            )
        try:
            if prism:
                from solveur.loads.wedge15 import parse_loads

                parsed_distributed_loads = parse_loads(distributed_loads, len(parsed_elements))
            else:
                parsed_distributed_loads = parse_distributed_loads(distributed_loads)
        except ValueError as exc:
            raise InputValidationError(str(exc)) from exc
        parsed_springs = [_parse_spring(item) for item in springs or []]
        parsed_masses = [_parse_mass(item) for item in concentrated_masses or []]
        parsed_constraints = [_parse_constraint(item) for item in multipoint_constraints or []]
        parsed_rbe2 = [_parse_rbe2(item) for item in rbe2 or []]
        parsed_rbe3 = [_parse_rbe3(item) for item in rbe3 or []]
        parsed_contacts = [_parse_contact(item) for item in contacts or []]
        return cls(
            nodes=np.asarray(nodes, dtype=float),
            elements=parsed_elements,
            materials=materials,
            fixed_dofs=parsed_fixed,
            loads=parsed_loads,
            distributed_loads=parsed_distributed_loads,
            springs=parsed_springs,
            concentrated_masses=parsed_masses,
            multipoint_constraints=parsed_constraints,
            rbe2=parsed_rbe2,
            rbe3=parsed_rbe3,
            contacts=parsed_contacts,
            analysis=AnalysisSettings.from_raw(analysis),
            schema_version=schema_version,
            units=units or {"system": "SI"},
            verification_profile=verification_profile,
        )


def _three_floats(value: Any, description: str) -> tuple[float, float, float]:
    try:
        values = tuple(float(component) for component in value)
    except (TypeError, ValueError, OverflowError) as exc:
        raise InputValidationError(f"{description} must contain three numeric values.") from exc
    if len(values) != 3:
        raise InputValidationError(f"{description} must contain three numeric values.")
    return values[0], values[1], values[2]


def _parse_spring(item: dict[str, Any]) -> SpringDefinition:
    if ("stiffness" in item) == ("stiffness_matrix" in item):
        raise InputValidationError("A spring must define exactly one of stiffness or stiffness_matrix.")
    system = str(item.get("coordinate_system", "global")).lower()
    if system not in {"global", "local"}:
        raise InputValidationError("Spring coordinate_system must be 'global' or 'local'.")
    if system == "global" and "orientation" in item:
        raise InputValidationError("Spring orientation is only valid for a local spring.")
    dofs = tuple(normalize_dof_name(name) for name in item["dofs"])
    raw = item.get("stiffness_matrix", item.get("stiffness"))
    if isinstance(raw, (int, float)):
        matrix = np.diag([float(raw)] * len(dofs))
    else:
        values = np.asarray(raw, dtype=float)
        matrix = np.diag(values) if values.ndim == 1 else values
    orientation = item.get("orientation")
    orientation_rows: tuple[tuple[float, float, float], ...] | None = None
    if orientation is not None:
        rotation = _finite_numeric_array(orientation, (3, 3), "Spring orientation must be a finite 3x3 matrix.")
        orientation_rows = tuple((float(row[0]), float(row[1]), float(row[2])) for row in rotation)
    spring = SpringDefinition(
        node_a=int(item["node_a"]),
        node_b=int(item["node_b"]) if item.get("node_b") is not None else None,
        dofs=dofs,
        stiffness=tuple(tuple(float(value) for value in row) for row in matrix),
        coordinate_system=system,
        orientation=orientation_rows,
    )
    spring.rotation_matrix()
    return spring


def _parse_mass(item: dict[str, Any]) -> ConcentratedMass | RotatingDisk:
    entity_type = str(item.get("type", "concentrated_mass")).strip().lower()
    if entity_type == "rotating_disk":
        try:
            return RotatingDisk(
                node=item["node"],
                mass=float(item["mass"]),
                diametral_inertia=float(item["diametral_inertia"]),
                polar_inertia=float(item["polar_inertia"]),
                axis_global=_three_floats(item["axis_global"], "Rotating disk axis_global"),
            )
        except (KeyError, TypeError, ValueError) as exc:
            raise InputValidationError(f"Invalid rotating disk definition: {exc}") from exc
    if "type" in item and entity_type != "concentrated_mass":
        raise InputValidationError(f"Unsupported concentrated mass type {item['type']!r}.")
    inertia = item.get("inertia")
    center = _finite_numeric_array(
        item.get("center_of_mass", (0.0, 0.0, 0.0)),
        (3,), "Concentrated-mass center_of_mass must contain three finite values.",
    )
    return ConcentratedMass(
        node=int(item["node"]),
        mass=float(item["mass"]),
        center_of_mass=(float(center[0]), float(center[1]), float(center[2])),
        inertia=(tuple(_three_floats(row, "Concentrated-mass inertia row") for row in inertia)
                 if inertia is not None else None),
    )


def _parse_constraint(item: dict[str, Any]) -> LinearConstraint:
    return LinearConstraint(
        terms=tuple(
            ConstraintTerm(
                node=int(term["node"]),
                dof=normalize_dof_name(term["dof"]),
                coefficient=float(term["coefficient"]),
            )
            for term in item["terms"]
        ),
        value=float(item.get("value", 0.0)),
        name=str(item.get("name", "")),
    )


def _parse_rbe2(item: dict[str, Any]) -> Rbe2Definition:
    return Rbe2Definition(
        master=int(item["master"]),
        slaves=tuple(int(node) for node in item["slaves"]),
        tie_rotations=bool(item.get("tie_rotations", False)),
        name=str(item.get("name", "")),
    )


def _parse_rbe3(item: dict[str, Any]) -> Rbe3Definition:
    return Rbe3Definition(
        reference=int(item["reference"]),
        independents=tuple((int(entry["node"]), float(entry["weight"])) for entry in item["independents"]),
        dofs=tuple(normalize_dof_name(name) for name in item.get("dofs", DOF_ORDER)),
        mode=str(item.get("mode", "rigid_body_projection")).lower(),
        name=str(item.get("name", "")),
    )


def _parse_contact(item: dict[str, Any]) -> FrictionlessContact:
    raw_slave_nodes = item.get("slave_nodes")
    if raw_slave_nodes is not None:
        parsed_slave_nodes = tuple(int(node) for node in raw_slave_nodes)
        if not parsed_slave_nodes:
            raise InputValidationError("A contact slave surface needs one or more nodes.")
        raw_slave_node = parsed_slave_nodes[0]
    else:
        raw_slave_node = int(item["slave_node"])
        parsed_slave_nodes = None
    raw_faces = item.get("master_faces")
    if raw_faces is not None:
        if not isinstance(raw_faces, list) or not raw_faces:
            raise InputValidationError("A contact master surface needs one or more triangular faces.")
        parsed_faces = tuple(
            (int(face[0]), int(face[1]), int(face[2]))
            for face in raw_faces
            if isinstance(face, list) and len(face) == 3
        )
        if len(parsed_faces) != len(raw_faces):
            raise InputValidationError("A contact master surface needs one or more triangular faces.")
        raw_master_nodes = parsed_faces[0]
    else:
        raw_master = tuple(int(node) for node in item["master_nodes"])
        if len(raw_master) != 3:
            raise InputValidationError("A frictionless contact needs exactly three master nodes.")
        raw_master_nodes = (raw_master[0], raw_master[1], raw_master[2])
        parsed_faces = None
    raw_slave_faces = item.get("slave_patch_faces")
    if raw_slave_faces is not None:
        if not isinstance(raw_slave_faces, list) or not raw_slave_faces:
            raise InputValidationError("A contact slave patch needs one or more triangular faces.")
        parsed_slave_faces = tuple(
            (int(face[0]), int(face[1]), int(face[2]))
            for face in raw_slave_faces
            if isinstance(face, list) and len(face) == 3
        )
        if len(parsed_slave_faces) != len(raw_slave_faces):
            raise InputValidationError("A contact slave patch needs one or more triangular faces.")
        if parsed_slave_nodes is None:
            raise InputValidationError("slave_patch_faces requires an explicit slave_nodes patch.")
    else:
        parsed_slave_faces = None
    return FrictionlessContact(
        slave_node=raw_slave_node,
        master_nodes=(raw_master_nodes[0], raw_master_nodes[1], raw_master_nodes[2]),
        master_faces=parsed_faces,
        slave_patch_nodes=parsed_slave_nodes,
        slave_patch_faces=parsed_slave_faces,
        name=str(item.get("name", "")),
        gap_tolerance=float(item.get("gap_tolerance", 1.0e-10)),
        friction_coefficient=float(item.get("friction_coefficient", 0.0)),
        tangential_stiffness=(
            float(item["tangential_stiffness"]) if item.get("tangential_stiffness") is not None else None
        ),
        tangential_stiffness_mode=str(item.get("tangential_stiffness_mode", "nodal")),
    )


def uses_neo(materials: Mapping) -> bool:
    return any(isinstance(v, Mapping) and v.get("type") == "compressible_neo_hookean"
               for v in materials.values())


def _check_reference_nodes(nodes: Any) -> None:
    for row in nodes:
        try:
            if any(isinstance(v, (bool, np.bool_)) or not isinstance(v, (float, int, np.integer, np.floating))
                   or not np.isfinite(float(v)) for v in row):
                raise InputValidationError("Expected finite real Neo-Hookean coordinates.")
        except (OverflowError, TypeError) as exc:
            raise InputValidationError("Invalid Neo-Hookean coordinates.") from exc
