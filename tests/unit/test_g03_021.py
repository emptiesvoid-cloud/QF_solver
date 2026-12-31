"""Direct and modal Newmark share the same initial conditions."""
import numpy as np
import pytest

from solveur.core.analyses.dynamic import _initial_vector
from solveur.core.dofs import DofManager
from solveur.core.errors import InputValidationError
from solveur.core.model import FiniteElementModel
from solveur.io.json_reader import JsonModelReader


def vector(entries):
    dofs = DofManager.from_node_requirements({0: {"UX"}, 1: {"UX", "UY", "UZ"}})
    return _initial_vector(dofs, entries, fixed_indices=np.array([0]))


@pytest.mark.parametrize("key, value", [
    ("node", True), ("node", 1.75), ("node", "1"), ("node", np.bool_(True)),
    ("dof", -6), ("dof", False), ("dof", np.bool_(False)), ("dof", 0.0),
    ("value", True), ("value", np.bool_(True)), ("value", "1"), ("value", np.nan),
    ("value", np.inf), ("value", 1j), ("node", 0), ("dof", 6),
])
def test_invalid_entry(key, value):
    with pytest.raises(InputValidationError):
        vector([{"node": 1, "dof": "UX", "value": 1.0, **{key: value}}])


@pytest.mark.parametrize("via_json", [True, False])
@pytest.mark.parametrize("method", ["newmark", "modal_newmark"])
@pytest.mark.parametrize("field, scale", [("initial_velocities", 10.), ("initial_displacements", .001)])
@pytest.mark.parametrize("order", [1, -1])
def test_initial_aliases(via_json, method, field, scale, order):
    entries = [dict(node=1, dof="ux", value=scale), dict(node=1, dof=0, value=scale)]
    raw = dict(
        nodes=[[0, 0, 0], [1, 0, 0], [0, 1, 0], [0, 0, 1]],
        elements=[dict(type="TET4", nodes=[0, 1, 2, 3], material="m")],
        materials={"m": dict(type="isotropic_3d", E=1000., nu=.25, density=1200.)},
        analysis=dict(type="transient_dynamic", method=method, time_step=.01, steps=10,
                      load_function="linear_ramp", **{field: entries}),
    )

    def read():
        model = JsonModelReader().from_dict(raw) if via_json else FiniteElementModel.from_raw(**raw)
        return vector(model.analysis.parameters[field])

    assert np.array_equal(read(), [0., scale, 0., 0.])
    entries[1]["value"] = 0.
    raw["analysis"][field] = entries[::order]
    with pytest.raises(InputValidationError, match="onflict"):
        read()


def test_preserve_numpy_and_fixed_zero():
    assert np.array_equal(vector([
        dict(node=0, dof="UX", value=0),
        dict(node=np.int64(1), dof=np.int32(1), value=np.float32(-2)),
    ]), [0, 0, -2, 0])


@pytest.mark.parametrize("file", [True, False])
@pytest.mark.parametrize("field", ["initial_displacements", "initial_velocities"])
@pytest.mark.parametrize("method", ["newmark", "modal_newmark"])
@pytest.mark.parametrize("first, second", [(0., 10.), (10., 0.), (1., True)])
def test_nested_conflict(tmp_path, file, field, method, first, second):
    import json

    def load(other):
        raw = dict(
            nodes=[[0, 0, 0], [1, 0, 0], [0, 1, 0], [0, 0, 1]],
            elements=[dict(type="TET4", nodes=[0, 1, 2, 3], material="m")],
            materials={"m": dict(type="isotropic_3d", E=1000., nu=.25, density=1200.)},
            analysis=dict(type="transient_dynamic", method=method, time_step=.01, steps=10,
                          load_function="linear_ramp", **{field: [dict(node=1, dof="UX", value=first)]},
                          parameters={field: [dict(node=1, dof=0, value=other)]}),
        )
        if file:
            path = tmp_path / "model.json"
            path.write_text(json.dumps(raw), encoding="utf-8")
            return JsonModelReader().read(path)
        return FiniteElementModel.from_raw(**raw)

    assert vector(load(first).analysis.parameters[field])[1] == first
    with pytest.raises(ValueError):
        load(second)
