"""Independent software regressions for named evidence and inclusive slope bounds."""

from itertools import permutations
import math
from types import SimpleNamespace

import pytest

from solveur.api import assess_result
from solveur.core.evidence_status import aggregate_checks
from solveur.verification.vnv_comparison import order_fit


def _assess(rows, *, required=("force",), optional=("work",), reported=None, profile="strict"):
    payload = {
        "checks": rows,
        "qualification": {"maturity": {"overall": "stable"}, "verification_profile": profile},
    }
    if reported is not None:
        payload["diagnostic"] = {"issue_checks": reported}
    result = SimpleNamespace(status="SUCCESS", audit=SimpleNamespace(to_dict=lambda: payload))
    return assess_result(result, required_checks=required, optional_checks=optional)


@pytest.mark.parametrize(
    "rows,expected",
    [
        ([{"name": "force", "id": "unrelated"}], "FAIL"),
        ([{"id": "unrelated", "name": "force"}], "FAIL"),
        ([{"name": "force", "id": "work"}], "FAIL"),
        ([{"name": "force", "id": ""}], "FAIL"),
        ([{"name": "force", "id": None}], "FAIL"),
        ([{"id": "force", "name": ["force"]}], "FAIL"),
        ([{"name": "force", "id": " force "}], "FAIL"),
        ([{"name": "force"}, {"id": "force"}], "FAIL"),
        ([{"name": "force"}, {"name": "work", "id": "force"}], "FAIL"),
        ([{"id": "force"}, {"name": "work"}, {"id": "work"}], "FAIL"),
        ([{"id": "force"}, {"id": "other"}], "FAIL"),
        ([{"name": "force"}, {}], "FAIL"),
        ([{"name": "work"}], "INCONCLUSIVE"),
        ([{"id": "force"}], "PASS"),
        ([{"name": "force"}], "PASS"),
        ([{"name": "force", "id": "force"}, {"id": "work"}], "PASS"),
    ],
)
def test_named_plan_has_one_unambiguous_match_per_measurement(rows, expected):
    checks = [{**item, "status": "PASS"} for item in rows]
    for sequence in permutations(checks):
        report = _assess(list(sequence))
        assert report["evidence_assessment"]["plan"]["status"] == expected
        assert report["status"] == ("PASS" if expected == "PASS" else "FAIL")
        assert aggregate_checks(sequence, required=["force"], optional=["work"])["status"] == expected


def test_named_plan_rejects_crossed_diagnostics_and_nonunique_plans():
    for required, optional in ((["force", "force"], []), (["force"], ["force"]), ([" force "], [])):
        with pytest.raises(ValueError):
            _assess([], required=required, optional=optional)
    rows = [{"name": "force", "status": "PASS"}, {"name": "work", "status": "NOT_RUN"}]
    ok = {"id": "work", "status": "NOT_RUN"}
    assert _assess(rows, reported=[ok])["status"] == "PASS"
    contradiction = {"id": "force", "name": "work", "status": "NOT_RUN"}
    assert _assess(rows, reported=[contradiction])["status"] == "FAIL"
    for profile in ("quick", "engineering", "strict", "qualification"):
        for bad in (dict(id="work"), dict(id="unknown"), dict(verdict="FAIL")):
            assert _assess([dict(rows[0], **bad)], profile=profile)["status"] == "FAIL"
    for order in permutations([{"name": "force", "status": "FAIL"}, {"id": "force", "status": "PASS"}]):
        report = _assess(list(order))["evidence_assessment"]["plan"]
        assert report["invalid"] and report["status"] == "FAIL"
        assert report["missing"] == ["force"]


@pytest.mark.parametrize(
    "sizes,errors,bound",
    [
        ([16, 8, 4, 2, 1], [512, 128, 64, 8, 2], 2.0),
        # Pair products of h are constant. The interior pair has a different coefficient.
        ([32, 8, 4, 1], [1024, 96, 24, 1], 2.0),
        ([64, 16, 4, 1], [1024, 192, 24, 2], 1.5),
        ([9, 6, 3, 1.5, 1], [1, 2, 7, 2, 1], 0.0),
        ([18, 12, 6, 3, 2], [324, 288, 54, 18, 4], 2.0),
    ],
)
def test_inclusive_boundary_by_exact_cancellation(sizes, errors, bound):
    # A symmetric residual in log space has zero covariance with the abscissa.
    center = order_fit(sizes, errors, 0, bound)
    assert center["observed_order"] == bound
    assert center["order_status"] == "PASS"
    for towards, expected in ((math.inf, "FAIL"), (0.0, "PASS")):
        perturbed = errors[:-1] + [math.nextafter(errors[-1], towards)]
        assert order_fit(sizes, perturbed, 0, bound)["order_status"] == expected
    assert order_fit(sizes, errors, min(errors), bound)["order_status"] == "INCONCLUSIVE"
    # For 0 + the smallest subnormal the interval can still straddle the bound.
    assert order_fit(sizes, errors, 0, math.nextafter(bound, math.inf))["order_status"] != "PASS"


def test_an_unproved_equality_does_not_pass_by_display_rounding():
    # 2**-6 is exact. A one-ulp change to the fine error makes the slope lower.
    fine = math.nextafter(2.0**-6, math.inf)
    errors = [1.0, 0.25, 0.0625, fine]
    assert order_fit([8, 4, 2, 1], errors, 0, 2)["order_status"] == "FAIL"
    assert order_fit([16, 8, 4, 2, 1], [512, 128, None, 8, 2], 0, 2)["order_status"] == "INCONCLUSIVE"
    # This ratio is outside the exact certificate's exponent budget.
    high = order_fit([4, 2, 1], [2**66, 2**33, 1], 0, 33)
    assert high["observed_order"] == 33 and high["order_status"] == "INCONCLUSIVE"
