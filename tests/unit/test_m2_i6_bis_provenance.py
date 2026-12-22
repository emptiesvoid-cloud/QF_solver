"""Provenance witnesses only: no assembly, factorization, or global solve."""
from dataclasses import replace
import hashlib
import json

import pytest

import qf_solver as qf
from test_experimental_shell_schema import document


@pytest.mark.parametrize("identity", ("QF-HCT3", "QF-MITC4D-N", "QF-MITC4D-D"))
def test_source_bytes_and_semantic_identity_remain_distinct(tmp_path, identity):
    payload = document(identity)
    raw = json.dumps(payload, indent=2).encode("utf-8")
    path = tmp_path / "input.json"
    path.write_bytes(raw)
    loaded = qf.load_experimental_model(path)
    memory = qf.experimental_model_from_dict(payload)
    assert loaded.source_bytes == raw
    assert loaded.source_sha256 == hashlib.sha256(raw).hexdigest()
    assert memory.source_sha256 is None and memory.source_bytes is None
    assert loaded.semantic_sha256 == memory.semantic_sha256
    output = tmp_path / "canonical.json"
    qf.save_experimental_model(loaded, output)
    again = qf.load_experimental_model(output)
    assert again.source_bytes == output.read_bytes() != raw
    assert again.semantic_sha256 == loaded.semantic_sha256
    assert again.source_sha256 != loaded.source_sha256
    assert loaded.source_bytes == raw


@pytest.mark.parametrize("tamper", ("digest", "missing", "bytes", "mutable", "memory_with_bytes", "memory_with_sha"))
def test_inconsistent_source_metadata_is_refused_before_any_native_call(tmp_path, monkeypatch, tamper):
    import solveur.experimental.shells.assembly as assembly

    monkeypatch.setattr(assembly, "assemble", lambda *a, **k: pytest.fail("assembly entered"))
    raw = json.dumps(document(), indent=2).encode("utf-8")
    path = tmp_path / "input.json"
    path.write_bytes(raw)
    model = qf.load_experimental_model(path)
    bad = {
        "digest": lambda: replace(model, source_sha256="0" * 64),
        "missing": lambda: replace(model, source_bytes=None),
        "bytes": lambda: replace(model, source_bytes=raw + b" "),
        "mutable": lambda: replace(model, source_bytes=bytearray(raw)),
        "memory_with_bytes": lambda: replace(model, source_sha256=None),
        "memory_with_sha": lambda: replace(qf.experimental_model_from_dict(document()), source_sha256=model.source_sha256),
    }[tamper]()
    with pytest.raises(qf.ExperimentalShellError, match="INTEGRITY") as error:
        qf.inspect_experimental_model(bad)
    assert error.value.stage == "integrity"


@pytest.mark.parametrize("change", ("material", "variant"))
def test_original_source_cannot_attest_a_modified_physical_request(tmp_path, change):
    payload = document("QF-MITC4D-N")
    path = tmp_path / "original.json"
    path.write_bytes(json.dumps(payload, indent=2).encode("utf-8"))
    original = qf.load_experimental_model(path)
    if change == "material":
        next(iter(payload["materials"].values()))["E"] *= 0.9
    else:
        payload["stabilization"] = "D"
    changed = qf.experimental_model_from_dict(payload)
    forged = replace(changed, source_bytes=original.source_bytes, source_sha256=original.source_sha256)
    with pytest.raises(qf.ExperimentalShellError, match="INTEGRITY"):
        qf.inspect_experimental_model(forged)
    assert original.resolved_id.value == "QF-MITC4D-N"
