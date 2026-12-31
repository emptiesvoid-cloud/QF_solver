"""First-ply indicators on prescribed stress paths, without an element solve."""

from decimal import Decimal, localcontext

import numpy as np
import pytest

from solveur.materials.composite import OrthotropicLamina
from solveur.materials.failure import CompositeFailureEvaluator, PlyStrengths
from solveur.materials.laminate import ClassicalLaminate, LaminaPly, LaminateShellMaterial
from solveur.post.shell_results import laminate_failure_summary, laminate_ply_results

LIMITS = PlyStrengths(1500e6, 1200e6, 50e6, 200e6, 75e6)


def _points(lower, upper, strengths=LIMITS):
    mat = OrthotropicLamina(140e9, 10e9, 0.25, 5e9, 1600, 4e9, 3e9)
    shell = LaminateShellMaterial(ClassicalLaminate((LaminaPly(mat, 0.02, 0.0, "test", strengths),)))

    def compliance(sigma):
        return np.array([-0.25 * sigma / 140e9, sigma / 10e9, 0.0])

    return laminate_ply_results(shell, compliance((lower + upper) / 2), compliance(upper - lower) / 0.02)


@pytest.mark.parametrize(
    "low,high,multiplier",
    [(-100, 20, x) for x in (0.5, 1, 2, 2.1, 2.5)]
    + [(20, -100, 1), (-100, -20, 1), (5, 20, 1), (-180, 40, 1), (40, -180, 1), (-198, 49, 1), (0, 0, 1)],
)
def test_reserve_envelope(low, high, multiplier):
    s = np.array([low, (low + high) / 2, high]) * multiplier
    rows = _points(s[0] * 1e6, s[2] * 1e6)
    indices = 0.015 * s + s**2 / 10000
    factors = [(50 if t > 0 else -200) / t if t else np.inf for t in s]
    result = laminate_failure_summary(rows)
    item = result["critical_by_criterion"]["tsai_wu"]
    print("MPa", s, "summary", item, "expected", min(factors))
    for p, fi, rf in zip(rows, indices, factors):
        data = p["failure_indices"]["tsai_wu"]
        assert data["index"] == pytest.approx(fi, abs=1e-10)
        if np.isfinite(rf):
            assert data["reserve_factor"] == pytest.approx(rf, rel=1e-10)
    assert item["index"] == pytest.approx(max(indices), abs=1e-10)
    assert result["all_passed"] == (max(indices) <= 1 + 1e-12)
    if not any(s):
        assert item["reserve_factor"] is None
        assert item.get("reserve_location") is None
        return
    assert item["reserve_factor"] == pytest.approx(min(factors), rel=1e-10)
    assert item["location"] == rows[np.argmax(indices)]["location"]
    assert item["reserve_location"]["location"] == rows[np.argmin(factors)]["location"]
    if min(s) == -180:
        assert item["reserve_factor"] < 1.20


def test_reserve_site_and_ties():
    first = _points(40e6, 40e6)[0]
    second = dict(_points(-180e6, -180e6)[-1], ply_index=2, ply_name="B")
    for rows in ([first, second], [second, first]):
        item = laminate_failure_summary(rows)["critical_by_criterion"]["tsai_wu"]
        assert item["ply_index"] == 0
        assert item["reserve_location"] == {"ply_index": 2, "ply_name": "B", "location": "upper", "z": 0.01}
    tie = dict(first, ply_index=1)
    item = laminate_failure_summary([tie, first])["critical_by_criterion"]["tsai_wu"]
    assert item["reserve_location"]["ply_index"] == item["ply_index"] == 1
    assert laminate_failure_summary([{}]) is None


def _oracle(stress, limits):
    # Independent bracketing on the polynomial. No floating root formula.
    with localcontext() as ctx:
        ctx.prec = 85
        x, y, t = map(Decimal.from_float, map(float, stress))
        xt, xc, yt, yc, shear, f = map(Decimal.from_float, map(float, vars(limits).values()))
        a = x / xt - x / xc + y / yt - y / yc
        b = x*x/(xt*xc) + y*y/(yt*yc) + 2*f*x*y/(xt*xc*yt*yc).sqrt() + (t/shear)**2

        def value(r):
            return r * (a + r * b)

        lo, hi = Decimal(0), Decimal(1)
        while value(hi) < 1:
            hi *= 2
        for _ in range(175):
            mid = (lo + hi) / 2
            if value(mid) < 1:
                lo = mid
            else:
                hi = mid
        return float(a + b), float(hi)


@pytest.mark.parametrize("factor", [1e-200, 1e-10, 1e-8, 1e-6, 1.0, 2.0])
@pytest.mark.parametrize("direction", [
    (-1200, 0, 0), (1500, 0, 0), (0, 50, 0), (0, -200, 0), (0, 0, 75), (320, 18, -22), (-100, -20, 15),
])
def test_root_homogeneity(direction, factor):
    stress = np.asarray(direction) * 1e6 * factor
    actual = CompositeFailureEvaluator.tsai_wu(stress, LIMITS)
    index, expected = _oracle(stress, LIMITS)
    print("Pa", stress, "RF", actual.reserve_factor, "expected", expected)
    assert actual.index == pytest.approx(index, abs=1e-10 * max(1, abs(index)))
    assert actual.reserve_factor == pytest.approx(expected, rel=1e-10, abs=0)
    boundary = CompositeFailureEvaluator.tsai_wu(stress * actual.reserve_factor, LIMITS)
    assert boundary.index == pytest.approx(1.0, abs=1e-10)


def test_root_cancellation():
    strengths = PlyStrengths(100e6, 4e23, 50e6, 200e6, 75e6)
    result = CompositeFailureEvaluator.tsai_wu(np.array([95e6, 0, 0]), strengths)
    assert result.reserve_factor == pytest.approx(100 / 95, rel=1e-12)
    assert result.passed
    assert CompositeFailureEvaluator.tsai_wu(np.zeros(3), strengths).reserve_factor is None

@pytest.mark.parametrize("rf", [float("inf"), float("nan"), -1.0, 0.0, None])
def test_invalid_reserve_cannot_disappear(rf):
    rows = _points(-180e6, 40e6)
    rows[0]["failure_indices"]["tsai_wu"]["reserve_factor"] = rf
    with pytest.raises(ValueError, match="reserve factor"):
        laminate_failure_summary(rows)


def test_zero_index_does_not_imply_zero_stress():
    # L+Q = 0 away from the origin, for sigma_2 = Yt - Yc.
    item = CompositeFailureEvaluator.tsai_wu(np.array([0, -150e6, 0]), LIMITS)
    assert item.index == pytest.approx(0.0, abs=1e-14)
    assert item.reserve_factor == pytest.approx(4.0 / 3)
    symmetric = PlyStrengths(1500e6, 1200e6, 200e6, 200e6, 75e6)
    summary = laminate_failure_summary(_points(-100e6, 20e6, symmetric))
    both = summary["critical_by_criterion"]["tsai_wu"]
    assert both["reserve_factor"] == pytest.approx(2)
    assert both["location"] == both["reserve_location"]["location"] == "lower"
