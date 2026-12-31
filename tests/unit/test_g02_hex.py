"""HEX body-load guards in isolation. No shape integration or element assembly."""

import numpy as np
import pytest

from solveur.core.errors import InputValidationError
from solveur.elements.solid.hex8 import Hex8Element
from solveur.elements.solid.hex20 import Hex20Element
from solveur.loads.integration import _hex8_body_vector, _hex20_body_vector

EDGES = (
    (0, 1), (0, 3), (0, 4), (1, 2), (1, 5), (2, 3),
    (2, 6), (3, 7), (4, 5), (4, 7), (5, 6), (6, 7),
)
OBLIQUE = np.array([[1.0, 0.3, 0.0], [0.0, 0.6, 0.2], [0.0, 0.0, 0.9]])


def _nodes(n, corners):
    if n == 8:
        return corners
    mids = [(corners[i] + corners[j]) / 2 for i, j in EDGES]
    return np.vstack((corners, mids))


@pytest.fixture(params=[8, 20], ids=["HEX8", "HEX20"])
def route(request, monkeypatch):
    n = request.param
    element, body = (Hex8Element, _hex8_body_vector) if n == 8 else (Hex20Element, _hex20_body_vector)
    # Keep every real geometry check, but skip every force accumulation.
    monkeypatch.setattr(element, "shape_functions", staticmethod(lambda point: ()))
    return n, element, body


@pytest.mark.parametrize("scale", [1e-6, 1e-5, 4e-5, 4.30e-5, 4.31e-5, 5e-5, 1e-3])
@pytest.mark.parametrize("mapping", ["cube", "oblique", "inverted"])
def test_body_geometry_scale(route, scale, mapping):
    n, element, body = route
    matrix, factor = {
        "cube": (np.eye(3), 1.0),
        "oblique": (OBLIQUE, 0.54),
        "inverted": (np.diag([-1.0, 1.0, 1.0]), -1.0),
    }[mapping]
    coords = _nodes(n, (scale / 2) * (Hex8Element.node_signs @ matrix.T))
    expected = (scale / 2)**3 * factor
    dets = [element.jacobian_determinant(coords, p) for p in element.integration_points]
    print(mapping, scale, expected, min(dets), max(dets))
    np.testing.assert_allclose(dets, expected, rtol=3e-12, atol=0)
    if factor < 0:
        with pytest.raises(ValueError):
            element.validate_geometry(coords)
        with pytest.raises(ValueError):
            body(coords, np.ones(3))
    else:
        element.validate_geometry(coords)
        np.testing.assert_array_equal(body(coords, np.ones(3)), np.zeros(3*n))


@pytest.mark.parametrize("factor", [1.0, 1000.0])
def test_consistent_length_units(route, factor):
    n, element, body = route
    # The physical force is unchanged when m and N/m^3 become mm and N/mm^3.
    edge = 4e-5 * factor
    coords = _nodes(n, (edge / 2) * Hex8Element.node_signs)
    density = np.array([3.0, -4.0, 5.0]) / factor**3
    np.testing.assert_allclose(edge**3 * density, [1.92e-13, -2.56e-13, 3.2e-13], rtol=1e-14, atol=0)
    element.validate_geometry(coords)
    assert not np.count_nonzero(body(coords, density))


@pytest.mark.parametrize("defect", ["collapse", "fold", "sliver", "nan", "subnormal", "overflow"])
def test_body_rejects_bad_geometry(route, defect):
    n, element, body = route
    corners = Hex8Element.node_signs.astype(float).copy()
    if defect == "collapse":
        corners[:, 2] = 0
    elif defect == "fold":
        # det J = 1 - 2.2 (1+xi)(1+eta)/8 is positive at all Gauss
        # points and negative at xi=eta=1, including on the quadratic map.
        corners[6, 2] -= 2.2
    elif defect == "sliver":
        corners *= np.array([1e4, 1e4, 1e-12])
    elif defect == "nan":
        corners[0, 0] = np.nan
    elif defect == "subnormal":
        corners *= 1e-103
    else:
        corners *= 1e104
    coords = _nodes(n, corners)
    if defect == "fold":
        assert min(element.jacobian_determinant(coords, p) for p in element.integration_points) > 0
        assert element.jacobian_determinant(coords, (1.0, 1.0, 1.0)) < 0
    if defect == "sliver":
        assert element.jacobian_determinant(coords, (0.0, 0.0, 0.0)) > 1e-14
        with pytest.raises(ValueError):
            element.validate_geometry(coords)
    with pytest.raises(InputValidationError):
        body(coords, np.ones(3))


@pytest.mark.parametrize("bad", [[1, 2], [0, np.inf, 1], [1, np.nan, 2]])
def test_body_guard_force(route, bad):
    n, _, body = route
    with pytest.raises(InputValidationError, match="finite force-density"):
        body(_nodes(n, Hex8Element.node_signs), np.asarray(bad))


@pytest.mark.parametrize("factor", [1.0, 1000.0])
@pytest.mark.parametrize("load_type", ["gravity", "body_force"])
def test_distributed_path_uses_family_gate(route, monkeypatch, factor, load_type):
    from solveur.core.model import FiniteElementModel
    from solveur.loads import integration

    n, _, body = route
    coords = _nodes(n, (2e-5 * factor) * Hex8Element.node_signs)
    # Force unit is N. The coherent mass unit changes from kg to tonne.
    density = 2700.0 / factor**4
    load = (
        dict(type="gravity", acceleration=[0.0, 0.0, -9.81 * factor])
        if load_type == "gravity"
        else dict(type="body_force", value=[0.0, 0.0, -26487.0 / factor**3])
    )
    model = FiniteElementModel.from_raw(
        nodes=coords.tolist(),
        elements=[dict(type=f"HEX{n}", nodes=list(range(n)), material="m")],
        materials={"m": dict(type="isotropic_3d", E=7e10 / factor**2, nu=0.3, density=density)},
        distributed_loads=[load],
    )
    calls = []

    def spy(points, force):
        calls.append(force.copy())
        return body(points, force)

    monkeypatch.setattr(integration, f"_hex{n}_body_vector", spy)
    result = integration.DistributedLoadIntegrator()._body_vector(model, 0, model.distributed_loads[0])
    assert not np.count_nonzero(result)
    np.testing.assert_allclose(calls, [[0.0, 0.0, -26487.0 / factor**3]], rtol=2e-15, atol=0)
