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


def test_direct_json_reuses_only_consecutive_frame_metadata(monkeypatch):
    choice = Selection("QF-MITC4D", "N", ShellIdentity("QF-MITC4D-N"))
    scope = Scope(choice, "0" * 64, "mitc4d-m2g/1", "native-i4/1", "mitc4d-native/1")
    store = EvidenceStore(scope)
    frame_a = store.record("frame/a", {"axes": [[1, 0, 0], [0, 1, 0], [0, 0, 1]]})
    frame_b = store.record("frame/b", {"axes": [[0, 1, 0], [-1, 0, 0], [0, 0, 1]]})
    zero = store.array("zero", np.array([0.]), "N/m")
    fields = []
    for frame in (frame_a, frame_a, frame_b, frame_b, frame_a):
        site = Site(0, "ELEMENT_CENTER", 0, (0., 0.), (0.5, 0.5, 0.), frame, "s")
        fields.append(NativeField(scope, "Q", site, zero, None, False))
    source = {"sha256": "1" * 64}
    state = ArchivedState(asdict(scope), {"solution": source, "decision": "INCONCLUSIVE", "warnings": []},
                          {}, {}, source, b"", {"result": source}, {})
    reads = []
    read_frame = store.json

    def observe_frame(ref):
        reads.append(ref)
        return read_frame(ref)

    monkeypatch.setattr(store, "json", observe_frame)
    document = json.loads(recovery_json(state, fields, store))
    assert reads == [frame_a, frame_b, frame_a]
    assert [row["frame_record"] for row in document["fields"]] == [
        read_frame(frame_a), read_frame(frame_a), read_frame(frame_b), read_frame(frame_b), read_frame(frame_a)
    ]
    assert all(row["present"] and row["values"] == [0.] for row in document["fields"])

    def fail_frame(ref):
        raise MemoryError("metadata failure witness")

    monkeypatch.setattr(store, "json", fail_frame)
    with pytest.raises(MemoryError, match="metadata failure witness"):
        recovery_json(state, fields, store)
