"""Direct static BEAM2 regressions for a straight rectangular cantilever."""

import math

import numpy as np
import pytest

from solveur.api import check_mesh, solve_model
from solveur.core.assembly.assembler import GlobalAssembler
from solveur.core.errors import MeshValidationError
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


def _cantilever(elements, axis=AUDIT_AXIS, reference=None, *, elastic=None, load_dof="UZ"):
    nodes = np.linspace(0.0, 1.0, elements + 1)[:, None] * axis
    section = {
        "type": "beam_isotropic",
        "E": E,
        "density": 7800,
        "A": A,
        "Iy": IY,
        "Iz": IZ,
        "J": J,
    }
    section.update({"nu": NU} if elastic is None else elastic)
    if reference is not None:
        section["reference_vector"] = reference
    return FiniteElementModel.from_raw(
        analysis={"type": "linear_static", "method": "direct"},
        nodes=nodes.tolist(),
        elements=[{"type": "BEAM2", "nodes": [i, i + 1], "material": "beam"} for i in range(elements)],
        materials={"beam": section},
        fixed_dofs=[{"node": 0, "dofs": ["UX", "UY", "UZ", "RX", "RY", "RZ"]}],
        loads=[{"node": elements, "dof": load_dof, "value": 1.0}],
    )


@pytest.mark.parametrize("elements", [1, 4, 5, 8, 16])
def test_beam2_public_api_refuses_ambiguous_frames_before_assembly(elements, monkeypatch):
    model = _cantilever(elements)
    report = check_mesh(model)
    assert report.status == "FAIL"
    assert sum("ambiguous" in error and "reference_vector" in error for error in report.errors) == elements

    def unexpected_assembly(*args, **kwargs):
        pytest.fail("The public solver entered assembly for an ambiguous BEAM2 mesh.")

    monkeypatch.setattr(GlobalAssembler, "prepare_plan", unexpected_assembly)
    with pytest.raises(MeshValidationError, match="ambiguous.*reference_vector"):
        solve_model(model)
    print(f"elements={elements} mesh={report.status} assembly=not_entered")


@pytest.mark.parametrize("elements", [1, 4, 5, 8, 16])
def test_beam2_rectangular_cantilever_preserves_explicit_orientation_under_subdivision(elements):
    for reference, inertia in (([0.0, 1.0, 0.0], IY), ([0.0, 0.0, 1.0], IZ)):
        result = solve_model(_cantilever(elements, reference=reference))
        assert result.status == "PASS"
        tip = result.displacements[result.dofs.index(elements, "UZ")]
        # Unit force and unit length with bending and transverse shear compliance.
        analytical_tip = 1 / (3 * E * inertia) + 1 / (KAPPA * G * A)
        relative_error = abs(tip / analytical_tip - 1)
        print(
            f"elements={elements} reference={reference} tip_m={tip:.17g} "
            f"analytical_tip_m={analytical_tip:.17g} relative_error={relative_error:.9g}"
        )
        assert tip == pytest.approx(analytical_tip, rel=1e-9, abs=0)


@pytest.mark.parametrize("y, inertia", [(0.9 - 2e-8, IY), (0.9 + 2e-8, IZ)])
def test_beam2_automatic_orientation_outside_switch_is_subdivision_invariant(y, inertia):
    axis = (math.sqrt(1 - y**2), y, 0.0)
    analytical_tip = 1 / (3 * E * inertia) + 1 / (KAPPA * G * A)
    for elements in (1, 16):
        result = solve_model(_cantilever(elements, axis=axis))
        assert result.status == "PASS"
        tip = result.displacements[result.dofs.index(elements, "UZ")]
        relative_error = abs(tip / analytical_tip - 1)
        print(
            f"elements={elements} axis_y={y:.8f} tip_m={tip:.17g} "
            f"analytical_tip_m={analytical_tip:.17g} relative_error={relative_error:.9g}"
        )
        assert tip == pytest.approx(analytical_tip, rel=1e-9, abs=0)


@pytest.mark.parametrize(
    "elastic, expected_g",
    [({"G": 80e9}, 80e9), ({"G": 55e9}, 55e9), ({"nu": NU}, G), ({"nu": NU, "G": 80.76923e9}, 80.76923e9)],
)
def test_beam2_torsion_retains_explicit_shear_modulus(elastic, expected_g):
    model = _cantilever(1, axis=(1.0, 0.0, 0.0), elastic=elastic, load_dof="RX")
    result = solve_model(model)
    assert result.status == "PASS"
    twist = result.displacements[result.dofs.index(1, "RX")]
    analytical_twist = 1 / (expected_g * J)
    print(f"elastic={elastic} twist_rad={twist:.17g} analytical_twist_rad={analytical_twist:.17g}")
    assert twist == pytest.approx(analytical_twist, rel=1e-12, abs=0)
