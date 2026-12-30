"""Only integration routing with doubles, analytical section laws and guards."""

import numpy as np
import pytest

from solveur.core.model import FiniteElementModel
from solveur.io.json_reader import JsonModelReader
from solveur.loads import integration
from solveur.loads.entities import BodyLoad, GravityLoad
from solveur.mesh.validation import MeshValidator

BASIS = np.array([[0.8, 0, 0.6], [0, 1, 0], [-0.6, 0, 0.8]])


def _data(kind, densities, *, axes=np.eye(3), metadata=False, alias=False):
    xy = [[0, 0], [1, 0], [0, 0.5]] if kind == "MITC3" else [[0, 0], [1, 0], [1, 0.5], [0, 0.5]]
    nodes = np.c_[xy, np.zeros(len(xy))] @ axes.T
    plies = [
        dict(E1=140e9, E2=10e9, nu12=0.25, G12=5e9, G13=4e9, G23=3e9,
             angle_deg=0, thickness=0.01, **{"rho" if alias else "density": rho})
        for rho in densities
    ]
    material = dict(type="shell_laminate", plies=plies)
    if metadata:
        material["density"] = sum(densities) / len(densities)
    return dict(
        nodes=nodes.tolist(),
        elements=[dict(type=kind, nodes=list(range(len(xy))), material="skin")],
        materials={"skin": material},
        distributed_loads=[{"type": "gravity", "acceleration": [9.81, 0, 0]}],
    )


@pytest.mark.parametrize("kind", ["MITC3", "MITC4"])
@pytest.mark.parametrize("alias", [True, False])
@pytest.mark.parametrize("entry", ["strict", "python", "redundant"])
def test_density_from_plies(kind, entry, alias):
    data = _data(kind, (1000, 8000), metadata=entry == "redundant", alias=alias)
    if entry == "strict":
        model = JsonModelReader().from_dict(data)
    else:
        model = FiniteElementModel.from_raw(**data)
    errors = []
    MeshValidator._check_distributed_loads(model, errors)
    assert not errors


@pytest.mark.parametrize("case", ["empty", "wrong", "unknown", "negative", "nan", "conflict", "zero"])
def test_density_refusals(case):
    data = _data("MITC4", (1000, 8000))
    model = FiniteElementModel.from_raw(**data)
    raw = model.materials["skin"]
    if case == "empty":
        raw["plies"] = []
    elif case == "wrong":
        raw["density"] = 2000
    elif case == "unknown":
        raw["plies"][0].pop("E1")
    elif case == "negative":
        raw["plies"][1]["density"] = -8000
    elif case == "nan":
        raw["plies"][0]["density"] = float("nan")
    elif case == "conflict":
        raw["plies"][0]["rho"] = 999
    else:
        for ply in raw["plies"]:
            ply["density"] = 0
    errors = []
    MeshValidator._check_distributed_loads(model, errors)
    assert errors
    # The strict input schema still has no top-level laminate density field.
    with pytest.raises(ValueError):
        JsonModelReader().from_dict(_data("MITC4", (1000, 8000), metadata=True))


def _doubles(monkeypatch, kind, axes, densities):
    """Prescribe the continuum section inertia at a single analytical station.

    Its translation map averages the nodes. For the triangle the test
    bubble is constrained by a nonuniform partition of unity. This probes
    work transfer without calling the real mass or condensation kernels.
    """
    n = 3 if kind == "MITC3" else 4
    area = 0.25 if n == 3 else 0.5
    i0 = sum(densities) * 0.01
    i1 = (densities[1] - densities[0]) * 0.01**2 / 2
    i2 = sum(densities) * 0.01**3 / 3
    normal = axes[:, 2]
    spin = np.cross(normal, np.eye(3)).T
    rotation_weights = np.ones(n) / n
    if n == 3:
        # Integral of b=27 L1 L2 L3 is 9 A / 20.
        rotation_weights = 11 / 60 + (9 / 20) * np.array([0.2, 0.3, 0.5])
    section = np.block([
        [i0 * np.eye(3), -i1 * spin],
        [i1 * spin, i2 * (np.eye(3) - np.outer(normal, normal))],
    ])
    mean = np.hstack([np.diag([1/n] * 3 + [r] * 3) for r in rotation_weights])
    matrix = area * mean.T @ section @ mean

    def fake_mass(self, coords):
        assert self.material.surface_density == pytest.approx(i0)
        assert self.material.first_moment_density == pytest.approx(i1)
        return matrix

    def surface(coords, traction, pressure):
        assert pressure is None
        return np.tile(np.r_[area * traction / n, np.zeros(3)], n)

    monkeypatch.setattr(integration.Mitc3ShellElement, "mass", fake_mass)
    monkeypatch.setattr(integration.MITC4Element, "mass", fake_mass)
    monkeypatch.setattr(integration, "_mitc3_surface_vector", surface)
    monkeypatch.setattr(integration, "_mitc4_surface_vector", surface)
    return area, i0, i1, rotation_weights


@pytest.mark.parametrize("kind", ["MITC3", "MITC4"])
@pytest.mark.parametrize("densities", [(1000, 8000), (8000, 1000), (4500, 4500)])
@pytest.mark.parametrize("axes", [np.eye(3), BASIS, np.diag([1, -1, -1])], ids=["xy", "rot", "flip"])
@pytest.mark.parametrize("component", [0, 1, 2])
def test_gravity_virtual_work(monkeypatch, kind, densities, axes, component):
    model = FiniteElementModel.from_raw(**_data(kind, densities, axes=axes, metadata=True))
    area, i0, i1, weights = _doubles(monkeypatch, kind, axes, densities)
    g = axes[:, component] * (9.81 if component == 0 else -9.81)
    oracle_f = area * i0 * g
    oracle_m = area * i1 * np.cross(axes[:, 2], g)
    theta = -0.4 * axes[:, 1]
    integrator = integration.DistributedLoadIntegrator()
    local = integrator._body_vector(model, 0, GravityLoad(tuple(g)))
    f, m = integrator._local_balance(model, 0, local)
    torque = m - np.cross(model.nodes.mean(axis=0), f)
    nodal = local.reshape(-1, 6)
    work = np.sum(nodal[:, 3:] @ theta)
    print("F", f, "torque", torque, "work", work, "expected", oracle_m @ theta)
    np.testing.assert_allclose(f, oracle_f, rtol=1e-10, atol=1e-10)
    np.testing.assert_allclose(torque, oracle_m, rtol=1e-10, atol=1e-10)
    np.testing.assert_allclose(nodal[:, 3:], np.outer(weights, oracle_m), rtol=1e-10, atol=1e-10)
    assert work == pytest.approx(oracle_m @ theta, rel=1e-10, abs=1e-10)
    assert abs(torque @ axes[:, 2]) < 1e-10


@pytest.mark.parametrize("kind", ["MITC3", "MITC4"])
def test_body_force_is_not_gravity(monkeypatch, kind):
    densities = (1000, 8000)
    model = FiniteElementModel.from_raw(**_data(kind, densities, axes=BASIS))
    area, _, _, _ = _doubles(monkeypatch, kind, BASIS, densities)
    body = BodyLoad((2.0, -3.0, 4.0), coordinate_system="local")
    local = integration.DistributedLoadIntegrator()._body_vector(model, 0, body).reshape(-1, 6)
    np.testing.assert_allclose(local[:, :3].sum(axis=0), area * 0.02 * (BASIS @ body.value))
    np.testing.assert_array_equal(local[:, 3:], np.zeros_like(local[:, 3:]))

@pytest.mark.parametrize("case", ["density", "acceleration", "geometry", "zero"])
def test_failed_admission_never_calls_mass(monkeypatch, case):
    model = FiniteElementModel.from_raw(**_data("MITC3", (1000, 8000)))

    def forbidden(*args):
        pytest.fail("No element evaluation on inadmissible inputs")

    monkeypatch.setattr(integration.Mitc3ShellElement, "mass", forbidden)
    monkeypatch.setattr(integration, "_mitc3_surface_vector", forbidden)
    g = (0, 0, -9.81)
    if case == "density":
        model.materials["skin"]["rho"] = 17
    elif case == "acceleration":
        g = (2.0,)
    elif case == "geometry":
        model.nodes[2] = [0.0, 1.5e-14, 0.0]
    else:
        for ply in model.materials["skin"]["plies"]:
            ply["density"] = 0.0
    with pytest.raises(ValueError, match="density|acceleration|geometry"):
        integration.DistributedLoadIntegrator()._body_vector(model, 0, GravityLoad(g))
