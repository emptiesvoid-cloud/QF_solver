"""Independent and scalar witnesses for the 0.3.2 throughput changes."""

import numpy as np
import pytest

from solveur.elements.solid.hex20 import Hex20Element
from solveur.elements.solid.tet10 import Tet10Element
from solveur.elements.solid.quadrature import tetra_lattice_points
from solveur.elements.solid.wedge6 import Wedge6Element
from solveur.paths import project_path


def test_tet10_lattice_preserves_scalar_values_after_mutations():
    corners = np.vstack((np.zeros(3), np.eye(3)))
    coords = np.vstack([corners, [(corners[a] + corners[b]) / 2 for a, b, _ in Tet10Element.edge_nodes]])
    points = tetra_lattice_points(4)
    for offset in (0.0, 0.037, 0.42, -0.75):
        coords[4, 1] = offset
        scalar = Tet10Element.jacobian_determinants(coords, points)
        batch = Tet10Element.jacobian_determinants(coords)
        np.testing.assert_array_equal(batch, scalar)
        batch[:] = np.nan
        np.testing.assert_array_equal(Tet10Element.jacobian_determinants(coords), scalar)
    assert scalar.min() != scalar.max()


def test_hex20_derivatives_include_faces_and_corners():
    # A serendipity shape is at most quadratic in any one coordinate.
    # A three-point one-sided stencil is exact for that polynomial.
    for p in [(-1.0, 1.0, -1.0), (1.0, 0.43, -0.28), (0.27, 0.41, 0.13), *Hex20Element.integration_points]:
        point = np.asarray(p)
        actual = Hex20Element.shape_derivatives_reference(point)
        for i in range(3):
            h = -0.125 if point[i] > 0 else 0.125
            step = h * np.eye(3)[i]
            shape = Hex20Element.shape_functions
            expected = (-3 * shape(point) + 4 * shape(point + step) - shape(point + 2 * step)) / (2 * h)
            np.testing.assert_allclose(actual[:, i], expected, atol=1e-14, rtol=2e-13)


def test_wedge6_both_rules_revalidate_changed_geometry():
    coords = Wedge6Element.reference_nodes.copy()
    for height in (1.0, 1.2):
        coords[3, 2] = height
        for rule, count in (("production", 6), ("reference", 100)):
            points = Wedge6Element.integration_data(coords, rule)
            assert len(points) == count
            for point, _, b, det in points:
                expected_b, expected_det = Wedge6Element.b_matrix(coords, point)
                assert det == expected_det
                np.testing.assert_array_equal(b, expected_b)
    coords[3] = coords[0]
    with pytest.raises(ValueError, match="coincident"):
        Wedge6Element.integration_data(coords)
    with pytest.raises(ValueError, match="coincident"):
        Wedge6Element.b_matrix(coords, (0.0, 0.0, 0.0))


def test_resource_search_rechecks_files_between_lookups(tmp_path):
    roots = (tmp_path / "a", tmp_path / "b")
    for root in roots:
        root.mkdir()
    target = "record.json"
    (roots[1] / target).write_text("{}")
    assert project_path(target, roots=roots) == roots[1] / target
    (roots[0] / target).write_text("{}")
    assert project_path(target, roots=roots) == roots[0] / target
    (roots[0] / target).unlink()
    assert project_path(target, roots=roots) == roots[1] / target


def test_tet10_lattice_at_sampled_jacobian_threshold():
    corners = np.vstack((np.zeros(3), np.eye(3)))
    unit = np.vstack([corners, [(corners[a] + corners[b]) / 2 for a, b, _ in Tet10Element.edge_nodes]])
    points = tetra_lattice_points(4)
    for side in (-1, 1):
        coords = unit * (np.cbrt(1e-14) * (1.0 + side * 1e-12))
        scalar = Tet10Element.jacobian_determinants(coords, points)
        np.testing.assert_array_equal(Tet10Element.jacobian_determinants(coords), scalar)
        assert bool(scalar.min() > 1e-14) == (side > 0)
        if side < 0:
            with pytest.raises(ValueError, match="sampled jacobian"):
                Tet10Element.stiffness_integration_rule(coords)
        else:
            assert Tet10Element.stiffness_integration_rule(coords)
