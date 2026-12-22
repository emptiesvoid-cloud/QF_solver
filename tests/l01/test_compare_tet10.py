"""Software-only check that the TET10 field comparator rejects altered stress."""

import importlib.util
import math
from pathlib import Path

import pytest

spec = importlib.util.spec_from_file_location("l01_tet10", Path(__file__).with_name("compare_tet10.py"))
assert spec is not None and spec.loader is not None
tet10 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tet10)


def test_tet10_comparator_rejects_perturbed_stress():
    a = (5 + 3 * math.sqrt(5)) / 20
    b = (5 - math.sqrt(5)) / 20
    q = 10 * 1000 / (210e9 * 0.7 / (1.3 * 0.4))
    lam = 210e9 * 0.3 / (1.3 * 0.4)
    modulus = 210e9 * 0.7 / (1.3 * 0.4)
    points = []
    for x in [a, b, b, b]:
        strain = q * (4 * x - 1)
        points.append({"coordinates": [x, 0, 0], "weight": 1 / 24,
                       "strain": [strain, 0, 0, 0, 0, 0],
                       "stress": [modulus * strain, lam * strain, lam * strain, 0, 0, 0]})
    result = {"status": "PASS", "displacements": [{"node": 1, "dofs": {"UX": q}}],
              "element_results": [{"integration_points": points}]}
    tet10.compare(result)
    points[0]["stress"][0] *= 1.01
    with pytest.raises(ValueError, match="Analytical error"):
        tet10.compare(result)
