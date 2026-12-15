"""Packaging only. Preserve original bytes and map every public path/hostname edit."""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import sys
import zipfile


def digest(b):
    return hashlib.sha256(b).hexdigest()


def file_sha(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def write(z, name, data):
    zi = zipfile.ZipInfo(name, date_time=(2026, 12, 15, 0, 0, 0))
    zi.external_attr = 0o100644 << 16
    z.writestr(zi, data, compress_type=zipfile.ZIP_DEFLATED, compresslevel=7)


def public_bytes(raw, path):
    if path.suffix.lower() not in (".py", ".txt", ".json", ".csv", ".xml", ".log", ".ps1", ".md", ".ini"):
        return raw
    veiled = raw
    home = str(Path.home())
    for name in (home, home.replace("\\", "/"), home.replace("\\", "\\\\")):
        for url in (name, name.lower(), name.upper()):
            veiled = veiled.replace(
                url.encode(), url.replace(Path.home().name, "USER").replace(Path.home().name.upper(), "USER").encode()
            )
    for name in (os.environ["COMPUTERNAME"], os.environ["COMPUTERNAME"].lower()):
        veiled = veiled.replace(name.encode(), b"WINDOWS-HOST")
    if path.suffix == ".xml" and b'hostname="' in veiled:
        assert b'hostname="WINDOWS-HOST"' in veiled, path
    return veiled


def pack(root, out):
    inputs = ["campaign", "setup", "source-seal.json", "model-seal.json", "source.tar"]
    paths = []
    for item in inputs:
        base = root / item
        assert base.exists(), base
        paths.extend(sorted(p for p in base.rglob("*") if p.is_file()) if base.is_dir() else [base])
    paths = [p for p in paths if not p.relative_to(root).as_posix().startswith("setup/pack-")]
    assert (root / "campaign/finished.json").is_file()
    parts = [("full", out / "L02-B1-full.zip"), ("public", out / "evidence.zip")]
    index = {}
    pub = {}
    edits = {}
    builder = Path(__file__).read_bytes()
    with (
        zipfile.ZipFile(parts[0][1], "x", allowZip64=True) as full,
        zipfile.ZipFile(parts[1][1], "x", allowZip64=True) as public,
    ):
        for path in paths:
            name = path.relative_to(root).as_posix()
            raw = path.read_bytes()
            fingerprint = digest(raw)
            index[name] = dict(bytes=len(raw), sha256=fingerprint)
            write(full, name, raw)
            if name == "source.tar" or "tmp" in path.relative_to(root).parts:
                continue
            data = public_bytes(raw, path)
            h = digest(data)
            if h != fingerprint:
                edits[name] = dict(original=fingerprint, public=h, original_bytes=len(raw), public_bytes=len(data))
            pub[name] = dict(bytes=len(data), sha256=h)
            write(public, name, data)
        for z, records in ((full, index), (public, pub)):
            write(z, "bundle.py", builder)
            records["bundle.py"] = dict(sha256=digest(builder), bytes=len(builder))
        redactions = dict(
            reason="Windows account path and JUnit machine name only. Original hashes are retained in receipts and seals.",
            mapping=edits,
            omitted={s: v for s, v in index.items() if s not in pub},
        )
        notes = json.dumps(redactions, indent=2, sort_keys=True).encode() + b"\n"
        for z, records in ((full, index), (public, pub)):
            write(z, "public-mapping.json", notes)
            records["public-mapping.json"] = dict(bytes=len(notes), sha256=digest(notes))
            write(z, "SHA256.json", json.dumps(dict(files=records), indent=2, sort_keys=True).encode() + b"\n")
    receipt = {}
    for key, path in parts:
        with zipfile.ZipFile(path) as z:
            inv = json.loads(z.read("SHA256.json"))["files"]
            assert set(inv) == set(z.namelist()) - {"SHA256.json"} and len(inv) + 1 == len(z.namelist())
            for name, expected in inv.items():
                with z.open(name) as stream:
                    actual = hashlib.file_digest(stream, "sha256").hexdigest()
                assert actual == expected["sha256"] and z.getinfo(name).file_size == expected["bytes"], name
            receipt[key] = dict(name=path.name, bytes=path.stat().st_size, sha256=file_sha(path), checked=len(inv))
            print(key, receipt[key], flush=True)
    receipt["redactions"] = len(edits)
    receipt["omissions"] = len(redactions["omitted"])
    (out / "bundle-receipt.json").write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit("bundle.py RUN_ROOT EMPTY_OUTPUT")
    pack(Path(sys.argv[1]), Path(sys.argv[2]))
