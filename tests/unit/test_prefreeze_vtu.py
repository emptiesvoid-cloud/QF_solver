from types import SimpleNamespace
from xml.etree import ElementTree as ET

import numpy as np
import pytest

from solveur.io.vtu_writer import _nodal_stress_fields


def test_vtu_stress_presence() -> None:
    zero = {"node": 0, "von_mises": 0., "principal_stress": [0., 0., 0.]}
    rows = [{"node": 2, "stress_trace": -10.}, zero]
    arrays = [ET.fromstring(x) for x in _nodal_stress_fields(SimpleNamespace(nodal_results=rows), 3)]
    data = {x.attrib["Name"]: x.text for x in arrays}
    assert data["NodalVonMises"] == "0 0 0"
    assert data["HasNodalVonMises"] == data["HasNodalPrincipalStress"] == "1 0 0"
    assert data["HasNodalStressTrace"] == "0 0 1"
    assert data["NodalStressTrace"] == "0 0 -10"
    array_row = {"node": 0, "principal_stress": np.array([3., 2., 1.])}
    assert "3 2 1" in "".join(_nodal_stress_fields(SimpleNamespace(nodal_results=[array_row]), 1))
    for row in ({"node": 1, "principal_stress": [True, 1., 2.]}, zero, {"node": False}, {"node": 0.1}, {"node": -1}, {"node": 3},
                {"node": 1, "principal_stress": [1., 2.]}, {"node": 1, "stress_trace": float("inf")},
                {"node": 1, "von_mises": float("nan")}):
        with pytest.raises(ValueError, match="VTU"):
            _nodal_stress_fields(SimpleNamespace(nodal_results=[zero, row]), 3)
