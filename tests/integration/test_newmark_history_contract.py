import json
from pathlib import Path

import numpy as np
import pytest

from solveur.api import solve_model
from solveur.core.errors import InputValidationError
from solveur.io.json_reader import JsonModelReader


def test_newmark_history_response_and_trace():
    """One free TET4 DOF, checked against an independent scalar Newmark recurrence."""
    base = json.loads((Path(__file__).parents[2] / "examples/tet4_transient_dynamic.json").read_text())
    base["analysis"] = {
        "type": "transient_dynamic", "method": "newmark", "steps": 2, "time_step": 0.01,
        "history_probes": [{"node": 1, "dof": "UX", "label": "tip"}],
    }
    base["fixed_dofs"].append({"node": 1, "dofs": ["UY", "UZ"]})
    for controls, factor, definition in (
        ({"load_table": [{"time": 0, "factor": 1}]}, 1.0, "load_table"),
        ({"load_factors": [0.0]}, 0.0, "load_factors"),
        ({"load_table": [{"time": 0, "factor": 1}], "load_factors_by_load": {"0": [2]}},
         2.0, "per_load_factors"),
    ):
        model = JsonModelReader().from_dict({**base, "analysis": {**base["analysis"], **controls}})
        result = solve_model(model).to_dict()["solver"]
        assert result["load_definition"] == definition
        assert result["global_load_definition"] == ("load_table" if definition == "per_load_factors" else definition)
        # Unit tetrahedron, E=1000, nu=0.25, rho=10.
        # K = (lambda + 2 mu) V = 200, M_11 = rho V / 10 = 1/6.
        mass, stiffness, dt = 1 / 6, 200.0, 0.01
        u = v = 0.0
        a = factor / mass
        assert len(result["time_history"]) == 2
        for row in result["time_history"]:
            predicted_u = u + dt * v + 0.25 * dt**2 * a
            predicted_v = v + 0.5 * dt * a
            a = (factor - stiffness * predicted_u) / (mass + 0.25 * dt**2 * stiffness)
            u = predicted_u + 0.25 * dt**2 * a
            v = predicted_v + 0.5 * dt * a
            assert row["load_component_factors"] == [factor]
            assert row["load_factor"] == (1.0 if definition == "per_load_factors" else factor)
            probe = row["probes"]["tip"]
            np.testing.assert_allclose(
                [probe["displacement"], probe["velocity"], probe["acceleration"]],
                [u, v, a], rtol=1e-10, atol=1e-12,
            )
            assert row["dynamic_residual_norm"] < 1e-10
    for controls in (
        {"load_table": [{"time": 0, "factor": 1}], "load_factors": [0.0]},
        {"load_table": [{"time": 0, "factor": 0}], "load_factors": [1.0]},
        {"load_factors": [0.0], "load_table": [{"time": 0, "factor": 1}]},
    ):
        with pytest.raises(InputValidationError):
            JsonModelReader().from_dict({**base, "analysis": {**base["analysis"], **controls}})


def test_newmark_json_example():
    from solveur.api.public import load_model

    model = load_model(Path(__file__).parents[2] / "examples/newmark_history_contract.json")
    solver = solve_model(model).to_dict()["solver"]
    assert solver["load_definition"] == "per_load_factors"
    assert solver["global_load_definition"] == "load_table"
    assert len(solver["time_history"]) == 2
    for row in solver["time_history"]:
        assert row["load_factor"] == 1.0
        assert row["load_component_factors"] == [2.0]
        assert row["dynamic_residual_norm"] < 1e-10
    first = solver["time_history"][0]["probes"]["tip"]
    np.testing.assert_allclose(first["displacement"], 6e-4 / 1.03, rtol=1e-10, atol=1e-12)
