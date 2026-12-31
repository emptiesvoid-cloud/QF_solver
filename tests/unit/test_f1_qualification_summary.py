"""Independent checks for the evidence and public decision layers."""

from __future__ import annotations

from itertools import product
from types import SimpleNamespace

import pytest

from solveur.core.evidence_status import aggregate_checks
from solveur.core.qualification import qualification_summary


_STATES = ("PASS", "WARNING", "FAIL", "INCONCLUSIVE", "NOT_RUN", "NOT_APPLICABLE", "PENDING_REVIEW", None)


@pytest.mark.parametrize("required,optional", product(_STATES, repeat=2))
def test_evidence_truth_table(required, optional):
    rows = [{"id": key, "status": s} for key, s in (("primary", required), ("secondary", optional)) if s]
    if "FAIL" in (required, optional):
        expected = "FAIL"
    elif required not in {"PASS", "WARNING"}:
        expected = "INCONCLUSIVE"
    elif required == "WARNING" or optional not in {"PASS", "NOT_APPLICABLE", "NOT_RUN", None}:
        expected = "WARNING"
    else:
        expected = "PASS"
    verdict = aggregate_checks(rows, required=["primary"], optional=["secondary"])
    assert verdict["status"] == expected
    assert verdict["missing"] == (["primary"] if required is None else [])
    assert aggregate_checks(reversed(rows), required=["primary"], optional=["secondary"]) == verdict


def test_catalogue_not_derived_from_the_observed_rows():
    first = {"id": "p", "status": "PASS"}
    assert aggregate_checks([], required=[])["status"] == "INCONCLUSIVE"
    assert aggregate_checks([first], required=[], optional=["p"])["status"] == "INCONCLUSIVE"
    assert aggregate_checks([first], required=["p", "q"])["missing"] == ["q"]
    for other in (first, {"id": "p", "status": "FAIL"}, {"id": "q", "status": "PASS"}):
        assert aggregate_checks([first, other], required=["p"])["status"] == "FAIL"
    assert aggregate_checks([{"id": "p", "status": "PASSED"}], required=["p"])["status"] == "FAIL"
    for plan in ([""], ["p", "p"], "p"):
        with pytest.raises(ValueError):
            aggregate_checks([], required=plan)
    with pytest.raises(ValueError):
        aggregate_checks([], required=["p"], optional=["p"])


def _summary(states=(), *, profile="engineering", status="PASS", counts=None, domain="PASS", **kwargs):
    payload = {
        "checks": [{"name": f"v{i}", "status": state} for i, state in enumerate(states)],
        "qualification": {
            "verification_profile": profile,
            "maturity": {"overall": "stable"},
            "units": {"system": "SI"},
            "qualification_domain": {"status": domain},
        },
    }
    if counts is not None:
        payload.update(detail="summary", diagnostic={"automatic_checks": counts})
    record = SimpleNamespace(audit=SimpleNamespace(to_dict=lambda: payload), status=status)
    return qualification_summary(record, **kwargs)


@pytest.mark.parametrize("profile", ["quick", "engineering", "strict", "qualification"])
def test_profile_maps_incomplete_evidence_without_creating_a_new_public_state(profile):
    adverse = "FAIL" if profile in ("strict", "qualification") else "WARNING"
    for states in ([], ["NOT_RUN"], ["INCONCLUSIVE", "PASS"], ["PENDING_REVIEW"], ["NOT_APPLICABLE"]):
        result = _summary(states, profile=profile)
        assert result["evidence_assessment"]["status"] == "INCONCLUSIVE"
        assert result["status"] == result["run_verdict"] == adverse
    assert _summary(["PASS"], profile=profile)["status"] == "PASS"
    assert _summary(["FAIL", "INCONCLUSIVE"], profile=profile)["status"] == "FAIL"
    assert _summary(["PASS"], profile=profile, status="INCONCLUSIVE")["status"] == adverse
    assert _summary(["PASS"], profile=profile, status="PAUSED")["status"] == adverse
    assert _summary(["PASS"], profile=profile, status="error")["status"] == "FAIL"
    assert _summary(["PASS"], profile=profile, domain="NOT_APPLICABLE")["status"] == "PASS"
    assert _summary(["PASS"], profile=profile, domain="INCONCLUSIVE")["status"] == adverse
    assert _summary(["PASS"], profile=profile, domain="FAIL")["status"] == "FAIL"


def test_named_plan_requires_individual_evidence_and_respects_optional_checks():
    plan = {"required_checks": ["v0"], "optional_checks": ["v1"]}
    assert _summary(["PASS"], **plan)["status"] == "PASS"
    assert _summary(["PASS", "INCONCLUSIVE"], **plan)["status"] == "WARNING"
    assert _summary(["INCONCLUSIVE", "PASS"], **plan)["evidence_assessment"]["status"] == "INCONCLUSIVE"
    assert _summary(["PASS", "FAIL"], **plan)["status"] == "FAIL"
    assert _summary(["PASS"], required_checks=["v0", "v1"])["evidence_assessment"]["plan"]["missing"] == ["v1"]
    with pytest.raises(ValueError):
        _summary(["PASS"], optional_checks=["v1"])


@pytest.mark.parametrize(
    "counts,states,status",
    [
        ({"PASS": 0, "FAIL": 0}, [], "WARNING"),
        ({"PASS": 4, "FAIL": 0, "WARNING": 0}, [], "PASS"),
        ({"PASS": 4, "FAIL": 1}, [], "FAIL"),
        ({"PASS": 4, "WARNING": 0}, ["WARNING"], "FAIL"),
        ({"PASS": 4, "INCONCLUSIVE": 1}, ["INCONCLUSIVE"], "WARNING"),
        ({"PASS": -1}, [], "FAIL"),
        ({"PASS": True}, [], "FAIL"),
        ({"PASS": 4.0}, [], "FAIL"),
        ({"PASSED": 4}, [], "FAIL"),
        ({"PASS": 0}, ["PASS"], "FAIL"),
    ],
)
def test_compact_legacy_audits_cannot_supply_a_missing_named_check(counts, states, status):
    assert _summary(states, counts=counts)["status"] == status
    assert _summary(states, counts=counts, required_checks=["independent-id"])["status"] != "PASS"


def test_public_assessment_compares_named_rows_and_compact_issues():
    from solveur.api import assess_result

    data = {
        "detail": "summary",
        "qualification": {"maturity": {"overall": "stable"}},
        "checks": [],
        "diagnostic": {"automatic_checks": {"PASS": 1}, "issue_checks": []},
    }
    result = SimpleNamespace(to_dict=lambda: data)
    assert assess_result(result)["status"] == "PASS"
    assert assess_result(result, required_checks=["proof"])["evidence_assessment"]["status"] == "INCONCLUSIVE"
    data["diagnostic"]["issue_checks"] = [{"name": "proof", "status": "FAIL"}]
    assert assess_result(result)["status"] == "FAIL"
    data["diagnostic"]["issue_checks"] = []
    data["numerical_status"] = "FAILED"
    assert assess_result(result)["status"] == "FAIL"
