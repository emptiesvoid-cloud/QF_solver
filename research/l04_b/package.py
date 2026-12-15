"""Write a deterministic public ZIP or an Owner archive with original logs and wheel."""

import hashlib
import json
from pathlib import Path
import shutil
import sys
import zipfile

FIXED_DATE = (2026, 12, 15, 0, 0, 0)
ARCHIVE = "L04-B-public.zip"


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def add(archive, name, path):
    info = zipfile.ZipInfo(name, FIXED_DATE)
    info.external_attr = 0o100644 << 16
    info.compress_type = zipfile.ZIP_STORED
    with path.open("rb") as source, archive.open(info, "w", force_zip64=True) as target:
        shutil.copyfileobj(source, target, 2**21)


def public(root):
    members = {path.relative_to(root).as_posix(): path for path in root.rglob("*")
               if path.is_file() and path.name not in {ARCHIVE, "SHA256SUMS"} and "__pycache__" not in path.parts}
    checksums = root / "SHA256SUMS"
    checksums.write_text("".join(f"{digest(path)}  {name}\n" for name, path in sorted(members.items())),
                         encoding="ascii", newline="\n")
    members["SHA256SUMS"] = checksums
    archive_path = root / ARCHIVE
    with zipfile.ZipFile(archive_path, "w") as archive:
        for name, path in sorted(members.items()):
            add(archive, name, path)
    return archive_path


def owner(root, private):
    members = {ARCHIVE: root / ARCHIVE}
    for name in ("source.zip", "PREFLIGHT.json", "EXECUTION_MANIFEST.json", "OWNER_DENSE_AUTHORIZATION.txt",
                 "pip-freeze.txt", "initial-preflight-refusal.log"):
        members[name] = private / name
    for directory in ("wheel", "job-dry", "job-solve", "job-readback", "governance"):
        for path in (private / directory).rglob("*"):
            if path.is_file() and "temp" not in path.parts:
                members[path.relative_to(private).as_posix()] = path
    identity = {name: {"sha256": digest(path), "bytes": path.stat().st_size} for name, path in sorted(members.items())}
    index = private / "OWNER_INDEX.json"
    index.write_text(json.dumps(identity, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    members[index.name] = index
    archive_path = private / "L04-B-Owner.zip"
    with zipfile.ZipFile(archive_path, "w") as archive:
        for name, path in sorted(members.items()):
            add(archive, name, path)
    with zipfile.ZipFile(archive_path) as archive:
        for name, record in identity.items():
            with archive.open(name) as stream:
                assert hashlib.file_digest(stream, "sha256").hexdigest() == record["sha256"]
    return archive_path


if __name__ == "__main__":
    command = sys.argv[1]
    root = Path(sys.argv[2])
    path = public(root) if command == "public" else owner(root, Path(sys.argv[3]))
    print(f"{digest(path)}  {path.name}")
