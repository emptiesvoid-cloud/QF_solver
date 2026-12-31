"""Development regressions for the solid audit. No assembly or solve."""
from itertools import product
from math import factorial

import numpy as np
import pytest

from solveur.compatibility.preflight import check_compatibility, preflight_model
from solveur.core.model import ElementDefinition, FiniteElementModel
from solveur.elements.solid.hex8 import Hex8Element
from solveur.elements.solid.hex20 import Hex20Element
from solveur.elements.solid.tet10 import Tet10Element
from solveur.materials.solid import NonlinearSolidMaterial, SolidMaterial, VonMisesElastoplasticMaterial
from solveur.mesh.quality_contract import INVALID, assess_element
from solveur.mesh.solid_validation import geometry_error
from solveur.post.shell_results import average_contributions
from solveur.verification.wp09_independent_reference import integrate_j2


def test_material_routes():
    for family, law in product(("TET4", "TET10", "HEX8", "HEX20"),
                               ("nonlinear_isotropic_3d", "von_mises_elastoplastic_3d", "j2")):
        for analysis in ("linear_static", "modal", "linear_buckling", "harmonic_response",
                         "transient_dynamic", "geometric_nonlinear_static"):
            result = check_compatibility(family, analysis, law)
            assert not result.ok and "nonlinear_static" in result.message, result
        assert check_compatibility(family, "nonlinear_static", law).ok
    model = FiniteElementModel(np.vstack((np.zeros(3), np.eye(3))),
                               [ElementDefinition("TET4", (0, 1, 2, 3), "m")],
                               {"m": {"type": "nonlinear_isotropic_3d", "E": 210000, "nu": 0, "hardening": 2.1e10}})
    assert not preflight_model(model).ok
    model.materials["m"]["type"] = "isotropic_3d"
    assert preflight_model(model).ok


# Gmsh type 17, independent of the shape function implementation.
EDGES = ((0, 1), (0, 3), (0, 4), (1, 2), (1, 5), (2, 3), (2, 6), (3, 7),
         (4, 5), (4, 7), (5, 6), (6, 7))


def with_edges(corners, element):
    if element is Hex8Element:
        return corners.copy()
    return np.vstack((corners, [(corners[i] + corners[j]) / 2 for i, j in EDGES]))


@pytest.mark.parametrize("element", [Hex8Element, Hex20Element])
@pytest.mark.parametrize("case", ["corner", "interior"])
def test_hidden_inversion(element, case):
    family = "HEX8" if element is Hex8Element else "HEX20"
    if case == "corner":
        cube = (Hex8Element.node_signs + 1) / 2
        cube[6] = 0.625
        coords = with_edges(cube, element)
        point = (0.95,) * 3
        expected = (1 - 9 * (1 + point[0])**2 / 32) / 8
    else:
        xi, eta, z = with_edges(Hex8Element.node_signs, element).T
        coords = np.column_stack(((z - 0.1) * xi, (z - 0.2) * eta, z))
        point, expected = (0, 0, 0.15), -0.0025
        assert min(element.jacobian_determinant(coords, p)
                   for p in [*Hex8Element.node_signs, (0, 0, 0)]) > 0
    gauss_min = min(element.jacobian_determinant(coords, p) for p in element.integration_points)
    observed = element.jacobian_determinant(coords, point)
    print(f"{family} {case} min_gauss={gauss_min:.12g} detJ={observed:.12g}")
    assert gauss_min > 0 and expected < 0
    assert observed == pytest.approx(expected, abs=1e-14)
    assessment = assess_element(0, family, coords)
    assert assessment.classification == INVALID
    assert "NONPOSITIVE" in " ".join(assessment.fatal_findings)
    assert "Jacobian" in geometry_error(0, family, coords)
    with pytest.raises(ValueError, match="Jacobian"):
        element.validate_geometry(coords)


@pytest.mark.parametrize("element", [Hex8Element, Hex20Element])
def test_distortion_and_subdivision(element):
    # detJ = (z - 0.15)^2 + b^2. Some parent Bernstein coefficients are negative.
    x, y, z = with_edges(Hex8Element.node_signs, element).T
    b = 0.003
    coords = np.column_stack(((z - 0.15) * x - b * y, b * x + (z - 0.15) * y, z))
    element.validate_geometry(coords)
    assert element.jacobian_determinant(coords, (0, 0, 0.15)) == pytest.approx(b*b)
    if element is Hex20Element:
        # Genuinely curved serendipity geometry with detJ = 1 - 2*c*x.
        element.validate_geometry(np.column_stack((x + 0.48 * (1-x*x), y, z)))
        with pytest.raises(ValueError, match="Jacobian"):
            element.validate_geometry(np.column_stack((x + 0.52 * (1-x*x), y, z)))


def test_quartic_rule():
    coords = Tet10Element.nodal_barycentric[:, 1:]
    cubic = Tet10Element(NonlinearSolidMaterial(210000, 0, hardening=2.1e10))
    # The pre-fix stateless path used stiffness_integration_rule for every law.
    rule = getattr(cubic, "constitutive_integration_rule", cubic.stiffness_integration_rule)(coords)
    for i, j, k in product(range(5), repeat=3):
        if i + j + k <= 4:
            exact = factorial(i) * factorial(j) * factorial(k) / factorial(i+j+k+3)
            value = sum(w * x**i * y**j * z**k for (_, x, y, z), w in rule)
            assert value == pytest.approx(exact, rel=1e-13, abs=1e-16)
    assert len(Tet10Element(SolidMaterial(210000, 0)).constitutive_integration_rule(coords)) == 4
    j2 = VonMisesElastoplasticMaterial(210000, 0, yield_stress=250)
    assert len(Tet10Element(j2, "hammer4").constitutive_integration_rule(coords)) == 4
    with pytest.raises(ValueError, match="positive quadrature weights"):
        Tet10Element(j2, "code_aster_5")
    # The signed rule remains a valid stateless cubic quadrature.
    signed = Tet10Element.code_aster_integration_rule()
    assert len(signed) == 5 and signed[0][1] < 0
    for i, j, k in product(range(4), repeat=3):
        if i + j + k <= 3:
            exact = factorial(i) * factorial(j) * factorial(k) / factorial(i+j+k+3)
            value = sum(w * x**i * y**j * z**k for (_, x, y, z), w in signed)
            assert value == pytest.approx(exact, rel=1e-13, abs=1e-16)


@pytest.mark.parametrize("hardening", [0.0, 3200.0])
@pytest.mark.parametrize("steps", [1, 100])
def test_reversal_energy(hardening, steps):
    material = VonMisesElastoplasticMaterial(210000, 0.3, yield_stress=250, hardening_modulus=hardening)
    state = reference = None
    shear3 = 3 * 210000 / 2.6
    alpha1 = (shear3 * 0.005 - 250) / (shear3 + hardening)
    alpha2 = alpha1 + (shear3 * 0.01 - 2 * (250 + hardening * alpha1)) / (shear3 + hardening)
    reference_alpha = 0.0
    reference_work = 0.0
    for x in np.r_[np.linspace(0, .005, steps + 1), np.linspace(.005, -.005, steps + 1)[1:]]:
        strain = np.array([x, -x/2, -x/2, 0, 0, 0])
        stress, _, state = material.stress_tangent_state(strain, state)
        other, reference = integrate_j2(strain, reference, young=210000, poisson=0.3,
                                        yield_stress=250, hardening_modulus=hardening)
        np.testing.assert_allclose(stress, other, atol=1e-10, rtol=1e-12)
        # WP09 supplies the independent return mapping. Integrate the exact
        # active plastic work between its successive yield radii here.
        updated_alpha = reference["equivalent_plastic_strain"]
        assert updated_alpha >= reference_alpha
        mean_yield_radius = 250 + 0.5 * hardening * (reference_alpha + updated_alpha)
        reference_work += mean_yield_radius * (updated_alpha - reference_alpha)
        reference_alpha = updated_alpha
        reference_stored = 0.5 * hardening * reference_alpha**2
        assert state["plastic_work"] == pytest.approx(reference_work, rel=1e-12)
        assert state["hardening_energy"] == pytest.approx(reference_stored, rel=1e-12)
        assert state["plastic_dissipation"] == pytest.approx(reference_work - reference_stored, rel=1e-12)
    assert reference_alpha == pytest.approx(alpha2, rel=1e-12)
    assert state["equivalent_plastic_strain"] == pytest.approx(alpha2, rel=1e-12)
    assert state["plastic_dissipation"] == pytest.approx(250 * alpha2, rel=1e-12)
    stored = 0.5 * hardening * alpha2**2
    assert state["hardening_energy"] == pytest.approx(stored, rel=1e-12)
    assert state["plastic_work"] == pytest.approx(250 * alpha2 + stored, rel=1e-12)
    _, _, unloaded = material.stress_tangent_state(strain * 0.99, state)
    for key in ("plastic_dissipation", "plastic_work", "hardening_energy"):
        assert unloaded[key] == state[key]


def test_nodal_frame_contract():
    positive = {"stress": [0, 0, 0, 30, 0, 0], "material_orientation": np.eye(3).tolist(),
                "material_stress": [0, 0, 0, 30, 0, 0], "material_strain": [0, 0, 0, .001, 0, 0]}
    negative = {**positive, "material_orientation": np.diag([-1, 1, -1]).tolist(),
                "material_stress": [0, 0, 0, -30, 0, 0], "material_strain": [0, 0, 0, -.001, 0, 0]}
    for rows in ([positive, negative], [negative, positive], [positive, {"stress": positive["stress"]}]):
        result = average_contributions(0, rows)
        assert result["stress"][3] == 30
        assert not {"material_orientation", "material_strain", "material_stress"}.intersection(result)
        assert result["material_frame_status"] == "omitted_incompatible_frames"
    same = average_contributions(0, [negative, negative])
    assert same["material_orientation"] == negative["material_orientation"]
    assert same["material_stress"][3] == -30
