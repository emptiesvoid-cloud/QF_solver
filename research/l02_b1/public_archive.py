"""Repack the redacted ZIP into one solid portable TAR/XZ stream, preserving every file."""

import hashlib
import io
import json
import os
from pathlib import Path
import sys
import tarfile
import zipfile


def hash_file(path):
    with path.open("rb") as src:
        return hashlib.file_digest(src, "sha256").hexdigest()


def publish(directory):
    source = directory / "evidence.zip"
    expected = json.loads((directory / "bundle-receipt.json").read_text(encoding="utf-8"))["public"]["sha256"]
    assert hash_file(source) == expected
    target = directory / "evidence.tar.xz"
    checks = {}
    with zipfile.ZipFile(source) as z, tarfile.open(target, "x:xz", preset=6, format=tarfile.PAX_FORMAT) as tar:
        manifest = json.loads(z.read("SHA256.json"))["files"]
        for name in sorted(z.namelist(), key=lambda x: (Path(x).suffix, Path(x).name, x)):
            member = tarfile.TarInfo(name)
            content = z.read(name)
            if name.endswith((".xml", ".log", ".json", ".py", ".ps1", ".md", ".txt", ".csv")):
                for word in (
                    str(Path.home()),
                    Path.home().as_posix(),
                    str(Path.home()).replace("\\", "\\\\"),
                    os.environ["COMPUTERNAME"],
                    "github_pat_",
                    "-----BEGIN PRIVATE KEY-----",
                ):
                    assert word.encode() not in content, name
            member.size = len(content)
            member.mtime = 0
            member.mode = 0o644
            assert member.isfile() and not Path(name).is_absolute() and ".." not in Path(name).parts
            checks[name] = hashlib.sha256(content).hexdigest()
            if name != "SHA256.json":
                assert checks[name] == manifest[name]["sha256"]
            tar.addfile(member, io.BytesIO(content))
    seen = set()
    with tarfile.open(target, "r|xz") as tar:
        for member in tar:
            assert member.name not in seen and member.isfile()
            with tar.extractfile(member) as f:
                h = hashlib.file_digest(f, "sha256").hexdigest()
                assert checks[member.name] == h, member.name
            seen.add(member.name)
    assert seen == set(checks) == set(manifest) | {"SHA256.json"}
    report = dict(
        name=target.name,
        sha256=hash_file(target),
        bytes=target.stat().st_size,
        original_zip=expected,
        inventory_members_verified=len(manifest),
        total_files=len(seen),
    )
    print(report, flush=True)
    (directory / "public-receipt.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    publish(Path(sys.argv[1]))
