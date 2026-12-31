"""Selection-only sentinels for the signed TET10/J2 rule. No element solve."""

import numpy as np
import pytest

from solveur.elements.solid.corotational_j2 import CorotationalJ2Tet10Element
from solveur.elements.solid.tet10 import Tet10Element
from solveur.elements.solid.total_lagrangian_j2 import TotalLagrangianJ2Tet10Element
from solveur.materials.solid import SolidMaterial, VonMisesElastoplasticMaterial


@pytest.mark.parametrize(
    "element",
    [Tet10Element, TotalLagrangianJ2Tet10Element, CorotationalJ2Tet10Element],
)
def test_stateful_j2_rejects_signed_rule(element):
    material = VonMisesElastoplasticMaterial(E=70e9, nu=0.3, yield_stress=250e6, hardening_modulus=1e9)
    with pytest.raises(ValueError, match="positive quadrature weights"):
        element(material, nonlinear_quadrature="code_aster_5")


@pytest.mark.parametrize(
    "element",
    [Tet10Element, TotalLagrangianJ2Tet10Element, CorotationalJ2Tet10Element],
)
def test_stateful_j2_keeps_positive_default(element):
    material = VonMisesElastoplasticMaterial(E=70e9, nu=0.3, yield_stress=250e6, hardening_modulus=1e9)
    instance = element(material)
    rule = instance.nonlinear_integration_rule() if isinstance(instance, Tet10Element) else instance._rule()
    assert len(rule) == 4
    assert all(weight > 0 for _, weight in rule)


def test_signed_rule_remains_available_for_linear_material():
    element = Tet10Element(SolidMaterial(E=70e9, nu=0.3), nonlinear_quadrature="code_aster_5")
    rule = element.nonlinear_integration_rule()
    assert len(rule) == 5
    assert rule[0][1] == pytest.approx(-2 / 15)
    assert np.isclose(sum(weight for _, weight in rule), 1 / 6)
