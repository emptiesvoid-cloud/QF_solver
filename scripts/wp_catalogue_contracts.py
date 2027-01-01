"""Prospective bindings for two immutable 0.2.7 catalogues.

Only the original declarations are accepted. A declaration is never an
executor status. Historical records and the general V&V reader stay unchanged.
"""

from __future__ import annotations

import hashlib
from importlib.metadata import version
from pathlib import Path
import platform

from solveur.verification.v2 import (
    InputFileIdentity,
    VnvCase,
    VnvSchemaError,
    load_json_strict,
    validate_case,
)


ROOT = Path(__file__).resolve().parents[1]
WP07 = ROOT / "qualification/0_2_7/vnv_v2/wp07_cases.json"
WP13 = ROOT / "qualification/0_2_7/golden/cases.json"
_CATALOGUES = {
    WP07: ("5c870902b5120363143645c99fa2cbae68513ce417bf28654a0e4565858c0e90",
           "predeclared", "run_wedge6_wp07.py"),
    WP13: ("85e5db562fe615ff626c0a701a5c2316aa25525318b2f5d8d67756571fc9b2d8",
           "predeclared_before_replay", "run_wp13_golden.py"),
}
_REFUSALS = {
    "WP07-JACOBIAN-TERRA-ADVERSARIAL": ("geometry", "WEDGE6_JACOBIAN_ORIENTATION_INVALID"),
    "WP13-PREFLIGHT-UNKNOWN-ELEMENT": ("descriptor_preflight", "UNKNOWN_ELEMENT"),
}
_J2_REFERENCE = ROOT / "qualification/vnv/references/abaqus_j2_uniaxial_2024.json"


def _file(path: Path, role: str) -> dict:
    return InputFileIdentity.from_bytes(
        logical_role=role, logical_id=path.relative_to(ROOT).as_posix(), content=path.read_bytes(),
        provenance="REPOSITORY", availability_status="AVAILABLE_AND_REPRODUCIBLE",
    ).to_dict()


def bound_cases(path: Path, *, archive_double: bool = False) -> tuple[VnvCase, ...]:
    """Bind the old scalar comparisons to current fixture code before execution."""
    digest, declaration, script = _CATALOGUES[path]
    original = path.read_bytes()
    if hashlib.sha256(original).hexdigest() != digest:
        raise VnvSchemaError("Unreviewed WP catalogue bytes.")
    cases = load_json_strict(path)
    if path.read_bytes() != original:
        raise VnvSchemaError("Changed WP catalogue.")
    reference = _file(path, "predeclared_oracles")
    if reference["sha256"] != digest:
        raise VnvSchemaError("Oracle identity mismatch.")
    generator = _file(ROOT / "scripts" / script, "fixture_generator")
    mode = "archive_double" if archive_double else "native"
    result = []
    for row in cases:
        case = validate_case(row)
        oracle = row["oracle"]
        provenance = oracle["provenance"]
        if case.schema_version != 1 or provenance.pop("status") != declaration:
            raise VnvSchemaError("Unexpected historical declaration.")
        provenance["declaration_status"] = declaration
        row["schema_version"] = 2
        row["provenance"]["observation_origin"] = mode
        row["provenance"]["observable_units"] = {case.oracle.observable: case.oracle.unit}
        if case.case_id in _REFUSALS:
            stage, code = _REFUSALS[case.case_id]
            if case.expected_failure != code or case.oracle.expected != code:
                raise VnvSchemaError("Refusal is inconsistent with the original expectation.")
            row["expected_failure"] = {
                "expected_stage": stage,
                "expected_error_type": "solveur.verification.v2.runner.VnvExecutionError",
                "expected_reason": code,
                "expected_error_code": code,
            }
        j2 = case.analysis == "material_point"
        references = [reference]
        if j2 and _J2_REFERENCE.is_file():
            references.append(_file(_J2_REFERENCE, "optional_external_comparison"))
        fixture = {"generator": script, "case": case.case_id, "fixture": case.model_input}
        metrics = {"scalar": case.oracle.observable, "unit": case.oracle.unit,
                   "fixture_units": "MPa, strain" if j2 else "m, N, s, kg"}
        if case.case_id == "WP07-K-SYMMETRY":
            # The historical implementation compared the numerator directly.
            # Keep that guarantee on this exact SI fixture, independently of
            # the dimensionless comparison requested by the declared oracle.
            metrics.update(normalization="max(abs(K-K.T))/max(abs(K))",
                           historical_max_skew_N_per_m=case.oracle.tolerance)
        row["execution_identity"] = {
            "case_contract_version": "wp-scalar/2", "units_resolved": True,
            "input_files": [generator], "reference_files": references,
            "mesh": {} if j2 else fixture, "material_data": {"model": case.material, "source": script},
            "boundary_conditions": {} if j2 else fixture, "loads": fixture,
            "solver_configuration": {"analysis": case.analysis, "route": case.route},
            "resolved_overrides": {"observation_origin": mode},
            "reference_identity": {"catalogue": digest, "case": case.case_id},
            "tolerance_policy": {"declared_by": digest},
            "metric_definitions": metrics,
            "software_versions": {name: version(name) for name in ("numpy", "scipy")},
            "numerical_environment": {"python": platform.python_version(), "system": platform.system()},
            "rotation_configuration": {},
        }
        result.append(validate_case(row))
    return tuple(result)
