"""Deterministic execution and evidence handling for V&V v2 cases."""

from __future__ import annotations

from copy import deepcopy
from dataclasses import MISSING, asdict, dataclass, fields as dataclass_fields
from decimal import Decimal, InvalidOperation
from datetime import datetime, timezone
from fractions import Fraction
import json
import math
from pathlib import Path
import platform
import re
from time import perf_counter
from typing import Any, Callable, Mapping

from solveur.core.evidence_status import STATUS_FIELDS
from solveur.io.manifest import content_digest
from solveur.verification.v2.execution_identity import ExecutionIdentity, ExecutionIdentityError
from solveur.verification.v2.schema import (
    CASE_SCHEMA_VERSION,
    ExpectedFailureContract,
    VnvCase,
    VnvSchemaError,
    VERDICTS,
    _finite_number,
    _mapping,
)


def _canonical(value: Any) -> Any:
    if isinstance(value, Mapping):
        result = {str(key): _canonical(value[key]) for key in sorted(value, key=str)}
        if len(result) != len(value):
            raise ValueError("Ambiguous V&V keys after JSON conversion.")
        return result
    if isinstance(value, (list, tuple)):
        return [_canonical(item) for item in value]
    if isinstance(value, float):
        if not math.isfinite(value):
            raise ValueError("Canonical V&V data cannot contain non-finite floats.")
        return value
    if isinstance(value, Path):
        return value.as_posix()
    return value


def canonical_json_bytes(value: Any) -> bytes:
    """Serialize JSON-compatible data with stable ordering and UTF-8 bytes."""

    return (json.dumps(_canonical(value), ensure_ascii=True, sort_keys=True, separators=(",", ":")) + "\n").encode("utf-8")


def _digest(value: Any) -> str:
    return content_digest(canonical_json_bytes(value))


canonical_sha256 = _digest


class ExternalUnavailableError(RuntimeError):
    """Raised by an executor when an external oracle cannot be run."""


class ResourceLimitedError(RuntimeError):
    """Raised by an executor when declared resources prevent completion."""


class DuplicateJsonKeyError(ValueError):
    """Raised when a machine-readable contract contains a duplicate key."""


class VnvExecutionError(RuntimeError):
    """Structured executor error that can satisfy an exact schema-2 expectation."""

    def __init__(self, *, stage: str, reason: str, error_code: str | None = None) -> None:
        super().__init__(reason)
        self.stage = stage
        self.reason = reason
        self.error_code = error_code


@dataclass(frozen=True)
class ExecutionOutput:
    """Solver-independent observations returned by a case executor."""

    observables: dict[str, Any]
    runtime_seconds: float = 0.0
    peak_memory_mb: float | None = None
    artifacts: dict[str, str] | None = None
    provenance: dict[str, Any] | None = None
    units: dict[str, str] | None = None


@dataclass(frozen=True)
class VnvEvidence:
    """Machine-readable evidence record emitted for one execution."""

    case_id: str
    requirement_id: str
    source_sha: str
    input_digest: str
    result_digest: str
    timestamp: str
    environment: dict[str, Any]
    observables: dict[str, Any]
    oracle: dict[str, Any]
    tolerance: float
    verdict: str
    failure_reason: str | None
    runtime_seconds: float
    peak_memory_mb: float | None
    provenance: dict[str, Any]
    artifact_classification: str
    execution_key: str | None = None
    identity_schema_version: int | None = None

    def __post_init__(self) -> None:
        if self.verdict not in VERDICTS:
            raise ValueError(f"Invalid V&V verdict {self.verdict!r}.")
        if self.execution_key is not None and not re.fullmatch(r"[0-9a-f]{64}", self.execution_key):
            raise ValueError("execution_key must be a lowercase SHA-256 digest.")
        if (self.execution_key is None) != (self.identity_schema_version is None):
            raise ValueError("execution_key and identity_schema_version must be present together.")

    def to_dict(self) -> dict[str, Any]:
        result = asdict(self)
        if self.execution_key is None:
            result.pop("execution_key")
            result.pop("identity_schema_version")
        return result


Executor = Callable[[VnvCase], ExecutionOutput | Mapping[str, Any]]


def _case_execution_identity(case: VnvCase, source_sha: str) -> ExecutionIdentity | None:
    if case.schema_version != CASE_SCHEMA_VERSION:
        return None
    supplemental = case.execution_identity
    if supplemental is None:
        raise VnvSchemaError("Schema-2 case has no execution identity block.")
    expected_failure = case.expected_failure
    if isinstance(expected_failure, ExpectedFailureContract):
        expected_failure_value: Any = expected_failure.to_dict()
    else:
        expected_failure_value = expected_failure
    payload = {
        "schema_version": 1,
        "source_sha": source_sha,
        "case_contract_version": supplemental["case_contract_version"],
        "units_resolved": supplemental["units_resolved"],
        "case_definition": {
            "case_id": case.case_id,
            "requirement_id": case.requirement_id,
            "capability_refs": list(case.capability_refs),
            "element": case.element,
            "analysis": case.analysis,
            "material": case.material,
            "route": case.route,
            "observables": list(case.observables),
            "expected_failure": expected_failure_value,
            "execution_tier": case.execution_tier,
        },
        "model_input": case.model_input,
        "input_files": supplemental["input_files"],
        "mesh": supplemental["mesh"],
        "material_data": supplemental["material_data"],
        "boundary_conditions": supplemental["boundary_conditions"],
        "loads": supplemental["loads"],
        "solver_configuration": supplemental["solver_configuration"],
        "resolved_overrides": supplemental["resolved_overrides"],
        "reference_identity": {
            "declared": supplemental["reference_identity"],
            "oracle": case.oracle.to_dict(),
        },
        "reference_files": supplemental["reference_files"],
        "tolerance_policy": {
            "declared": supplemental["tolerance_policy"],
            "case_tolerance": case.tolerance,
            "oracle_tolerance": case.oracle.tolerance,
            "comparison_rule": case.oracle.comparison_rule,
        },
        "metric_definitions": {
            "declared": supplemental["metric_definitions"],
            "observables": list(case.observables),
        },
        "software_versions": supplemental["software_versions"],
        "numerical_environment": supplemental["numerical_environment"],
        "rotation_configuration": supplemental["rotation_configuration"],
    }
    try:
        return ExecutionIdentity.from_dict(payload)
    except (ExecutionIdentityError, TypeError) as exc:
        raise VnvSchemaError(f"Cannot build schema-2 execution identity: {exc}") from exc


def _matches_expected_failure(expected: ExpectedFailureContract, exc: Exception) -> bool:
    actual_type = f"{type(exc).__module__}.{type(exc).__qualname__}"
    actual_stage = getattr(exc, "stage", None)
    actual_reason = getattr(exc, "reason", str(exc))
    actual_code = getattr(exc, "error_code", None)
    if actual_type != expected.expected_error_type or actual_stage != expected.expected_stage:
        return False
    if actual_reason != expected.expected_reason:
        return False
    if expected.expected_error_code is not None and actual_code != expected.expected_error_code:
        return False
    if expected.optional_message_pattern is not None:
        if re.search(expected.optional_message_pattern, str(exc)) is None:
            return False
    return True


def validate_case(data: VnvCase | Mapping[str, Any]) -> VnvCase:
    if not isinstance(data, VnvCase):
        return VnvCase.from_dict(data)
    # asdict() reconstructs dictionaries recursively, so a custom producer
    # mapping could have silently overwritten a repeated key before validation.
    raw = vars(data).copy()
    raw["oracle"] = vars(data.oracle)
    if isinstance(data.expected_failure, ExpectedFailureContract):
        raw["expected_failure"] = vars(data.expected_failure)
    for name in ("capability_refs", "observables"):
        if isinstance(raw[name], tuple):
            raw[name] = list(raw[name])
    if data.execution_identity is None:
        raw.pop("execution_identity", None)
    return VnvCase.from_dict(raw)


def _default_environment() -> dict[str, str]:
    return {
        "python": platform.python_version(),
        "platform": platform.platform(),
        "implementation": platform.python_implementation(),
    }


def _labels(value: Any, name: str) -> dict[str, str]:
    labels = _mapping(value, name)
    for key, label in labels.items():
        if not isinstance(label, str) or not label.strip():
            raise VnvSchemaError(f"Expected nonempty text in {name}.{key}.")
    return labels


def _provenance(value: Any) -> dict[str, Any]:
    fields = _mapping(value, "provenance")
    for key in ("observable_units", "artifacts"):
        if key in fields:
            fields[key] = _labels(fields[key], key)
    return fields


def _measurement(value: Any, name: str) -> float:
    number = _finite_number(value, name)
    if number < 0:
        raise VnvSchemaError(f"Negative execution measurement {name!r}.")
    return number


def _coerce_output(value: ExecutionOutput | Mapping[str, Any]) -> ExecutionOutput:
    # Preserve the typed optional defaults. In a dictionary a supplied block
    # must be an object, including empty blocks. Never call dict on pairs.
    if isinstance(value, ExecutionOutput):
        fields = {item.name: getattr(value, item.name) for item in dataclass_fields(value)}
        for name in ("artifacts", "provenance", "units"):
            if fields[name] is None:
                del fields[name]
    else:
        fields = _mapping(value, "executor output")
    _require_complete(fields)
    allowed = set(ExecutionOutput.__dataclass_fields__) | set(STATUS_FIELDS) | {"warnings", "errors"}
    extra = set(fields) - allowed
    if extra:
        raise VnvSchemaError(f"Unknown executor fields: {sorted(extra)}.")
    peak = fields.get("peak_memory_mb")
    return ExecutionOutput(
        observables=_mapping(fields.get("observables"), "observables"),
        runtime_seconds=_measurement(fields.get("runtime_seconds", 0.0), "runtime_seconds"),
        peak_memory_mb=None if peak is None else _measurement(peak, "peak_memory_mb"),
        artifacts=_labels(fields["artifacts"], "artifacts") if "artifacts" in fields else None,
        provenance=_provenance(fields["provenance"]) if "provenance" in fields else None,
        units=_labels(fields["units"], "units") if "units" in fields else None,
    )


def _require_complete(record: Mapping[str, Any]) -> None:
    if record.get("errors") or record.get("warnings"):
        raise VnvSchemaError("Scalar evidence contains unresolved diagnostics.")
    for key in STATUS_FIELDS:
        if key in record and record[key] not in ("PASS", "COMPLETED", "SUCCESS"):
            raise VnvSchemaError(f"Unsuccessful or unresolved executor field {key!r}.")


def _numeric(value: Any) -> bool:
    return type(value) is int or (type(value) is float and math.isfinite(value))


def _require_executable(case: VnvCase) -> None:
    """A readable historical catalogue may describe a different, composite executor."""
    oracle = case.oracle
    if len(set(case.observables)) != len(case.observables):
        raise VnvSchemaError("Duplicate observable in the V&V contract.")
    if case.tolerance != oracle.tolerance:
        raise VnvSchemaError("The case and scalar oracle must declare the same tolerance.")
    for declaration in (case.provenance, oracle.provenance):
        source = _provenance(declaration)
        _require_complete(source)
        if "observable_units" in source and source["observable_units"].get(oracle.observable) != oracle.unit:
            raise VnvSchemaError("Provenance contradicts the oracle unit.")
    if str(oracle.provenance.get("verification", "")).strip().lower() == "unverified":
        raise VnvSchemaError("An explicitly unverified oracle cannot support a scalar verdict.")
    if case.expected_failure is not None:
        return
    if oracle.observable not in case.observables:
        raise VnvSchemaError("Scalar oracle must target a declared observable.")
    if oracle.comparison_rule not in {"present", "exact", "absolute", "relative"}:
        raise VnvSchemaError("Unknown comparison rule.")
    if oracle.comparison_rule != "present" and oracle.expected is None:
        raise VnvSchemaError("A comparison requires a non-null oracle reference.")
    if oracle.comparison_rule in {"absolute", "relative"} and not _numeric(oracle.expected):
        raise VnvSchemaError("Expected a finite numeric oracle.")
    if oracle.comparison_rule == "relative" and oracle.expected == 0:
        raise VnvSchemaError("A zero reference requires an absolute error contract.")
    canonical_json_bytes(oracle.to_dict())


def _exact(actual: Any, expected: Any) -> bool:
    # JSON booleans are distinct from numbers, including inside aggregate values.
    if _numeric(actual) and _numeric(expected):
        return actual == expected
    if isinstance(expected, Mapping) and isinstance(actual, Mapping):
        return actual.keys() == expected.keys() and all(_exact(actual[k], v) for k, v in expected.items())
    if isinstance(actual, (list, tuple)) and isinstance(expected, (list, tuple)):
        return len(actual) == len(expected) and all(_exact(a, b) for a, b in zip(actual, expected))
    return type(actual) is type(expected) and actual == expected


def _compare(case: VnvCase, observables: Mapping[str, Any]) -> tuple[bool, str | None]:
    oracle = case.oracle
    if oracle.observable not in observables:
        return False, f"Missing observable {oracle.observable!r}."
    observed = observables[oracle.observable]
    expected = oracle.expected
    if oracle.comparison_rule == "present":
        if observed is None:
            return False, f"Observable {oracle.observable!r} is null."
        return True, None
    if oracle.comparison_rule == "exact":
        if _exact(observed, expected):
            return True, None
        return False, f"Exact comparison failed for {oracle.observable!r}."
    if not _numeric(observed) or not _numeric(expected):
        return False, f"Observable {oracle.observable!r} and oracle expected value must be finite numbers."
    difference = abs(Fraction(observed) - Fraction(expected))
    tolerance = Fraction(oracle.tolerance)
    bound = tolerance if oracle.comparison_rule == "absolute" else tolerance * abs(Fraction(expected))
    if difference <= bound:
        return True, None
    return False, f"{oracle.comparison_rule.capitalize()} error exceeds {oracle.tolerance:.6e} for {oracle.observable!r}."


def _result_digest(case: VnvCase, observables: Mapping[str, Any], verdict: str, reason: str | None) -> str:
    return canonical_sha256(
        {
            "case_id": case.case_id,
            "observables": dict(observables),
            "verdict": verdict,
            "failure_reason": reason,
        }
    )


class VnvRunner:
    """Run validated cases and persist evidence without touching legacy runners."""

    def __init__(self, *, source_sha: str, environment: Mapping[str, Any] | None = None) -> None:
        if not isinstance(source_sha, str) or len(source_sha) < 7:
            raise ValueError("source_sha must identify the executed source revision.")
        self.source_sha = source_sha
        self.environment = _default_environment() if environment is None else _mapping(environment, "environment")

    def run(self, data: VnvCase | Mapping[str, Any], executor: Executor) -> VnvEvidence:
        case = validate_case(data)
        _require_executable(case)
        snapshot = canonical_json_bytes(case.to_dict())
        execution_case = deepcopy(case)
        execution_identity = _case_execution_identity(case, self.source_sha)
        execution_key = execution_identity.execution_key() if execution_identity is not None else None
        input_digest = canonical_sha256(case.model_input)
        started = perf_counter()
        observables: dict[str, Any] = {}
        failure_reason: str | None = None
        verdict = "PASS"
        runtime_seconds = 0.0
        peak_memory_mb: float | None = None
        provenance = dict(case.provenance)
        try:
            supplied = executor(execution_case)
        except ExternalUnavailableError as exc:
            verdict = "SKIPPED_EXTERNAL_UNAVAILABLE"
            failure_reason = str(exc) or exc.__class__.__name__
        except ResourceLimitedError as exc:
            verdict = "RESOURCE_LIMITED"
            failure_reason = str(exc) or exc.__class__.__name__
        except Exception as exc:  # The evidence record must classify executor failures, never hide them.
            failure_reason = str(exc) or exc.__class__.__name__
            if isinstance(case.expected_failure, ExpectedFailureContract) and _matches_expected_failure(
                case.expected_failure, exc
            ):
                failure_reason = str(getattr(exc, "reason", failure_reason))
                verdict = "EXPECTED_FAILURE_PASS"
            elif isinstance(case.expected_failure, str) and re.search(
                rf"(?<!\w){re.escape(case.expected_failure)}(?!\w)", failure_reason
            ):
                verdict = "EXPECTED_FAILURE_PASS"
            else:
                verdict = "FAIL" if case.expected_failure is None else "INVALID_EVIDENCE"
        else:
            # Malformed output is never a successful expected *executor* failure.
            try:
                output = _coerce_output(supplied)
                canonical_json_bytes(output.observables)
                observables = deepcopy(dict(output.observables))
                runtime_seconds = output.runtime_seconds
                peak_memory_mb = output.peak_memory_mb
                for key, value in (output.provenance or {}).items():
                    if key in provenance and canonical_json_bytes(provenance[key]) != canonical_json_bytes(value):
                        raise VnvSchemaError(f"Executor contradicted provenance field {key!r}.")
                    provenance[key] = deepcopy(value)
                _require_complete(provenance)
                if output.artifacts is not None:
                    if "artifacts" in provenance and provenance["artifacts"] != output.artifacts:
                        raise VnvSchemaError("Contradictory executor artifact declarations.")
                    provenance["artifacts"] = output.artifacts
                declared = provenance.get("observable_units")
                if declared is not None and output.units is not None and declared != output.units:
                    raise VnvSchemaError("Contradictory executor unit declarations.")
                units = output.units if output.units is not None else declared
                if units is not None:
                    if units.get(case.oracle.observable) != case.oracle.unit:
                        raise VnvSchemaError("Observable unit differs from the declared oracle unit.")
                    provenance["observable_units"] = dict(units)
                canonical_json_bytes(provenance)
                if case.expected_failure:
                    verdict = "FAIL"
                    failure_reason = f"Expected failure {case.expected_failure!r} did not occur."
                else:
                    passed, failure_reason = _compare(case, observables)
                    verdict = "PASS" if passed else "FAIL"
            except (TypeError, ValueError, OverflowError) as exc:
                verdict = "INVALID_EVIDENCE"
                failure_reason = str(exc) or type(exc).__name__
                runtime_seconds, peak_memory_mb = 0.0, None
                provenance = dict(case.provenance)
        try:
            changed = canonical_json_bytes(execution_case.to_dict()) != snapshot
        except (TypeError, ValueError, OverflowError):
            changed = True
        if changed:
            verdict = "INVALID_EVIDENCE"
            failure_reason = "Executor changed its case contract or model input."
        runtime_seconds = runtime_seconds or (perf_counter() - started)
        result_digest = _result_digest(case, observables, verdict, failure_reason)
        return VnvEvidence(
            case_id=case.case_id,
            requirement_id=case.requirement_id,
            source_sha=self.source_sha,
            input_digest=input_digest,
            result_digest=result_digest,
            timestamp=datetime.now(timezone.utc).isoformat(),
            environment=dict(self.environment),
            observables=observables,
            oracle=case.oracle.to_dict(),
            tolerance=case.tolerance,
            verdict=verdict,
            failure_reason=failure_reason,
            runtime_seconds=float(runtime_seconds),
            peak_memory_mb=peak_memory_mb,
            provenance=provenance,
            artifact_classification="CONTROLLED_PROOF",
            execution_key=execution_key,
            identity_schema_version=1 if execution_identity is not None else None,
        )

    @staticmethod
    def write_evidence(evidence: VnvEvidence, path: str | Path) -> Path:
        target = Path(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(canonical_json_bytes(evidence.to_dict()))
        return target


def load_cases(path: str | Path) -> tuple[VnvCase, ...]:
    payload = load_json_strict(path)
    if not isinstance(payload, list):
        raise VnvSchemaError("V&V case catalog root must be a list.")
    return tuple(validate_case(item) for item in payload)


def load_prospective_cases(path: str | Path) -> tuple[VnvCase, ...]:
    """Load a new-campaign catalog and reject implicit inheritance of schema 1."""

    cases = load_cases(path)
    if not cases:
        raise VnvSchemaError("Prospective V&V case catalogs must not be empty.")
    legacy = [case.case_id for case in cases if case.schema_version != CASE_SCHEMA_VERSION]
    if legacy:
        raise VnvSchemaError(
            "Prospective catalogs must explicitly use schema_version 2; legacy cases: " + ", ".join(legacy)
        )
    return cases


def load_evidence(path: str | Path) -> VnvEvidence:
    return load_evidence_from_dict(load_json_strict(path))


def replay_case(
    data: VnvCase | Mapping[str, Any],
    executor: Executor,
    previous: VnvEvidence | Mapping[str, Any],
    *,
    source_sha: str,
    environment: Mapping[str, Any] | None = None,
) -> tuple[bool, str, VnvEvidence | None]:
    """Replay a case and explicitly classify source, input or result mismatches."""

    case = validate_case(data)
    try:
        # Validate both representations before trusting their fields or invoking
        # an executor. A frozen dataclass can still contain mutable dictionaries.
        if isinstance(previous, VnvEvidence):
            prior = load_evidence_from_dict(vars(previous))
        else:
            prior = load_evidence_from_dict(previous)
    except (TypeError, ValueError, OverflowError):
        return False, "INVALID_PRIOR_EVIDENCE", None
    if prior.source_sha != source_sha:
        return False, "SOURCE_SHA_MISMATCH", None
    input_digest = canonical_sha256(case.model_input)
    if prior.input_digest != input_digest:
        return False, "INPUT_DIGEST_MISMATCH", None
    runner = VnvRunner(source_sha=source_sha, environment=environment)
    if case.schema_version == CASE_SCHEMA_VERSION:
        identity = _case_execution_identity(case, source_sha)
        expected_key = identity.execution_key() if identity is not None else None
        if prior.execution_key is None:
            return False, "EXECUTION_KEY_MISSING", None
        if prior.identity_schema_version != 1 or prior.execution_key != expected_key:
            return False, "EXECUTION_KEY_MISMATCH", None
    if (
        prior.case_id != case.case_id
        or prior.requirement_id != case.requirement_id
        or canonical_json_bytes(prior.oracle) != canonical_json_bytes(case.oracle.to_dict())
        or prior.tolerance != case.tolerance
    ):
        return False, "ORACLE_CONTRACT_MISMATCH", None
    try:
        _require_complete(prior.provenance)
        units = prior.provenance.get("observable_units")
        if units is not None and units.get(case.oracle.observable) != case.oracle.unit:
            return False, "OBSERVABLE_UNITS_MISMATCH", None
        for key, value in case.provenance.items():
            if key not in prior.provenance or canonical_json_bytes(value) != canonical_json_bytes(prior.provenance[key]):
                return False, "INVALID_PRIOR_PROVENANCE", None
    except VnvSchemaError:
        return False, "INVALID_PRIOR_PROVENANCE", None
    if prior.result_digest != _result_digest(case, prior.observables, prior.verdict, prior.failure_reason):
        return False, "PRIOR_RESULT_MISMATCH", None
    current = runner.run(case, executor)
    if current.provenance.get("observable_units") != prior.provenance.get("observable_units"):
        return False, "OBSERVABLE_UNITS_MISMATCH", current
    if current.result_digest != prior.result_digest:
        return False, "RESULT_DIGEST_MISMATCH", current
    if current.verdict not in {"PASS", "EXPECTED_FAILURE_PASS"}:
        return False, current.verdict, current
    return True, "PASS", current


def load_evidence_from_dict(payload: Mapping[str, Any]) -> VnvEvidence:
    fields = _mapping(payload, "evidence")
    missing = _required_evidence_fields() - set(fields)
    if missing:
        raise VnvSchemaError(f"Evidence is missing fields: {sorted(missing)}.")
    extra = set(fields) - set(VnvEvidence.__dataclass_fields__)
    if extra:
        raise VnvSchemaError(f"Unexpected evidence fields: {sorted(extra)}.")
    for name in ("environment", "observables", "oracle"):
        fields[name] = _mapping(fields[name], name)
    fields["provenance"] = _provenance(fields["provenance"])
    _measurement(fields["runtime_seconds"], "runtime_seconds")
    if fields["peak_memory_mb"] is not None:
        _measurement(fields["peak_memory_mb"], "peak_memory_mb")
    _measurement(fields["tolerance"], "tolerance")
    if fields.get("identity_schema_version") is not None and type(fields["identity_schema_version"]) is not int:
        raise VnvSchemaError("Invalid identity schema version.")
    try:
        canonical_json_bytes(fields)
        return VnvEvidence(**fields)
    except (ValueError, TypeError, OverflowError) as exc:
        raise VnvSchemaError("Malformed V&V evidence.") from exc


def _required_evidence_fields() -> set[str]:
    return {
        name
        for name, field in VnvEvidence.__dataclass_fields__.items()
        if field.default is MISSING and field.default_factory is MISSING
    }


def load_json_strict(path: str | Path) -> Any:
    """Load UTF-8 JSON and fail closed when an object repeats a key."""

    def reject_duplicates(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        result: dict[str, Any] = {}
        for key, value in pairs:
            if key in result:
                raise DuplicateJsonKeyError(f"Duplicate JSON key {key!r} in {Path(path)}.")
            result[key] = value
        return result

    def read_number(token: str) -> float:
        try:
            number = float(token)
            if not math.isfinite(number) or (not number and Decimal(token)):
                raise VnvSchemaError(f"Non-finite or underflowing V&V JSON number {token!r}.")
            return number
        except InvalidOperation as exc:
            raise VnvSchemaError("Invalid V&V JSON number.") from exc

    return json.loads(
        Path(path).read_text(encoding="utf-8"),
        object_pairs_hook=reject_duplicates,
        parse_constant=read_number,
        parse_float=read_number,
    )
