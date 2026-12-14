"""Exercise the acceptance boundary without running FEM."""

import copy
import importlib.util
from pathlib import Path

import pytest

spec = importlib.util.spec_from_file_location("l01_compare", Path(__file__).with_name("compare_tet4.py"))
assert spec is not None and spec.loader is not None
comparator = importlib.util.module_from_spec(spec)
spec.loader.exec_module(comparator)


def test_analytical_comparator_rejects_one_percent_displacement_error():
    u = comparator.U
    data = {
        "status": "PASS",
        "displacements": [{"node": 1, "dofs": {"UX": u, "UY": 0.0, "UZ": 0.0}}],
        "element_results": [{"stress": [6000.0, comparator.LAMBDA * u, comparator.LAMBDA * u, 0.0, 0.0, 0.0],
                             "strain": [u, 0.0, 0.0, 0.0, 0.0, 0.0]}],
    }
    comparator.compare(data)
    changed = copy.deepcopy(data)
    changed["displacements"][0]["dofs"]["UX"] *= 1.01
    with pytest.raises(ValueError, match="Analytical error"):
        comparator.compare(changed)
