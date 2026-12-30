"""Scalar data only. Cover Python objects, callback dictionaries and stored evidence."""

from dataclasses import dataclass, replace
import json
from types import MappingProxyType

import pytest

from solveur.verification.v2.runner import (
    DuplicateJsonKeyError,
    ExecutionOutput,
    VnvRunner,
    load_evidence,
    load_evidence_from_dict,
    replay_case,
    validate_case,
)
from solveur.verification.v2.schema import VnvSchemaError


_SOURCE = "a" * 40


def _case():
    return {
        "case_id": "AXIAL", "requirement_id": "FORCE", "capability_refs": ["scalar"],
        "element": "fixture", "analysis": "scalar", "material": "none", "route": "callback",
        "model_input": {"x": 1}, "observables": ["force"], "execution_tier": "T0",
        "tolerance": 0.0, "provenance": {"origin": "control"},
        "oracle": {
            "type": "ANALYTICAL", "source": "synthetic", "observable": "force", "unit": "N",
            "comparison_rule": "exact", "tolerance": 0.0, "expected": 1,
            "provenance": {"method": "identity"},
        },
    }


class _Ambiguous(dict):
    """A mapping adapter exposing two values for one field before materialisation."""

    def items(self):
        return [("force", "mm"), ("force", "N")]


@pytest.mark.parametrize("typed", [False, True])
@pytest.mark.parametrize(
    "key,bad",
    [
        ("units", [["force", "mm"], ["force", "N"]]),
        ("units", (("force", "N"),)),
        ("units", _Ambiguous(force="N")),
        ("units", {"force": "N", " force ": "mm"}),
        ("units", {"force": "N", "extra": False}),
        ("units", {"force": "N", 1: "N"}),
        ("provenance", [["execution_status", "FAIL"], ["execution_status", "PASS"]]),
        ("provenance", [("origin", "incompatible"), ("origin", "control")]),
        ("provenance", {"observable_units": [["force", "N"]]}),
        ("provenance", {"observable_units": None}),
        ("provenance", {"status": "PASS", "run_verdict": "FAIL"}),
        ("provenance", {"origin": "other"}),
        ("provenance", {"execution_status ": "FAIL"}),
        ("artifacts", [("report", "wrong"), ("report", "ok")]),
        ("artifacts", {"report": False}),
        ("artifacts", {"report": ""}),
        ("observables", [["force", 2], ["force", 1]]),
        ("observables", {"force": 1, " force ": 2}),
        ("observables", {"force": 1, "other": float("inf")}),
    ],
)
def test_executor_blocks_are_checked_before_conversion(typed, key, bad):
    data = {"observables": {"force": 1}, key: bad}
    supplied = ExecutionOutput(**data) if typed else data
    record = VnvRunner(source_sha=_SOURCE).run(_case(), lambda _: supplied)
    assert record.verdict == "INVALID_EVIDENCE" and record.failure_reason
    json.dumps(record.to_dict(), allow_nan=False)


@pytest.mark.parametrize("typed", [False, True])
@pytest.mark.parametrize("optional", [False, True])
def test_legitimate_outputs_remain_readable(tmp_path, typed, optional):
    runner = VnvRunner(source_sha=_SOURCE)
    data = {"observables": MappingProxyType({"force": 1.0, "extra": [0.0, 0.5]})}
    if optional:
        data.update(
            artifacts={"report": "ok.json"}, units=MappingProxyType({"force": "N"}),
            provenance={"origin": "control", "metadata": [1, 2], "observable_units": {"force": "N"}},
            runtime_seconds=0.25, peak_memory_mb=0.0,
        )

    def execute(_):
        return ExecutionOutput(**data) if typed else data

    record = runner.run(_case(), execute)
    assert record.verdict == "PASS"
    reread = load_evidence(runner.write_evidence(record, tmp_path / "out.json"))
    assert reread.to_dict() == record.to_dict()
    assert replay_case(_case(), execute, reread, source_sha=_SOURCE)[:2] == (True, "PASS")


@pytest.mark.parametrize("typed", [False, True])
@pytest.mark.parametrize("field", ["runtime_seconds", "peak_memory_mb"])
@pytest.mark.parametrize("bad", [10**400, 2**53 + 1, False, -1.0, float("nan"), float("inf")], ids=(
    "overflow", "integer-loss", "boolean", "negative", "nan", "infinity"
))
def test_invalid_measurements_are_classified(typed, field, bad):
    data = {"observables": {"force": 1}, field: bad}
    evidence = VnvRunner(source_sha=_SOURCE).run(_case(), lambda _: ExecutionOutput(**data) if typed else data)
    assert evidence.verdict == "INVALID_EVIDENCE"
    json.dumps(evidence.to_dict(), allow_nan=False)


@pytest.mark.parametrize("typed", [False, True])
@pytest.mark.parametrize(
    "change",
    [
        {"observables": {"force": float("nan")}},
        {"observables": [["force", 2], ["force", 1]]},
        {"runtime_seconds": 10**400},
        {"peak_memory_mb": -0.5},
        {"environment": [("solver", "A"), ("solver", "B")]},
        {"provenance": [["status", "FAIL"], ["status", "PASS"]]},
        {"provenance": {"origin": "different"}},
        {"provenance": {"observable_units": [["force", "N"]]}},
        {"tolerance": False},
    ],
)
def test_replay_rejects_untrusted_structure_before_execution(typed, change):
    runner = VnvRunner(source_sha=_SOURCE)
    original = runner.run(_case(), lambda _: {"observables": {"force": 1}})
    prior = replace(original, **change) if typed else {**original.to_dict(), **change}
    replay = replay_case(_case(), lambda _: pytest.fail("invalid evidence reached executor"), prior, source_sha=_SOURCE)
    assert replay[0] is False and replay[1].startswith("INVALID_PRIOR") and replay[2] is None


def test_strict_deserialization_checks_both_keys_and_shapes(tmp_path):
    runner = VnvRunner(source_sha=_SOURCE)
    row = runner.run(_case(), lambda _: ExecutionOutput({"force": 1}, units={"force": "N"})).to_dict()
    p = tmp_path / "evidence.json"
    for old, new in [
        ('"force": 1', '"force": 5, "force": 1'),
        ('"force": "N"', '"force": "mm", "force": "N"'),
        ('"origin": "control"', '"status": "FAIL", "status": "PASS", "origin": "control"'),
    ]:
        serialized = json.dumps(row)
        assert old in serialized
        p.write_text(serialized.replace(old, new), encoding="utf-8")
        with pytest.raises(DuplicateJsonKeyError):
            load_evidence(p)
    for extra in (
        {"observables": [["force", 2], ["force", 1]]},
        {"provenance": {"observable_units": [["force", "N"]]}},
        {"units": {"force": "mm"}},
        {"execution_status": "FAIL"},
    ):
        altered = {**row, **extra}
        with pytest.raises(VnvSchemaError):
            load_evidence_from_dict(altered)
        p.write_text(json.dumps(altered), encoding="utf-8")
        with pytest.raises(VnvSchemaError):
            load_evidence(p)
        assert not replay_case(_case(), lambda _: pytest.fail("untrusted replay"), altered, source_sha=_SOURCE)[0]


def test_invalid_contract_stops_before_callback():
    runner = VnvRunner(source_sha=_SOURCE)
    for path in (("provenance",), ("oracle", "provenance"), ("oracle",)):
        case = _case()
        owner = case if len(path) == 1 else case["oracle"]
        owner[path[-1]] = [["status", "FAIL"], ["status", "PASS"]]
        with pytest.raises(VnvSchemaError):
            runner.run(case, lambda _: pytest.fail("invalid case reached callback"))
    for data in (
        {"units": {"force": "N"}, "provenance": {"observable_units": {"force": "mm"}}},
        {"observable_units": {"force": "mm"}},
        {"artifacts": None}, {"units": None}, {"provenance": None},
    ):
        result = runner.run(_case(), lambda _: {"observables": {"force": 1}, **data})
        assert result.verdict == "INVALID_EVIDENCE"


@pytest.mark.parametrize("extra", [
    {"unit": "mm"},
    {"diagnostics": {"execution_status": "FAIL"}},
    {"observable_units": {"force": "N"}},
    {"provenance": {"artifacts": {"out": "B.json"}}, "artifacts": {"out": "A.json"}},
    {"provenance": {"observable_units": {"force": "N", "moment": False}}},
])
def test_unrecognized_or_conflicting_declarations_are_never_discarded(extra):
    record = VnvRunner(source_sha=_SOURCE).run(_case(), lambda _: {"observables": {"force": 1}, **extra})
    assert record.verdict == "INVALID_EVIDENCE"


def test_replay_does_not_run_on_missing_provenance_or_wrong_units():
    runner = VnvRunner(source_sha=_SOURCE)
    prior = runner.run(_case(), lambda _: {"observables": {"force": 1}})
    for source, reason in (({}, "INVALID_PRIOR_PROVENANCE"), ({"observable_units": {"force": "mm"}},
                                                             "OBSERVABLE_UNITS_MISMATCH")):
        result = replay_case(_case(), lambda _: pytest.fail("unnecessary callback"),
                             replace(prior, provenance=source), source_sha=_SOURCE)
        assert result == (False, reason, None)
    for oracle in (False, True):
        data = _case()
        target = data["oracle"] if oracle else data
        target["provenance"]["observable_units"] = {"force": "mm"}
        with pytest.raises(VnvSchemaError):
            runner.run(data, lambda _: pytest.fail("incompatible measurement"))


@pytest.mark.parametrize("status", ["FAIL", "INCONCLUSIVE", "SUCCESS"])
def test_extended_typed_output_preserves_execution_state(status):
    @dataclass(frozen=True)
    class Reported(ExecutionOutput):
        execution_status: str = "FAIL"

    output = Reported({"force": 1}, execution_status=status)
    record = VnvRunner(source_sha=_SOURCE).run(_case(), lambda _: output)
    assert record.verdict == ("PASS" if status == "SUCCESS" else "INVALID_EVIDENCE")


@pytest.mark.parametrize("field", ["case", "oracle"])
def test_typed_case_must_validate_before_recursive_dataclass_conversion(field):
    class Source(dict):
        def items(self):
            if getattr(self, "original", False):
                return [("status", "FAIL"), ("status", "PASS")]
            return super().items()

    source = Source(status="PASS")
    source.original = True
    case = validate_case(_case())
    if field == "case":
        case = replace(case, provenance=source)
    else:
        case = replace(case, oracle=replace(case.oracle, provenance=source))
    called = []
    with pytest.raises(VnvSchemaError):
        VnvRunner(source_sha=_SOURCE).run(case, lambda _: called.append(1) or {"observables": {"force": 1}})
    assert not called
