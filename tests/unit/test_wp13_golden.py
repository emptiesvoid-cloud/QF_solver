"""WP13 catalogue and offline replay contracts, plus one explicit native selection."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from scripts import run_wp13_golden as golden
from scripts.wp_catalogue_contracts import WP13, bound_cases
from solveur.verification.v2 import (
    ExecutionOutput,
    VnvExecutionError,
    VnvRunner,
    VnvSchemaError,
    load_cases,
    load_json_strict,
    replay_case,
)


def test_wp13_catalog_covers_the_declared_golden_set() -> None:
    cases = load_cases(WP13)
    assert len(cases) == 9
    assert len({case.case_id for case in cases}) == 9
    assert {case.element for case in cases} >= {"TET4", "TET10", "HEX8", "HEX20", "WEDGE6", "PYRAMID5"}
    assert all(case.provenance["source_snapshot"] == "94ce10a53e31ad6884383c7ec8ce1761d9533eff" for case in cases)
    assert all(case.provenance["artifact_classification"] == "CONTROLLED_PROOF" for case in cases)
    material_case, = (case for case in bound_cases(WP13) if case.analysis == "material_point")
    assert golden._j2_has_reference(material_case) == (
        golden.ROOT / "qualification/vnv/references/abaqus_j2_uniaxial_2024.json"
    ).is_file()
    limits = golden._j2_limits(external=False)
    assert len(limits) == 29 and len(golden._j2_limits(external=True)) == 30
    checks = [dict(name=name, value=value, limit=value, status="PASS") for name, (_, value) in limits.items()]
    golden._check_j2(checks, external=False)
    for broken in (checks[:-1], checks[:-1] + [checks[0]], checks[:1] + checks, []):
        with pytest.raises(ValueError, match="Incomplete J2"):
            golden._check_j2(broken, external=False)
    for mutation in ({"limit": 1.0}, {"value": float("nan")}, {"status": "FAIL"}, {"value": 2.0e-6}):
        with pytest.raises(ValueError, match="Unverified J2"):
            golden._check_j2([checks[0] | mutation, *checks[1:]], external=False)
    for old, new in zip(cases, bound_cases(WP13), strict=True):
        assert old.case_id == new.case_id and old.tolerance == new.tolerance
        assert old.model_input == new.model_input and old.observables == new.observables
        expected = old.oracle.to_dict()
        metadata = expected["provenance"]
        metadata["declaration_status"] = metadata.pop("status")
        assert new.oracle.to_dict() == expected


def test_wp13_golden_run_and_replay_are_deterministic(tmp_path: Path) -> None:
    """Exercise all nine records without dispatching a solver in remaining-software."""
    path = WP13.with_name("evidence.json")
    assert hashlib.sha256(path.read_bytes()).hexdigest() == "a967485b016e1bd81442967a8be93c6b78c6ec114ca8ab8e05e5598c8be8d856"
    archive = load_json_strict(path)
    cases = bound_cases(WP13, archive_double=True)
    source = "94ce10a53e31ad6884383c7ec8ce1761d9533eff"
    assert {row["source_sha"] for row in archive} == {source}
    assert [row["case_id"] for row in archive] == [case.case_id for case in cases]
    rows = {row["case_id"]: row for row in archive}

    def execute(case):
        row = rows[case.case_id]
        if case.case_id == "WP13-PREFLIGHT-UNKNOWN-ELEMENT":
            assert row["verdict"] == "EXPECTED_FAILURE_PASS" and row["failure_reason"] == "UNKNOWN_ELEMENT"
            raise VnvExecutionError(stage="descriptor_preflight", reason="UNKNOWN_ELEMENT", error_code="UNKNOWN_ELEMENT")
        assert row["verdict"] == "PASS"
        assert set(row["observables"]) == set(case.observables)
        return ExecutionOutput(row["observables"])

    runner = VnvRunner(source_sha=source, environment={"test": "wp13_archive_double"})
    records = [runner.run(case, execute) for case in cases]
    assert [record.verdict for record in records] == ["PASS"] * 8 + ["EXPECTED_FAILURE_PASS"]
    for case, prior in zip(cases, records, strict=True):
        ok, reason, current = replay_case(case, execute, prior, source_sha=source)
        assert ok and reason == "PASS" and current is not None
        assert current.provenance["observation_origin"] == "archive_double"
    ok, reason, current = replay_case(bound_cases(WP13)[0], execute, records[0], source_sha=source)
    assert not ok and reason == "EXECUTION_KEY_MISMATCH" and current is None

    def wrong_stage(case):
        raise VnvExecutionError(stage="load", reason="UNKNOWN_ELEMENT", error_code="UNKNOWN_ELEMENT")

    assert runner.run(cases[-1], wrong_stage).verdict == "INVALID_EVIDENCE"
    with pytest.raises(RuntimeError, match="approved-fem"):
        _require_native_route("tests/unit/test_wp13_golden.py::test_wp13_native_golden_run_and_replay", (), None)
    output = tmp_path / "incomplete.json"
    for broken in ([], archive[:-1], archive[:-1] + [archive[0]], archive[::-1]):
        output.write_text(json.dumps(broken), encoding="utf-8")
        with pytest.raises(VnvSchemaError, match="complete ordered catalogue"):
            golden.replay(output)


def _require_native_route(node, plugins, diagnostic) -> None:
    """Check dispatch only. The external supervisor is the admission authority."""
    if diagnostic is not None:
        if diagnostic.authorized_node() == node:
            return
        raise RuntimeError("Unbound WP13 diagnostic.")
    # Only the approved-fem worker installs this fixture, after validating
    # the complete ordered selection. Do not consume a WEDGE15 permit.
    routes = {(type(p).__module__, type(p).__name__): p for p in plugins}
    suite = routes.get(("ci_main_reviewed_suite", "ExactSuite"))
    if (("qf_cicd_ph.reference", "Fixture") not in routes
            or suite is None or node not in suite.expected):
        raise RuntimeError("WP13 requires approved-fem or an individually supervised diagnostic.")


def test_wp13_native_golden_run_and_replay(tmp_path: Path, request: pytest.FixtureRequest) -> None:
    """Approved FEM only. Retain the entire original native run AND replay."""
    manager = request.config.pluginmanager
    _require_native_route(request.node.nodeid, manager.get_plugins(), manager.get_plugin("qf_wp13_diagnostic"))
    output = tmp_path / "golden-evidence.json"
    assert golden.run(output) == {"EXPECTED_FAILURE_PASS": 1, "PASS": 8}
    records = load_json_strict(output)
    cases = bound_cases(WP13)
    assert len(records) == 9
    assert [row["case_id"] for row in records] == [case.case_id for case in cases]
    assert [row["verdict"] for row in records] == ["PASS"] * 8 + ["EXPECTED_FAILURE_PASS"]
    assert {row["source_sha"] for row in records} == {golden._source_sha()}
    assert all(row["result_digest"] and row["execution_key"] for row in records)
    assert all(row["provenance"]["observation_origin"] == "native" for row in records)
    assert golden.replay(output) == {"PASS": 9, "MISMATCH": 0}
