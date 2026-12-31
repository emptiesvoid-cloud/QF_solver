"""Exercise result aggregation on records only, without invoking an element."""
from copy import deepcopy
from types import SimpleNamespace

import numpy as np
import pytest

from solveur.post.stress import StressPostProcessor


@pytest.mark.parametrize("kind", ["single", "shared", "reverse", "same", "other", "mixed", "missing"])
def test_wedge15_coordinates_belong_to_incidences(kind):
    model = SimpleNamespace(nodes=np.array([[3., 2., 1.]]), node_count=1)
    first = {"node": 0, "local_node": 0, "natural_coordinates": [0., 0., -1.], "stress_trace": 2.}
    second = {"node": 0, "local_node": 4, "natural_coordinates": [1., 0., 1.], "stress_trace": 4.}
    if kind == "same":
        second["natural_coordinates"] = first["natural_coordinates"]
    if kind == "missing":
        del first["natural_coordinates"]
    rows = [{"type": "WEDGE15", "nodal_results": [first]}]
    if kind != "single":
        rows.append({"type": "WEDGE15", "nodal_results": [second]})
    if kind in {"mixed", "other"}:
        rows[-1]["type"] = "HEX8"
    if kind == "other":
        rows.pop(0)
    if kind == "reverse":
        rows.reverse()
    original = deepcopy(rows)
    row, = StressPostProcessor.nodal_results(model, rows)
    assert rows == original
    assert (row["x"], row["y"], row["z"]) == (3., 2., 1.)
    assert row["stress_trace"] == {"single": 2., "other": 4.}.get(kind, 3.)
    if kind in {"other", "mixed"}:
        assert row["natural_coordinates"] == second["natural_coordinates"]
    else:
        assert "natural_coordinates" not in row
