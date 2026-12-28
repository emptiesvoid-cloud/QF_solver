import json
from pathlib import Path

import numpy as np
import pytest

from solveur.core.analyses.dynamic import NewmarkDynamicSolver
from solveur.core.errors import InputValidationError
from solveur.core.model import FiniteElementModel
from solveur.io.json_reader import JsonModelReader


def test_global_history_contract():
    base = json.loads((Path(__file__).parents[2] / "examples/tet4_transient_dynamic.json").read_text())
    del base["analysis"]["load_function"]
    table = [{"time": 0, "factor": 1}]
    for reader in (lambda data: FiniteElementModel.from_raw(**data), JsonModelReader().from_dict):
        for controls, expected, source in (
            ({"load_table": table}, 1.0, "load_table"),
            ({"load_factors": [0.0]}, 0.0, "load_factors"),
            ({"load_table": table, "load_factors_by_load": {"0": [2]}}, 2.0, "per_load_factors"),
        ):
            model = reader({**base, "analysis": {**base["analysis"], **controls}})
            solver = NewmarkDynamicSolver()
            params = model.analysis.parameters
            actual = solver._dynamic_load(params, 1, 0.01, 2, 0.01, np.zeros(1), [np.ones(1)])
            np.testing.assert_array_equal(actual, [expected])
            assert solver._load_definition(params) == source
        for controls in (
            {"load_table": table, "load_factors": [0.0]},
            {"load_factors": [1.0], "load_table": [{"time": 0, "factor": 0}]},
            {"load_function": "constant", "load_table": table},
            {"load_function": "linear_ramp", "load_factors": [1]},
            {"load_factors": []},
            {"load_factors": [float("nan")]},
            {"load_factors": [float("inf")]},
            {"load_table": [{"time": 1, "factor": 0}, {"time": 1, "factor": 1}]},
            {"load_table": [{"time": -1, "factor": 1}]},
            {"load_table": [{"time": 0, "factor": float("inf")}]},
        ):
            with pytest.raises(InputValidationError):
                reader({**base, "analysis": {**base["analysis"], **controls}})


def test_partial_history_fallback_and_mutation():
    solver = NewmarkDynamicSolver()
    params = {"load_table": [{"time": 0, "factor": 1}], "load_factors_by_load": {"0": [2]}}
    np.testing.assert_array_equal(
        solver._dynamic_load(params, 1, 0.1, 2, 0.1, np.zeros(2), [np.array([2.0, 0]), np.array([0, 3.0])]),
        [4.0, 3.0],
    )
    assert solver._load_definition(params) == "per_load_factors"
    assert solver._load_definition({**params, "load_factors_by_load": {}}) == "load_table"
    params["load_factors"] = [0]
    with pytest.raises(InputValidationError):
        solver._dynamic_load(params, 1, 0.1, 2, 0.1, np.zeros(2), [np.ones(2)])
    with pytest.raises(InputValidationError):
        solver._load_definition(params)


def test_split_declarations_and_numeric_boundaries():
    base = json.loads((Path(__file__).parents[2] / "examples/tet4_transient_dynamic.json").read_text())
    del base["analysis"]["load_function"]
    table = [{"time": 0.0, "factor": -1e308}, {"time": 1e-32, "factor": 1e308}]
    for reader in (lambda data: FiniteElementModel.from_raw(**data), JsonModelReader().from_dict):
        for controls in (
            {"load_table": table, "parameters": {"load_factors": [0.0]}},
            {"load_factors": [0.0], "parameters": {"load_factors": [1.0]}},
            {"load_factors": [True]},
            {"load_factors": ["1.0"]},
            {"load_factors": None},
            {"load_table": [{"time": 0, "factor": 1}, {"time": -1, "factor": 2}]},
            {"load_table": [{"time": 2**53, "factor": 0}, {"time": 2**53 + 1, "factor": 1}]},
            {"load_function": "sine", "load_frequency_hz": float("inf")},
            {"load_factors_by_load": None},
        ):
            with pytest.raises(InputValidationError):
                reader({**base, "analysis": {**base["analysis"], **controls}})
    solver = NewmarkDynamicSolver()
    assert solver._load_factor({"load_table": table}, 1, 0.5e-32, 2, 0.5e-32) == 0.0
    for sequence in ((1.0, -2.0), np.array([1.0, -2.0])):
        model = FiniteElementModel.from_raw(**{**base, "analysis": {**base["analysis"], "load_factors": sequence}})
        assert solver._load_factor(model.analysis.parameters, 5, 0.05, 5, 0.01) == -2.0


def test_numeric_history_snapshots_preserve_identity_and_mutation(tmp_path):
    from solveur.api.public import load_model, save_model
    from solveur.core.analyses.dynamic import _checkpoint_signature_payload
    from solveur.io.dynamic_checkpoint import NpzDynamicCheckpointStore

    raw = json.loads((Path(__file__).parents[2] / "examples/newmark_history_contract.json").read_text())
    raw["analysis"] = {"type": "transient_dynamic", "method": "newmark", "steps": 2, "load_factors": [0.0, 1.0]}
    model = FiniteElementModel.from_raw(**raw)
    store = NpzDynamicCheckpointStore()
    original = store.signature(_checkpoint_signature_payload(model))
    values = np.array([0.0, 1.0], dtype=np.float32)
    model.analysis.parameters["load_factors"] = values
    path = tmp_path / "array.json"
    save_model(model, path)
    loaded = load_model(path).analysis.parameters
    assert loaded["load_factors"] == [0.0, 1.0]
    assert loaded["time_step"] == 0.01 and loaded["steps"] == 2
    assert "time_step" not in model.analysis.parameters
    assert store.signature(_checkpoint_signature_payload(model)) == original
    assert model.analysis.parameters["load_factors"] is values
    values[1] = -1.0
    assert store.signature(_checkpoint_signature_payload(model)) != original
    model.analysis.parameters["load_factors_by_load"] = {np.int64(0): [np.float32(0.5)]}
    save_model(model, path)
    assert load_model(path).analysis.parameters["load_factors_by_load"] == {"0": [0.5]}
    values[0] = np.nan
    with pytest.raises(InputValidationError):
        save_model(model, path)


def test_newmark_writer_preserves_defaults_and_explicit_aliases(tmp_path):
    from solveur.api.public import load_model, save_model
    from solveur.core.analyses.dynamic import _validated_newmark_parameters

    raw = json.loads((Path(__file__).parents[2] / "examples/newmark_history_contract.json").read_text())
    path = tmp_path / "time-grid.json"
    for controls in ({}, {"dt": np.float32(0.125), "time_steps": np.int64(5)}):
        raw["analysis"] = {"type": "transient_dynamic", "method": "newmark", **controls}
        model = FiniteElementModel.from_raw(**raw)
        params = model.analysis.parameters
        before = _validated_newmark_parameters(params)
        save_model(model, path)
        loaded = load_model(path).analysis.parameters
        assert _validated_newmark_parameters(loaded) == before
        assert set(params) == set(controls)
        assert set(loaded) == (set(controls) or {"time_step", "steps"})
