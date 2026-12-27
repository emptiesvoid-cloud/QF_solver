"""Bounded development witnesses reconstructed from the 26 December audit."""
import numpy as np
import pytest

from solveur.core.assembly.assembler import GlobalAssembler
from solveur.core.errors import MeshValidationError
from solveur.core.model import BoundaryCondition, ElementDefinition, FiniteElementModel, NodalLoad
from solveur.core.router import AnalysisRouter
from solveur.core.solvers.static import LinearStaticSolver
from solveur.elements.solid.hex8 import Hex8Element
from solveur.elements.solid.hex20 import Hex20Element
from solveur.elements.solid.tet10 import Tet10Element
from solveur.materials.solid import NonlinearSolidMaterial

ELASTIC = dict(type="isotropic_3d", E=210000., nu=0.)
CUBIC = dict(ELASTIC, type="nonlinear_isotropic_3d", hardening=2.1e10)
J2 = dict(ELASTIC, type="von_mises_elastoplastic_3d", yield_stress=250.)
DOFS = ("UX", "UY", "UZ")
LINEAR = dict(type="linear_static", method="direct", residual_failure_tolerance=1e-8)
NEWTON = dict(type="nonlinear_static", method="newton_raphson", load_steps=6, max_iterations=40, tolerance=1e-10)


def single_dof(material, analysis=None):
    return FiniteElementModel(
        np.vstack((np.zeros(3), np.eye(3))), [ElementDefinition("TET4", (0, 1, 2, 3), "m")], {"m": material},
        [BoundaryCondition(i, DOFS[1:] if i == 1 else DOFS) for i in range(4)],
        [NodalLoad(1, "UX", 70.)], analysis=analysis or LINEAR,
    )


@pytest.mark.parametrize("law", [ELASTIC, CUBIC, J2], ids=["elastic", "cubic", "j2"])
def test_static_equilibrium_or_refusal(law):
    model = single_dof(law)
    try:
        result = AnalysisRouter().solve(model)
    except ValueError as exc:
        assert law != ELASTIC and "nonlinear_static" in str(exc)
        print(law["type"], str(exc))
    else:
        stress = result.element_results[0]["stress"][0]
        print(law["type"], "ux", result.displacements[3], "sigma", stress, "force", stress/6,
              "residual", result.solver["relative_residual_norm"])
        assert result.solver["relative_residual_norm"] <= 1e-8
        assert result.displacements[3] == pytest.approx(.002)
        assert stress / 6 == pytest.approx(70., rel=1e-12)
        assert law == ELASTIC
        return
    with pytest.raises(ValueError, match="nonlinear_static"):
        LinearStaticSolver().solve(model, detail_level="summary")
    for assemble in (GlobalAssembler().assemble_stiffness, GlobalAssembler().assemble_stiffness_and_mass):
        with pytest.raises(ValueError, match="nonlinear_static"):
            assemble(model, model.dof_manager())


@pytest.mark.parametrize("element", [Hex8Element, Hex20Element])
@pytest.mark.parametrize("case", ["corner", "interior"])
def test_invalid_hex_routes(element, case):
    corners = Hex8Element.node_signs.copy()
    if case == "corner":
        corners = (corners + 1) / 2
        corners[6] = .625
    coords = corners
    if element is Hex20Element:
        edges = ((0, 1), (0, 3), (0, 4), (1, 2), (1, 5), (2, 3),
                 (2, 6), (3, 7), (4, 5), (4, 7), (5, 6), (6, 7))
        coords = np.vstack((corners, [(corners[a]+corners[b])/2 for a, b in edges]))
    if case == "interior":
        x, y, z = coords.T
        coords = np.column_stack(((z-.1)*x, (z-.2)*y, z))
    family = "HEX8" if element is Hex8Element else "HEX20"
    model = FiniteElementModel(
        coords, [ElementDefinition(family, tuple(range(len(coords))), "m")], {"m": ELASTIC},
        [BoundaryCondition(i, DOFS[1:] if i == 1 else DOFS) for i in range(len(coords))],
        [NodalLoad(1, "UX", 1.)], analysis=LINEAR,
    )
    with pytest.raises(MeshValidationError, match="Jacobian"):
        AnalysisRouter().solve(model)
    with pytest.raises(ValueError, match="Jacobian"):
        element.integration_data(coords)


def tet10_mode():
    coords = Tet10Element.nodal_barycentric[:, 1:].copy()
    x, y, z = coords.T
    mode = np.column_stack((x*x/2 - x*y, x*x/2, z*0)).ravel()
    return coords, mode


@pytest.mark.parametrize("offset", [0., 1e-11])
def test_tet10_projected_response(offset):
    coords, mode = tet10_mode()
    coords[4, 0] += offset
    a = .005
    material = NonlinearSolidMaterial(210000., 0., hardening=2.1e10)
    force, tangent = Tet10Element(material).internal_force_and_tangent(coords, a*mode)
    q = 210000*a/60 + 2.1e10*a**3/210
    dq = 210000/60 + 3*2.1e10*a*a/210
    projected = (mode @ force, mode @ tangent @ mode)
    print(f"offset={offset} Q={projected[0]:.12g} dQ={projected[1]:.12g}")
    np.testing.assert_allclose(projected, (q, dq), rtol=1e-9 if offset else 1e-12)


def test_tet10_newton():
    coords, mode = tet10_mode()
    assert Tet10Element.edge_nodes[:3] == ((0, 1, 4), (1, 2, 5), (2, 0, 6))
    model = FiniteElementModel(
        coords, [ElementDefinition("TET10", tuple(range(10)), "m")], {"m": CUBIC},
        [BoundaryCondition(i, DOFS) for i, point in enumerate(coords) if point[0] == 0],
        [NodalLoad(i, "UX", force) for i, force in ((1, 60.), (4, -60.), (5, -60.), (6, 60.))],
        analysis=NEWTON,
    )
    result = AnalysisRouter().solve(model)
    exact = .005 * mode
    relative = np.linalg.norm(result.displacements-exact) / np.linalg.norm(exact)
    print(f"ux1={result.displacements[3]:.12g} relative={relative:.12g}")
    assert result.displacements[3] == pytest.approx(.0025, rel=1e-8)
    assert relative < 1e-8
    points = result.element_results[0]["integration_points"]
    assert len(points) == 64
    q = sum(p["weight"] * p["stress"][0] * (p["coordinates"][0]-p["coordinates"][1]) for p in points)
    assert q == pytest.approx(30, rel=1e-8)


@pytest.mark.parametrize("cylindrical", [False, True])
def test_orthotropic_recovery(cylindrical):
    material = dict(type="orthotropic_3d", E1=120000., E2=70000., E3=100000., nu12=.2, nu13=.2,
                    nu23=.2, G12=30000., G13=31000., G23=25000.)
    if cylindrical:
        material["orientation_field"] = dict(type="cylindrical_tangent", origin=[0, 0, 0], axis=[0, 0, 1])
        materials = {"a": material}
    else:
        materials = {"a": dict(material, orientation=np.eye(3).tolist()),
                     "b": dict(material, orientation=np.diag([-1, 1, -1]).tolist())}
    model = FiniteElementModel(
        np.array([[0, 0, 0], [0, 1, 0], [0, 0, 1], [1, 0, 0], [-1, 0, 0]]),
        [ElementDefinition("TET4", (0, 1, 2, 3), "a"), ElementDefinition("TET4", (0, 2, 1, 4), "a" if cylindrical else "b")],
        materials, [BoundaryCondition(i, DOFS[1:] if i == 1 else DOFS) for i in range(5)],
        [NodalLoad(1, "UX", 10.)], analysis=LINEAR,
    )
    result = AnalysisRouter().solve(model)
    assert result.solver["relative_residual_norm"] <= 1e-8
    global_shear = [e["stress"][3] for e in result.element_results]
    local_shear = [e["material_stress"][3] for e in result.element_results]
    shared = result.nodal_results[0]
    print(f"cylindrical={cylindrical} global={global_shear} local={local_shear} "
          f"node={shared.get('material_stress')} frame={shared.get('material_orientation')}")
    if not cylindrical:
        np.testing.assert_allclose(global_shear, [30, 30], rtol=1e-12)
        np.testing.assert_allclose(local_shear, [30, -30], rtol=1e-12)
    for row in result.nodal_results[:3]:
        assert row["stress"][3] == pytest.approx(30, rel=1e-12)
        assert not {"material_orientation", "material_stress", "material_strain"}.intersection(row)
        assert row["material_frame_status"] == "omitted_incompatible_frames"
    for row in result.nodal_results[3:]:
        assert np.linalg.det(row["material_orientation"]) == pytest.approx(1.)


def test_total_lagrangian_identity():
    model = single_dof(ELASTIC, dict(NEWTON, kinematics="total_lagrangian"))
    result = AnalysisRouter().solve(model)
    row = result.element_results[0]
    print(row["type"], row["kinematics"])
    assert row["type"] == "TET4_TOTAL_LAGRANGIAN"
    assert row["kinematics"] == "green_lagrange_second_piola"
    for item in (row, *row["integration_points"], *row["nodal_results"], *result.nodal_results):
        assert item["stress_measure"] == "SECOND_PIOLA_KIRCHHOFF"
        assert item["strain_measure"] == "GREEN_LAGRANGE"
    point = row["integration_points"][0]
    ux = result.displacements[3]
    green = ux + .5 * ux**2
    assert point["green_lagrange_strain"][0][0] == pytest.approx(green, rel=1e-11)
    assert point["second_piola_stress"][0][0] == pytest.approx(210000 * green, rel=1e-11)
    assert (1+ux)*row["stress"][0]/6 == pytest.approx(70., rel=1e-8)
