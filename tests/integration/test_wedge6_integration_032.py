"""Bounded development checks with independent small-prism references."""

import math

import numpy as np
import pytest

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
        (SurfaceLoad(0, "pressure", 2.0, face=1), (0, 0, -6), (-6, 4, 0)),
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


def test_distortion_volume_and_hidden_inversion() -> None:
    # For x=(1+a*z)r and y=(1+2*a*z)s, integrate the determinant
    # over the unit triangle and 0 <= z <= 1 independently.
    for taper in (0.0, 0.25, 1.0, 3.0):
        nodes = _NODES.copy()
        nodes[4, 0] = 1 + taper
        nodes[5, 1] = 1 + 2 * taper
        volume = 0.5 * (1 + 1.5 * taper + 2 * taper**2 / 3)
        np.testing.assert_allclose(Wedge6Element.volume(nodes), volume, rtol=2e-13)
    # Both Gauss line points have positive determinant, while the
    # determinant is negative between z=1/3 and z=2/3.
    folded = _NODES.copy()
    folded[4, 0] = -2.0
    folded[5, 1] = -0.5
    for point in Wedge6Element.integration_points:
        assert Wedge6Element.jacobian_determinant(folded, point) > 0
    with pytest.raises(ValueError, match="JACOBIAN_ORIENTATION_INVALID"):
        Wedge6Element.validate_geometry(folded)


def _stacked_prisms(length: float, layers: int, traction: np.ndarray) -> tuple[FiniteElementModel, np.ndarray]:
    """Two conforming triangles per layer, exact consistent linear end traction."""
    square = ((0, 0), (1, 0), (1, 1), (0, 1))
    faces = ((0, 1, 2), (0, 2, 3))
    nodes = [[x, y, length * i / layers] for i in range(layers + 1) for x, y in square]
    elements = [
        {"type": "WEDGE6", "nodes": [4 * j + a for j in (i, i + 1) for a in face], "material": "m"}
        for i in range(layers) for face in faces
    ]
    force = np.zeros(4)
    for face in faces:
        # Integral of N_i N_j is A (1 + delta_ij) / 12 on a triangle of area A = 1/2.
        for a in face:
            force[a] += (sum(traction[b] for b in face) + traction[a]) / 24
    model = FiniteElementModel.from_raw(
        nodes=nodes,
        elements=elements,
        materials={"m": {"type": "isotropic_3d", "E": 1200.0, "nu": 0.0, "density": 1.0}},
        fixed_dofs=[{"node": i, "dofs": ["UX", "UY", "UZ"]} for i in range(4)],
        loads=[{"node": 4 * layers + i, "dof": "UZ", "value": float(f)} for i, f in enumerate(force)],
        analysis={"type": "linear_static", "method": "direct"},
    )
    return model, force


def test_prism_interface_transmits_constant_traction() -> None:
    model, force = _stacked_prisms(4.0, 3, np.ones(4))
    result = AnalysisRouter().solve(model)
    expected = np.zeros_like(model.nodes, dtype=float)
    expected[:, 2] = model.nodes[:, 2] / 1200.0
    assert result.status == "PASS"
    np.testing.assert_allclose(result.displacements.reshape(-1, 3), expected, atol=1e-14, rtol=2e-12)
    np.testing.assert_allclose(force.sum(), 1.0, atol=1e-14)
    assert result.audit.equilibrium["force_balance_relative_error"] < 1e-12
    assert result.audit.equilibrium["moment_balance_relative_error"] < 1e-12


def test_end_moment_cantilever_refinement() -> None:
    # Exact 3D solution at nu=0: u_x = -k z^2/2, u_z = k (x-1/2) z.
    # Only sigma_zz = E k (x-1/2) is nonzero. E k = 12 gives a unit moment.
    x = np.array([-0.5, 0.5, 0.5, -0.5])
    for length in (2.0, 8.0):
        exact_work = 0.01 * length
        previous = 0.0
        for layers in (1, 2, 4, 8):
            model, force = _stacked_prisms(length, layers, 12.0 * x)
            result = AnalysisRouter().solve(model)
            assert result.status == "PASS"
            np.testing.assert_allclose([force.sum(), force @ x], [0.0, 1.0], atol=1e-14)
            ratio = float(force @ result.displacements.reshape(-1, 3)[-4:, 2]) / exact_work
            print(f"L={length:g} layers={layers} work/exact={ratio:.10f}")
            # Conforming nested spaces with exact stiffness and boundary work.
            assert previous < ratio <= 1.0 + 1e-12
            assert result.audit.equilibrium["linear_energy_identity_relative_error"] < 1e-12
            previous = ratio


def test_tapered_wedge_json_example(tmp_path) -> None:
    from pathlib import Path
    from xml.etree import ElementTree

    from solveur.api.public import load_model, solve_model
    from solveur.io.vtu_writer import VtuResultWriter

    model = load_model(Path(__file__).parents[2] / "examples/wedge6_032.json")
    result = solve_model(model)
    path = tmp_path / "prism.vtu"
    VtuResultWriter().write(result, model, path)
    grid = ElementTree.parse(path)
    assert grid.findtext(".//Cells/DataArray[@Name='types']") == "13"
    assert grid.findtext(".//Cells/DataArray[@Name='connectivity']") == "0 1 2 3 4 5"
    text = grid.findtext(".//PointData/DataArray[@Name='Displacement']")
    assert text
    np.testing.assert_allclose(np.fromstring(text, sep=" "), result.displacements, rtol=5e-12, atol=1e-15)
    assert result.status == "PASS" and result.element_count == 1
    assert result.displacements[11] > 0.0
    assert result.audit.equilibrium["force_balance_relative_error"] < 1e-12
    assert result.audit.equilibrium["moment_balance_relative_error"] < 1e-12
