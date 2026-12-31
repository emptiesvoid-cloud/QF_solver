"""Tsai-Hill domain and floating-point guards without a FEM calculation."""

from fractions import Fraction
from math import sqrt

import numpy as np
import pytest

from solveur.materials.failure import CompositeFailureEvaluator, PlyStrengths


def strengths(x=50.0, y=200.0):
    return PlyStrengths(Xt=x, Xc=x, Yt=y, Yc=y, S12=40.0)


@pytest.mark.parametrize("ratio", [2.0, 2.1, 4.0, 10.0])
@pytest.mark.parametrize("sign", [-1.0, 1.0])
@pytest.mark.parametrize("scale", [1e-3, 1.0, 1e3])
def test_indefinite_or_singular_same_sign_quadrant_is_rejected(ratio, sign, scale):
    material = strengths(x=50.0, y=ratio * 50.0)
    with pytest.raises(ValueError, match="Tsai-Hill.*Y < 2 X"):
        CompositeFailureEvaluator.tsai_hill(np.array([sign * 100, sign * 200, 0]) * scale, material)


@pytest.mark.parametrize("sign", [-1.0, 1.0])
def test_opposite_sign_stresses_remain_admissible(sign):
    result = CompositeFailureEvaluator.tsai_hill(np.array([sign * 100, -sign * 200, 0]), strengths())
    # 4 + 8 + 1 for the documented coefficients, despite Y > 2 X.
    assert result.index == pytest.approx(13.0)
    assert result.reserve_factor == pytest.approx(1.0 / sqrt(13.0))
    assert not result.passed


@pytest.mark.parametrize("ratio", [0.5, 1.0, 1.9, 1.99])
@pytest.mark.parametrize("sign", [-1.0, 1.0])
def test_positive_same_sign_quadrants_preserve_the_documented_quadratic(ratio, sign):
    material = strengths(x=50.0, y=ratio * 50.0)
    sigma = np.array([sign * 20.0, sign * 40.0, 5.0])
    result = CompositeFailureEvaluator.tsai_hill(sigma, material)
    x, y, s1, s2, t = map(Fraction.from_float, (50.0, ratio * 50.0, *sigma))
    expected = (s1 / x) ** 2 - s1 * s2 / x**2 + (s2 / y) ** 2 + (t / 40) ** 2
    assert result.index == pytest.approx(float(expected), rel=5e-14, abs=1e-16)
    assert result.reserve_factor == pytest.approx(1.0 / sqrt(float(expected)), rel=5e-14)
    assert sum(result.components.values()) == pytest.approx(result.index, rel=5e-14, abs=1e-16)


@pytest.mark.parametrize("stress,expected", [([0, 0, 0], 0), ([100, 0, 0], 4), ([0, 200, 0], 1), ([0, 0, 40], 1)])
def test_zero_and_single_component_controls(stress, expected):
    result = CompositeFailureEvaluator.tsai_hill(np.array(stress), strengths())
    assert result.index == expected
    assert (result.reserve_factor is None) == (expected == 0)


def test_pure_transverse_stress_does_not_evaluate_unused_overflowing_ratio():
    x, y = 2.0**-500, 2.0**600
    material = PlyStrengths(Xt=x, Xc=x, Yt=y, Yc=y, S12=1.0)
    result = CompositeFailureEvaluator.tsai_hill(np.array([0.0, y, 0.0]), material)
    assert result.index == 1.0
    assert result.reserve_factor == 1.0
    assert result.components["interaction"] == 0.0


def test_selected_tensile_and_compressive_strengths_are_independent():
    material = PlyStrengths(Xt=50., Xc=200., Yt=100., Yc=150., S12=40.)
    with pytest.raises(ValueError, match="Tsai-Hill.*Y < 2 X"):
        CompositeFailureEvaluator.tsai_hill(np.array([10., 20., 0.]), material)
    compression = CompositeFailureEvaluator.tsai_hill(np.array([-10., -20., 0.]), material)
    assert compression.index > 0.0
    assert CompositeFailureEvaluator.maximum_stress(np.array([100., 200., 0.]), material).index == 2.0
    assert np.isfinite(CompositeFailureEvaluator.tsai_wu(np.array([100., 200., 0.]), material).index)


def test_near_singular_positive_form_does_not_cancel_to_false_pass():
    x = 1.0
    y = 2.0 - 2.0**-52
    s1 = 3.0 * 2.0**24 + 2.0**-27
    s2 = 2.0 * s1
    shear = 11.0 / 16.0
    material = PlyStrengths(Xt=x, Xc=x, Yt=y, Yc=y, S12=1.0)
    result = CompositeFailureEvaluator.tsai_hill(np.array([s1, s2, shear]), material)
    fx, fy, f1, f2, ft = map(Fraction.from_float, (x, y, s1, s2, shear))
    exact = (f1 / fx) ** 2 - f1 * f2 / fx**2 + (f2 / fy) ** 2 + ft**2
    assert float(exact) > 1.0
    assert result.index == pytest.approx(float(exact), rel=5e-15)
    assert result.reserve_factor == pytest.approx(1.0 / sqrt(float(exact)), rel=5e-15)
    assert not result.passed


@pytest.mark.parametrize("stress", [[1e-300, 0, 0], [1e300, 1e300, 0]])
def test_unrepresentable_nonzero_index_is_not_reported_as_pass(stress):
    with pytest.raises(ValueError, match="Tsai-Hill"):
        CompositeFailureEvaluator.tsai_hill(np.array(stress), strengths(x=50, y=50))
