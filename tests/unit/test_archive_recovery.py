import hashlib
import json
from io import BytesIO

import pytest

from research.archive_recovery import recover


def test_recovery_keeps_raw_bytes_and_maps_crlf_to_replay(tmp_path, monkeypatch):
    raw = b"one\ntwo\n"
    converted = b"one\r\ntwo\r\n"
    record = {
        "commit": "a" * 40,
        "files": [{
            "source_path": "j16/source.json",
            "target_path": "j17/result.json",
            "source_sha256": hashlib.sha256(raw).hexdigest(),
            "output_sha256": hashlib.sha256(converted).hexdigest(),
            "source_bytes": len(raw),
            "transform": "lf_to_crlf",
        }],
    }
    manifest = tmp_path / "checkout/research/archive_recovery/manifest.json"
    manifest.parent.mkdir(parents=True)
    manifest.write_text(json.dumps(record), encoding="utf-8")
    monkeypatch.setattr(recover, "MANIFEST", manifest)
    monkeypatch.setattr(recover, "urlopen", lambda *args, **kwargs: BytesIO(raw))
    out = tmp_path / "archive"
    monkeypatch.setattr("sys.argv", ["recover", "--output", str(out)])
    recover.main()
    assert (out / "git-blobs/j16/source.json").read_bytes() == raw
    assert (out / "replay-root/j17/result.json").read_bytes() == converted


def test_recovery_refuses_tampered_source(tmp_path, monkeypatch):
    record = {
        "commit": "a" * 40,
        "files": [{
            "source_path": "source.json",
            "target_path": "result.json",
            "source_sha256": hashlib.sha256(b"expected").hexdigest(),
            "output_sha256": hashlib.sha256(b"expected").hexdigest(),
            "source_bytes": 8,
            "transform": "identity",
        }],
    }
    manifest = tmp_path / "checkout/research/archive_recovery/manifest.json"
    manifest.parent.mkdir(parents=True)
    manifest.write_text(json.dumps(record), encoding="utf-8")
    monkeypatch.setattr(recover, "MANIFEST", manifest)
    monkeypatch.setattr(recover, "urlopen", lambda *args, **kwargs: BytesIO(b"tampered"))
    out = tmp_path / "archive"
    monkeypatch.setattr("sys.argv", ["recover", "--output", str(out)])
    with pytest.raises(ValueError, match="Source bytes differ"):
        recover.main()
    assert not (out / "replay-root/result.json").exists()

@pytest.mark.parametrize(("collection", "filename"), [("j24b", "j24b-de3f39c.json"), ("j8", "j8-737538d.json")])
def test_named_collection_uses_its_own_manifest(tmp_path, monkeypatch, collection, filename):
    raw = b"archived zip"
    manifest_dir = tmp_path / "checkout/research/archive_recovery"
    manifest_dir.mkdir(parents=True)
    (manifest_dir / filename).write_text(json.dumps({
        "commit": "b" * 40,
        "files": [{
            "source_path": "j24/raw.zip",
            "target_path": "j24/raw.zip",
            "source_sha256": hashlib.sha256(raw).hexdigest(),
            "output_sha256": hashlib.sha256(raw).hexdigest(),
            "source_bytes": len(raw),
            "transform": "identity",
        }],
    }), encoding="utf-8")
    monkeypatch.setattr(recover, "MANIFEST", manifest_dir / "qfusion-b2f4c09.json")
    monkeypatch.setattr(recover, "urlopen", lambda *args, **kwargs: BytesIO(raw))
    out = tmp_path / "archive"
    monkeypatch.setattr("sys.argv", ["recover", "--collection", collection, "--output", str(out)])
    recover.main()
    assert (out / "replay-root/j24/raw.zip").read_bytes() == raw
