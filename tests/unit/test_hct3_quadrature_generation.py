"""Independent checks of the triangle rule. No global assembly or solve."""

from fractions import Fraction
from itertools import permutations
import math
from pathlib import Path
import subprocess
import sys

import numpy as np
import pytest

from solveur.experimental.shells.hct3 import geometry, q12, resources

pytestmark = pytest.mark.numerical_unit


def test_rebuild_q12_outside_the_source_tree(tmp_path):
    generator = Path(__file__).resolve().parents[2] / "scripts" / "generate_hct3_quadrature.py"
    isolated = tmp_path / "generate.py"
    isolated.write_bytes(generator.read_bytes())
    output = tmp_path / "rebuilt.npz"
    subprocess.run(
        [sys.executable, "-I", "-S", "-B", str(isolated), "--output", str(output)],
        check=True, cwd=tmp_path, timeout=30,
    )
    assert output.read_bytes() == resources.sealed_q12_bytes()


def test_q12_simplex_moments_through_degree_22():
    rule = q12.Rule.load(resources.sealed_q12_bytes())
    assert np.all(rule.weights > 0) and np.all(rule.L > 0)
    assert np.max(np.abs(rule.L.sum(axis=1) - 1)) <= 5e-16
    assert abs(math.fsum(rule.weights) - 0.5) <= 1e-15
    assert len(np.unique(rule.L, axis=0)) == 144
    powers = rule.L[:, :, None] ** np.arange(23)
    count = 0
    for degree in range(23):
        for i in range(degree + 1):
            for j in range(degree - i + 1):
                k = degree - i - j
                expected = math.factorial(i) * math.factorial(j) * math.factorial(k) / math.factorial(degree + 2)
                values = powers[:, 0, i] * powers[:, 1, j] * powers[:, 2, k]
                assert abs(math.fsum(rule.weights * values) / expected - 1) <= 2e-12
                count += 1
    assert count == 2300


def test_q12_mapping_and_orientation():
    rule = q12.Rule.load(resources.sealed_q12_bytes())
    vertices = np.array([[-0.25, 0.125], [0.75, -0.125], [1.125, 0.875]])
    a, b = vertices[1:] - vertices[0]
    area = (a[0] * b[1] - a[1] * b[0]) / 2
    centroid = vertices.mean(axis=0)
    second = (vertices.T @ vertices + 9 * np.outer(centroid, centroid)) / 12
    for order in permutations(range(3)):
        xy = vertices[list(order)]
        if (order[1] - order[0]) % 3 != 1:
            with pytest.raises(ValueError, match="reversed"):
                geometry.Triangle.from_points(xy, order)
            continue
        tri = geometry.Triangle.from_points(xy, order)
        points, weights = rule.mapped(tri)
        assert np.all(weights > 0)
        np.testing.assert_allclose(weights.sum(axis=1), area / 3, rtol=1e-13, atol=0)
        x, w = points.reshape(-1, 2), weights.ravel()
        np.testing.assert_allclose(w @ x / area, centroid, rtol=2e-12, atol=0)
        np.testing.assert_allclose((x.T * w) @ x / area, second, rtol=2e-12, atol=0)


def test_q12_local_contraction_against_closed_moments():
    tri = geometry.Triangle.from_points([(0, 0), (1, 0), (0.25, 0.5)])
    rule = q12.Rule.load(resources.sealed_q12_bytes())
    _, weights = rule.mapped(tri)
    form = q12.polar(tri)
    moments = q12.moments(form, rule, weights, "q12")
    # Independent reference on each third of the triangle, area = 1/12.
    exact = np.tile((np.eye(3, dtype=int).astype(object) + 1) * Fraction(1, 144), (3, 1, 1))
    assert np.max(abs(moments - exact)) <= Fraction(1, 10**13) * np.max(abs(exact))
    a, scale = q12.contract(form, 2, moments)
    b, denominator = q12.contract(form, 2, exact)
    measured = a * Fraction(1, scale)
    expected = b * Fraction(1, denominator)
    assert np.max(abs(measured - expected)) <= Fraction(1, 10**10) * np.max(abs(expected))
    u = np.array([Fraction(i % 7 - 3, 16) for i in range(27)], dtype=object)
    target = expected @ u
    assert np.max(abs(target)) > 0
    assert np.max(abs(measured @ u - target)) <= Fraction(1, 10**10) * np.max(abs(target))
