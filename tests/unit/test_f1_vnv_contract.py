"""Pure scalar test vectors. No mesh construction, assembly, or solve."""

from __future__ import annotations

import json
import math
from dataclasses import replace
from types import SimpleNamespace

import pytest

from solveur.core.errors import InputValidationError
from solveur.verification.v2.runner import (
    ExecutionOutput,
    ExternalUnavailableError,
    VnvRunner,
    load_json_strict,
    replay_case,
)
from solveur.verification.v2.schema import VnvSchemaError
from solveur.verification.vnv_comparison import metric_error, order_fit
from solveur.verification.vnv_runner import _convergence
from solveur.verification.vnv_types import VnvConvergenceSpec, VnvQuantitySpec


def _assessment(errors, sizes=(4, 2, 1), minimum=1, monotone=True, resolution=1e-15):
    spec = VnvConvergenceSpec("u", monotone, minimum, 2.0, resolution)
    rows = [
        {"level": str(i), "h": h, "metric_value": value, "metric": "absolute_error"}
        for i, (h, value) in enumerate(zip(sizes, errors, strict=True))
    ]
    records, checks = _convergence(SimpleNamespace(quantities=(), convergence=(spec,)), {"u": rows})
    return records[0], {item["id"]: item["status"] for item in checks}


@pytest.mark.parametrize(
    "errors,status,reason,trend,order",
    [
        ([1, 0, 0], "INCONCLUSIVE", "censored_series", True, None),
        ([0.1, 0, 0], "INCONCLUSIVE", "censored_series", True, None),
        ([0, 0, 0], "INCONCLUSIVE", "all_observed_errors_zero", True, None),
        ([1, 1, 1], "FAIL", "measured_log_fit", True, 0),
        ([1, 0.5, 0.25], "PASS", "measured_log_fit", True, 1),
        ([1, 0.25, 0.0625], "PASS", "measured_log_fit", True, 2),
        ([1, 0.5, 0.6], "FAIL", "measured_log_fit", False, -math.log2(0.6) / 2),
        ([1, 0, 0.1], "FAIL", "censored_series", False, None),
        ([math.ulp(1.0)] * 3, "INCONCLUSIVE", "resolution_limited", True, None),
        ([1, 0.3, 1e-15], "INCONCLUSIVE", "censored_series", True, None),
        ([1, None, 0.2], "INCONCLUSIVE", "missing_or_invalid_metric", None, None),
        ([1, math.nan, 0.2], "INCONCLUSIVE", "missing_or_invalid_metric", None, None),
        ([1, math.inf, 0.2], "INCONCLUSIVE", "missing_or_invalid_metric", None, None),
    ],
)
def test_complete_series_contract(errors, status, reason, trend, order):
    record, checks = _assessment(errors)
    assert record["status"] == status
    assert record["order_reason"] == reason
    assert record["monotonic"] is trend
    if order is None:
        assert record["observed_order"] is None
        assert checks["CONV-u-order"] == "INCONCLUSIVE"
    else:
        assert record["observed_order"] == pytest.approx(order, rel=1e-14)
        assert checks["CONV-u-order"] == ("PASS" if order >= 1 else "FAIL")


@pytest.mark.parametrize(
    "sizes",
    [(2, 1), (4, 4, 1), (4, 0, 1), (4, 2, -1), (4, 1, 2), (math.inf, 2, 1), (4, math.nan, 1)],
)
def test_unusable_abscissae_have_no_order(sizes):
    record, checks = _assessment([1, 0.25, 0.0625][: len(sizes)], sizes)
    assert record["status"] == "INCONCLUSIVE"
    assert record["observed_order"] is None
    assert checks["CONV-u-order"] == "INCONCLUSIVE"


def test_slope_is_distinct_from_trend_and_final_value():
    record, checks = _assessment([0, 0, 0], minimum=None)
    assert record["status"] == "PASS"
    assert record["order_status"] == "NOT_APPLICABLE"
    assert "CONV-u-order" not in checks
    errors, sizes = [1, 0.125, 0.2, 0.01], [8, 4, 2, 1]
    record, checks = _assessment(errors, sizes)
    assert record["observed_order"] > 1
    assert checks["CONV-u-monotonic"] == "FAIL" and record["status"] == "FAIL"
    assert _assessment(errors, sizes, monotone=False)[0]["status"] == "PASS"
    # Dropping the zero and fitting just the three remaining samples is forbidden.
    partial, _ = _assessment([1, 0.25, 0.0625, 0], sizes)
    assert partial["resolved_count"] == 3 and partial["status"] == "INCONCLUSIVE"
    for sizes in ([1e308, 1, 1e-307], [1.0, 1 - 2**-53, 1 - 2**-52]):
        assert order_fit(sizes, sizes, 0.0)["observed_order"] == 1


@pytest.mark.parametrize(
    "sizes,errors,minimum,expected",
    [
        ([8, 2, 1], [1, 1 / 16, 1 / 64], 2, "PASS"),
        ([1, 2**-10, 2**-20], [1, 2**-10, math.nextafter(2**-20, math.inf)], 1, "FAIL"),
        ([1, 2**-10, 2**-20], [1, 2**-10, math.nextafter(2**-20, 0)], 1, "PASS"),
        ([4, 2, 1], [1, 0.28, 0.25], 1, "PASS"),
        ([16, 4, 1], [1, 1 / 8, 1 / 64], 1.5, "PASS"),
    ],
)
def test_inclusive_order_limit_precedes_display_rounding(sizes, errors, minimum, expected):
    # For equal log spacing on three levels the slope only uses the end points.
    record, checks = _assessment(errors, sizes, minimum=minimum)
    assert checks["CONV-u-order"] == expected
    assert record["status"] == expected


_ABSOLUTE = VnvQuantitySpec("x", "length", "absolute_error", 1.0, 0.0, {}, unit="m")
_RELATIVE = replace(_ABSOLUTE, metric="relative_error", limit=0.25)


@pytest.mark.parametrize(
    "actual,ref,spec,expected",
    [
        (0.0, -0.0, _ABSOLUTE, "PASS"),
        (0.0, 0.0, _RELATIVE, "INCONCLUSIVE"),
        (1.0, 0.0, _RELATIVE, "INCONCLUSIVE"),
        (1.0, 0.0, replace(_RELATIVE, absolute_floor=4.0), "PASS"),
        (1.0, 0.0, replace(_RELATIVE, absolute_floor=4.0, floor_declared=False), "INCONCLUSIVE"),
        (2e-21, 1e-21, _RELATIVE, "FAIL"),
        (2e-21, 1e-21, replace(_RELATIVE, absolute_floor=1e-18), "PASS"),
        (2.0, -2.0, _RELATIVE, "FAIL"),
        (-1.25, -1.0, _RELATIVE, "PASS"),
        (math.nextafter(1.25, math.inf), 1.0, _RELATIVE, "FAIL"),
        (1.0, -(2**-54), _ABSOLUTE, "FAIL"),
        (1e308, -1e308, replace(_RELATIVE, limit=2.0), "PASS"),
        (1e308, -1e308, _ABSOLUTE, "FAIL"),
        (1e308, 5e-324, _RELATIVE, "FAIL"),
        (5e-324, 0.0, replace(_RELATIVE, absolute_floor=2.0), "INCONCLUSIVE"),
    ],
)
def test_dimensioned_and_scaled_comparisons(actual, ref, spec, expected):
    result = metric_error(actual, ref, spec)
    assert result["status"] == expected
    if ref == 0:
        assert result["relative_error"] is None
    if ref == 1e-21 and spec.absolute_floor:
        assert result["relative_error"] == 1.0
        assert result["metric_value"] == pytest.approx(0.001)
        assert result["metric_reason"] == "declared_floor"
    json.dumps(result, allow_nan=False)


@pytest.mark.parametrize("bad", [True, math.nan, math.inf, -math.inf, None, "1"])
def test_invalid_scalars_never_compare(bad):
    for actual, ref in [(bad, 1), (1, bad)]:
        with pytest.raises(InputValidationError):
            metric_error(actual, ref, _ABSOLUTE)


def _case(expected=1, rule="exact"):
    return {
        "case_id": "F1-SCALAR",
        "requirement_id": "F1",
        "capability_refs": ["scalar"],
        "element": "fixture",
        "analysis": "software",
        "material": "none",
        "route": "scalar",
        "model_input": {"x": 1},
        "observables": ["x"],
        "execution_tier": "T0",
        "tolerance": 0.0,
        "provenance": {"source": "synthetic"},
        "oracle": {
            "type": "ANALYTICAL",
            "source": "controlled data",
            "observable": "x",
            "unit": "m",
            "comparison_rule": rule,
            "tolerance": 0.0,
            "expected": expected,
            "provenance": {"reference": "fixture"},
        },
    }


@pytest.mark.parametrize(
    "rule,expected,actual,verdict",
    [
        ("exact", 1, True, "FAIL"),
        ("exact", {"v": [True]}, {"v": [1]}, "FAIL"),
        ("exact", {"v": [1]}, {"v": [1.0]}, "PASS"),
        ("absolute", 2**53, 2**53 + 1, "FAIL"),
        ("absolute", 0.0, -0.0, "PASS"),
        ("relative", 1e-300, 2e-300, "FAIL"),
        ("present", None, None, "FAIL"),
        ("present", None, False, "PASS"),
        ("absolute", 1.0, math.nan, "INVALID_EVIDENCE"),
    ],
)
def test_scalar_v2_does_not_infer_exactness(rule, expected, actual, verdict):
    evidence = VnvRunner(source_sha="1234567").run(_case(expected, rule), lambda _: ExecutionOutput({"x": actual}))
    assert evidence.verdict == verdict
    json.dumps(evidence.to_dict(), allow_nan=False)


def test_v2_contract_execution_and_replay_are_distinct(tmp_path):
    runner = VnvRunner(source_sha="1234567")
    for case in (_case(None), _case(0, "relative"), {**_case(), "observables": ["y"]}, {**_case(), "tolerance": 1}):
        with pytest.raises(VnvSchemaError):
            runner.run(case, lambda _: pytest.fail("unusable contract reached executor"))
    for data in (
        {"observables": {"x": 1}, "status": "FAIL"},
        {"observables": {"x": 1}, "units": {"x": "mm"}},
        {"observables": {"x": 1}, "runtime_seconds": True},
        {"observables": {"x": 1}, "provenance": {"source": "overridden"}},
        {"observables": {"x": 1}, "peak_memory_mb": math.inf},
    ):
        assert runner.run(_case(), lambda _: data).verdict == "INVALID_EVIDENCE"

    def positive(_):
        return ExecutionOutput({"x": 1}, units={"x": "m"})

    def mutated(case):
        case.model_input["x"] = 2
        return positive(case)

    def wrong(_):
        return ExecutionOutput({"x": 2})

    def unavailable(_):
        raise ExternalUnavailableError("missing external code")

    assert runner.run(_case(), mutated).verdict == "INVALID_EVIDENCE"
    for executor, verdict in [(wrong, "FAIL"), (unavailable, "SKIPPED_EXTERNAL_UNAVAILABLE")]:
        prior = runner.run(_case(), executor)
        assert prior.verdict == verdict
        assert replay_case(_case(), executor, prior, source_sha="1234567")[:2] == (False, verdict)
    prior = runner.run(_case(), positive)
    assert replay_case(_case(), positive, prior, source_sha="1234567")[:2] == (True, "PASS")
    for key, value, reason in [
        ("oracle", {}, "ORACLE_CONTRACT_MISMATCH"),
        ("observables", {"x": True}, "PRIOR_RESULT_MISMATCH"),
        ("provenance", {"observable_units": {"x": "mm"}}, "OBSERVABLE_UNITS_MISMATCH"),
    ]:
        forged = {**prior.to_dict(), key: value}
        assert replay_case(_case(), positive, forged, source_sha="1234567")[:2] == (False, reason)
    for token in ("NaN", "Infinity", "-Infinity", "1e-800", "1e309"):
        p = tmp_path / "scalar.json"
        p.write_text('{"value":' + token + "}", encoding="utf-8")
        with pytest.raises(ValueError):
            load_json_strict(p)


def test_only_executor_failures_can_meet_the_legacy_contract():
    runner = VnvRunner(source_sha="1234567")
    contract = {**_case(), "expected_failure": "EXPECTED"}

    def exception(message):
        def execute(_):
            raise RuntimeError(message)

        return execute

    from solveur.verification.v2.runner import VnvExecutionError

    # Archive readability does not make an untyped message a mechanical rejection.
    for exc in (
        KeyError("EXPECTED"),
        RuntimeError("EXPECTED"),
        VnvExecutionError(stage="load", reason="EXPECTED", error_code="GEOMETRY"),
        VnvExecutionError(stage="geometry", reason="EXPECTED", error_code="OTHER"),
    ):
        def fail_before_proof(_):
            raise exc

        evidence = runner.run(contract, fail_before_proof)
        assert evidence.verdict == "INVALID_EVIDENCE"
        assert evidence.failure_reason == str(exc)
        assert replay_case(contract, fail_before_proof, evidence, source_sha="1234567")[:2] == (
            False, "INVALID_EVIDENCE"
        )
    assert runner.run(contract, exception("UNEXPECTED")).verdict == "INVALID_EVIDENCE"
    malformed = {**contract, "expected_failure": "observables"}
    assert runner.run(malformed, lambda _: {}).verdict == "INVALID_EVIDENCE"
    assert runner.run(contract, lambda _: {"observables": {"x": 1}}).verdict == "FAIL"


def test_schema_two_structured_failures_and_replay_stay_tied_to_identity():
    from solveur.verification.v2.runner import VnvExecutionError, validate_case

    data = _case()
    identity = {
        "case_contract_version": "scalar-1",
        "units_resolved": True,
        "input_files": [],
        "mesh": {},
        "material_data": {},
        "boundary_conditions": {},
        "loads": {},
        "solver_configuration": {"method": "test"},
        "resolved_overrides": {},
        "reference_identity": {"id": "scalar-only"},
        "reference_files": [],
        "tolerance_policy": {"id": "no-deviation"},
        "metric_definitions": {"x": "m"},
        "software_versions": {"executor": "synthetic"},
        "numerical_environment": {"dtype": "binary64"},
        "rotation_configuration": {},
    }
    source = "0123456789abcdef0123456789abcdef01234567"
    data.update(schema_version=2, execution_identity=identity, expected_failure=None)
    runner = VnvRunner(source_sha=source)

    def positive(_):
        return ExecutionOutput({"x": 1}, units={"x": "m"})

    prior = runner.run(validate_case(data), positive)
    assert prior.verdict == "PASS" and prior.execution_key
    assert replay_case(data, positive, prior, source_sha=source)[:2] == (True, "PASS")
    identity["solver_configuration"]["method"] = "different"
    assert replay_case(data, positive, prior, source_sha=source)[:2] == (False, "EXECUTION_KEY_MISMATCH")
    data["expected_failure"] = {
        "expected_stage": "input",
        "expected_error_type": f"{VnvExecutionError.__module__}.{VnvExecutionError.__qualname__}",
        "expected_error_code": "UNSUPPORTED",
        "expected_reason": "negative control",
    }

    def raise_error(code):
        def execute(_):
            raise VnvExecutionError(stage="input", reason="negative control", error_code=code)

        return execute

    assert runner.run(data, positive).verdict == "FAIL"
    assert runner.run(data, raise_error("OTHER")).verdict == "INVALID_EVIDENCE"
    assert runner.run(data, raise_error("UNSUPPORTED")).verdict == "EXPECTED_FAILURE_PASS"


@pytest.mark.parametrize(
    "route",
    ["executor", "provenance", "errors", "audit", "numerical", "source", "replay", "positive"],
)
def test_conflicting_status_fields_cannot_endorse_a_matching_number(route):
    from solveur.api import assess_result
    from solveur.verification.vnv_evidence import source_check

    runner = VnvRunner(source_sha="1234567")
    flags = {"status": "PASS", "verdict": "FAIL"}
    output = {"observables": {"x": 1}}
    if route in {"audit", "numerical"}:
        audit = {
            "checks": [{"name": "x", "status": "PASS"}],
            "qualification": {"maturity": {"overall": "stable"}},
        }
        if route == "audit":
            audit.update(run_verdict="FAIL", status="PASS")
        record = SimpleNamespace(
            audit=SimpleNamespace(to_dict=lambda: audit),
            numerical_status="PASS",
            status="FAIL" if route == "numerical" else "PASS",
        )
        assert assess_result(record)["status"] == "FAIL"
    elif route == "source":
        result = SimpleNamespace(mesh={}, diagnostics=flags)
        assert source_check("L", 1, "qf", result)["status"] == "FAIL"
    elif route == "replay":
        previous = runner.run(_case(), lambda _: output).to_dict()
        previous["provenance"].update(flags)
        assert not replay_case(_case(), lambda _: output, previous, source_sha="1234567")[0]
    else:
        if route == "executor":
            output.update(flags)
        elif route == "provenance":
            output["provenance"] = flags
        elif route == "errors":
            output.update(status="PASS", errors=["incomplete extraction"])
        else:
            output.update(status="PASS", verdict="PASS", errors=[])
        target = "PASS" if route == "positive" else "INVALID_EVIDENCE"
        assert runner.run(_case(), lambda _: output).verdict == target
