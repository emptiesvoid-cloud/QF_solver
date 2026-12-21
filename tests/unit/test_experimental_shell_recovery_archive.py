"""Provenance checks use a synthetic store and never invoke a solver."""
import hashlib
import json
import zipfile

import pytest

from solveur.experimental.shells.recovery_archive import read_lifted


def sha(data):
    return hashlib.sha256(data).hexdigest()


def test_lifted_archive_provenance(tmp_path):
    selection = {"formulation": "QF-MITC4D", "resolved_id": "QF-MITC4D-N", "stabilization": "N"}
    scope = {"selection": selection, "kernel_revision": "mitc4d-m2g/1", "recovery_revision": "mitc4d-native/1",
             "storage_revision": "native-i4/1", "domain_revision": "shell-input/2"}
    payloads = {}

    def ref(role, data, representation, shape=(), unit="SI", frame="global"):
        digest = sha(data)
        payloads[digest] = data
        return dict(role=role, sha256=digest, shape=shape, representation=representation, unit=unit, frame=frame)

    vector = ref("lifted_solution", bytes(8), "binary64-le-C", (1,), "m,rad")
    trace = {"scope": scope, "lifted_solution": vector}
    def encode(x):
        return json.dumps(x).encode()
    assembly = ref("assembly", encode({"plan": {"scope": scope, "addresses": [{}]}}), "i4/json")
    reduction = ref("reduction", encode({"assembly": assembly}), "i4/json")
    solution = ref("solution", encode({"trace": trace, "reduction": reduction}), "i4/json")
    result = ref("result", encode({"solution": solution}), "i4/json")
    path = tmp_path / "store.zip"
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("inventory.json", encode({"state": "COMMITTED", "scope": scope, "refs": [vector, assembly, reduction, solution, result]}))
        for digest, data in payloads.items():
            z.writestr("bytes/" + digest, data)
    pin = sha(path.read_bytes())
    got = read_lifted(path, archive_sha256=pin, result_sha256=result["sha256"], selection=selection)
    assert got.lifted_bytes == bytes(8)
    with pytest.raises(ValueError, match="Archive digest"):
        read_lifted(path, archive_sha256="0" * 64, result_sha256=result["sha256"], selection=selection)
    with pytest.raises(ValueError, match="Result digest"):
        read_lifted(path, archive_sha256=pin, result_sha256="0" * 64, selection=selection)
    wrong = {"formulation": "QF-MITC4D", "resolved_id": "QF-MITC4D-D", "stabilization": "D"}
    with pytest.raises(ValueError, match="Selection mismatch"):
        read_lifted(path, archive_sha256=pin, result_sha256=result["sha256"], selection=wrong)
    with pytest.raises(ValueError, match="Explicit supported selection"):
        read_lifted(path, archive_sha256=pin, result_sha256=result["sha256"], selection={})
