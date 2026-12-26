"""Stress recovery for solved models."""

from __future__ import annotations

from typing import cast

import numpy as np

from solveur.elements.shell.mitc4 import MITC4Element, ShellMaterial

from solveur.core.dofs import DofManager
from solveur.core.nonlinear.material_state import MaterialStateTable
from solveur.core.model import FiniteElementModel
from solveur.elements.registry import ElementRegistry
from solveur.elements.beam.beam2 import Beam2Element
from solveur.elements.shell.mitc3 import Mitc3ShellElement
from solveur.elements.solid.hex8 import Hex8Element
from solveur.elements.solid.hex20 import Hex20Element
from solveur.elements.solid.tet10 import Tet10Element
from solveur.elements.solid.tet4 import Tet4Element
from solveur.elements.solid.total_lagrangian_j2 import (
    TotalLagrangianJ2Element,
    TotalLagrangianJ2Hex8Element,
    TotalLagrangianJ2Hex20Element,
    TotalLagrangianJ2Tet10Element,
    TotalLagrangianJ2Tet4Element,
)
from solveur.elements.solid.corotational_j2 import (
    CORRECTED_COROTATIONAL_J2,
    CORRECTED_RESULT_SCHEMA,
    LEGACY_COROTATIONAL_J2,
    CorotationalJ2Hex8Element,
    CorotationalJ2Hex20Element,
    CorotationalJ2Tet10Element,
    CorotationalJ2Tet4Element,
)
from solveur.elements.solid.hex8_eas_experimental import require_hex8_eas_scope
from solveur.materials.factory import MaterialFactory
from solveur.materials.solid_routes import require_linear_solid_response
from solveur.materials.beam import BeamSectionMaterial
from solveur.materials.laminate import LaminateShellMaterial
from solveur.materials.solid import SolidConstitutiveMaterial
from solveur.post.shell_nodal_frames import SHELL_TYPES, ShellRecoveryGeometry, average_shell_contributions
from solveur.post.shell_results import (
    average_contributions as _average_contributions,
    laminate_failure_summary as _laminate_failure_summary,
    laminate_outer_faces as _laminate_outer_faces,
    laminate_ply_results as _laminate_ply_results,
    laminate_section_results as _laminate_section_results,
    shell_face_results as _shell_face_results,
    shell_nodal_results as _shell_nodal_results,
)
from solveur.post.solid_results import hex8_result as _hex8_result
from solveur.post.solid_results import hex8_eas_experimental_result as _hex8_eas_experimental_result
from solveur.post.solid_results import hex20_result as _hex20_result
from solveur.post.solid_results import wedge6_result as _wedge6_result
from solveur.post.solid_results import pyramid5_result as _pyramid5_result
from solveur.post.solid_recovery import (
    _average_solid_points,
    _material_state,
    _orthotropic_fields,
    _solid_nodal_results,
    _solid_point_result,
    _solid_result,
    _state_for_point,
    _stress_from_state,
    _tet10_extrapolated_nodal_results,
)


def _stress_tensor_voigt(tensor: np.ndarray) -> np.ndarray:
    """Convert a symmetric 3x3 stress tensor to the public six-component order."""
    value = np.asarray(tensor, dtype=float)
    if value.shape != (3, 3) or not np.all(np.isfinite(value)):
        raise ValueError("Stress post-processing requires a finite 3x3 tensor.")
    skew = float(np.linalg.norm(value - value.T)) / max(float(np.linalg.norm(value)), 1.0)
    if skew > 1.0e-10:
        raise ValueError(f"Cauchy stress is not symmetric within the corrected stress contract ({skew:.6e}).")
    return np.asarray(
        [value[0, 0], value[1, 1], value[2, 2], value[0, 1], value[1, 2], value[0, 2]],
        dtype=float,
    )


def _finite_kinematic_reference_positions(
    element: TotalLagrangianJ2Element, coords: np.ndarray
) -> list[np.ndarray]:
    """Map the kernel's quadrature sites in their original order onto the reference mesh."""
    if isinstance(element, TotalLagrangianJ2Tet10Element):
        return [Tet10Element.shape_functions(point) @ coords for point, _ in element._rule()]
    if isinstance(element, TotalLagrangianJ2Hex8Element):
        return [Hex8Element.shape_functions(point) @ coords for point in Hex8Element.integration_points]
    if isinstance(element, TotalLagrangianJ2Hex20Element):
        return [Hex20Element.shape_functions(point) @ coords for point in Hex20Element.integration_points]
    # TET4 integrates at the barycentre of the linear reference tetrahedron.
    return [np.mean(coords, axis=0)]


class StressPostProcessor:
    """Recover element strains and stresses where implemented."""

    def element_results(
        self,
        model: FiniteElementModel,
        dofs: DofManager,
        displacement: np.ndarray,
        material_states: MaterialStateTable | None = None,
    ) -> list[dict[str, object]]:
        results: list[dict[str, object]] = []
        if model.analysis.type not in {"nonlinear_static", "geometric_nonlinear_static"}:
            require_linear_solid_response(model)
        require_hex8_eas_scope(model)
        for index, definition in enumerate(model.elements):
            spec = ElementRegistry.get(definition.type)
            edofs = []
            for node in definition.nodes:
                edofs.extend(dofs.node_indices(node, spec.dofs))
            local_u = displacement[edofs]
            coords = model.nodes[list(definition.nodes)]
            material = MaterialFactory.create(model.materials[definition.material], coordinates=coords)
            states = (material_states or {}).get(index)
            kinematics = str(model.analysis.parameters.get("kinematics", "small_strain")).lower()
            corotational_strain_limit = float(model.analysis.parameters.get("corotational_max_local_strain", 0.05))
            if (
                kinematics in {"total_lagrangian", "total_lagrangian_j2"}
                and definition.type in {"TET4", "TET10", "HEX8", "HEX20"}
                and isinstance(material, SolidConstitutiveMaterial)
            ):
                results.append(
                    self._total_lagrangian_j2_result(
                        index,
                        definition.type,
                        definition.nodes,
                        material,
                        coords,
                        local_u,
                        states,
                        nonlinear_quadrature=str(
                            model.analysis.parameters.get("tet10_nonlinear_quadrature", "hammer4")
                        ),
                        result_label=kinematics,
                    )
                )
            elif (
                kinematics == "corotational_j2"
                and definition.type in {"TET4", "TET10", "HEX8", "HEX20"}
                and isinstance(material, SolidConstitutiveMaterial)
            ):
                results.append(
                    self._total_lagrangian_j2_result(
                        index,
                        definition.type,
                        definition.nodes,
                        material,
                        coords,
                        local_u,
                        states,
                        nonlinear_quadrature=str(
                            model.analysis.parameters.get("tet10_nonlinear_quadrature", "hammer4")
                        ),
                        result_label=kinematics,
                        corotational_strain_limit=corotational_strain_limit,
                        corotational_formulation_id=str(
                            model.analysis.parameters.get("corotational_formulation", LEGACY_COROTATIONAL_J2)
                        ),
                    )
                )
            elif definition.type == "TET4" and isinstance(material, SolidConstitutiveMaterial):
                results.append(
                    self._tet4_result(index, definition.type, definition.nodes, material, coords, local_u, states)
                )
            elif definition.type == "TET10" and isinstance(material, SolidConstitutiveMaterial):
                results.append(
                    self._tet10_result(
                        index,
                        definition.type,
                        definition.nodes,
                        material,
                        coords,
                        local_u,
                        states,
                        nonlinear_quadrature=str(
                            model.analysis.parameters.get("tet10_nonlinear_quadrature", "hammer4")
                        ),
                    )
                )
            elif definition.type == "HEX8" and isinstance(material, SolidConstitutiveMaterial):
                results.append(
                    _hex8_result(index, definition.type, definition.nodes, material, coords, local_u, states)
                )
            elif definition.type == "HEX8_EAS_EXPERIMENTAL" and isinstance(material, SolidConstitutiveMaterial):
                results.append(
                    _hex8_eas_experimental_result(
                        index, definition.type, definition.nodes, material, coords, local_u, states
                    )
                )
            elif definition.type == "HEX20" and isinstance(material, SolidConstitutiveMaterial):
                results.append(
                    _hex20_result(index, definition.type, definition.nodes, material, coords, local_u, states)
                )
            elif definition.type == "WEDGE6" and isinstance(material, SolidConstitutiveMaterial):
                results.append(
                    _wedge6_result(index, definition.type, definition.nodes, material, coords, local_u, states)
                )
            elif definition.type == "PYRAMID5" and isinstance(material, SolidConstitutiveMaterial):
                results.append(
                    _pyramid5_result(index, definition.type, definition.nodes, material, coords, local_u, states)
                )
            elif definition.type == "MITC4" and isinstance(material, ShellMaterial):
                results.append(self._mitc4_result(index, definition.type, definition.nodes, material, coords, local_u))
            elif definition.type == "MITC4" and isinstance(material, LaminateShellMaterial):
                results.append(self._mitc4_result(index, definition.type, definition.nodes, material, coords, local_u))
            elif definition.type == "MITC3" and isinstance(material, (ShellMaterial, LaminateShellMaterial)):
                results.append(self._mitc3_result(index, definition.type, definition.nodes, material, coords, local_u))
            elif definition.type == "BEAM2" and isinstance(material, BeamSectionMaterial):
                results.append(self._beam2_result(index, definition.type, definition.nodes, material, coords, local_u))
        return results

    @staticmethod
    def nodal_results(model: FiniteElementModel, element_results: list[dict[str, object]]) -> list[dict[str, object]]:
        """Average element-side recovered quantities onto connected nodes."""
        contributions: dict[int, list[dict[str, object]]] = {node: [] for node in range(model.node_count)}
        shell_contributions: dict[int, list[tuple[ShellRecoveryGeometry, dict[str, object]]]] = {}
        for result in element_results:
            nodal_results = result.get("nodal_results", [])
            if not isinstance(nodal_results, list):
                continue
            geometry = (
                ShellRecoveryGeometry.from_element(model, result)
                if nodal_results and result.get("type") in SHELL_TYPES
                else None
            )
            for item in nodal_results:
                if isinstance(item, dict) and "node" in item:
                    node = int(item["node"])
                    if geometry is None:
                        contributions[node].append(item)
                    else:
                        shell_contributions.setdefault(node, []).append((geometry, item))
        rows: list[dict[str, object]] = []
        for node in range(model.node_count):
            other = contributions[node]
            shell = shell_contributions.get(node)
            if shell:
                row = average_shell_contributions(node, model.nodes[node], shell, other)
            elif other:
                row = _average_contributions(node, other)
            else:
                continue
            row["x"], row["y"], row["z"] = [float(value) for value in model.nodes[node]]
            rows.append(row)
        return rows

    @staticmethod
    def _total_lagrangian_j2_result(
        index: int,
        element_type: str,
        nodes: tuple[int, ...],
        material: SolidConstitutiveMaterial,
        coords: np.ndarray,
        local_u: np.ndarray,
        states: list[dict[str, object]] | None,
        *,
        nonlinear_quadrature: str = "hammer4",
        result_label: str = "total_lagrangian_j2",
        corotational_strain_limit: float = 0.05,
        corotational_formulation_id: str = LEGACY_COROTATIONAL_J2,
    ) -> dict[str, object]:
        """Recover finite-kinematic fields with the selected strain and stress measures."""
        if result_label == "corotational_j2":
            element_class = {
                "TET4": CorotationalJ2Tet4Element,
                "TET10": CorotationalJ2Tet10Element,
                "HEX8": CorotationalJ2Hex8Element,
                "HEX20": CorotationalJ2Hex20Element,
            }[element_type]
        else:
            element_class = {
                "TET4": TotalLagrangianJ2Tet4Element,
                "TET10": TotalLagrangianJ2Tet10Element,
                "HEX8": TotalLagrangianJ2Hex8Element,
                "HEX20": TotalLagrangianJ2Hex20Element,
            }[element_type]
        if element_type == "TET10":
            if result_label == "corotational_j2":
                element = element_class(
                    material,
                    nonlinear_quadrature=nonlinear_quadrature,
                    max_corotational_strain=corotational_strain_limit,
                    formulation_id=corotational_formulation_id,
                )
            else:
                element = element_class(material, nonlinear_quadrature=nonlinear_quadrature)
        else:
            if result_label == "corotational_j2":
                element = element_class(
                    material,
                    max_corotational_strain=corotational_strain_limit,
                    formulation_id=corotational_formulation_id,
                )
            else:
                element = element_class(material)
        raw_points = element.integration_point_results(coords, local_u, states)
        reference_positions = _finite_kinematic_reference_positions(element, coords)
        corrected = result_label == "corotational_j2" and corotational_formulation_id == CORRECTED_COROTATIONAL_J2
        points: list[dict[str, object]] = []
        for raw, reference_position in zip(raw_points, reference_positions, strict=True):
            if corrected:
                cauchy = np.asarray(raw["cauchy_stress"], dtype=float)
                stress = _stress_tensor_voigt(cauchy)
                strain = np.asarray(raw["biot_strain"], dtype=float)
            else:
                stress = np.asarray(raw["stress"], dtype=float)
                strain = np.asarray(raw["strain"], dtype=float)
            state = raw.get("material_state")
            state_dict = state if isinstance(state, dict) else None
            points.append(
                _solid_point_result(
                    index=int(raw["index"]),
                    location="gauss",
                    barycentric=[],
                    coordinates=reference_position,
                    weight=float(raw["weight"]),
                    strain=strain,
                    stress=stress,
                    von_mises=Tet4Element.von_mises(stress),
                    state=state_dict,
                )
            )
            points[-1].update(
                {
                    "deformation_gradient": raw["deformation_gradient"],
                    "second_piola_stress": raw["second_piola_stress"],
                    "cauchy_stress": raw["cauchy_stress"],
                    "det_f": raw["det_f"],
                }
            )
            if not corrected:
                points[-1]["green_lagrange_strain"] = raw["green_lagrange_strain"]
            if result_label == "corotational_j2":
                if corrected:
                    points[-1].update(
                        {
                            "formulation_id": raw["formulation_id"],
                            "state_schema": raw["state_schema"],
                            "semantic_version": raw["semantic_version"],
                            "result_schema_version": raw["result_schema_version"],
                            "maturity": "EXPERIMENTAL",
                            "qualification_status": "NOT_ASSESSED",
                            "stress_measure": "CAUCHY",
                            "stress_frame": "CURRENT_CONFIGURATION",
                            "strain_measure": "BIOT_STRAIN",
                            "strain_frame": "MATERIAL_REFERENCE_FRAME",
                            "von_mises_measure": "CAUCHY",
                            "principal_stress_measure": "CAUCHY",
                            "principal_strain_measure": "BIOT_STRAIN",
                            "deviatoric_stress_measure": "CAUCHY",
                            "stress_trace_measure": "CAUCHY",
                            "strain_trace_measure": "BIOT_STRAIN",
                            "hydrostatic_pressure_measure": "CAUCHY",
                            "biot_strain": raw["biot_strain"],
                            "biot_stress": raw["biot_stress"],
                            "first_piola_stress": raw["first_piola_stress"],
                            "stress_semantics": {
                                **cast(dict[str, object], raw["stress_semantics"]),
                                "principal_strain": {"strain_measure": "BIOT_STRAIN"},
                                "deviatoric_stress": {"stress_measure": "CAUCHY"},
                                "stress_trace": {"stress_measure": "CAUCHY"},
                                "strain_trace": {"strain_measure": "BIOT_STRAIN"},
                                "hydrostatic_pressure": {"stress_measure": "CAUCHY"},
                            },
                            "availability": {
                                "stress": {"status": "AVAILABLE", "reason": None},
                                "strain": {"status": "AVAILABLE", "reason": None},
                                "von_mises": {"status": "AVAILABLE", "reason": None},
                                "principal_stress": {"status": "AVAILABLE", "reason": None},
                                "principal_strain": {"status": "AVAILABLE", "reason": None},
                                "deviatoric_stress": {"status": "AVAILABLE", "reason": None},
                                "stress_trace": {"status": "AVAILABLE", "reason": None},
                                "strain_trace": {"status": "AVAILABLE", "reason": None},
                                "hydrostatic_pressure": {"status": "AVAILABLE", "reason": None},
                                "biot_stress": {"status": "AVAILABLE", "reason": None},
                                "first_piola_stress": {"status": "AVAILABLE", "reason": None},
                                "second_piola_stress": {"status": "AVAILABLE", "reason": None},
                                "cauchy_stress": {"status": "AVAILABLE", "reason": None},
                            },
                        }
                    )
                else:
                    points[-1].update(
                        {
                            "corotation": raw["corotation"],
                            "right_stretch": raw["right_stretch"],
                            "corotational_strain": raw["corotational_strain"],
                            "corotational_strain_norm": raw["corotational_strain_norm"],
                            "local_stress": raw["local_stress"],
                            "first_piola_stress": raw["first_piola_stress"],
                        }
                    )
        weights = np.asarray([float(cast(float, point["weight"])) for point in points], dtype=float)
        normalized = weights / max(float(np.sum(weights)), np.finfo(float).eps)
        strain = sum(normalized[i] * np.asarray(point["strain"], dtype=float) for i, point in enumerate(points))
        stress = sum(normalized[i] * np.asarray(point["stress"], dtype=float) for i, point in enumerate(points))
        aggregate_state: dict[str, object] = {
            "model": f"{result_label}_corotational"
            if result_label == "corotational_j2"
            else f"{result_label}_green_lagrange",
            "kinematics": "corotational_small_strain"
            if result_label == "corotational_j2"
            else "green_lagrange_second_piola",
            "equivalent_plastic_strain": float(
                sum(
                    normalized[i] * float(cast(float, point.get("equivalent_plastic_strain", 0.0)))
                    for i, point in enumerate(points)
                )
            ),
        }
        result = _solid_result(strain, stress, aggregate_state)
        result["kinematics"] = (
            "corotational_biot_strain"
            if corrected
            else "corotational_small_strain"
            if result_label == "corotational_j2"
            else "green_lagrange_second_piola"
        )
        result["von_mises"] = Tet4Element.von_mises(stress)
        if corrected:
            nodal_results = _solid_nodal_results(
                coords, nodes, result, float(result["von_mises"]), f"{result_label}_average"
            )
            averaged_measures = {
                name: sum(
                    normalized[index] * np.asarray(raw[name], dtype=float) for index, raw in enumerate(raw_points)
                ).tolist()
                for name in (
                    "biot_stress",
                    "biot_strain",
                    "first_piola_stress",
                    "second_piola_stress",
                    "cauchy_stress",
                )
            }
            result.update(
                {
                    "formulation_id": CORRECTED_COROTATIONAL_J2,
                    "semantic_version": "corotational_stress/v2",
                    "result_schema_version": CORRECTED_RESULT_SCHEMA,
                    "maturity": "EXPERIMENTAL",
                    "qualification_status": "NOT_ASSESSED",
                    "numerical_pass_implies_qualification": False,
                    "stress_measure": "CAUCHY",
                    "stress_frame": "CURRENT_CONFIGURATION",
                    "strain_measure": "BIOT_STRAIN",
                    "strain_frame": "MATERIAL_REFERENCE_FRAME",
                    "von_mises_measure": "CAUCHY",
                    "principal_stress_measure": "CAUCHY",
                    "principal_strain_measure": "BIOT_STRAIN",
                    "deviatoric_stress_measure": "CAUCHY",
                    "stress_trace_measure": "CAUCHY",
                    "strain_trace_measure": "BIOT_STRAIN",
                    "hydrostatic_pressure_measure": "CAUCHY",
                    "biot_strain": averaged_measures["biot_strain"],
                    "biot_stress": averaged_measures["biot_stress"],
                    "first_piola_stress": averaged_measures["first_piola_stress"],
                    "second_piola_stress": averaged_measures["second_piola_stress"],
                    "cauchy_stress": averaged_measures["cauchy_stress"],
                    "stress_semantics": {
                        "stress": {
                            "stress_measure": "CAUCHY",
                            "stress_frame": "CURRENT_CONFIGURATION",
                        },
                        "strain": {
                            "strain_measure": "BIOT_STRAIN",
                            "strain_frame": "MATERIAL_REFERENCE_FRAME",
                        },
                        "von_mises": {"stress_measure": "CAUCHY"},
                        "principal_stress": {"stress_measure": "CAUCHY"},
                        "principal_strain": {"strain_measure": "BIOT_STRAIN"},
                        "deviatoric_stress": {"stress_measure": "CAUCHY"},
                        "stress_trace": {"stress_measure": "CAUCHY"},
                        "strain_trace": {"strain_measure": "BIOT_STRAIN"},
                        "hydrostatic_pressure": {"stress_measure": "CAUCHY"},
                        "stress_measure": "CAUCHY",
                        "stress_frame": "CURRENT_CONFIGURATION",
                        "strain_measure": "BIOT_STRAIN",
                        "strain_frame": "MATERIAL_REFERENCE_FRAME",
                        "semantic_version": "corotational_stress/v2",
                        "result_schema_version": CORRECTED_RESULT_SCHEMA,
                        **cast(dict[str, object], raw_points[0]["stress_semantics"]),
                    },
                    "availability": {
                        "stress": {"status": "AVAILABLE", "reason": None},
                        "strain": {"status": "AVAILABLE", "reason": None},
                        "principal_strain": {"status": "AVAILABLE", "reason": None},
                        "deviatoric_stress": {"status": "AVAILABLE", "reason": None},
                        "stress_trace": {"status": "AVAILABLE", "reason": None},
                        "strain_trace": {"status": "AVAILABLE", "reason": None},
                        "hydrostatic_pressure": {"status": "AVAILABLE", "reason": None},
                        "biot_stress": {"status": "AVAILABLE", "reason": None},
                        "cauchy_stress": {"status": "AVAILABLE", "reason": None},
                        "von_mises": {"status": "AVAILABLE", "reason": None},
                        "principal_stress": {"status": "AVAILABLE", "reason": None},
                        "first_piola_stress": {"status": "AVAILABLE", "reason": None},
                        "second_piola_stress": {"status": "AVAILABLE", "reason": None},
                    },
                }
            )
            for nodal in nodal_results:
                nodal.update(
                    {
                        "formulation_id": CORRECTED_COROTATIONAL_J2,
                        "maturity": "EXPERIMENTAL",
                        "qualification_status": "NOT_ASSESSED",
                        "numerical_pass_implies_qualification": False,
                        "stress_measure": "CAUCHY",
                        "stress_frame": "CURRENT_CONFIGURATION",
                        "strain_measure": "BIOT_STRAIN",
                        "strain_frame": "MATERIAL_REFERENCE_FRAME",
                        "von_mises_measure": "CAUCHY",
                        "principal_stress_measure": "CAUCHY",
                        "principal_strain_measure": "BIOT_STRAIN",
                        "deviatoric_stress_measure": "CAUCHY",
                        "stress_trace_measure": "CAUCHY",
                        "strain_trace_measure": "BIOT_STRAIN",
                        "hydrostatic_pressure_measure": "CAUCHY",
                        "semantic_version": "corotational_stress/v2",
                        "result_schema_version": CORRECTED_RESULT_SCHEMA,
                        "stress_semantics": {
                            "stress_measure": "CAUCHY",
                            "stress_frame": "CURRENT_CONFIGURATION",
                            "strain_measure": "BIOT_STRAIN",
                            "strain_frame": "MATERIAL_REFERENCE_FRAME",
                            "von_mises_measure": "CAUCHY",
                            "principal_stress_measure": "CAUCHY",
                            "principal_strain_measure": "BIOT_STRAIN",
                            "deviatoric_stress_measure": "CAUCHY",
                            "stress_trace_measure": "CAUCHY",
                            "strain_trace_measure": "BIOT_STRAIN",
                            "hydrostatic_pressure_measure": "CAUCHY",
                            "semantic_version": "corotational_stress/v2",
                            "result_schema_version": CORRECTED_RESULT_SCHEMA,
                        },
                        "availability": {
                            name: {"status": "AVAILABLE", "reason": None}
                            for name in (
                                "stress",
                                "strain",
                                "principal_stress",
                                "principal_strain",
                                "von_mises",
                                "deviatoric_stress",
                                "stress_trace",
                                "strain_trace",
                                "hydrostatic_pressure",
                            )
                        },
                    }
                )
        else:
            nodal_results = _solid_nodal_results(
                coords, nodes, result, float(result["von_mises"]), f"{result_label}_average"
            )
        if result_label in {"total_lagrangian", "total_lagrangian_j2"}:
            measures = {"strain_measure": "GREEN_LAGRANGE", "stress_measure": "SECOND_PIOLA_KIRCHHOFF"}
            result.update(measures)
            for item in (*points, *nodal_results):
                item.update(measures)
        return {
            "element": index,
            "type": f"{element_type}_{result_label.upper()}",
            "location": "integration_average",
            **result,
            "integration_points": points,
            "nodal_results": nodal_results,
        }

    @staticmethod
    def _tet4_result(
        index: int,
        element_type: str,
        nodes: tuple[int, ...],
        material: SolidConstitutiveMaterial,
        coords: np.ndarray,
        local_u: np.ndarray,
        states: list[dict[str, object]] | None = None,
    ) -> dict[str, object]:
        element = Tet4Element(material)
        strain = element.strain(coords, local_u)
        state = _state_for_point(material, strain, states, 0)
        stress = _stress_from_state(state, element.stress(coords, local_u))
        result = _solid_result(strain, stress, state)
        result.update(_orthotropic_fields(material, strain, stress))
        point_result = _solid_point_result(
            index=0,
            location="centroid",
            barycentric=[0.25, 0.25, 0.25, 0.25],
            coordinates=np.mean(coords, axis=0),
            weight=abs(Tet4Element.signed_volume(coords)),
            strain=strain,
            stress=stress,
            von_mises=Tet4Element.von_mises(stress),
            state=state,
        )
        point_result.update(_orthotropic_fields(material, strain, stress))
        integration_points = [point_result]
        return {
            "element": index,
            "type": element_type,
            **result,
            "von_mises": Tet4Element.von_mises(stress),
            "integration_points": integration_points,
            "nodal_results": _solid_nodal_results(
                coords, nodes, result, Tet4Element.von_mises(stress), "constant_strain"
            ),
        }

    @staticmethod
    def _tet10_result(
        index: int,
        element_type: str,
        nodes: tuple[int, ...],
        material: SolidConstitutiveMaterial,
        coords: np.ndarray,
        local_u: np.ndarray,
        states: list[dict[str, object]] | None = None,
        nonlinear_quadrature: str = "hammer4",
    ) -> dict[str, object]:
        element = Tet10Element(material, nonlinear_quadrature=nonlinear_quadrature)
        strain = element.strain(coords, local_u)
        stress = element.stress(coords, local_u)
        state = _material_state(material, strain)
        integration_points = []
        quadrature = element.constitutive_integration_rule(coords)
        if hasattr(material, "stress_tangent_state"):
            quadrature_name = element.nonlinear_quadrature
        else:
            quadrature_name = "hammer" if len(quadrature) == 4 else "duffy_4"
        for point_index, (point, weight) in enumerate(quadrature):
            b_matrix, det_j = Tet10Element.b_matrix(coords, point)
            point_strain = b_matrix @ np.asarray(local_u, dtype=float)
            point_state = _state_for_point(material, point_strain, states, point_index)
            point_stress = _stress_from_state(point_state, material.stress_tangent(point_strain)[0])
            shape = Tet10Element.shape_functions(point)
            point_result = _solid_point_result(
                index=point_index,
                location=quadrature_name,
                barycentric=list(point),
                coordinates=shape @ coords,
                weight=weight * det_j,
                strain=point_strain,
                stress=point_stress,
                von_mises=Tet10Element.von_mises(point_stress),
                state=point_state,
            )
            point_result.update(_orthotropic_fields(material, point_strain, point_stress))
            integration_points.append(point_result)
        averaged_result = _average_solid_points(integration_points)
        if states:
            result = averaged_result
            result["material_state"] = {
                "model": str(integration_points[0].get("material_state", {}).get("model", "path_dependent")),
                "source": "committed_integration_point_average",
            }
            result_stress = np.asarray(result["stress"], dtype=float)
            location = "integration_average"
        else:
            result = _solid_result(strain, stress, state)
            result_stress = stress
            location = "center"
        result.update(_orthotropic_fields(material, np.asarray(result["strain"]), result_stress))
        if states:
            nodal_results = _solid_nodal_results(
                coords,
                nodes,
                averaged_result,
                float(np.mean([point["von_mises"] for point in integration_points])),
                "integration_average",
            )
        else:
            nodal_results = _tet10_extrapolated_nodal_results(element, material, coords, nodes, integration_points)
        return {
            "element": index,
            "type": element_type,
            "location": location,
            **result,
            "von_mises": Tet10Element.von_mises(result_stress),
            "integration_points": integration_points,
            "nodal_results": nodal_results,
        }

    @staticmethod
    def _mitc4_result(
        index: int,
        element_type: str,
        nodes: tuple[int, ...],
        material: ShellMaterial | LaminateShellMaterial,
        coords: np.ndarray,
        global_u: np.ndarray,
    ) -> dict[str, object]:
        element = MITC4Element(material)
        frame, coords_2d = element.project_to_local_midplane(coords)
        source_material = material
        if isinstance(material, LaminateShellMaterial):
            material = material.oriented_for_frame(frame)
        transform = element.transform_dofs(frame)
        local_u = transform @ np.asarray(global_u, dtype=float)
        tying = element.shear_tying_vectors(coords_2d)
        strains = element.strain_matrices_local(coords_2d, 0.0, 0.0, tying)
        membrane_strain = strains.Bm @ local_u
        curvature = strains.Bb @ local_u
        shear_strain = strains.Bs @ local_u
        coupling = np.asarray(getattr(material, "coupling_matrix", np.zeros((3, 3), dtype=float)), dtype=float)
        membrane_force = material.membrane_matrix @ membrane_strain + coupling @ curvature
        bending_moment = coupling.T @ membrane_strain + material.bending_matrix @ curvature
        shear_force = material.shear_matrix @ shear_strain
        if isinstance(material, LaminateShellMaterial):
            ply_results = _laminate_ply_results(material, membrane_strain, curvature)
            shell_faces = _laminate_outer_faces(ply_results)
        else:
            ply_results = []
            shell_faces = _shell_face_results(material, membrane_strain, curvature)
        center_point: dict[str, object] = {
            "index": 0,
            "location": "center",
            "natural_coordinates": [0.0, 0.0],
            "coordinates": np.mean(coords, axis=0).tolist(),
            "weight": 4.0,
            "membrane_strain": membrane_strain.tolist(),
            "curvature": curvature.tolist(),
            "shear_strain": shear_strain.tolist(),
            "membrane_force": membrane_force.tolist(),
            "bending_moment": bending_moment.tolist(),
            "shear_force": shear_force.tolist(),
            "shell_faces": shell_faces,
        }
        result: dict[str, object] = {
            "element": index,
            "type": element_type,
            "location": "center",
            "local_frame": frame.tolist(),
            "membrane_strain": membrane_strain.tolist(),
            "curvature": curvature.tolist(),
            "shear_strain": shear_strain.tolist(),
            "membrane_force": membrane_force.tolist(),
            "bending_moment": bending_moment.tolist(),
            "shear_force": shear_force.tolist(),
            "shell_faces": shell_faces,
            "integration_points": [center_point],
            "nodal_results": _shell_nodal_results(nodes, coords, membrane_strain, curvature, shear_strain, shell_faces),
        }
        if isinstance(material, LaminateShellMaterial):
            center_point["ply_results"] = ply_results
            result["ply_results"] = ply_results
            sections = _laminate_section_results(ply_results)
            center_point["shell_sections"] = sections
            result["shell_sections"] = sections
            if source_material.reference_direction is not None:
                offset = source_material.orientation_angle_deg(frame)
                result["material_reference_direction"] = source_material.reference_direction.tolist()
                result["material_angle_offset_deg"] = offset
                result["ply_directions_global"] = [
                    (
                        np.cos(np.deg2rad(ply.angle_deg)) * frame[0] + np.sin(np.deg2rad(ply.angle_deg)) * frame[1]
                    ).tolist()
                    for ply in material.laminate.plies
                ]
            failure_summary = _laminate_failure_summary(ply_results)
            if failure_summary is not None:
                center_point["failure_summary"] = failure_summary
                result["failure_summary"] = failure_summary
        return result

    @staticmethod
    def _mitc3_result(
        index: int,
        element_type: str,
        nodes: tuple[int, ...],
        material: ShellMaterial | LaminateShellMaterial,
        coords: np.ndarray,
        global_u: np.ndarray,
    ) -> dict[str, object]:
        element = Mitc3ShellElement(material)
        frame, _ = element.project_to_local_midplane(coords)
        source_material = material
        if isinstance(material, LaminateShellMaterial):
            material = material.oriented_for_frame(frame)
        strains = element.generalized_strains(coords, global_u)
        membrane_strain = strains["membrane"]
        curvature = strains["curvature"]
        shear_strain = strains["shear"]
        coupling = np.asarray(getattr(material, "coupling_matrix", np.zeros((3, 3), dtype=float)), dtype=float)
        membrane_force = material.membrane_matrix @ membrane_strain + coupling @ curvature
        bending_moment = coupling.T @ membrane_strain + material.bending_matrix @ curvature
        shear_force = material.shear_matrix @ shear_strain
        if isinstance(material, LaminateShellMaterial):
            ply_results = _laminate_ply_results(material, membrane_strain, curvature)
            shell_faces = _laminate_outer_faces(ply_results)
        else:
            ply_results = []
            shell_faces = _shell_face_results(material, membrane_strain, curvature)
        center_point: dict[str, object] = {
            "index": 0,
            "location": "centroid",
            "natural_coordinates": [1.0 / 3.0, 1.0 / 3.0],
            "coordinates": np.mean(coords, axis=0).tolist(),
            "weight": 0.5,
            "membrane_strain": membrane_strain.tolist(),
            "curvature": curvature.tolist(),
            "shear_strain": shear_strain.tolist(),
            "membrane_force": membrane_force.tolist(),
            "bending_moment": bending_moment.tolist(),
            "shear_force": shear_force.tolist(),
            "shell_faces": shell_faces,
        }
        result: dict[str, object] = {
            "element": index,
            "type": element_type,
            "location": "centroid",
            "local_frame": frame.tolist(),
            "membrane_strain": membrane_strain.tolist(),
            "curvature": curvature.tolist(),
            "shear_strain": shear_strain.tolist(),
            "drilling_strain": strains["drilling"].tolist(),
            "membrane_force": membrane_force.tolist(),
            "bending_moment": bending_moment.tolist(),
            "shear_force": shear_force.tolist(),
            "shell_faces": shell_faces,
            "integration_points": [center_point],
            "nodal_results": _shell_nodal_results(nodes, coords, membrane_strain, curvature, shear_strain, shell_faces),
        }
        if isinstance(material, LaminateShellMaterial):
            center_point["ply_results"] = ply_results
            result["ply_results"] = ply_results
            sections = _laminate_section_results(ply_results)
            center_point["shell_sections"] = sections
            result["shell_sections"] = sections
            if source_material.reference_direction is not None:
                offset = source_material.orientation_angle_deg(frame)
                result["material_reference_direction"] = source_material.reference_direction.tolist()
                result["material_angle_offset_deg"] = offset
                result["ply_directions_global"] = [
                    (
                        np.cos(np.deg2rad(ply.angle_deg)) * frame[0] + np.sin(np.deg2rad(ply.angle_deg)) * frame[1]
                    ).tolist()
                    for ply in material.laminate.plies
                ]
            failure_summary = _laminate_failure_summary(ply_results)
            if failure_summary is not None:
                center_point["failure_summary"] = failure_summary
                result["failure_summary"] = failure_summary
        return result

    @staticmethod
    def _beam2_result(
        index: int,
        element_type: str,
        nodes: tuple[int, ...],
        material: BeamSectionMaterial,
        coords: np.ndarray,
        global_u: np.ndarray,
    ) -> dict[str, object]:
        response = Beam2Element(material).response(coords, global_u)
        return {
            "element": index,
            "type": element_type,
            "nodes": [int(node) for node in nodes],
            "location": "element_local",
            **response,
        }
