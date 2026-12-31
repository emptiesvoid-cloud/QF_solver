"""Consistent finite element integration of distributed mechanical loads."""

from __future__ import annotations

from typing import cast
import math
from dataclasses import dataclass

import numpy as np

from solveur.elements.shell.mitc4 import MITC4Element, ShellMaterial

from solveur.core.dofs import DOF_ORDER, TRANSLATION_DOFS, DofManager
from solveur.core.errors import InputValidationError
from solveur.core.model import FiniteElementModel
from solveur.elements.registry import ElementRegistry
from solveur.elements.beam.beam2 import Beam2Element
from solveur.elements.shell.mitc3 import Mitc3ShellElement
from solveur.elements.solid.hex8 import Hex8Element
from solveur.elements.solid.hex_jacobian import require_positive_jacobian
from solveur.elements.solid.hex20 import Hex20Element
from solveur.elements.solid.quadrature import tetra_duffy_rule, triangle_duffy_rule, triangle_shape_functions
from solveur.elements.solid.tet4 import Tet4Element
from solveur.elements.solid.tet10 import Tet10Element
from solveur.elements.solid.wedge6 import Wedge6Element
from solveur.elements.solid.wedge15 import Wedge15Element
from solveur.loads.entities import Wedge15NodalTraction
from solveur.loads.wedge15 import validate_load as validate_prism_load
from solveur.mesh.wedge15 import has_prism, integer as prism_index, real as prism_value
from solveur.mesh.wedge15 import require_static as require_prism_scope
from solveur.elements.solid.pyramid5 import Pyramid5Element
from solveur.loads.entities import (
    BodyLoad, DistributedLoad, EdgeLoad, GravityLoad, LineLoad, Quad8NodalTraction, SurfaceLoad,
)
from solveur.loads.shell_gravity import laminate_gravity_density
from solveur.materials.factory import MaterialFactory
from solveur.materials.laminate import LaminateShellMaterial
from solveur.mesh.topology import (
    HEX8_FACES,
    HEX20_FACES,
    MITC3_EDGES,
    MITC4_EDGES,
    TET10_FACES,
    TET4_FACES,
    WEDGE6_FACES,
    PYRAMID5_FACES,
)

@dataclass(frozen=True)
class IntegratedLoad:
    """One assembled distributed load and its global balance."""

    vector: np.ndarray
    details: dict[str, object]


@dataclass(frozen=True)
class SparseIntegratedLoad:
    """Sparse contribution of one distributed load."""

    indices: np.ndarray
    values: np.ndarray
    details: dict[str, object]


def _validated_element_index(element_index: object, element_count: int) -> int:
    if (
        isinstance(element_index, (bool, np.bool_))
        or not isinstance(element_index, (int, np.integer))
        or not 0 <= int(element_index) < element_count
    ):
        raise InputValidationError(
            f"Distributed load target {element_index!r} is not an existing element index."
        )
    return int(element_index)


class DistributedLoadIntegrator:
    """Integrate typed loads and scatter them through the global dof map."""

    def integrate(
        self,
        model: FiniteElementModel,
        dofs: DofManager,
        load: DistributedLoad,
        index: int,
    ) -> IntegratedLoad:
        sparse = self.integrate_sparse(model, dofs, load, index)
        vector = np.zeros(dofs.ndof, dtype=float)
        vector[sparse.indices] = sparse.values
        return IntegratedLoad(vector, sparse.details)

    def integrate_sparse(
        self,
        model: FiniteElementModel,
        dofs: DofManager,
        load: DistributedLoad,
        index: int,
    ) -> SparseIntegratedLoad:
        """Integrate one load with finite contributions and valid target indices.

        This direct interface does not replace full model or mesh validation.
        An explicitly empty body-load target list remains an empty contribution.
        """
        if has_prism(model):
            require_prism_scope(model)
            validate_prism_load(load, len(model.elements))
        contributions: list[tuple[int, np.ndarray]] = []
        if isinstance(load, (GravityLoad, BodyLoad)):
            element_indices = load.elements if load.elements is not None else tuple(range(len(model.elements)))
            for element_index in element_indices:
                element_index = _validated_element_index(element_index, len(model.elements))
                local = self._body_vector(model, element_index, load)
                contributions.append((element_index, local))
        elif isinstance(load, (SurfaceLoad, Quad8NodalTraction, Wedge15NodalTraction)):
            element_index = _validated_element_index(load.element, len(model.elements))
            local = self._surface_vector(model, load)
            contributions.append((element_index, local))
            element_indices = (element_index,)
        elif isinstance(load, EdgeLoad):
            element_index = _validated_element_index(load.element, len(model.elements))
            local = self._edge_vector(model, load)
            contributions.append((element_index, local))
            element_indices = (element_index,)
        elif isinstance(load, LineLoad):
            element_index = _validated_element_index(load.element, len(model.elements))
            local = self._line_vector(model, load)
            contributions.append((element_index, local))
            element_indices = (element_index,)
        else:
            raise InputValidationError(f"Unsupported distributed load {type(load).__name__}.")
        for element_index, local in contributions:
            if not np.all(np.isfinite(local)):
                raise InputValidationError(
                    f"Distributed load integration produced non-finite values for element {element_index}."
                )
        with np.errstate(over="ignore", invalid="ignore", under="ignore"):
            indices, values = self._merge_contributions(model, dofs, contributions)
        if not np.all(np.isfinite(values)):
            raise InputValidationError("Distributed load assembly produced non-finite nodal values.")
        resultant: np.ndarray = np.zeros(3, dtype=float)
        moment: np.ndarray = np.zeros(3, dtype=float)
        for element_index, local in contributions:
            local_resultant, local_moment = self._local_balance(model, element_index, local)
            resultant += local_resultant
            moment += local_moment
        vector_norm = float(np.hypot.reduce(np.abs(values)))
        if not np.isfinite(vector_norm):
            raise InputValidationError("Distributed load norm is not representable as a finite value.")
        details = {
            "index": index,
            "type": load.type,
            "element_indices": list(element_indices),
            "resultant": resultant.tolist(),
            "moment_about_origin": moment.tolist(),
            "vector_norm": vector_norm,
            "nonzero_dof_count": _significant_entry_count(values),
        }
        if isinstance(load, (SurfaceLoad, Wedge15NodalTraction)) and model.elements[load.element].type == "WEDGE15":
            details.update(face=prism_index(load.face, "face", 5), formulation="WEDGE15", geometry="affine",
                           trace="TRI6" if load.face in (0, 1) else "QUAD8")
        if not np.all(np.isfinite(resultant)) or not np.all(np.isfinite(moment)):
            raise InputValidationError("Distributed load balance produced non-finite resultants or moments.")
        return SparseIntegratedLoad(indices, values, details)

    def _body_vector(
        self,
        model: FiniteElementModel,
        element_index: int,
        load: GravityLoad | BodyLoad,
    ) -> np.ndarray:
        definition = model.elements[element_index]
        if definition.type == "WEDGE15":
            if not isinstance(load, BodyLoad):
                raise InputValidationError("WEDGE15_LOAD: a force per unit volume is required.")
            return Wedge15Element.body_force_vector(model.nodes[list(definition.nodes)], np.asarray(load.value))
        material = MaterialFactory.create(model.materials[definition.material])
        coords = model.nodes[list(definition.nodes)]
        if isinstance(load, GravityLoad):
            density = float(getattr(material, "density", 0.0))
            if definition.type in {"MITC3", "MITC4"} and isinstance(material, LaminateShellMaterial):
                density = laminate_gravity_density(model.materials[definition.material], material)
                if material.first_moment_density != 0.0:
                    # In the retained coordinates a uniform translational
                    # acceleration does work through M a. This includes the
                    # MITC3 bubble projection and the signs of both couples.
                    if definition.type == "MITC3":
                        _mitc3_load_area(coords)
                    shell = Mitc3ShellElement(material) if definition.type == "MITC3" else MITC4Element(material)
                    vector = np.asarray(load.acceleration, dtype=float)
                    if vector.shape != (3,) or not np.all(np.isfinite(vector)):
                        raise InputValidationError("Gravity requires three finite acceleration components.")
                    acceleration = np.zeros((len(definition.nodes), 6))
                    acceleration[:, :3] = vector
                    return shell.mass(coords) @ acceleration.ravel()
            if density <= 0.0:
                raise InputValidationError(
                    f"Gravity load requires positive density on element {element_index} ({definition.type})."
                )
            force_density = density * np.asarray(load.acceleration, dtype=float)
        else:
            force_density = np.asarray(load.value, dtype=float)
            if load.coordinate_system == "local":
                if definition.type not in {"MITC3", "MITC4"}:
                    raise InputValidationError("Local body_force coordinates are supported for shell elements only.")
                frame = (
                    Mitc3ShellElement.local_frame(coords)
                    if definition.type == "MITC3"
                    else MITC4Element.local_frame(coords)
                )
                force_density = frame.T @ force_density
        if definition.type == "TET4":
            volume = Tet4Element.signed_volume(coords)
            return np.tile(force_density * volume / 4.0, 4)
        if definition.type == "TET10":
            return _tet10_body_vector(coords, force_density)
        if definition.type in {"HEX8", "HEX8_EAS_EXPERIMENTAL"}:
            return _hex8_body_vector(coords, force_density)
        if definition.type == "HEX20":
            return _hex20_body_vector(coords, force_density)
        if definition.type == "WEDGE6":
            return _wedge6_body_vector(coords, force_density)
        if definition.type == "PYRAMID5":
            return _pyramid5_body_vector(coords, force_density)
        if definition.type == "MITC4" and isinstance(material, (ShellMaterial, LaminateShellMaterial)):
            return _mitc4_surface_vector(coords, force_density * material.t, pressure=None)
        if definition.type == "MITC3" and isinstance(material, (ShellMaterial, LaminateShellMaterial)):
            return _mitc3_surface_vector(coords, force_density * material.t, pressure=None)
        raise InputValidationError(f"Body loads are unsupported for element {definition.type}.")

    @staticmethod
    def _surface_vector(
        model: FiniteElementModel, load: SurfaceLoad | Quad8NodalTraction | Wedge15NodalTraction
    ) -> np.ndarray:
        definition = model.elements[load.element]
        coords = model.nodes[list(definition.nodes)]
        if definition.type == "WEDGE15":
            if isinstance(load, Wedge15NodalTraction):
                return Wedge15Element.face_load_vector(coords, load.face, traction=np.asarray(load.nodal_values))
            if not isinstance(load, SurfaceLoad) or load.face is None:
                raise InputValidationError("WEDGE15_LOAD: expected a prism face load.")
            if load.kind == "pressure":
                return Wedge15Element.face_load_vector(coords, load.face, pressure=prism_value(load.value, "pressure"))
            return Wedge15Element.face_load_vector(coords, load.face, traction=np.asarray(load.value))
        if isinstance(load, Wedge15NodalTraction):
            raise InputValidationError("Prism nodal traction requires WEDGE15.")
        if definition.type in {"HEX8", "HEX8_EAS_EXPERIMENTAL", "HEX20"}:
            require_positive_jacobian(coords)
        if isinstance(load, Quad8NodalTraction):
            if definition.type != "HEX20":
                raise InputValidationError("surface_traction_nodal requires a HEX20 QUAD8 face.")
            if model.analysis.type != "linear_static":
                raise InputValidationError("surface_traction_nodal requires linear_static analysis.")
            return _solid_face_vector(
                coords, HEX20_FACES[load.face], None, None, "global",
                nodal_traction=np.asarray(load.nodal_values, dtype=float),
            )
        pressure = float(cast(float, load.value)) if load.kind == "pressure" else None
        traction = None if pressure is not None else np.asarray(load.value, dtype=float)
        if definition.type == "TET4":
            return _solid_face_vector(coords, TET4_FACES[int(cast(int, load.face))], traction, pressure, load.coordinate_system)
        if definition.type == "TET10":
            return _solid_face_vector(coords, TET10_FACES[int(cast(int, load.face))], traction, pressure, load.coordinate_system)
        if definition.type in {"HEX8", "HEX8_EAS_EXPERIMENTAL"}:
            return _solid_face_vector(coords, HEX8_FACES[int(cast(int, load.face))], traction, pressure, load.coordinate_system)
        if definition.type == "HEX20":
            return _solid_face_vector(coords, HEX20_FACES[int(cast(int, load.face))], traction, pressure, load.coordinate_system)
        if definition.type == "WEDGE6":
            return _solid_face_vector(coords, WEDGE6_FACES[int(cast(int, load.face))], traction, pressure, load.coordinate_system)
        if definition.type == "PYRAMID5":
            return _solid_face_vector(coords, PYRAMID5_FACES[int(cast(int, load.face))], traction, pressure, load.coordinate_system)
        if definition.type == "MITC4":
            if traction is not None and load.coordinate_system == "local":
                traction = MITC4Element.local_frame(coords).T @ traction
            return _mitc4_surface_vector(coords, traction, pressure)
        if definition.type == "MITC3":
            if traction is not None and load.coordinate_system == "local":
                traction = Mitc3ShellElement.local_frame(coords).T @ traction
            return _mitc3_surface_vector(coords, traction, pressure)
        raise InputValidationError(f"Surface loads are unsupported for element {definition.type}.")

    @staticmethod
    def _edge_vector(model: FiniteElementModel, load: EdgeLoad) -> np.ndarray:
        definition = model.elements[load.element]
        if definition.type not in {"MITC3", "MITC4"}:
            raise InputValidationError("edge_traction is supported for shell elements only.")
        coords = model.nodes[list(definition.nodes)]
        traction = np.asarray(load.value, dtype=float)
        if load.coordinate_system == "local":
            frame = (
                Mitc3ShellElement.local_frame(coords)
                if definition.type == "MITC3"
                else MITC4Element.local_frame(coords)
            )
            traction = frame.T @ traction
        edges = MITC3_EDGES if definition.type == "MITC3" else MITC4_EDGES
        first, second = edges[load.edge]
        length = float(np.linalg.norm(coords[second] - coords[first]))
        local: np.ndarray = np.zeros(len(definition.nodes) * 6, dtype=float)
        local[6 * first : 6 * first + 3] = 0.5 * length * traction
        local[6 * second : 6 * second + 3] = 0.5 * length * traction
        return local

    @staticmethod
    def _line_vector(model: FiniteElementModel, load: LineLoad) -> np.ndarray:
        definition = model.elements[load.element]
        if definition.type != "BEAM2":
            raise InputValidationError("line_load is supported for BEAM2 only.")
        coords = model.nodes[list(definition.nodes)]
        material = MaterialFactory.create(model.materials[definition.material], coordinates=coords)
        element = Beam2Element(material)
        length = element.length(coords)
        traction = np.asarray(load.value, dtype=float)
        rotation = element.local_frame(coords)
        local_traction = traction if load.coordinate_system == "local" else rotation @ traction
        qx, qy, qz = local_traction
        local: np.ndarray = np.zeros(12, dtype=float)
        local[[0, 6]] = 0.5 * length * qx
        local[[1, 7]] = 0.5 * length * qy
        local[[2, 8]] = 0.5 * length * qz
        local[5] = qy * length**2 / 12.0
        local[11] = -local[5]
        local[4] = -qz * length**2 / 12.0
        local[10] = -local[4]
        return element.transformation(coords).T @ local

    @staticmethod
    def _scatter(
        model: FiniteElementModel,
        dofs: DofManager,
        element_index: int,
        local: np.ndarray,
        global_vector: np.ndarray,
    ) -> None:
        definition = model.elements[element_index]
        spec = ElementRegistry.get(definition.type)
        indices = [index for node in definition.nodes for index in dofs.node_indices(node, spec.dofs)]
        global_vector[np.asarray(indices, dtype=int)] += local

    @staticmethod
    def _merge_contributions(
        model: FiniteElementModel,
        dofs: DofManager,
        contributions: list[tuple[int, np.ndarray]],
    ) -> tuple[np.ndarray, np.ndarray]:
        raw_indices = []
        raw_values = []
        for element_index, local in contributions:
            definition = model.elements[element_index]
            spec = ElementRegistry.get(definition.type)
            indices = [
                index
                for node in definition.nodes
                for index in dofs.node_indices(node, spec.dofs)
            ]
            raw_indices.extend(indices)
            raw_values.extend(np.asarray(local, dtype=float))
        if not raw_indices:
            return np.zeros(0, dtype=int), np.zeros(0, dtype=float)
        indices = np.asarray(raw_indices, dtype=int)
        unique, inverse = np.unique(indices, return_inverse=True)
        values = np.zeros(unique.size, dtype=float)
        np.add.at(values, inverse, np.asarray(raw_values, dtype=float))
        if not np.all(np.isfinite(values)):
            raise InputValidationError("Distributed load accumulation produced non-finite nodal values.")
        significant = np.abs(values) > 1.0e-30
        return unique[significant], values[significant]

    @staticmethod
    def _local_balance(
        model: FiniteElementModel,
        element_index: int,
        local: np.ndarray,
    ) -> tuple[np.ndarray, np.ndarray]:
        definition = model.elements[element_index]
        names = ElementRegistry.get(definition.type).dofs
        width = len(names)
        resultant: np.ndarray = np.zeros(3, dtype=float)
        moment: np.ndarray = np.zeros(3, dtype=float)
        force_names = ("UX", "UY", "UZ")
        moment_names = ("RX", "RY", "RZ")
        for local_node, node in enumerate(definition.nodes):
            block = np.asarray(local[local_node * width : (local_node + 1) * width])
            force = np.asarray(
                [block[names.index(name)] if name in names else 0.0 for name in force_names]
            )
            nodal_moment = np.asarray(
                [block[names.index(name)] if name in names else 0.0 for name in moment_names]
            )
            resultant += force
            moment += np.cross(model.nodes[node], force) + nodal_moment
        return resultant, moment


def _tet10_body_vector(coords: np.ndarray, force_density: np.ndarray) -> np.ndarray:
    local: np.ndarray = np.zeros(30, dtype=float)
    for point, weight in tetra_duffy_rule(5):
        shape = Tet10Element.shape_functions(point)
        derivatives = Tet10Element.shape_derivatives_reference(point)
        det_j = float(np.linalg.det(derivatives.T @ coords))
        if det_j <= 1.0e-14:
            raise InputValidationError(f"Invalid TET10 Jacobian {det_j:.6e} during body load integration.")
        for node, value in enumerate(shape):
            local[3 * node : 3 * node + 3] += weight * det_j * value * force_density
    return local


def _hex8_body_vector(coords: np.ndarray, force_density: np.ndarray) -> np.ndarray:
    coords = np.asarray(coords, dtype=float)
    force_density = np.asarray(force_density, dtype=float)
    if coords.shape != (8, 3) or not np.all(np.isfinite(coords)):
        raise InputValidationError("HEX8 body load requires eight finite nodal coordinates.")
    if force_density.shape != (3,) or not np.all(np.isfinite(force_density)):
        raise InputValidationError("HEX8 body load requires three finite force-density components.")
    try:
        # Keep the element's relative test and its closed-cube certificate.
        Hex8Element.validate_geometry(coords)
    except (ValueError, ArithmeticError) as exc:
        raise InputValidationError(f"Invalid HEX8 Jacobian during body load integration. {exc}") from exc
    local: np.ndarray = np.zeros(24, dtype=float)
    for point in Hex8Element.integration_points:
        weight = 1.0
        shape = Hex8Element.shape_functions(point)
        determinant = Hex8Element.jacobian_determinant(coords, point)
        # As for HEX20, reject weights too small for normal precision.
        if not np.isfinite(determinant) or determinant < np.finfo(float).tiny:
            raise InputValidationError(f"Invalid HEX8 Jacobian {determinant:.6e} during body load integration.")
        for node, value in enumerate(shape):
            local[3 * node : 3 * node + 3] += weight * determinant * value * force_density
    if not np.all(np.isfinite(local)):
        raise InputValidationError("HEX8 body load integration produced non-finite nodal values.")
    return local


def _hex20_body_vector(coords: np.ndarray, force_density: np.ndarray) -> np.ndarray:
    coords = np.asarray(coords, dtype=float)
    force_density = np.asarray(force_density, dtype=float)
    if coords.shape != (20, 3) or not np.all(np.isfinite(coords)):
        raise InputValidationError("HEX20 body load requires twenty finite nodal coordinates.")
    if force_density.shape != (3,) or not np.all(np.isfinite(force_density)):
        raise InputValidationError("HEX20 body load requires three finite force-density components.")
    try:
        # HEX20 uses det(J / ||J||_2) and checks raw representability.
        Hex20Element.validate_geometry(coords)
    except (ValueError, ArithmeticError) as exc:
        raise InputValidationError(f"Invalid HEX20 Jacobian during body load integration. {exc}") from exc
    local: np.ndarray = np.zeros(60, dtype=float)
    for point, weight in zip(Hex20Element.integration_points, Hex20Element.integration_weights):
        shape = Hex20Element.shape_functions(point)
        with np.errstate(over="ignore", invalid="ignore", under="ignore"):
            determinant = Hex20Element.jacobian_determinant(coords, point)
        if not np.isfinite(determinant) or determinant < np.finfo(float).tiny:
            raise InputValidationError(f"Invalid HEX20 Jacobian {determinant:.6e} during body load integration.")
        with np.errstate(over="ignore", invalid="ignore", under="ignore"):
            for node, value in enumerate(shape):
                local[3 * node : 3 * node + 3] += weight * determinant * value * force_density
    if not np.all(np.isfinite(local)):
        raise InputValidationError("HEX20 body load integration produced non-finite nodal values.")
    return local


def _wedge6_body_vector(coords: np.ndarray, force_density: np.ndarray) -> np.ndarray:
    local: np.ndarray = np.zeros(18, dtype=float)
    for point, weight, _, determinant in Wedge6Element.integration_data(coords):
        shape = Wedge6Element.shape_functions(point)
        for node, value in enumerate(shape):
            local[3 * node : 3 * node + 3] += weight * determinant * value * force_density
    return local


def _pyramid5_body_vector(coords: np.ndarray, force_density: np.ndarray) -> np.ndarray:
    local: np.ndarray = np.zeros(15, dtype=float)
    for point, weight, _, determinant in Pyramid5Element.integration_data(coords):
        shape = Pyramid5Element.shape_functions(point)
        for node, value in enumerate(shape):
            local[3 * node : 3 * node + 3] += weight * determinant * value * force_density
    return local


def _quadrilateral_face_gauss_rule(node_count: int) -> tuple[tuple[float, float], ...]:
    """Return the one-dimensional Gauss rule used on a QUAD4 or QUAD8 face."""
    if node_count == 4:
        point = 1.0 / math.sqrt(3.0)
        return ((-point, 1.0), (point, 1.0))
    if node_count == 8:
        point = math.sqrt(3.0 / 5.0)
        return ((-point, 5.0 / 9.0), (0.0, 8.0 / 9.0), (point, 5.0 / 9.0))
    raise ValueError("Quadrilateral face rule requires four or eight nodes.")


def _solid_face_vector(
    coords: np.ndarray,
    face_nodes: tuple[int, ...],
    traction: np.ndarray | None,
    pressure: float | None,
    coordinate_system: str,
    *,
    nodal_traction: np.ndarray | None = None,
) -> np.ndarray:
    local = np.zeros(coords.shape[0] * 3, dtype=float)
    face_coords = coords[list(face_nodes)]
    if len(face_nodes) in {4, 8}:
        rule = _quadrilateral_face_gauss_rule(len(face_nodes))
        for xi, weight_xi in rule:
            for eta, weight_eta in rule:
                if len(face_nodes) == 8:
                    shape, derivatives = _quad8_shape_data(xi, eta)
                else:
                    signs = np.asarray(((-1.0, -1.0), (1.0, -1.0), (1.0, 1.0), (-1.0, 1.0)))
                    shape = 0.25 * (1.0 + signs[:, 0] * xi) * (1.0 + signs[:, 1] * eta)
                    derivatives = np.column_stack(
                        (
                            0.25 * signs[:, 0] * (1.0 + signs[:, 1] * eta),
                            0.25 * signs[:, 1] * (1.0 + signs[:, 0] * xi),
                        )
                    )
                quadrature_weight = weight_xi * weight_eta
                tangent_u = derivatives[:, 0] @ face_coords
                tangent_v = derivatives[:, 1] @ face_coords
                area_vector = np.cross(tangent_u, tangent_v)
                measure = float(np.linalg.norm(area_vector))
                if measure <= 1.0e-14:
                    raise InputValidationError("Degenerate quadrilateral face encountered during surface load integration.")
                if pressure is not None:
                    weighted_traction = -pressure * area_vector
                else:
                    applied = (
                        shape @ nodal_traction if nodal_traction is not None else np.asarray(traction, dtype=float)
                    )
                    if coordinate_system == "local":
                        e1 = tangent_u / np.linalg.norm(tangent_u)
                        e3 = area_vector / measure
                        e2 = np.cross(e3, e1)
                        applied = np.column_stack((e1, e2, e3)) @ applied
                    weighted_traction = applied * measure
                for face_node, value in zip(face_nodes, shape):
                    local[3 * face_node : 3 * face_node + 3] += quadrature_weight * value * weighted_traction
        return local
    for barycentric, weight in triangle_duffy_rule(5):
        shape, derivatives = triangle_shape_functions(len(face_nodes), barycentric)
        tangent_u = derivatives[:, 0] @ face_coords
        tangent_v = derivatives[:, 1] @ face_coords
        area_vector = np.cross(tangent_u, tangent_v)
        measure = float(np.linalg.norm(area_vector))
        if measure <= 1.0e-14:
            raise InputValidationError("Degenerate face encountered during surface load integration.")
        if pressure is not None:
            weighted_traction = -pressure * area_vector * weight
        else:
            applied = np.asarray(traction, dtype=float)
            if coordinate_system == "local":
                e1 = tangent_u / np.linalg.norm(tangent_u)
                e3 = area_vector / measure
                e2 = np.cross(e3, e1)
                applied = np.column_stack((e1, e2, e3)) @ applied
            weighted_traction = applied * measure * weight
        for face_node, value in zip(face_nodes, shape):
            local[3 * face_node : 3 * face_node + 3] += value * weighted_traction
    return local


def _quad8_shape_data(xi: float, eta: float) -> tuple[np.ndarray, np.ndarray]:
    """Return QUAD8 shape functions and derivatives in edge-node order."""
    point = np.asarray((xi, eta), dtype=float)
    signs = np.asarray(((-1.0, -1.0), (1.0, -1.0), (1.0, 1.0), (-1.0, 1.0)))
    shape: np.ndarray = np.zeros(8, dtype=float)
    derivatives: np.ndarray = np.zeros((8, 2), dtype=float)
    for index, sign in enumerate(signs):
        factors = 1.0 + sign * point
        product = float(np.prod(factors))
        linear = float(sign @ point) - 1.0
        shape[index] = 0.25 * product * linear
        for axis in range(2):
            other_product = float(np.prod(np.delete(factors, axis)))
            derivatives[index, axis] = 0.25 * sign[axis] * (other_product * linear + product)
    edge_data = ((0, 1, -1.0), (1, 0, 1.0), (0, 1, 1.0), (1, 0, -1.0))
    for index, (free_axis, fixed_axis, fixed_sign) in enumerate(edge_data, start=4):
        free_value = point[free_axis]
        fixed_factor = 1.0 + fixed_sign * point[fixed_axis]
        shape[index] = 0.5 * (1.0 - free_value**2) * fixed_factor
        derivatives[index, free_axis] = -free_value * fixed_factor
        derivatives[index, fixed_axis] = 0.5 * fixed_sign * (1.0 - free_value**2)
    return shape, derivatives


def _mitc4_surface_vector(
    coords: np.ndarray,
    traction: np.ndarray | None,
    pressure: float | None,
) -> np.ndarray:
    # This route can be called without a preceding mesh or element check.
    # Reject the same invalid projected MITC4 maps before integrating loads.
    shell = MITC4Element(ShellMaterial(E=1.0, nu=0.3, t=1.0))
    try:
        _, projected = shell.project_to_local_midplane(coords)
        shell._check_jacobian(projected)
    except ValueError as exc:
        raise InputValidationError(f"Invalid MITC4 surface load geometry: {exc}") from exc
    local: np.ndarray = np.zeros(24, dtype=float)
    point = 1.0 / math.sqrt(3.0)
    for xi, eta in ((-point, -point), (point, -point), (point, point), (-point, point)):
        shape, derivatives = MITC4Element.shape_functions(xi, eta)
        tangent_xi = derivatives[:, 0] @ coords
        tangent_eta = derivatives[:, 1] @ coords
        area_vector = np.cross(tangent_xi, tangent_eta)
        measure = float(np.linalg.norm(area_vector))
        if measure <= 1.0e-14:
            raise InputValidationError("Degenerate MITC4 surface load geometry.")
        weighted_traction = -pressure * area_vector if pressure is not None else np.asarray(traction) * measure
        for node, value in enumerate(shape):
            local[6 * node : 6 * node + 3] += value * weighted_traction
    return local


def _mitc3_load_area(coords: np.ndarray) -> tuple[np.ndarray, float]:
    area_vector = 0.5 * np.cross(coords[1] - coords[0], coords[2] - coords[0])
    area = float(np.linalg.norm(area_vector))
    if not np.isfinite(area) or area <= 1.0e-14:
        raise InputValidationError("Degenerate MITC3 surface load geometry.")
    return area_vector, area


def _mitc3_surface_vector(
    coords: np.ndarray,
    traction: np.ndarray | None,
    pressure: float | None,
) -> np.ndarray:
    """Return the exact consistent vector for a constant load on a flat TRI3."""
    local: np.ndarray = np.zeros(18, dtype=float)
    area_vector, area = _mitc3_load_area(coords)
    total_force = -float(pressure) * area_vector if pressure is not None else np.asarray(traction) * area
    for node in range(3):
        local[6 * node : 6 * node + 3] = total_force / 3.0
    return local


def load_balance(model: FiniteElementModel, dofs: DofManager, vector: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Return global force and moment about the origin for one nodal vector."""
    values = np.asarray(vector, dtype=float)
    node_count = model.node_count
    if node_count and dofs.ndof == 3 * node_count and all(
        dofs.node_dofs.get(node) == TRANSLATION_DOFS for node in range(node_count)
    ):
        forces = values.reshape(node_count, 3)
        return np.sum(forces, axis=0), np.sum(np.cross(model.nodes, forces), axis=0)

    indices: np.ndarray = np.full((node_count, len(DOF_ORDER)), -1, dtype=int)
    for (node, name), index in dofs._indices.items():
        if 0 <= node < node_count:
            indices[node, DOF_ORDER.index(name)] = index
    active = indices >= 0
    components: np.ndarray = np.zeros((node_count, len(DOF_ORDER)), dtype=float)
    components[active] = values[indices[active]]
    forces = components[:, :3]
    couples = components[:, 3:]
    return np.sum(forces, axis=0), np.sum(np.cross(model.nodes, forces), axis=0) + np.sum(couples, axis=0)


def _significant_entry_count(vector: np.ndarray) -> int:
    scale = float(np.max(np.abs(vector), initial=0.0))
    tolerance = max(1.0e-30, scale * 1.0e-12)
    return int(np.count_nonzero(np.abs(vector) > tolerance))
