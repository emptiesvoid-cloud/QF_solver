"""Concentrated mass admission at each public construction seam, no solve."""

import numpy as np
import pytest

from solveur.core.dofs import DOF_ORDER, TRANSLATION_DOFS
from solveur.core.errors import InputValidationError
from solveur.core.model import FiniteElementModel
from solveur.elements.discrete import ConcentratedMass
from solveur.io.json_reader import JsonModelReader


def raw_model(center, inertia=None):
    mass = {"node": 0, "mass": 10.0, "center_of_mass": center}
    if inertia is not None:
        mass["inertia"] = inertia
    return {"nodes": [[0., 0., 0.]], "elements": [], "materials": {},
            "springs": [{"node_a": 0, "dofs": ["UX", "UY", "UZ"], "stiffness": [1., 1., 1.]}],
            "concentrated_masses": [mass]}


@pytest.mark.parametrize("center", [[], [0., 0.], [0., 0., 0., 0.],
                                     [float("nan"), 0., 0.], [1., float("nan"), 0.],
                                     [float("inf"), 0., 0.], "000", [0., "0", 0.],
                                     [False, 0., 0.], [np.bool_(True), 0., 0.]])
@pytest.mark.parametrize("with_inertia", [False, True])
def test_invalid_center_refused_before_dof_selection_in_all_routes(center, with_inertia):
    inertia = [[2., 0., 0.], [0., 3., 0.], [0., 0., 4.]] if with_inertia else None
    typed = ConcentratedMass(node=0, mass=10., center_of_mass=center, inertia=inertia)
    with pytest.raises(InputValidationError, match="center_of_mass"):
        typed.active_dofs()
    with pytest.raises(InputValidationError, match="center_of_mass"):
        typed.matrix()
    with pytest.raises(InputValidationError, match="center_of_mass"):
        model = FiniteElementModel.from_raw(**raw_model(center, inertia))
        model.dof_manager()
    with pytest.raises(InputValidationError, match="center_of_mass") as json_error:
        JsonModelReader().from_dict(raw_model(center, inertia))
    assert "root must define at least one finite element or spring" not in str(json_error.value)


@pytest.mark.parametrize("center", [[0., 0., 0.], [0.1, -0.2, 0.3]])
@pytest.mark.parametrize("with_inertia", [False, True])
@pytest.mark.parametrize("route", ["typed", "raw", "json"])
def test_valid_center_and_inertia_preserve_rigid_body_energy(center, with_inertia, route):
    inertia = np.diag([2., 3., 4.]) if with_inertia else None
    if route == "typed":
        entity = ConcentratedMass(0, 10., center, inertia)
    else:
        data = raw_model(center, None if inertia is None else inertia.tolist())
        model = FiniteElementModel.from_raw(**data) if route == "raw" else JsonModelReader().from_dict(data)
        entity = model.concentrated_masses[0]
        assert model.dof_manager().ndof == len(entity.active_dofs())
    velocity = np.array([0.3, -0.4, 0.5])
    omega = np.array([0.1, -0.2, 0.3])
    rotational = with_inertia or np.any(np.asarray(center) != 0.0)
    assert entity.active_dofs() == (DOF_ORDER if rotational else TRANSLATION_DOFS)
    vector = np.concatenate((velocity, omega)) if rotational else velocity
    expected = 0.5 * 10.0 * np.dot(velocity + np.cross(omega, center), velocity + np.cross(omega, center))
    if with_inertia:
        expected += 0.5 * float(omega @ inertia @ omega)
    actual = 0.5 * float(vector @ entity.matrix() @ vector)
    assert actual == pytest.approx(expected, rel=1e-12, abs=1e-14)


def test_typed_and_raw_accept_finite_numpy_center_without_boolean_coercion():
    center = np.array([0.1, -0.2, 0.3], dtype=np.float64)
    typed = ConcentratedMass(0, 10., center)
    assert typed.active_dofs() == DOF_ORDER
    model = FiniteElementModel.from_raw(**raw_model(center))
    np.testing.assert_array_equal(model.concentrated_masses[0].center_of_mass, center)
