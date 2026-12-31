"""Reference-map geometry tests, without a finite-element solve."""

import math

import numpy as np
import pytest

from solveur.elements.shell.mitc4 import MITC4Element, ShellMaterial
from solveur.mesh.quality import MeshQualityThresholds
from solveur.mesh.validation_geometry import check_element_geometry


def quad(a, scale, angle, shift):
    # X/L = r + (a-1)rs, Y/L = s + (a-1)rs, r,s in [0,1].
    xy = np.array([[0, 0], [1, 0], [a, a], [0, 1]], dtype=float)
    c, s = math.cos(angle), math.sin(angle)
    rotation = np.array([[c, -s], [s, c]])
    xy = scale * xy @ rotation.T + np.asarray(shift)
    return np.column_stack((xy, np.zeros(4)))


@pytest.mark.parametrize("a", [0.4, 0.45, 0.5])
@pytest.mark.parametrize("scale", [0.1, 1.0])
@pytest.mark.parametrize("angle", [0.0, 0.73])
@pytest.mark.parametrize("cyclic", [0, 1, 2, 3])
def test_closed_square_rejects_nonpositive_corner(a, scale, angle, cyclic):
    coords = np.roll(quad(a, scale, angle, (0.25, -0.5)), cyclic, axis=0)
    # Analytic minimum of det(dX/dxi), xi and eta in [-1,1].
    assert 0.25 * scale**2 * min(1.0, 2.0 * a - 1.0) <= 0.0
    shell = MITC4Element(ShellMaterial(E=1.0, nu=0.3, t=1.0))
    _, projected = shell.project_to_local_midplane(coords)
    with pytest.raises(ValueError, match="(?i)(jacobian|quadrilateral|inverted)"):
        shell._check_jacobian(projected)


@pytest.mark.parametrize("a", [0.6, 0.9, 1.0])
@pytest.mark.parametrize("scale", [0.1, 1.0])
@pytest.mark.parametrize("cyclic", [0, 1, 2, 3])
def test_closed_square_preserves_valid_convex_maps(a, scale, cyclic):
    coords = np.roll(quad(a, scale, 0.73, (0.25, -0.5)), cyclic, axis=0)
    assert 0.25 * scale**2 * min(1.0, 2.0 * a - 1.0) > 0.0
    shell = MITC4Element(ShellMaterial(E=1.0, nu=0.3, t=1.0))
    _, projected = shell.project_to_local_midplane(coords)
    shell._check_jacobian(projected)


@pytest.mark.parametrize("a", [0.4, 0.45, 0.5])
def test_mesh_validation_reports_impossible_map(a):
    errors, warnings = [], []
    check_element_geometry(MeshQualityThresholds(), 17, "MITC4", quad(a, 1.0, 0.0, (0, 0)), errors, warnings)
    assert any("MITC4" in message and "17" in message for message in errors)


@pytest.mark.parametrize("bad", [float("nan"), float("inf"), -float("inf")])
def test_direct_geometry_check_refuses_nonfinite_coordinates(bad):
    coords = np.array([[0., 0.], [1., 0.], [1., 1.], [0., 1.]])
    coords[0, 0] = bad
    shell = MITC4Element(ShellMaterial(E=1.0, nu=0.3, t=1.0))
    with np.errstate(invalid="ignore"):
        with pytest.raises(ValueError, match="(?i)(jacobian|quadrilateral|inverted)"):
            shell._check_jacobian(coords)


@pytest.mark.parametrize("a", [.4, .45, .5])
def test_direct_surface_guard_stops_before_integration(a, monkeypatch):
    from solveur.core.errors import InputValidationError
    from solveur.loads import integration

    # A sentinel for the first load quadrature operation, after geometry.
    class Guard:
        def __getattr__(self, attr):
            return getattr(np, attr)

        def zeros(self, size, *args, **kwargs):
            if size == 24:
                pytest.fail("surface quadrature reached")
            return np.zeros(size, *args, **kwargs)

    monkeypatch.setattr(integration, "np", Guard())
    with pytest.raises(InputValidationError, match="MITC4 surface load geometry"):
        integration._mitc4_surface_vector(quad(a, 1., 0., (0., 0.)), None, 1.)
