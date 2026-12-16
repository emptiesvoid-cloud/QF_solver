"""Authenticate the published L04-B inputs and optionally the local Owner archive."""

import argparse
import hashlib
import io
import json
from pathlib import Path
import subprocess
from zipfile import ZipFile

SCIENCE = "4cef0cd1463fd3f9ca0507725b2807f8121756d1"
PUBLIC = "cf7cd078b52b3f6f5b7d40252033e56c26aa8d368740744df02a962c3521ac37"
OWNER = "66595e7350e9333d42eeca49f83cd8b1c5b757c52ff980e5203d3a8b4875f431"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def unzip(data):
    with ZipFile(io.BytesIO(data)) as archive:
        assert len(archive.namelist()) == len(set(archive.namelist()))
        return {name: archive.read(name) for name in archive.namelist()}


def public_inputs(public):
    data = public.read_bytes()
    assert digest(data) == PUBLIC
    members = unzip(data)
    checksums = dict(line.split("  ", 1)[::-1] for line in members["SHA256SUMS"].decode().splitlines())
    assert set(checksums) == members.keys() - {"SHA256SUMS"}
    assert all(digest(members[name]) == checksum for name, checksum in checksums.items())
    manifest = json.loads(members["EXECUTION_MANIFEST.json"])
    assert digest(members["PREFLIGHT.json"]) == manifest["preflight_sha256"]
    assert all(digest(members[name]) == checksum for name, checksum in manifest["files"].items())
    readback = json.loads(members["native/readback.json"])
    assert [row["p"] for row in readback] == manifest["prescribed_levels"]
    assert all(digest(members[f"native/{row['checkpoint']}"]) == row["sha256"] for row in readback)
    assert members["native/accepted.npz"] == members["native/accepted.step00000004.npz"]
    return members


def check_owner(path, public, members):
    data = path.read_bytes()
    assert digest(data) == OWNER
    owner = unzip(data)
    index = json.loads(owner["OWNER_INDEX.json"])
    assert set(index) == owner.keys() - {"OWNER_INDEX.json"}
    for name, record in index.items():
        assert record == {"bytes": len(owner[name]), "sha256": digest(owner[name])}, name
    assert owner["L04-B-public.zip"] == public.read_bytes()
    manifest = json.loads(members["EXECUTION_MANIFEST.json"])
    assert digest(owner["source.zip"]) == manifest["source_archive_sha256"]
    wheel = next(name for name in owner if name.startswith("wheel/") and name.endswith(".whl"))
    assert digest(owner[wheel]) == manifest["wheel_sha256"]
    with ZipFile(io.BytesIO(owner["source.zip"])) as source:
        for name, checksum in manifest["adapter"].items():
            assert digest(source.read(f"scripts/{name}")) == checksum
    for stage in ("dry", "solve", "readback"):
        name = f"job-{stage}"
        raw_receipt = owner[f"{name}/receipt.json"]
        assert raw_receipt == members[f"receipts/{stage}.json"]
        receipt = json.loads(raw_receipt)
        command_bytes = owner[f"{name}/command.json"]
        assert digest(command_bytes) == receipt["command_sha256"]
        command = json.loads(command_bytes)
        assert command["manifest_sha256"] == digest(owner["EXECUTION_MANIFEST.json"])
        assert command["limits"] == manifest["limits"]
        for filename, checksum in receipt["logs"].items():
            assert digest(owner[f"{name}/logs/{filename}"]) == checksum
    return {"sha256": OWNER, "verified_index_entries": len(index), "archived_wheel_sha256": digest(owner[wheel]),
            "archived_source_sha256": digest(owner["source.zip"])}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("public", type=Path)
    parser.add_argument("--owner", type=Path)
    parser.add_argument("--git", action="store_true", help="compare all inputs with blobs in the scientific commit")
    args = parser.parse_args()
    members = public_inputs(args.public)
    report = {"scientific_commit": SCIENCE, "public_archive_sha256": PUBLIC, "verified_public_entries": len(members)}
    if args.git:
        for name, data in {"L04-B-public.zip": args.public.read_bytes(), **members}.items():
            assert data == subprocess.check_output(["git", "show", f"{SCIENCE}:research/l04_b/{name}"]), name
        report["verified_git_blobs"] = len(members) + 1
    if args.owner:
        report["owner"] = check_owner(args.owner, args.public, members)
    print(json.dumps(report, indent=2))
