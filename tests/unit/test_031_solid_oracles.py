"""Analytical inputs for geometry, material, quadrature and post-processing only."""
from math import comb

import numpy as np
import pytest

from solveur.compatibility import preflight_model
from solveur.core.model import ElementDefinition, FiniteElementModel
from solveur.elements.solid.hex8 import Hex8Element
from solveur.elements.solid.hex20 import Hex20Element
from solveur.elements.solid.tet10 import Tet10Element
from solveur.elements.solid.total_lagrangian_j2 import TotalLagrangianJ2Tet4Element
from solveur.materials.factory import MaterialFactory
from solveur.materials.solid import NonlinearSolidMaterial, SolidMaterial, VonMisesElastoplasticMaterial
from solveur.mesh.quality_contract import INVALID, assess_element
from solveur.post.stress import StressPostProcessor


def test_material_point_and_dispatch():
    # Unit simplex, one free axial displacement. At the linear prediction,
    # integrate the point stress on the plane normal to x (grad N1 = e_x).
    strain = np.array([6*70/210000, 0, 0, 0, 0, 0])
    data = [dict(type="isotropic_3d"), dict(type="nonlinear_isotropic_3d", hardening=2.1e10),
            dict(type="von_mises_elastoplastic_3d", yield_stress=250.)]
    for i, law in enumerate(data):
        material = dict(law, E=210000., nu=0.)
        model = FiniteElementModel(np.vstack((np.zeros(3), np.eye(3))),
                                   [ElementDefinition("TET4", (0, 1, 2, 3), "m")], {"m": material})
        stress, _ = MaterialFactory.create(material).stress_tangent(strain)
        expected = [420., 420.+2.1e10*.002**3, 420./3 + 2*250./3][i]
        assert stress[0] == pytest.approx(expected, rel=1e-13)
        print(law["type"], "sigma_xx", stress[0], "F", stress[0]/6, "preflight", preflight_model(model).ok)
    assert not preflight_model(model).ok


def test_projected_polynomial_oracle():
    # Scalar integration of the analytical strain field, independent of B,
    # element force, tangent, and the Newton loop.
    material = NonlinearSolidMaterial(210000., 0., hardening=2.1e10)
    element = Tet10Element(material)
    coords = Tet10Element.nodal_barycentric[:, 1:]
    rule = getattr(element, "constitutive_integration_rule", element.stiffness_integration_rule)(coords)
    m2, m4 = [sum(w * (x-y)**p for (_, x, y, _), w in rule) for p in (2, 4)]
    a = .005
    q = material.E*a*m2 + material.hardening*a**3*m4
    dq = material.E*m2 + 3*material.hardening*a*a*m4
    print(f"sites={len(rule)} Q={q:.12g} dQ={dq:.12g}")
    np.testing.assert_allclose([m2, m4, q, dq], [1/60, 1/210, 30, 11000], rtol=1e-13)


@pytest.mark.parametrize("kind", ["fixed", "cylindrical"])
def test_orthotropic_centroid_frames(kind):
    nodes = np.array([[0, 0, 0], [0, 1, 0], [0, 0, 1], [1, 0, 0], [-1, 0, 0]], dtype=float)
    model = FiniteElementModel(nodes, [], {})
    data = dict(type="orthotropic_3d", E1=120000., E2=70000., E3=100000., nu12=.2, nu13=.2,
                nu23=.2, G12=30000., G13=31000., G23=25000.)
    contributions = []
    for element, frame in zip(([0, 1, 2, 3], [0, 2, 1, 4]), (np.eye(3), np.diag([-1, 1, -1])), strict=True):
        if kind == "fixed":
            data["orientation"] = frame
        else:
            data["orientation_field"] = dict(type="cylindrical_tangent", axis=[0, 0, 1], origin=[0, 0, 0])
        mat = MaterialFactory.create(data, coordinates=nodes[element])
        stress = np.array([0., 0., 0., 30., 0., 0.])
        local = mat.stress_material_axes(stress)
        contributions.append({"nodal_results": [dict(node=0, stress=stress.tolist(), material_stress=local.tolist(),
                                                      material_orientation=mat.orientation.tolist())]})
    row = StressPostProcessor.nodal_results(model, contributions)[0]
    if kind == "fixed":
        assert [e["nodal_results"][0]["material_stress"][3] for e in contributions] == [30., -30.]
    print(kind, "tau_xy", row["stress"][3], "local", row.get("material_stress"),
          "orientation", row.get("material_orientation"))
    assert row["stress"][3] == 30
    assert "material_stress" not in row and "material_orientation" not in row
    assert row["material_frame_status"] == "omitted_incompatible_frames"


@pytest.mark.parametrize("label", ["total_lagrangian", "total_lagrangian_j2"])
def test_total_lagrangian_post_contract(monkeypatch, label):
    # Supply a known integration record. No element response or solve is run.
    f = 1.0005
    green = (f*f-1)/2
    pk2 = 210000*green
    record = dict(index=0, weight=1/6, deformation_gradient=np.diag([f, 1, 1]).tolist(),
                  strain=[green, 0., 0., 0., 0., 0.], stress=[pk2, 0., 0., 0., 0., 0.],
                  green_lagrange_strain=np.diag([green, 0, 0]).tolist(),
                  second_piola_stress=np.diag([pk2, 0, 0]).tolist(),
                  cauchy_stress=np.diag([f*pk2, 0, 0]).tolist(), det_f=f)
    monkeypatch.setattr(TotalLagrangianJ2Tet4Element, "integration_point_results", lambda *args: [record])
    mat = (SolidMaterial(210000., 0.) if label == "total_lagrangian" else
           VonMisesElastoplasticMaterial(210000., 0., yield_stress=250.))
    row = StressPostProcessor._total_lagrangian_j2_result(
        0, "TET4", (0, 1, 2, 3), mat, np.vstack((np.zeros(3), np.eye(3))), np.zeros(12), None, result_label=label,
    )
    print(label, row["type"], row["kinematics"])
    assert row["type"] == "TET4_" + label.upper()
    assert row["kinematics"] == "green_lagrange_second_piola"
    for item in (row, *row["integration_points"], *row["nodal_results"]):
        assert item["stress"][0] == pk2 and item["strain"][0] == green
        assert item["strain_measure"] == "GREEN_LAGRANGE"
        assert item["stress_measure"] == "SECOND_PIOLA_KIRCHHOFF"


def test_unresolved_interior_zero():
    # Non-dyadic double root. No corner of any midpoint subdivision hits it.
    x, y, z = Hex8Element.node_signs.T
    coords = np.column_stack(((3*z-1)*x, (3*z-1)*y, z))
    report = assess_element(0, "HEX8", coords)
    assert report.classification == INVALID
    assert "HEX_JACOBIAN_UNRESOLVED" in report.fatal_findings
    assert not report.metrics["jacobian_sign_consistent"]
    with pytest.raises(ValueError, match="unresolved"):
        Hex8Element.validate_geometry(coords)


def test_quintic_serendipity_coefficients():
    from solveur.elements.solid.hex_jacobian import _coefficients

    mids = np.zeros((12, 3))
    for point, (_, fixed, signs) in zip(mids, Hex20Element.edge_data, strict=True):
        point[list(fixed)] = signs
    x, y, z = np.vstack((Hex20Element.node_signs, mids)).T
    # True degree five in z. Rotate the natural axes to check all three transforms.
    coords = np.column_stack((x*(1+z*z/4), y*(1-z*z/2), z+z*z/4))
    for axis in range(3):
        natural = np.roll(np.column_stack((x, y, z)), axis+1, axis=1)
        lookup = {tuple(p): q for p, q in zip(natural, coords, strict=True)}
        rotated = np.array([lookup[tuple(p)] for p in np.column_stack((x, y, z))])
        Hex20Element.validate_geometry(rotated)
        tensor = _coefficients(rotated)
        # Compare normalized Bernstein evaluation at off-grid locations
        # against detJ = (1+zÃ‚Â²/4)(1-zÃ‚Â²/2)(1+z/2).
        for value in (-.81, -.12, .39, .87):
            t = (value+1)/2
            basis = np.array([comb(5, i)*t**i*(1-t)**(5-i) for i in range(6)])
            actual = np.moveaxis(tensor, axis, 0)[:, 0, 0] @ basis / tensor[0, 0, 0]
            expected = (1+value**2/4)*(1-value**2/2)*(1+value/2) / (1.25*.5*.5)
            assert actual == pytest.approx(expected, rel=1e-13)


def test_direct_guards_before_any_kernel(monkeypatch):
    from solveur.core.assembly.assembler import GlobalAssembler
    from solveur.core.solvers.static import LinearStaticSolver
    from solveur.mesh.validation import MeshValidator

    def unexpected(*args, **kwargs):
        pytest.fail("A linear operator or recovery kernel was reached.")

    monkeypatch.setattr(GlobalAssembler, "_assemble_matrix", unexpected)
    monkeypatch.setattr(GlobalAssembler, "prepare_plan", unexpected)
    monkeypatch.setattr(MeshValidator, "_check_mechanical_rank", unexpected)
    monkeypatch.setattr(StressPostProcessor, "_tet4_result", unexpected)
    model = FiniteElementModel(np.vstack((np.zeros(3), np.eye(3))),
                               [ElementDefinition("TET4", (0, 1, 2, 3), "m")],
                               {"m": dict(type="nonlinear_isotropic_3d", E=210000, nu=0, hardening=2.1e10)})
    assert MeshValidator().validate(model).status == "FAIL"
    dofs = model.dof_manager()
    with pytest.raises(ValueError, match="nonlinear_static"):
        LinearStaticSolver().solve(model, detail_level="summary")
    with pytest.raises(ValueError, match="nonlinear_static"):
        GlobalAssembler().assemble_stiffness(model, dofs)
    with pytest.raises(ValueError, match="nonlinear_static"):
        GlobalAssembler().assemble_stiffness_and_mass(model, dofs)
    with pytest.raises(ValueError, match="nonlinear_static"):
        StressPostProcessor().element_results(model, dofs, np.zeros(12))


def test_kinematic_preflight():
    from solveur.core.analyses.settings import AnalysisSettings

    model = FiniteElementModel(np.vstack((np.zeros(3), np.eye(3))),
                               [ElementDefinition("TET4", (0, 1, 2, 3), "m")],
                               {"m": dict(type="isotropic_3d", E=210000, nu=0),
                                "unused": dict(type="nonlinear_isotropic_3d", E=210000, nu=0, hardening=2.1e10)})
    assert preflight_model(model).ok
    model.analysis = AnalysisSettings("linear_static", "direct", {"kinematics": "total_lagrangian"})
    assert not preflight_model(model).ok
    model.analysis = AnalysisSettings("nonlinear_static", "newton_raphson", {"kinematics": "total_lagrangian"})
    assert preflight_model(model).ok
    model.analysis = AnalysisSettings("nonlinear_static", "newton_raphson", {"kinematics": "corotational_j2"})
    assert not preflight_model(model).ok
    model.materials["m"] = dict(type="von_mises_elastoplastic_3d", E=210000, nu=0, yield_stress=250.)
    assert preflight_model(model).ok
    model.analysis = AnalysisSettings("nonlinear_static", "newton_raphson")
    model.materials["m"] = dict(type="orthotropic_3d", orientation_field={"type": "cylindrical_tangent"})
    assert preflight_model(model).results[0].reason == "NONLINEAR_ORIENTATION_FIELD_UNSUPPORTED"


def test_restarted_plastic_energies():
    from solveur.core.nonlinear.material_state import material_states_to_dict

    material = VonMisesElastoplasticMaterial(210000., .3, yield_stress=250., hardening_modulus=3200.)
    strain = np.array([.005, -.0025, -.0025, 0., 0., 0.])
    _, _, state = material.stress_tangent_state(strain, None)
    old = {key: value for key, value in state.items() if key not in {"plastic_work", "hardening_energy"}}
    old["plastic_dissipation"] = .1
    _, _, unloaded = material.stress_tangent_state(.99*strain, old)
    assert old["plastic_dissipation"] == .1
    encoded = material_states_to_dict({0: [unloaded]})[0]["integration_points"][0]
    for key in ("plastic_dissipation", "plastic_work", "hardening_energy"):
        assert encoded[key] == state[key]
