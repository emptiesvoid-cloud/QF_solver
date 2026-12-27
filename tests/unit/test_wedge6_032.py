"""Development witnesses for WEDGE6 polynomial integration and invariance."""

from math import factorial

import numpy as np

from solveur.elements.solid.wedge6 import Wedge6Element, _MASS_RULE
from solveur.materials.solid import SolidMaterial


def _tapered_nodes() -> np.ndarray:
    # x=(1+z)r, y=(1+2z)s, z=(t+1)/2.
    return np.asarray(((0, 0, 0), (1, 0, 0), (0, 1, 0),
                       (0, 0, 1), (2, 0, 1), (0, 3, 1)), dtype=float)


def test_mass_rule_integrates_reference_monomials() -> None:
    # Integral over r,s >= 0, r+s <= 1, -1 <= t <= 1.
    for i in range(4):
        for j in range(4 - i):
            for k in range(5):
                triangle = factorial(i) * factorial(j) / factorial(i + j + 2)
                line = 0.0 if k % 2 else 2.0 / (k + 1)
                actual = sum(w * r**i * s**j * t**k for (r, s, t), w in _MASS_RULE)
                np.testing.assert_allclose(actual, triangle * line, atol=2e-15, rtol=2e-14)


def test_six_point_rule_misses_tapered_mass_polynomial() -> None:
    # Pure scalar quadrature witness, independent of element matrices.
    # For x=(1+z)r, y=(1+2z)s, z=(t+1)/2 the first
    # diagonal mass integrand is (1-r-s)^2(1-z)^2(1+z)(1+2z).
    exact = (1.0 / 3.0 + 3.0 / 12.0 + 2.0 / 30.0) / 12.0
    def integrand(point: tuple[float, float, float]) -> float:
        r, s, t = point
        z = (t + 1.0) / 2.0
        return (1.0 - r - s)**2 * (1.0 - z)**2 * (1.0 + z) * (1.0 + 2.0 * z) / 2.0

    six = sum(w * integrand(p) for p, w in zip(
        Wedge6Element.integration_points, Wedge6Element.integration_weights, strict=True))
    enriched = sum(w * integrand(p) for p, w in _MASS_RULE)
    assert abs(six - exact) > 1e-4
    np.testing.assert_allclose(enriched, exact, atol=1e-15, rtol=1e-14)


def test_tapered_mass_matches_analytic_moments() -> None:
    # Integral Li*Lj on the triangle times integral of
    # z^p*(1-z)^q*(1+z)*(1+2z) on [0,1].
    expected = np.zeros((6, 6))
    for i in range(6):
        for j in range(6):
            triangle = (2.0 if i % 3 == j % 3 else 1.0) / 24.0
            p = int(i >= 3) + int(j >= 3)
            q = 2 - p
            line = sum(
                coefficient * factorial(p + power) * factorial(q)
                / factorial(p + power + q + 1)
                for power, coefficient in enumerate((1.0, 3.0, 2.0))
            )
            expected[i, j] = 7.0 * triangle * line
    element = Wedge6Element(SolidMaterial(E=100.0, nu=0.25, density=7.0))
    np.testing.assert_allclose(element.mass(_tapered_nodes()), np.kron(expected, np.eye(3)),
                               atol=2e-15, rtol=2e-14)


def test_mass_with_triangle_dependent_jacobian() -> None:
    # x=r, y=s, Z=z*(1+r+2s). The physical volume factor is L0 + 2 L1 + 3 L2.
    nodes = np.array([(0, 0, 0), (1, 0, 0), (0, 1, 0), (0, 0, 1), (1, 0, 2), (0, 1, 3)], dtype=float)
    element = Wedge6Element(SolidMaterial(E=100.0, nu=0.25, density=1.0))
    expected = np.zeros((6, 6))
    for i, j in np.ndindex(6, 6):
        line = 1 / 3 if i // 3 == j // 3 else 1 / 6
        for k, height in enumerate((1, 2, 3)):
            powers = np.bincount([i % 3, j % 3, k], minlength=3)
            triangle = np.prod([factorial(int(power)) for power in powers]) / factorial(5)
            expected[i, j] += line * height * triangle
    np.testing.assert_allclose(element.mass(nodes), np.kron(expected, np.eye(3)), atol=2e-15, rtol=2e-14)
    np.testing.assert_allclose(expected.sum(), 1.0, atol=1e-15)


def test_tapered_mass_and_stiffness_cyclic_permutation() -> None:
    element = Wedge6Element(SolidMaterial(E=100.0, nu=0.25, density=7.0))
    nodes = _tapered_nodes()
    for operation in (element.mass, element.stiffness):
        original = operation(nodes)
        for shift in range(3):
            lower = np.roll(np.arange(3), shift)
            # Reversing both triangle orientation and thickness preserves det J.
            for permutation in (np.r_[lower, lower + 3], np.r_[lower[::-1] + 3, lower[::-1]]):
                dofs = (3 * permutation[:, None] + np.arange(3)).reshape(-1)
                permuted = operation(nodes[permutation])
                np.testing.assert_allclose(permuted, original[np.ix_(dofs, dofs)], atol=5e-14, rtol=2e-13)


def test_affine_strain_on_tapered_prism() -> None:
    element = Wedge6Element(SolidMaterial(E=100.0, nu=0.25, density=7.0))
    nodes = _tapered_nodes()
    gradient = np.asarray(((0.1, 0.2, 0.3), (0.4, -0.2, 0.5), (-0.1, 0.6, 0.3)))
    displacement = (nodes @ gradient.T + (0.3, -0.4, 0.2)).reshape(-1)
    expected = (0.1, -0.2, 0.3, 0.6, 1.1, 0.2)
    for point in ((0.1, 0.2, -0.7), (0.3, 0.5, 0.8)):
        np.testing.assert_allclose(element.strain_at(nodes, displacement, point),
                                   expected, atol=1e-15, rtol=1e-14)
