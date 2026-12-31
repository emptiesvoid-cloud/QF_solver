"""Spring input routes and frame semantics without a finite-element solve."""

from copy import deepcopy
from math import sqrt

import numpy as np
import pytest

from solveur.core.errors import InputValidationError
from solveur.core.model import FiniteElementModel
from solveur.elements.discrete import SpringDefinition
from solveur.io.json_reader import JsonModelReader
from solveur.io.model_writer import model_to_dict


Q90 = [[0., -1., 0.], [1., 0., 0.], [0., 0., 1.]]
R = 1.0 / sqrt(2.0)
Q45 = [[R, -R, 0.], [R, R, 0.], [0., 0., 1.]]


def model_data(spring):
    return {"nodes": [[0., 0., 0.]], "elements": [], "materials": {}, "springs": [deepcopy(spring)]}


@pytest.mark.parametrize("other", [100., 1000.])
@pytest.mark.parametrize("route", ["raw", "json"])
def test_duplicate_stiffness_fields_are_refused_even_when_equal(other, route):
    data = model_data({"node_a": 0, "dofs": ["UX", "UY", "UZ"],
                       "stiffness": 100., "stiffness_matrix": np.diag([other]*3).tolist()})
    with pytest.raises(InputValidationError, match="(?i)(exactly one|stiffness)"):
        (FiniteElementModel.from_raw(**data) if route == "raw" else JsonModelReader().from_dict(data))


@pytest.mark.parametrize("system,orientation", [
    ("unknown", Q90), ("global", Q90), ("local", None),
    ("local", [[1, 0], [0, 1]]), ("local", [[-1, 0, 0], [0, 1, 0], [0, 0, 1]]),
    ("local", [[float("nan"), 0, 0], [0, 1, 0], [0, 0, 1]]),
    ("local", [["0", -1, 0], [1, 0, 0], [0, 0, 1]]),
    ("local", [[False, -1, 0], [1, 0, 0], [0, 0, 1]]),
])
@pytest.mark.parametrize("route", ["typed", "raw", "json"])
def test_invalid_frame_refused_before_dof_selection(system, orientation, route):
    raw = {"node_a": 0, "dofs": ["UX", "UY", "UZ"], "stiffness": [100., 200., 300.],
           "coordinate_system": system}
    if orientation is not None:
        raw["orientation"] = orientation
    with pytest.raises(InputValidationError):
        if route == "typed":
            spring = SpringDefinition(0, ("UX", "UY", "UZ"), ((100., 0., 0.), (0., 200., 0.), (0., 0., 300.)),
                                      coordinate_system=system, orientation=orientation)
            spring.active_dofs()
        else:
            data = model_data(raw)
            model = FiniteElementModel.from_raw(**data) if route == "raw" else JsonModelReader().from_dict(data)
            model.dof_manager()


@pytest.mark.parametrize("route", ["raw", "json"])
def test_global_orientation_key_is_invalid_even_when_null(route):
    data = model_data({"node_a": 0, "dofs": ["UX"], "stiffness": 1.,
                       "coordinate_system": "global", "orientation": None})
    with pytest.raises(InputValidationError, match="(?i)orientation"):
        FiniteElementModel.from_raw(**data) if route == "raw" else JsonModelReader().from_dict(data)


@pytest.mark.parametrize("frame", ["global", "local90", "local45"])
@pytest.mark.parametrize("route", ["typed", "raw", "json"])
def test_valid_spring_frames_preserve_matrix_and_virtual_energy(frame, route):
    system = "global" if frame == "global" else "local"
    orientation = None if frame == "global" else Q90 if frame == "local90" else Q45
    raw = {"node_a": 0, "dofs": ["UX", "UY", "UZ"], "stiffness": [100., 200., 300.],
           "coordinate_system": system}
    if orientation is not None:
        raw["orientation"] = orientation
    if route == "typed":
        spring = SpringDefinition(0, ("UX", "UY", "UZ"), ((100., 0., 0.), (0., 200., 0.), (0., 0., 300.)),
                                  coordinate_system=system, orientation=orientation)
    else:
        data = model_data(raw)
        model = FiniteElementModel.from_raw(**data) if route == "raw" else JsonModelReader().from_dict(data)
        spring = model.springs[0]
        assert model.dof_manager().ndof == 3
    q = np.eye(3) if orientation is None else np.asarray(orientation)
    expected = q @ np.diag([100., 200., 300.]) @ q.T
    actual = spring.nodal_stiffness()[:3, :3]
    np.testing.assert_allclose(actual, expected, rtol=1e-13, atol=1e-13)
    u = np.array([0.01, 0.02, -0.03])
    assert 0.5 * float(u @ actual @ u) == pytest.approx(
        0.5 * float((q.T @ u) @ np.diag([100., 200., 300.]) @ (q.T @ u))
    )


@pytest.mark.parametrize("local", [False, True])
def test_global_and_local_serialization_roundtrip_respects_frame_contract(local):
    spring = {"node_a": 0, "dofs": ["UX", "UY", "UZ"], "stiffness": [100., 200., 300.],
              "coordinate_system": "local" if local else "global"}
    if local:
        spring["orientation"] = Q90
    model = FiniteElementModel.from_raw(**model_data(spring))
    serialized = model_to_dict(model)
    assert ("orientation" in serialized["springs"][0]) is local
    loaded = JsonModelReader().from_dict(serialized)
    np.testing.assert_allclose(loaded.springs[0].nodal_stiffness(), model.springs[0].nodal_stiffness())


def test_typed_spring_accepts_finite_numpy_orientation():
    spring = SpringDefinition(0, ("UX",), ((2.,),), coordinate_system="LOCAL", orientation=np.array(Q90))
    assert spring.active_dofs() == ("UX", "UY", "UZ")
    assert spring.nodal_stiffness()[1, 1] == pytest.approx(2.0)
