"""Bounded development checks with independent small-prism references."""

import math

import numpy as np

from solveur.core.model import FiniteElementModel
from solveur.core.router import AnalysisRouter
from solveur.elements.solid.wedge6 import Wedge6Element
from solveur.loads.entities import BodyLoad, SurfaceLoad
from solveur.loads.integration import DistributedLoadIntegrator
from solveur.materials.solid import SolidMaterial


_NODES = np.asarray(((0, 0, 0), (1, 0, 0), (0, 1, 0),
                     (0, 0, 1), (1, 0, 1), (0, 1, 1)), dtype=float)


def _model(analysis: dict, nodes: np.ndarray = _NODES) -> FiniteElementModel:
    return FiniteElementModel.from_raw(
        nodes=nodes.tolist(),
        elements=[{"type": "WEDGE6", "nodes": list(range(6)), "material": "solid"}],
        materials={"solid": {"type": "isotropic_3d", "E": 100.0, "nu": 0.25, "density": 7.0}},
        fixed_dofs=[{"node": i, "dofs": ["UX", "UY", "UZ"]} for i in (0, 2, 3, 4, 5)],
        loads=[{"node": 1, "dof": "UX", "value": 1.0}],
        analysis=analysis,
    )


def _node_block_reference() -> tuple[float, float, float, float, float]:
    # Gradient of N1 is (1-z, 0, -x). Integrals over the unit
    # prism are int((1-z)^2)=1/6, int(x^2)=1/12, int(x(1-z))=1/12.
    lam = 40.0
    mu = 40.0
    return ((lam + 2 * mu) / 6 + mu / 12, mu / 4,
            mu / 6 + (lam + 2 * mu) / 12, -(lam + mu) / 12, 7.0 / 36)


def test_static_single_node_analytic_response() -> None:
    result = AnalysisRouter().solve(_model({"type": "linear_static", "method": "direct"}))
    kxx, _, kzz, kxz, _ = _node_block_reference()
    ux = 1.0 / (kxx - kxz * kxz / kzz)
    uz = -kxz * ux / kzz
    assert result.status == "PASS"
    np.testing.assert_allclose(result.displacements[3:6], (ux, 0.0, uz), rtol=2e-12, atol=1e-14)
    assert result.audit is not None
    assert result.audit.equilibrium["force_balance_relative_error"] < 1e-12
    assert result.audit.equilibrium["moment_balance_relative_error"] < 1e-12
    assert result.audit.equilibrium["linear_energy_identity_relative_error"] < 1e-12


def test_modal_single_node_analytic_spectrum() -> None:
    result = AnalysisRouter().solve(_model({"type": "modal", "method": "eigh", "modes": 3}))
    kxx, kyy, kzz, kxz, mass = _node_block_reference()
    delta = math.sqrt((kxx - kzz)**2 + 4 * kxz**2)
    expected = sorted(((kxx + kzz - delta) / (2 * mass), kyy / mass,
                       (kxx + kzz + delta) / (2 * mass)))
    np.testing.assert_allclose(result.eigenvalues, expected, rtol=2e-12, atol=1e-12)
    np.testing.assert_allclose(result.frequencies_hz, np.sqrt(expected) / (2 * math.pi), rtol=2e-12)


def test_tapered_distributed_load_resultants_and_moments() -> None:
    nodes = np.asarray(((0, 0, 0), (1, 0, 0), (0, 1, 0),
                        (0, 0, 1), (2, 0, 1), (0, 3, 1)), dtype=float)
    model = _model({"type": "linear_static", "method": "direct"}, nodes)
    integrator = DistributedLoadIntegrator()
    for load, expected_force, expected_moment in (
        (SurfaceLoad(0, "pressure", 2.0, face=1), (0, 0, -3), (-3, 2, 0)),
        (BodyLoad((0, 0, -2)), (0, 0, -19 / 6), None),
    ):
        vector = integrator.integrate(model, model.dof_manager(), load, 0).vector.reshape(6, 3)
        np.testing.assert_allclose(vector.sum(axis=0), expected_force, rtol=1e-12, atol=1e-13)
        if expected_moment is not None:
            np.testing.assert_allclose(np.cross(nodes, vector).sum(axis=0), expected_moment,
                                       rtol=1e-12, atol=1e-13)


def test_rigid_modes_and_rotation_on_tapered_prism() -> None:
    nodes = np.asarray(((0, 0, 0), (1, 0, 0), (0, 1, 0),
                        (0, 0, 1), (2, 0, 1), (0, 3, 1)), dtype=float)
    element = Wedge6Element(SolidMaterial(E=100, nu=0.25, density=7))
    stiffness = element.stiffness(nodes)
    for axis in np.eye(3):
        for field in (np.tile(axis, 6), np.cross(axis, nodes).reshape(-1)):
            assert np.linalg.norm(stiffness @ field) < 1e-12 * np.linalg.norm(stiffness) * np.linalg.norm(field)
    rotation = np.asarray(((0, -1, 0), (0, 0, 1), (-1, 0, 0)), dtype=float)
    transform = np.kron(np.eye(6), rotation)
    rotated = element.stiffness(nodes @ rotation.T + (2, -3, 4))
    np.testing.assert_allclose(rotated, transform @ stiffness @ transform.T, rtol=1e-12, atol=1e-12)


def test_bending_interpolation_energy_refinement() -> None:
    # nu=0 gives an exact pure-bending field with no transverse stress.
    # The nodal interpolation introduces gamma_xz=k*(z_mid-z).
    material = SolidMaterial(E=100, nu=0)
    element = Wedge6Element(material)
    length, curvature, mu = 4.0, 1e-3, 50.0
    base = _NODES[:3].copy()
    base[:, 0] -= 1 / 3
    exact = 100 * curvature**2 * length / 72
    for segments in (1, 2, 4):
        h = length / segments
        energy = 0.0
        for index in range(segments):
            nodes = np.vstack((base + (0, 0, index * h), base + (0, 0, (index + 1) * h)))
            x, _, z = nodes.T
            u = np.column_stack((curvature * z**2 / 2, np.zeros(6), -curvature * x * z)).reshape(-1)
            energy += 0.5 * float(u @ element.stiffness(nodes) @ u)
        expected = exact + mu * curvature**2 * length * h**2 / 48
        np.testing.assert_allclose(energy, expected, rtol=2e-12, atol=1e-17)
