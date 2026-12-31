"""Availability is independent of the value. No mechanics."""
from types import SimpleNamespace
import xml.etree.ElementTree as ET

import pytest

from solveur.io.vtu_writer import _shell_face_masks


@pytest.mark.parametrize("kind", ["WEDGE15", "MITC3", "MITC4", "HEX20"])
@pytest.mark.parametrize("nodal", [True, False])
def test_masks(kind, nodal):
    model = SimpleNamespace(elements=[SimpleNamespace(type=kind)]*2, node_count=2)
    result = SimpleNamespace(nodal_results=[{"node": 0, "shell_top_von_mises": 0.0}],
                             element_results=[{"element": 0, "shell_faces": [{"face": "top", "von_mises": 0.0}]}])
    rows = _shell_face_masks(result, model, nodal=nodal)
    if kind == "HEX20":
        assert rows == []
        return
    top, bottom = map(ET.fromstring, rows)
    assert top.get("type") == bottom.get("type") == "UInt8"
    assert top.text.split() == ["1", "0"]
    assert bottom.text.split() == ["0", "0"]
