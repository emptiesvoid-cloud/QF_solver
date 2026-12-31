"""Fail-closed compatibility checks before assembly and solve dispatch."""

from __future__ import annotations

import json
from dataclasses import dataclass, replace
from functools import lru_cache
from typing import Any

from solveur.compatibility.descriptors import (
    ElementCapabilityDescriptor,
    get_element_descriptor,
    normalize_element_name,
)
from solveur.elements.solid.hex8_eas_experimental import hex8_eas_scope_errors
from solveur.compatibility.mitc3_modal_public_scope import mitc3_modal_public_scope
from solveur.compatibility.mitc3_newmark_public_scope import mitc3_newmark_public_scope
from solveur.compatibility.mitc3_static_wp04_public_scope import mitc3_static_wp04_public_scope
from solveur.compatibility.mitc3_public_scope import mitc3_public_scope
from solveur.compatibility.mitc4_public_scope import mitc4_public_scope
from solveur.compatibility.mitc4_static_wp04_public_scope import mitc4_static_wp04_public_scope
from solveur.compatibility.shell_dynamic_public_scope import shell_dynamic_public_scope
from solveur.loads.entities import Quad8NodalTraction
from solveur.materials.solid_routes import FINITE_SOLID_KINEMATICS, NONLINEAR_GUIDANCE, NONLINEAR_SOLID_LAWS
from solveur.mesh.quality_contract import INVALID, MeshQualityAssessment, assess_model
from solveur.paths import project_path


REGISTRY_PATH = project_path("qualification/0_2_7/capability_registry_v2.json")
ANALYSIS_ALIASES = {
    "static": "linear_static",
    "newmark": "transient_dynamic",
    "newmark_transient": "transient_dynamic",
    "dynamic": "transient_dynamic",
    "harmonic": "harmonic_response",
    "buckling": "linear_buckling",
    "nonlinear": "nonlinear_static",
    "tl": "geometric_nonlinear_static",
}
MATERIAL_ALIASES = {
    "elastic": "isotropic_3d",
    "solid_elastic": "isotropic_3d",
    "j2": "von_mises_elastoplastic_3d",
    "small_strain_j2": "von_mises_elastoplastic_3d",
    "finite_kinematic_j2": "finite_kinematic_j2",
    "finite-kinematic-j2": "finite_kinematic_j2",
}
NOT_QUALIFIED_MATERIALS = {"finite_kinematic_j2"}
STATUS_CODES = {"SUPPORTED_ROUTE", "EXPERIMENTAL_ROUTE", "NOT_QUALIFIED_ROUTE", "UNSUPPORTED_ROUTE"}


@dataclass(frozen=True)
class CompatibilityResult:
    """Stable structured result for one technical combination check."""

    status: str
    reason: str
    message: str
    element_family: str | None
    analysis: str | None
    material_model: str | None
    formulation_or_route: str | None = None
    registry_maturity: str | None = None

    @property
    def ok(self) -> bool:
        return self.status != "UNSUPPORTED_ROUTE"

    def as_dict(self) -> dict[str, str | None]:
        return {
            "status": self.status,
            "reason": self.reason,
            "message": self.message,
            "element_family": self.element_family,
            "analysis": self.analysis,
            "material_model": self.material_model,
            "formulation_or_route": self.formulation_or_route,
            "registry_maturity": self.registry_maturity,
        }


class CompatibilityError(ValueError):
    """Raised when a model contains a technically unsupported combination."""

    def __init__(self, result: CompatibilityResult) -> None:
        self.result = result
        super().__init__(f"{result.reason}: {result.message}")


@dataclass(frozen=True)
class ModelCompatibilityReport:
    """Combined preflight result for all model elements and load categories."""

    results: tuple[CompatibilityResult, ...]
    mesh_quality: MeshQualityAssessment | None = None
    qualified_scope: str | None = None

    @property
    def status(self) -> str:
        if any(result.status == "UNSUPPORTED_ROUTE" for result in self.results):
            return "UNSUPPORTED_ROUTE"
        if any(result.status == "NOT_QUALIFIED_ROUTE" for result in self.results):
            return "NOT_QUALIFIED_ROUTE"
        if any(result.status == "EXPERIMENTAL_ROUTE" for result in self.results):
            return "EXPERIMENTAL_ROUTE"
        return "SUPPORTED_ROUTE"

    @property
    def ok(self) -> bool:
        return all(result.ok for result in self.results)

    def raise_for_error(self) -> None:
        for result in self.results:
            if not result.ok:
                raise CompatibilityError(result)


def _normalize_analysis(value: str) -> str:
    key = str(value).strip().lower()
    return ANALYSIS_ALIASES.get(key, key)


def _normalize_material(value: str) -> str:
    key = str(value).strip().lower()
    return MATERIAL_ALIASES.get(key, key)


@lru_cache(maxsize=1)
def _registry_rows() -> tuple[dict[str, Any], ...]:
    try:
        payload = json.loads(REGISTRY_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return ()
    return tuple(row for row in payload.get("records", []) if row.get("record_kind") == "combination")


def _registry_maturity(element: str, analysis: str) -> str | None:
    for row in _registry_rows():
        row_analysis = _normalize_analysis(str(row.get("analysis", "")))
        if row.get("element_family") == element and row_analysis == analysis:
            return str(row.get("qualification_state", "")) or None
    return None


def _result(
    status: str,
    reason: str,
    message: str,
    element: str | None,
    analysis: str | None,
    material: str | None,
    route: str | None,
    maturity: str | None = None,
) -> CompatibilityResult:
    if status not in STATUS_CODES:
        raise ValueError(f"Invalid compatibility status {status!r}.")
    return CompatibilityResult(status, reason, message, element, analysis, material, route, maturity)


def _route_status(
    descriptor: ElementCapabilityDescriptor,
    analysis: str,
    material: str,
    route: str | None,
) -> CompatibilityResult:
    element = descriptor.canonical_name
    if analysis not in descriptor.supported_analyses:
        return _result(
            "UNSUPPORTED_ROUTE",
            "ANALYSIS_NOT_SUPPORTED",
            f"{element} does not declare analysis {analysis!r}.",
            element,
            analysis,
            material,
            route,
        )
    if material not in descriptor.supported_material_families:
        return _result(
            "UNSUPPORTED_ROUTE",
            "MATERIAL_NOT_SUPPORTED",
            f"{element} does not declare material {material!r}.",
            element,
            analysis,
            material,
            route,
        )
    if element == "WEDGE15":
        if route not in (None, "linear_static", "direct"):
            return _result(
                "UNSUPPORTED_ROUTE", "WEDGE15_SCOPE", "WEDGE15 requires direct static analysis.",
                element, analysis, material, route,
            )
        return _result(
            "EXPERIMENTAL_ROUTE", "WEDGE15_NATIVE_PENDING",
            "Strict affine WEDGE15, direct linear statics only. Native verification pending.",
            element, analysis, material, route, "EXPERIMENTAL",
        )
    if material in NONLINEAR_SOLID_LAWS and analysis != "nonlinear_static":
        return _result(
            "UNSUPPORTED_ROUTE", "NONLINEAR_SOLID_REQUIRES_NONLINEAR_STATIC",
            f"{element} + {analysis} + {material}: {NONLINEAR_GUIDANCE}",
            element, analysis, material, route,
        )
    if route == "arc_length" and analysis != "nonlinear_static":
        return _result(
            "UNSUPPORTED_ROUTE",
            "FORMULATION_NOT_SUPPORTED",
            "arc_length requires nonlinear_static.",
            element,
            analysis,
            material,
            route,
        )
    if material in NOT_QUALIFIED_MATERIALS:
        return _result(
            "NOT_QUALIFIED_ROUTE",
            "MATERIAL_NOT_QUALIFIED",
            f"{material} is present as research inventory, not a qualified route.",
            element,
            analysis,
            material,
            route,
            "NOT_QUALIFIED",
        )
    maturity = _registry_maturity(element, analysis)
    if maturity == "NOT_QUALIFIED":
        return _result(
            "NOT_QUALIFIED_ROUTE",
            "REGISTRY_NOT_QUALIFIED",
            f"{element} + {analysis} is explicitly not qualified.",
            element,
            analysis,
            material,
            route,
            maturity,
        )
    if route in {"modal_superposition", "modal_newmark"}:
        return _result(
            "EXPERIMENTAL_ROUTE",
            "EXPERIMENTAL_METHOD",
            f"{analysis}/{route} is a new method-specific experimental route.",
            element,
            analysis,
            material,
            route,
            "EXPERIMENTAL",
        )
    if route == "arc_length" or maturity == "EXPERIMENTAL" or maturity is None:
        reason = (
            "EXPERIMENTAL_ROUTE" if route == "arc_length" or maturity == "EXPERIMENTAL" else "NO_REGISTRY_COMBINATION"
        )
        return _result(
            "EXPERIMENTAL_ROUTE",
            reason,
            f"{element} + {analysis} is technically declared but remains experimental/bounded by its registry state.",
            element,
            analysis,
            material,
            route,
            maturity,
        )
    return _result(
        "SUPPORTED_ROUTE",
        "SUPPORTED_COMBINATION",
        f"{element} + {analysis} is declared and has an active bounded registry record.",
        element,
        analysis,
        material,
        route,
        maturity,
    )


def check_compatibility(
    element_family: str,
    analysis: str,
    material_model: str,
    *,
    formulation_or_route: str | None = None,
    load_categories: tuple[str, ...] = (),
    backend: str | None = None,
) -> CompatibilityResult:
    """Check one combination and return a deterministic structured outcome."""

    normalized_analysis = _normalize_analysis(analysis)
    normalized_material = _normalize_material(material_model)
    try:
        descriptor = get_element_descriptor(element_family)
    except KeyError:
        return _result(
            "UNSUPPORTED_ROUTE",
            "UNKNOWN_ELEMENT",
            f"Unknown element family {element_family!r}.",
            None,
            normalized_analysis,
            normalized_material,
            formulation_or_route,
        )
    if backend is not None and backend not in {"scipy_sparse", "scipy_dense", "auto"}:
        return _result(
            "UNSUPPORTED_ROUTE",
            "BACKEND_NOT_SUPPORTED",
            f"Backend {backend!r} is not declared for {descriptor.canonical_name}.",
            descriptor.canonical_name,
            normalized_analysis,
            normalized_material,
            formulation_or_route,
        )
    if backend not in {None, "auto"} and backend not in descriptor.backend_restrictions:
        return _result(
            "UNSUPPORTED_ROUTE",
            "BACKEND_NOT_SUPPORTED",
            f"Backend {backend!r} is not declared for {descriptor.canonical_name}.",
            descriptor.canonical_name,
            normalized_analysis,
            normalized_material,
            formulation_or_route,
        )
    result = _route_status(descriptor, normalized_analysis, normalized_material, formulation_or_route)
    if not result.ok:
        return result
    unsupported_loads = sorted(set(load_categories) - set(descriptor.supported_load_categories))
    if unsupported_loads:
        return _result(
            "UNSUPPORTED_ROUTE",
            "LOAD_NOT_SUPPORTED",
            f"{descriptor.canonical_name} does not declare load category/categories {unsupported_loads!r}.",
            descriptor.canonical_name,
            normalized_analysis,
            normalized_material,
            formulation_or_route,
            result.registry_maturity,
        )
    if "surface_traction_nodal" in load_categories and normalized_analysis != "linear_static":
        return _result(
            "UNSUPPORTED_ROUTE",
            "LOAD_NOT_SUPPORTED",
            "surface_traction_nodal requires linear_static analysis.",
            descriptor.canonical_name,
            normalized_analysis,
            normalized_material,
            formulation_or_route,
            result.registry_maturity,
        )
    return result


def get_maturity(element_family: str, analysis: str, material_model: str = "isotropic_3d") -> str | None:
    """Return registry qualification state without inferring it from code."""

    element = normalize_element_name(element_family)
    return _registry_maturity(element, _normalize_analysis(analysis))


def explain_compatibility(**kwargs: Any) -> dict[str, str | None]:
    return check_compatibility(**kwargs).as_dict()


def _load_categories(model: Any) -> tuple[str, ...]:
    categories: list[str] = ["nodal"] if getattr(model, "loads", []) else []
    for load in getattr(model, "distributed_loads", []):
        if isinstance(load, Quad8NodalTraction):
            continue  # Checked only against its target element.
        load_type = str(getattr(load, "type", "")).lower()
        categories.append("surface_traction" if load_type == "surface_traction" else load_type)
    if getattr(model, "contacts", []):
        categories.append("frictionless_contact")
    return tuple(dict.fromkeys(categories))


def preflight_model(model: Any) -> ModelCompatibilityReport:
    """Build a model report before any assembly or solver is entered."""
    from solveur.experimental.shells.model import reject_experimental_model

    reject_experimental_model(model)

    analysis_settings = getattr(model, "analysis", None)
    analysis = str(getattr(analysis_settings, "type", "linear_static"))
    method = str(getattr(analysis_settings, "method", ""))
    route = (
        "arc_length"
        if method == "arc_length"
        else "modal_superposition"
        if analysis == "harmonic_response" and method == "modal_superposition"
        else "modal_newmark"
        if analysis == "transient_dynamic" and method == "modal_newmark"
        else analysis
    )
    from solveur.core.analyses.mitc4_harmonic_exact import OPTION, witness_requested
    from solveur.core.errors import InputValidationError

    from solveur.core.model import uses_neo

    if uses_neo(getattr(model, "materials", {})):
        from solveur.core.analyses.neo_hookean import validate_neo

        law = "compressible_neo_hookean"
        try:
            validate_neo(model)
        except InputValidationError as exc:
            return ModelCompatibilityReport((_result(
                "UNSUPPORTED_ROUTE", "NEO_SCOPE", str(exc), None, analysis, law, route),))
        return ModelCompatibilityReport((_result(
            "EXPERIMENTAL_ROUTE", "NEO_EXPERIMENTAL", "Experimental compressible solids only.",
            model.elements[0].type, analysis, law, route, "EXPERIMENTAL"),))

    if OPTION in getattr(analysis_settings, "parameters", {}):
        try:
            witness_requested(model)
        except InputValidationError as exc:
            failure = _result("UNSUPPORTED_ROUTE", "MITC4_HARMONIC_EXACT_SCOPE", str(exc),
                              None, _normalize_analysis(analysis), None, route)
            return ModelCompatibilityReport((failure,))
    from solveur.core.analyses.navier_modal_exact import (
        OPTION as NAVIER_MODAL_OPTION,
        witness_requested as navier_modal_witness_requested,
    )

    if NAVIER_MODAL_OPTION in getattr(analysis_settings, "parameters", {}):
        try:
            navier_modal_witness_requested(model)
        except InputValidationError as exc:
            failure = _result(
                "UNSUPPORTED_ROUTE",
                "NAVIER_MODAL_EXACT_SCOPE",
                str(exc),
                None,
                _normalize_analysis(analysis),
                None,
                route,
            )
            return ModelCompatibilityReport((failure,))
    from solveur.mesh.wedge15 import require_model as require_prism_model

    if any(str(e.type).upper() == "WEDGE15" for e in getattr(model, "elements", [])):
        try:
            require_prism_model(model)
        except ValueError as exc:
            failure = _result("UNSUPPORTED_ROUTE", "WEDGE15_SCOPE", str(exc),
                              "WEDGE15", _normalize_analysis(analysis), None, route)
            return ModelCompatibilityReport((failure,))
        # The generic quality catalogue has no WEDGE15 metric. Avoid reporting an
        # empty VALID assessment. The dedicated mesh report contains its checks.
        loads = _load_categories(model)
        return ModelCompatibilityReport(tuple(
            check_compatibility(e.type, analysis, model.materials[e.material]["type"],
                                formulation_or_route=route, load_categories=loads)
            for e in model.elements
        ))
    loads = _load_categories(model)
    nodal_traction_targets = {
        load.element for load in getattr(model, "distributed_loads", []) if isinstance(load, Quad8NodalTraction)
    }
    results: list[CompatibilityResult] = []
    quality_report = assess_model(model)
    kinematics = str(getattr(analysis_settings, "parameters", {}).get("kinematics", "small_strain")).lower()
    expected_law = FINITE_SOLID_KINEMATICS.get(kinematics)
    for index, element in enumerate(getattr(model, "elements", [])):
        material_data = getattr(model, "materials", {}).get(element.material)
        if not isinstance(material_data, dict):
            results.append(
                _result(
                    "UNSUPPORTED_ROUTE",
                    "MATERIAL_REFERENCE_MISSING",
                    f"Material reference {element.material!r} is not defined.",
                    str(element.type).upper(),
                    _normalize_analysis(analysis),
                    None,
                    route,
                )
            )
            continue
        result = check_compatibility(
            element.type,
            analysis,
            str(material_data.get("type", "")),
            formulation_or_route=route,
            load_categories=(*loads, "surface_traction_nodal") if index in nodal_traction_targets else loads,
        )
        if result.ok and result.element_family in {"TET4", "TET10", "HEX8", "HEX20"}:
            if expected_law and result.analysis != "geometric_nonlinear_static" and (
                result.analysis != "nonlinear_static" or result.material_model != expected_law
            ):
                result = replace(
                    result, status="UNSUPPORTED_ROUTE", reason="INCOMPATIBLE_SOLID_KINEMATICS",
                    message=f"{kinematics} requires nonlinear_static and material type '{expected_law}'.",
                )
            elif result.analysis == "nonlinear_static" and material_data.get("orientation_field") is not None:
                result = replace(
                    result, status="UNSUPPORTED_ROUTE", reason="NONLINEAR_ORIENTATION_FIELD_UNSUPPORTED",
                    message="Nonlinear material-state initialization does not support a centroid orientation_field.",
                )
        results.append(result)
    if any(e.type == "HEX8_L1_EXPERIMENTAL" for e in getattr(model, "elements", [])):
        from solveur.experimental.j7_l1.scope import matches_witness

        if not matches_witness(model):
            results.append(
                _result(
                    "UNSUPPORTED_ROUTE",
                    "EXPERIMENTAL_SCOPE_UNSUPPORTED",
                    "HEX8_L1_EXPERIMENTAL requires the frozen J7 16x2x2 model, loads and direct options.",
                    "HEX8_L1_EXPERIMENTAL",
                    _normalize_analysis(analysis),
                    "isotropic_3d",
                    route,
                    "EXPERIMENTAL_NOT_QUALIFIED",
                )
            )
    eas_scope_errors = hex8_eas_scope_errors(model)
    if eas_scope_errors:
        results.append(
            _result(
                "UNSUPPORTED_ROUTE",
                "EXPERIMENTAL_SCOPE_UNSUPPORTED",
                " ".join(eas_scope_errors),
                "HEX8_EAS_EXPERIMENTAL",
                _normalize_analysis(analysis),
                "isotropic_3d",
                route,
                "EXPERIMENTAL_NOT_QUALIFIED",
            )
        )
    if not results and (getattr(model, "springs", []) or getattr(model, "concentrated_masses", [])):
        results.append(check_compatibility("DISCRETE", analysis, "discrete_linear", load_categories=loads))
    if not results:
        results.append(
            _result(
                "UNSUPPORTED_ROUTE",
                "NO_ELEMENTS_OR_ENTITIES",
                "Model has no compatible finite elements or discrete entities.",
                None,
                _normalize_analysis(analysis),
                None,
                route,
            )
        )
    if quality_report.classification == INVALID:
        for assessment in quality_report.elements:
            if assessment.classification != INVALID:
                continue
            results.append(
                _result(
                    "UNSUPPORTED_ROUTE",
                    "MESH_GEOMETRY_INVALID",
                    f"{assessment.element_family} element {assessment.element_id} failed mesh quality checks: "
                    f"{', '.join(assessment.fatal_findings)}.",
                    assessment.element_family,
                    _normalize_analysis(analysis),
                    None,
                    route,
                )
            )
    scope = None
    if all(result.status == "EXPERIMENTAL_ROUTE" for result in results):
        scope = (
            mitc3_public_scope(model)
            or mitc4_public_scope(model)
            or mitc3_modal_public_scope(model)
            or mitc3_newmark_public_scope(model)
            or mitc3_static_wp04_public_scope(model)
            or mitc4_static_wp04_public_scope(model)
            or shell_dynamic_public_scope(model)
        )
        if scope is not None:
            results = [
                replace(result, status="SUPPORTED_ROUTE", reason="OWNER_QUALIFIED_BOUNDED",
                        message=f"Owner accepted the frozen public witness {scope}.",
                        registry_maturity="QUALIFIED_BOUNDED")
                for result in results
            ]
    return ModelCompatibilityReport(tuple(results), quality_report, scope)
