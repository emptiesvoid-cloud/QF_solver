"""Direct static BEAM2 regressions for a straight rectangular cantilever."""

import math

import numpy as np
import pytest

from solveur.api import solve_model
from solveur.core.model import FiniteElementModel


E = 210e9
NU = 0.3
G = E / (2 * (1 + NU))
B, H = 0.01, 0.10
A = B * H
IY, IZ = B * H**3 / 12, H * B**3 / 12
J = H * B**3 * (1 / 3 - 0.21 * (B / H) * (1 - (B / H) ** 4 / 12))
KAPPA = 5 / 6
AUDIT_AXIS = (math.sqrt(0.19), 0.9, 0.0)


def _cantilever(elements, axis=AUDIT_AXIS, reference=None):
    nodes = np.linspace(0.0, 1.0, elements + 1)[:, None] * axis
    section = {
        "type": "beam_isotropic",
        "E": E,
        "nu": NU,
        "density": 7800,
        "A": A,
        "Iy": IY,
        "Iz": IZ,
        "J": J,
    }
    if reference is not None:
        section["reference_vector"] = reference
    return FiniteElementModel.from_raw(
        analysis={"type": "linear_static", "method": "direct"},
        nodes=nodes.tolist(),
        elements=[{"type": "BEAM2", "nodes": [i, i + 1], "material": "beam"} for i in range(elements)],
        materials={"beam": section},
        fixed_dofs=[{"node": 0, "dofs": ["UX", "UY", "UZ", "RX", "RY", "RZ"]}],
        loads=[{"node": elements, "dof": "UZ", "value": 1.0}],
    )


@pytest.mark.parametrize("elements", [1, 4, 5, 8, 16])
def test_beam2_rectangular_cantilever_preserves_explicit_orientation_under_subdivision(elements):
    for reference, inertia in (([0.0, 1.0, 0.0], IY), ([0.0, 0.0, 1.0], IZ)):
        result = solve_model(_cantilever(elements, reference=reference))
        assert result.status == "PASS"
        tip = result.displacements[result.dofs.index(elements, "UZ")]
        # Unit force and unit length with bending and transverse shear compliance.
        analytical_tip = 1 / (3 * E * inertia) + 1 / (KAPPA * G * A)
        assert tip == pytest.approx(analytical_tip, rel=1e-9, abs=0)


@pytest.mark.parametrize("y, inertia", [(0.9 - 2e-8, IY), (0.9 + 2e-8, IZ)])
def test_beam2_automatic_orientation_outside_switch_is_subdivision_invariant(y, inertia):
    axis = (math.sqrt(1 - y**2), y, 0.0)
    analytical_tip = 1 / (3 * E * inertia) + 1 / (KAPPA * G * A)
    for elements in (1, 16):
        result = solve_model(_cantilever(elements, axis=axis))
        assert result.status == "PASS"
        assert result.displacements[result.dofs.index(elements, "UZ")] == pytest.approx(analytical_tip, rel=1e-9, abs=0)
