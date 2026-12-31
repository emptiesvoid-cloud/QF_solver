"""Machine-readable requirement traceability and qualification readiness."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
from typing import TYPE_CHECKING, Any, cast

from solveur.core.errors import InputValidationError
from solveur.paths import PACKAGE_PARENT, project_path, project_resource_roots, project_root

if TYPE_CHECKING:
    from solveur.core.model import FiniteElementModel


PROJECT_ROOT = project_root()
DEFAULT_REGISTRY = project_path("qualification/requirements.json")
DEFAULT_FORMULA_REGISTRY = project_path("qualification/formulas.json")
REQUIRED_LINK_FIELDS = ("design", "code", "functions", "tests", "artifacts")
PATH_LINK_FIELDS = ("design", "code", "tests", "artifacts")
FORMULA_LINK_FIELDS = ("document", "section", "code", "functions", "tests", "reference_id", "reference")
MECHANICAL_PREFIXES = ("REQ-SOL-", "REQ-MOD-", "REQ-DYN-", "REQ-HAR-", "REQ-NL-", "REQ-COMP-")


def _declared_scope_names(path: Path = DEFAULT_REGISTRY) -> tuple[str, ...]:
    """Read CLI scope choices from the controlled registry, not a duplicate list."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return ()
    scopes = data.get("scopes", {}) if isinstance(data, dict) else {}
    return tuple(sorted(str(name) for name in scopes if isinstance(name, str)))


QUALIFICATION_SCOPES = _declared_scope_names()


@dataclass(frozen=True)
class ReadinessCheck:
    """One traceability readiness check."""

    identifier: str
    status: str
    detail: str

    def to_dict(self) -> dict[str, str]:
        return {"id": self.identifier, "status": self.status, "detail": self.detail}


@dataclass(frozen=True)
class QualificationReadiness:
    """Readiness verdict for one declared qualification scope."""

    status: str
    scope: str
    scope_status: str
    requirement_count: int
    covered_requirement_count: int
    formula_count: int
    covered_formula_count: int
    orphan_requirements: tuple[str, ...]
    orphan_formulas: tuple[str, ...]
    missing_paths: tuple[str, ...]
    missing_independent_references: tuple[str, ...]
    artifact_aliases_used: tuple[str, ...]
    formula_issues: tuple[str, ...]
    checks: tuple[ReadinessCheck, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "status": self.status,
            "scope": self.scope,
            "scope_status": self.scope_status,
            "requirement_count": self.requirement_count,
            "covered_requirement_count": self.covered_requirement_count,
            "formula_count": self.formula_count,
            "covered_formula_count": self.covered_formula_count,
            "orphan_requirements": list(self.orphan_requirements),
            "orphan_formulas": list(self.orphan_formulas),
            "missing_paths": list(self.missing_paths),
            "missing_independent_references": list(self.missing_independent_references),
            "artifact_aliases_used": list(self.artifact_aliases_used),
            "formula_issues": list(self.formula_issues),
            "checks": [check.to_dict() for check in self.checks],
        }


@dataclass(frozen=True)
class FormulaTraceability:
    """Coverage report for controlled mechanical formulas."""

    status: str
    requested_count: int
    covered_count: int
    orphan_formulas: tuple[str, ...]
    issues: tuple[str, ...]
    checks: tuple[ReadinessCheck, ...]


class FormulaRegistry:
    """Validate formula-to-document, code, test and reference links."""

    def __init__(self, path: str | Path = DEFAULT_FORMULA_REGISTRY) -> None:
        self.path = Path(path)
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise InputValidationError(f"Cannot load formula registry {self.path}: {exc}") from exc
        if not isinstance(data, dict) or int(data.get("schema_version", 0)) != 1:
            raise InputValidationError("Formula registry schema_version must be 1.")
        records = data.get("formulas")
        if not isinstance(records, list):
            raise InputValidationError("Formula registry must contain a formula list.")
        self.formulas = {
            str(item.get("id", "")): item
            for item in records
            if isinstance(item, dict) and item.get("id")
        }
        if len(self.formulas) != len(records):
            raise InputValidationError("Formula registry contains an invalid or duplicate formula id.")

    def validate(self, identifiers: list[str], requirement_ids: set[str]) -> FormulaTraceability:
        checks: list[ReadinessCheck] = []
        orphans: list[str] = []
        issues: list[str] = []
        covered = 0
        roots = project_resource_roots()
        for identifier in identifiers:
            record = self.formulas.get(identifier)
            if record is None:
                orphans.append(identifier)
                checks.append(ReadinessCheck(f"FORMULA-{identifier}", "FAIL", "formula record missing"))
                continue
            record_issues = self._record_issues(record, requirement_ids, roots)
            if record_issues:
                issues.extend(f"{identifier}:{issue}" for issue in record_issues)
                checks.append(ReadinessCheck(f"FORMULA-{identifier}", "FAIL", "; ".join(record_issues)))
            else:
                covered += 1
                checks.append(
                    ReadinessCheck(
                        f"FORMULA-{identifier}",
                        "PASS",
                        "document/code/function/test/reference links verified",
                    )
                )
        status = "PASS" if not orphans and not issues else "FAIL"
        return FormulaTraceability(
            status=status,
            requested_count=len(identifiers),
            covered_count=covered,
            orphan_formulas=tuple(sorted(set(orphans))),
            issues=tuple(sorted(set(issues))),
            checks=tuple(checks),
        )

    @staticmethod
    def _record_issues(
        record: dict[str, object], requirement_ids: set[str], roots: tuple[Path, ...] | None = None
    ) -> list[str]:
        issues = [f"missing {field}" for field in FORMULA_LINK_FIELDS if not record.get(field)]
        requirement = str(record.get("requirement", ""))
        if requirement not in requirement_ids:
            issues.append(f"unknown requirement {requirement!r}")
        document = _resolve_link(str(record.get("document", "")), roots)
        if document is None:
            issues.append(f"missing document {record.get('document')!r}")
        elif str(record.get("section", "")) not in document.read_text(encoding="utf-8"):
            issues.append(f"missing section {record.get('section')!r}")
        code_paths = [_resolve_link(str(path), roots) for path in _as_list(record.get("code"))]
        test_paths = [_resolve_link(str(path), roots) for path in _as_list(record.get("tests"))]
        if any(path is None for path in code_paths):
            issues.append("missing code path")
        if any(path is None for path in test_paths):
            issues.append("missing test path")
        code_text = "\n".join(path.read_text(encoding="utf-8") for path in code_paths if path is not None)
        for symbol in _as_list(record.get("functions")):
            name = str(symbol).rsplit(".", 1)[-1]
            if not re.search(rf"\bdef\s+{re.escape(name)}\s*\(", code_text):
                issues.append(f"missing function {symbol}")
        reference = _resolve_link(str(record.get("reference", "")).split("#", 1)[0], roots)
        if reference is None:
            issues.append(f"missing reference {record.get('reference')!r}")
        elif str(record.get("reference_id", "")) not in reference.read_text(encoding="utf-8"):
            issues.append(f"missing reference id {record.get('reference_id')!r}")
        return issues


class QualificationRegistry:
    """Load and evaluate the controlled requirement registry."""

    def __init__(self, path: str | Path = DEFAULT_REGISTRY, formula_path: str | Path | None = None) -> None:
        self.path = Path(path)
        self.formula_path = Path(formula_path) if formula_path is not None else self.path.with_name("formulas.json")
        try:
            self.data = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise InputValidationError(f"Cannot load qualification registry {self.path}: {exc}") from exc
        self.requirements = {
            str(item.get("id", "")): item
            for item in self.data.get("requirements", [])
            if isinstance(item, dict) and item.get("id")
        }
        self.artifact_aliases = self._load_artifact_aliases()

    def _load_artifact_aliases(self) -> dict[str, str]:
        """Load optional controlled copies for historical artifact paths."""
        declaration = self.data.get("artifact_aliases", {})
        if not isinstance(declaration, dict):
            return {}
        inline = declaration.get("aliases", {})
        aliases: dict[str, str] = {}
        if isinstance(inline, dict):
            aliases.update({str(source): str(target) for source, target in inline.items() if source and target})
        path_value = declaration.get("path")
        if path_value:
            path = _resolve_registry_path(str(path_value), self.path)
            if not path.is_file():
                # The alias archive is generated after the source registry is
                # edited.  Keep ordinary readiness usable during that short
                # transition; unresolved historical paths remain failures.
                return aliases
            try:
                payload = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError) as exc:
                raise InputValidationError(f"Cannot load artifact alias registry {path}: {exc}") from exc
            if not isinstance(payload, dict) or not isinstance(payload.get("aliases"), dict):
                raise InputValidationError("Artifact alias registry must contain an aliases object.")
            aliases.update({str(source): str(target) for source, target in payload["aliases"].items() if source and target})
        return aliases

    @property
    def scopes(self) -> tuple[str, ...]:
        return tuple(sorted(self.data.get("scopes", {})))

    def readiness(self, scope: str) -> QualificationReadiness:
        scopes = self.data.get("scopes", {})
        if scope not in scopes:
            allowed = ", ".join(self.scopes)
            raise InputValidationError(f"Unknown qualification scope {scope!r}; allowed: {allowed}.")
        roots = project_resource_roots()
        scope_data = scopes[scope]
        scope_status = str(scope_data.get("status", "development"))
        identifiers = [str(value) for value in scope_data.get("requirements", [])]
        checks: list[ReadinessCheck] = []
        orphans: list[str] = []
        missing_paths: list[str] = []
        artifact_aliases_used: list[str] = []
        missing_references: list[str] = []
        formula_identifiers: list[str] = []

        checks.append(
            ReadinessCheck(
                "SCOPE-CANDIDATE",
                "PASS" if scope_status in {"candidate", "qualified"} else "FAIL",
                f"scope_status={scope_status}",
            )
        )
        for identifier in identifiers:
            requirement = self.requirements.get(identifier)
            if requirement is None:
                orphans.append(identifier)
                checks.append(ReadinessCheck(f"REQ-{identifier}", "FAIL", "requirement record missing"))
                continue
            missing_fields = [field for field in REQUIRED_LINK_FIELDS if not requirement.get(field)]
            if missing_fields:
                orphans.append(identifier)
                checks.append(
                    ReadinessCheck(f"REQ-{identifier}", "FAIL", "missing links: " + ", ".join(missing_fields))
                )
            else:
                checks.append(
                    ReadinessCheck(
                        f"REQ-{identifier}",
                        "PASS",
                        "design/code/function/test/artifact links present",
                    )
                )
            for field in PATH_LINK_FIELDS:
                for relative in requirement.get(field, []):
                    relative_path = str(relative)
                    if field == "artifacts":
                        exists, alias = self._artifact_path_exists(relative_path, roots)
                        if alias is not None:
                            artifact_aliases_used.append(f"{relative_path}->{alias}")
                    else:
                        exists = _linked_path(relative_path, roots).exists()
                    if not exists:
                        missing_paths.append(f"{identifier}:{field}:{relative}")
            if identifier.startswith(MECHANICAL_PREFIXES) and not requirement.get("independent_references"):
                missing_references.append(identifier)
            formula_identifiers.extend(str(value) for value in requirement.get("formulas", []))

        formula_report = FormulaTraceability("PASS", 0, 0, (), (), ())
        if formula_identifiers:
            formula_report = FormulaRegistry(self.formula_path).validate(
                formula_identifiers,
                set(identifiers),
            )
            checks.extend(formula_report.checks)

        checks.append(
            ReadinessCheck(
                "TRACE-PATHS",
                "PASS" if not missing_paths else "FAIL",
                (
                    "all linked paths exist"
                    if not artifact_aliases_used
                    else f"all linked paths exist ({len(artifact_aliases_used)} via controlled artifact alias(es))"
                )
                if not missing_paths
                else f"{len(missing_paths)} linked path(s) missing",
            )
        )
        checks.append(
            ReadinessCheck(
                "MECHANICAL-REFERENCES",
                "PASS" if not missing_references else "FAIL",
                "independent references declared"
                if not missing_references
                else "missing for: " + ", ".join(missing_references),
            )
        )
        failures = any(item.status == "FAIL" for item in checks)
        covered = len(identifiers) - len(set(orphans))
        return QualificationReadiness(
            status="FAIL" if failures else "PASS",
            scope=scope,
            scope_status=scope_status,
            requirement_count=len(identifiers),
            covered_requirement_count=covered,
            formula_count=formula_report.requested_count,
            covered_formula_count=formula_report.covered_count,
            orphan_requirements=tuple(sorted(set(orphans))),
            orphan_formulas=formula_report.orphan_formulas,
            missing_paths=tuple(sorted(set(missing_paths))),
            missing_independent_references=tuple(sorted(set(missing_references))),
            artifact_aliases_used=tuple(sorted(set(artifact_aliases_used))),
            formula_issues=formula_report.issues,
            checks=tuple(checks),
        )

    def _artifact_path_exists(self, relative: str, roots: tuple[Path, ...]) -> tuple[bool, str | None]:
        direct = project_path(relative, roots=roots)
        if direct.exists():
            return True, None
        target = self.artifact_aliases.get(relative)
        if not target:
            return False, None
        resolved = _resolve_registry_path(target, self.path)
        return resolved.exists(), target if resolved.exists() else None


def qualification_readiness(scope: str, registry_path: str | Path = DEFAULT_REGISTRY) -> QualificationReadiness:
    """Evaluate one controlled qualification scope."""
    return QualificationRegistry(registry_path).readiness(scope)


def scope_for_model(model: object) -> str | None:
    """Map a standard model to its declared progressive qualification scope."""
    analysis = str(getattr(getattr(model, "analysis", None), "type", ""))
    elements = list(getattr(model, "elements", []))
    element_types = {str(getattr(element, "type", "")) for element in elements}
    materials = getattr(model, "materials", {})
    material_types = {
        str(materials.get(str(getattr(element, "material", "")), {}).get("type", ""))
        for element in elements
        if isinstance(materials, dict) and str(getattr(element, "material", "")) in materials
    }
    if "compressible_neo_hookean" in material_types:
        return None
    isotropic_shell_scope = not material_types or material_types == {"shell_isotropic"}
    if analysis == "nonlinear_static":
        return "material-nonlinear"
    if analysis == "geometric_nonlinear_static" and element_types == {"TET4"}:
        return "tet4-total-lagrangian-structural-v2"
    if analysis == "modal" and element_types == {"MITC4"} and isotropic_shell_scope:
        return "mitc4-modal"
    if analysis == "transient_dynamic" and element_types == {"MITC4"} and isotropic_shell_scope:
        return "mitc4-transient-dynamic"
    if analysis == "harmonic_response" and element_types == {"MITC4"} and isotropic_shell_scope:
        return "mitc4-harmonic-response"
    if analysis == "modal" and element_types == {"MITC3"} and isotropic_shell_scope:
        return "mitc3-modal"
    if analysis == "transient_dynamic" and element_types == {"MITC3"} and isotropic_shell_scope:
        return "mitc3-transient-dynamic"
    if analysis == "harmonic_response" and element_types == {"MITC3"} and isotropic_shell_scope:
        return "mitc3-harmonic-response"
    if analysis == "modal" and element_types == {"TET4"}:
        return "tet4-modal"
    if analysis == "transient_dynamic" and element_types == {"TET4"}:
        return "tet4-transient-dynamic"
    if analysis == "harmonic_response" and element_types == {"TET4"}:
        return "tet4-harmonic-response"
    if analysis == "modal" and element_types == {"TET10"}:
        return "tet10-modal"
    if analysis == "transient_dynamic" and element_types == {"TET10"}:
        return "tet10-transient-dynamic"
    if analysis == "harmonic_response" and element_types == {"TET10"}:
        return "tet10-harmonic-response"
    if analysis in {"modal", "transient_dynamic", "harmonic_response"} and element_types == {"BEAM2"}:
        return "beam2-linear-dynamics"
    if (
        analysis in {"modal", "transient_dynamic", "harmonic_response"}
        and not element_types
        and (bool(getattr(model, "springs", None)) or bool(getattr(model, "concentrated_masses", None)))
    ):
        return "discrete-linear-dynamics"
    if analysis in {"modal", "transient_dynamic", "harmonic_response"}:
        return "linear-dynamics"
    if analysis == "linear_static" and element_types == {"TET4"}:
        return "tet4-linear-static"
    if analysis == "linear_static" and element_types == {"BEAM2"}:
        return "beam2-linear-static"
    if analysis == "linear_static" and element_types == {"TET10"}:
        return "tet10-linear-static"
    if analysis == "linear_static" and element_types == {"HEX20"} and _is_hex20_regular_l2(model):
        return "hex20-regular-l2"
    if analysis == "linear_static" and element_types == {"MITC4"} and isotropic_shell_scope:
        return "mitc4-linear-static"
    if analysis == "linear_static" and element_types == {"MITC3"}:
        if material_types == {"shell_laminate"}:
            return "mitc3-laminate-static"
        if isotropic_shell_scope:
            return "mitc3-linear-static"
    return None


def _is_hex20_regular_l2(model: object) -> bool:
    """Bind this candidate scope to the exact manufactured regular L2 model."""
    if getattr(model, "node_count", None) != 785 or len(cast("FiniteElementModel", model).elements) != 128:
        return False
    from solveur.io.model_writer import model_to_dict

    try:
        payload = model_to_dict(cast("FiniteElementModel", model))
        payload.pop("verification_profile")
        serialized = json.dumps(payload, sort_keys=True, separators=(",", ":"), allow_nan=False)
    except (AttributeError, TypeError, ValueError):
        return False
    return sha256(serialized.encode("utf-8")).hexdigest() == (
        "c3a8b0ee8a20db6e7ac1f05692fdb79047315189706f03729cc05ac800b35301"
    )


def model_traceability_summary(model: object) -> dict[str, Any]:
    """Return compact evidence metadata for the model's declared scope."""
    from solveur.compatibility.mitc3_modal_public_scope import mitc3_modal_public_scope
    from solveur.compatibility.mitc3_newmark_public_scope import mitc3_newmark_public_scope
    from solveur.compatibility.mitc3_static_wp04_public_scope import mitc3_static_wp04_public_scope
    from solveur.compatibility.mitc4_static_wp04_public_scope import mitc4_static_wp04_public_scope
    from solveur.compatibility.shell_dynamic_public_scope import shell_dynamic_public_scope

    bounded_scope = (
        mitc3_modal_public_scope(model)
        or mitc3_newmark_public_scope(model)
        or mitc3_static_wp04_public_scope(model)
        or mitc4_static_wp04_public_scope(model)
        or shell_dynamic_public_scope(model)
    )
    if bounded_scope is not None:
        return {"status": "PASS", "scope": bounded_scope, "scope_status": "QUALIFIED_BOUNDED"}
    scope = scope_for_model(model)
    if scope is None:
        return {
            "status": "FAIL",
            "scope": "unscoped",
            "reason": "No progressive qualification scope covers this feature combination.",
        }
    report = qualification_readiness(scope)
    return {
        "status": report.status,
        "scope": report.scope,
        "scope_status": report.scope_status,
        "requirement_count": report.requirement_count,
        "covered_requirement_count": report.covered_requirement_count,
        "formula_count": report.formula_count,
        "covered_formula_count": report.covered_formula_count,
        "orphan_requirements": list(report.orphan_requirements),
        "orphan_formulas": list(report.orphan_formulas),
    }


def _linked_path(relative: str, roots: tuple[Path, ...] | None = None) -> Path:
    """Resolve source links to the corresponding module in an installed wheel."""
    candidate = project_path(relative, roots=roots)
    parts = Path(relative).parts
    if not candidate.exists() and parts[:2] == ("src", "solveur") and ".." not in parts:
        return PACKAGE_PARENT.joinpath(*parts[1:])
    return candidate


def _resolve_registry_path(relative: str, registry_path: Path) -> Path:
    """Resolve a project-relative or test-registry-relative artifact path."""
    candidate = Path(relative)
    if candidate.is_absolute():
        return candidate
    project_candidate = project_path(relative)
    root_relative = candidate.parts and candidate.parts[0] in {
        "docs",
        "examples",
        "output",
        "qualification",
        "results",
        "scripts",
        "src",
        "tests",
    }
    if project_candidate.exists() or root_relative:
        return project_candidate
    return (registry_path.parent / candidate).resolve()


def _resolve_link(relative: str, roots: tuple[Path, ...] | None = None) -> Path | None:
    candidate = _linked_path(relative, roots)
    return candidate if candidate.is_file() else None


def _as_list(value: object) -> list[object]:
    return list(value) if isinstance(value, list) else []
