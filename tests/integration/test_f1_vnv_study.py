"""Synthetic study files exercise the public API, reports and CLI. No FE execution."""

from __future__ import annotations

import hashlib
import json
import math
from argparse import Namespace
from pathlib import Path

import pytest

from solveur.api import run_vnv_study
from solveur.cli.vnv import command_vnv_compare
from solveur.core.errors import ExitCode, InputValidationError
from solveur.verification import vnv_runner
from solveur.verification.vnv_schema import VnvStudyLoader
from tests.helpers.vnv import build_vnv_study


def _load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def _write(path, obj):
    path.write_text(json.dumps(obj, indent=2), encoding="utf-8")


def _digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _external_pin(path):
    # External implementation only needs the specification and the seven input files.
    study = _load(path)
    pack = {
        "protocol": "qf-vnv-reference-v1",
        "study_sha256": _digest(path),
        "reference_sha256": {item["id"]: _digest(path.parent / item["reference_result"]) for item in study["levels"]},
    }
    message = json.dumps(pack, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return hashlib.sha256(message.encode("ascii")).hexdigest()


def _scalar(tmp_path, decision="accepted"):
    path = build_vnv_study(
        tmp_path / "input", decision=decision, include_artifacts=False, deformation_requirement="none"
    )
    study = _load(path)
    study["convergence"] = []
    study["quantities"][0]["unit"] = "m"
    _write(path, study)
    return path


def test_external_oracle_is_bound_to_the_declared_contract_and_inputs(tmp_path):
    path = _scalar(tmp_path)
    study = _load(path)
    study["acceptance"]["require_oracle"] = True
    _write(path, study)
    pin = _external_pin(path)
    unbound = run_vnv_study(path, tmp_path / "unbound")
    assert unbound.oracle["scope"] == "review_digest_missing"
    assert unbound.evidence["unresolved"] == ["REFERENCE"]
    assert unbound.status == unbound.automated_verdict == "INCONCLUSIVE"
    output = tmp_path / "bound"
    bound = run_vnv_study(path, output, oracle_sha256=pin)
    assert bound.status == "ACCEPTED" and bound.oracle["scope"] == "matched_external_digest"
    report = _load(output / "comparison.json")
    manifest = _load(output / "vnv_manifest.json")
    assert manifest["oracle_binding"] == report["oracle_binding"] == bound.oracle
    assert manifest["evidence_assessment"] == report["evidence_assessment"] == bound.evidence
    assert _digest(output / "inputs/study.json") == bound.oracle["study_sha256"]
    assert len({c["id"] for c in bound.checks}) == len(bound.checks) == len(bound.evidence["required"])
    for item in manifest["source_inputs"]:
        assert _digest(Path(item["path"])) == item["sha256"]
    with pytest.raises(InputValidationError):
        run_vnv_study(path, tmp_path / "bad-pin", oracle_sha256="not a digest")
    ref = path.parent / study["levels"][0]["reference_result"]
    original = ref.read_bytes()
    item = _load(ref)
    item["quantities"]["tip_uz"]["value"] = 10.02
    _write(ref, item)
    changed = run_vnv_study(path, tmp_path / "changed", oracle_sha256=pin)
    assert changed.status == "FAIL" and changed.evidence["failed"] == ["REFERENCE"]
    ref.write_bytes(original)
    study["quantities"][0]["extraction"]["component"] = "UX"
    _write(path, study)
    assert run_vnv_study(path, tmp_path / "altered", oracle_sha256=pin).status == "FAIL"
    study["reference"]["verification"] = "unverified"
    _write(path, study)
    assert run_vnv_study(path, tmp_path / "negative", oracle_sha256=_external_pin(path)).status == "INCONCLUSIVE"


@pytest.mark.parametrize(
    "values,minimum,expected,reason",
    [
        ([10.1, 10.0, 10.0], 1, "INCONCLUSIVE", "censored_series"),
        ([10.0, 10.0, 10.0], 1, "INCONCLUSIVE", "all_observed_errors_zero"),
        ([10.0, 10.0, 10.0], None, "PASS", "all_observed_errors_zero"),
        ([10.1, 10.0, 10.01], 1, "FAIL", "censored_series"),
    ],
)
def test_zero_tail_includes_neither_exactness_claim_nor_implicit_approval(tmp_path, values, minimum, expected, reason):
    path = build_vnv_study(
        tmp_path / "study", decision="accepted", include_artifacts=False, deformation_requirement="none"
    )
    study = _load(path)
    study["convergence"][0]["minimum_order"] = minimum
    _write(path, study)
    for level, value in zip(study["levels"], values, strict=True):
        source = path.parent / level["qf_result"]
        raw = _load(source)
        raw["quantities"]["tip_uz"]["value"] = value
        _write(source, raw)
    out = tmp_path / "report"
    run = run_vnv_study(path, out)
    assert run.automated_verdict == expected
    assert run.status == ("ACCEPTED" if expected == "PASS" else expected)
    assert run.owner_decision == "accepted"
    assert run.convergence[0]["order_reason"] == reason and run.convergence[0]["observed_order"] is None
    markdown = (out / "study_report.md").read_text(encoding="utf-8")
    assert "| exact |" not in markdown and reason in markdown
    assert _load(out / "comparison.json")["convergence"] == run.convergence
    if not any(value != 10 for value in values):
        assert "convergence_plot" not in run.files
        assert not (out / "convergence.png").exists()


@pytest.mark.parametrize(
    "change",
    [
        "sign",
        "factor",
        "version",
        "units",
        "unit_change",
        "level",
        "observable",
        "alias",
        "missing",
        "no_reference",
        "infinite",
        "underflow",
        "bool",
        "duplicate",
        "magnitude",
        "no_quantity",
        "unit_system",
    ],
)
def test_fault_injection_in_normalized_inputs(tmp_path, change):
    path = _scalar(tmp_path)
    study = _load(path)
    qpath = path.parent / study["levels"][0]["qf_result"]
    rpath = path.parent / study["levels"][0]["reference_result"]
    q, r = _load(qpath), _load(rpath)
    val = q["quantities"]["tip_uz"]
    if change == "sign":
        val["value"] *= -1
    elif change == "factor":
        val["value"] *= 10
    elif change == "version":
        r["producer"]["version"] = "other"
    elif change == "units":
        val["unit"] = r["quantities"]["tip_uz"]["unit"] = "mm"
    elif change == "unit_change":
        del study["quantities"][0]["unit"]
        val["unit"] = r["quantities"]["tip_uz"]["unit"] = "mm"
    elif change == "level":
        study["levels"][0]["qf_result"] = study["levels"][1]["qf_result"]
    elif change == "observable":
        q["quantities"] = {"tip_ux": val}
    elif change == "alias":
        q["quantities"][" tip_uz "] = val
    elif change == "missing":
        q["quantities"] = {}
    elif change == "infinite":
        val["value"] = math.inf
    elif change == "bool":
        val["value"] = True
    elif change == "magnitude":
        val["value"] = 2**53 + 1
    elif change == "no_quantity":
        r["quantities"]["tip_uz"]["value"] = None
    elif change == "unit_system":
        q["units_system"] = r["units_system"] = "inconsistent"
    _write(qpath, q)
    _write(rpath, r)
    _write(path, study)
    if change == "no_reference":
        rpath.unlink()
    elif change == "duplicate":
        qpath.write_text('{"schema_version": 1,' + qpath.read_text(encoding="utf-8")[1:], encoding="utf-8")
    elif change == "underflow":
        qpath.write_text(qpath.read_text(encoding="utf-8").replace(str(val["value"]), "1e-9999"), encoding="utf-8")
    if change in {"sign", "factor"}:
        assert run_vnv_study(path, tmp_path / "out").status == "FAIL"
    else:
        with pytest.raises(InputValidationError):
            run_vnv_study(path, tmp_path / "out")


@pytest.mark.parametrize(
    "field,value",
    [("require_monotonic", "false"), ("error_resolution", -1), ("minimum_order", -1), ("minimum_order", True)],
)
def test_invalid_criteria_are_not_defaulted(tmp_path, field, value):
    path = build_vnv_study(tmp_path)
    data = _load(path)
    data["convergence"][0][field] = value
    _write(path, data)
    with pytest.raises(InputValidationError):
        VnvStudyLoader().load(path)


@pytest.mark.parametrize(
    "diagnostics,expected",
    [
        ({"status": "FAILED"}, "FAIL"),
        ({"run_verdict": "FAIL", "status": "PASS"}, "FAIL"),
        ({"numerical_status": "INCONCLUSIVE"}, "INCONCLUSIVE"),
        ({"execution_status": "PAUSED"}, "INCONCLUSIVE"),
        ({"warnings": ["limited"]}, "WARNING"),
        ({"errors": ["executor error"]}, "FAIL"),
    ],
)
def test_machine_diagnostics_and_cli_block_even_an_accepted_review(tmp_path, diagnostics, expected):
    path = _scalar(tmp_path)
    q = path.parent / _load(path)["levels"][0]["qf_result"]
    raw = _load(q)
    raw["diagnostics"].update(diagnostics)
    _write(q, raw)
    out = tmp_path / "out"
    args = Namespace(study=path, output=out, require_approval=True)
    assert command_vnv_compare(args) == int(ExitCode.QUALIFICATION_REJECTED)
    assert _load(out / "vnv_manifest.json")["status"] == expected


def test_preplanned_check_remains_required_if_a_producer_silently_omits_it(tmp_path, monkeypatch):
    path = build_vnv_study(tmp_path / "inputs", decision="accepted")
    monkeypatch.setattr(vnv_runner, "_deformation_checks", lambda level, artifacts: [])
    run = run_vnv_study(path, tmp_path / "out")
    assert run.status == "INCONCLUSIVE"
    assert len(run.evidence["missing"]) == 12
    assert set(run.evidence["missing"]) == {item for item in run.evidence["required"] if item.startswith("ART-")}


def test_zero_reference_scopes_and_extreme_scale_are_serializable(tmp_path):
    path = _scalar(tmp_path)
    study = _load(path)
    r = path.parent / study["levels"][0]["reference_result"]
    q = path.parent / study["levels"][0]["qf_result"]
    for source in (r, q):
        item = _load(source)
        item["quantities"]["tip_uz"]["value"] = 0.0
        _write(source, item)
    for floor, expect in [(None, "INCONCLUSIVE"), (0.0, "INCONCLUSIVE"), (1e-6, "PASS")]:
        spec = study["quantities"][0]
        if floor is None:
            del spec["absolute_floor"]
        else:
            spec["absolute_floor"] = floor
        _write(path, study)
        run = run_vnv_study(path, tmp_path / f"case-{floor}")
        assert run.automated_verdict == expect
        assert run.comparisons[0]["relative_error"] is None
        json.dumps(run.to_dict(), allow_nan=False)
    for source, scale in [(q, 1e308), (r, 1e-308)]:
        item = _load(source)
        item["visualization"]["deformation_scale"] = scale
        _write(source, item)
    run = run_vnv_study(path, tmp_path / "extreme")
    assert run.status == "FAIL"
    json.dumps(run.to_dict(), allow_nan=False)


@pytest.mark.parametrize(
    "stage,expected",
    [
        ("missing", "FAIL"),
        ("broken_json", "FAIL"),
        ("reader", "FAIL"),
        ("io_error", "FAIL"),
        ("wrong_cause", "FAIL"),
        ("typed_geometry", "EXPECTED_FAILURE"),
        ("serialization", "FAIL"),
        ("unexpected_success", "FAIL"),
        ("nonfinite", "FAIL"),
        ("incomplete", "FAIL"),
        ("positive", "PASS"),
    ],
)
def test_legacy_runner_distinguishes_a_missing_file_from_an_invalid_element(tmp_path, monkeypatch, stage, expected):
    from types import SimpleNamespace
    from solveur.core.errors import MeshValidationError
    from solveur.verification.framework import runner as legacy

    # Replace both dependencies before attempting even a missing-file test.
    # No physical executor, mesh reader or model is reachable.
    geometric = "Mesh validation failed: Element 0: invalid TET4 signed corner volume -1.666667e-01."

    def read(_):
        if stage == "reader":
            raise MeshValidationError(geometric)
        return object()

    def serialize():
        if stage == "serialization":
            raise MeshValidationError(geometric)
        if stage == "nonfinite":
            return {"status": "PASS", "max_displacement": math.inf}
        if stage == "incomplete":
            return {"status": "PASS", "run_verdict": "INCONCLUSIVE"}
        return {"status": "PASS", "max_displacement": 0.1}

    def execute(_):
        if stage == "io_error":
            raise OSError("log not accessible")
        if stage == "wrong_cause":
            raise MeshValidationError("missing boundary condition")
        if stage == "typed_geometry":
            raise MeshValidationError(geometric)
        return SimpleNamespace(to_dict=serialize)

    monkeypatch.setattr(legacy, "JsonModelReader", lambda: SimpleNamespace(from_dict=read))
    monkeypatch.setattr(legacy, "AnalysisRouter", lambda: SimpleNamespace(solve=execute))
    path = tmp_path / "examples/fake.json"
    if stage != "missing":
        path.parent.mkdir()
        path.write_text("{" if stage == "broken_json" else "{}", encoding="utf-8")
    contract = SimpleNamespace(
        case_id="SYNTHETIC",
        analysis_type="software",
        input_model="examples/fake.json",
        solver_configuration={},
        cost_profile="SMOKE",
        model_overrides={},
        oracle_configuration={},
        expected_failure=None if stage in {"positive", "nonfinite", "incomplete"} else "INVALID_ELEMENT",
    )
    env = {"source": {"sha": "abc1234"}, "captured_at_utc": "2026-01-01T00:00:00Z", "solver_version": "test"}
    result = legacy.VnvRunner(tmp_path)._run_case(contract, tmp_path, "F1", env, resume=False)
    data = _load(result)
    assert data["status"] == expected
    json.dumps(data, allow_nan=False)


def test_partial_artifacts_and_old_output_cannot_be_used_as_current_evidence(tmp_path):
    path = build_vnv_study(tmp_path / "in")
    output = tmp_path / "out"
    output.mkdir()
    prior = output / "comparison.json"
    prior.write_text('{"status": "PASS"}', encoding="utf-8")
    old = prior.read_bytes()
    with pytest.raises(InputValidationError, match="empty"):
        run_vnv_study(path, output)
    assert prior.read_bytes() == old
    (path.parent / "results/h1_qf.png").write_bytes(b"")
    with pytest.raises(InputValidationError, match="empty"):
        run_vnv_study(path, tmp_path / "new")
