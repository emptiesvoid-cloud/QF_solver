"""A true zero and an unavailable field must survive JSON distinctly."""
import json

import numpy as np
import pytest

from solveur.experimental.shells.assembly import EvidenceStore
from solveur.experimental.shells.catalog import Selection, ShellIdentity
from solveur.experimental.shells.contracts import NativeField, Scope, Site
from solveur.experimental.shells.exports import recovery_json
from solveur.experimental.shells.recovery_archive import ArchivedState
from dataclasses import asdict


def test_json_preserves_absence_and_zero():
    choice = Selection("QF-MITC4D", "N", ShellIdentity("QF-MITC4D-N"))
    scope = Scope(choice, "0" * 64, "mitc4d-m2g/1", "native-i4/1", "mitc4d-native/1")
    store = EvidenceStore(scope)
    frame = store.record("frame", {"axes": [[1, 0, 0], [0, 1, 0], [0, 0, 1]]})
    site = Site(0, "ELEMENT_CENTER", 0, (0., 0.), (0.5, 0.5, 0.), frame, "s")
    zero = store.array("zero", np.array([0.]), "N/m")
    fields = (NativeField(scope, "Q", site, zero, None, False),
              NativeField(scope, "unsupported", site, None, "NOT_IMPLEMENTED", True))
    source = {"sha256": "1" * 64}
    state = ArchivedState(asdict(scope), {"solution": source, "decision": "INCONCLUSIVE", "warnings": ["test"]},
                          {}, {}, source, b"", {"result": source}, {})
    doc = json.loads(recovery_json(state, fields, store))
    assert doc["decision"] == "INCONCLUSIVE" and doc["warnings"] == ["test"]
    assert doc["fields"][0]["present"] and doc["fields"][0]["values"] == [0.]
    assert not doc["fields"][1]["present"] and doc["fields"][1]["values"] is None
    assert doc["fields"][1]["unavailable_reason"] == "NOT_IMPLEMENTED"
    assert doc["fields"][0]["site"]["position"] == [0.5, 0.5, 0.]
    other = Scope(choice, "2" * 64, "mitc4d-m2g/1", "native-i4/1", "mitc4d-native/1")
    with pytest.raises(ValueError, match="Mixed field scope"):
        recovery_json(state, [NativeField(other, "Q", site, zero, None, False)], store)
