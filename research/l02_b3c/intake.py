"""Verify the Owner archive and Git objects. Writes only under the new B3c root."""

import hashlib
import json
import subprocess
import sys
import zipfile
from datetime import datetime, timezone
from pathlib import Path

OLD = "52b6941ad76eb58b054ef4ce5531efccefd69abf"
B1 = "aa3edf541a14dc27da97c71a10d585f68bc20402"
ZIP = "39f005910cf73c4eba0aa91d2096f0412ef9a5792fafa7725b15f76e36d7162f"
ARCHIVE = "2d4c79cc8e15d7e91027078013e3c5f7b1d32ebde5ebcebbdc167b2fb13ccedd"


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def inspect(root, source):
    out = root / "intake" / "owner"
    repo = root / "repo"
    assert digest(source) == ZIP == source.with_suffix(".zip.sha256").read_text().split()[0]

    def tree(commit, *prefixes):
        result = subprocess.check_output(["git", "ls-tree", "-r", commit, "--", *prefixes], cwd=repo).decode("utf8")
        return {k: x.split()[-1] for x, k in (line.split("\t", 1) for line in result.splitlines())}

    tracked = tree(OLD, "research/l02_b1", "research/l02_b3a", "research/l02_b3b", "scripts")
    original = tree(B1, "research/l02_b1")
    assert all(tracked[k] == h for k, h in original.items())
    out.mkdir(exist_ok=False)
    with zipfile.ZipFile(source) as z:
        assert len(z.namelist()) == len(set(z.namelist())) == 203 and z.testzip() is None
        index = z.read("L02-B3ab/SHA256SUMS.txt")
        files = {p: h for h, p in (s.split("  ", 1) for s in index.decode("utf8").splitlines())}
        assert len(files) == 202
        assert set(z.namelist()) == {"L02-B3ab/" + p for p in [*files, "SHA256SUMS.txt"]}
        for name, value in files.items():
            assert name in tracked or name in {"CI.json", "REVUE.html"}
            data = z.read("L02-B3ab/" + name)
            assert hashlib.sha256(data).hexdigest() == value
            if name in tracked:
                assert hashlib.sha1(f"blob {len(data)}\0".encode() + data).hexdigest() == tracked[name]
                p = out / name
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_bytes(data)
        assert all(k in files for k in tracked if k.startswith("research/"))
    assert digest(out / "research/l02_b3b/evidence.tar.xz") == ARCHIVE
    docs = {
        k: v for k, v in files.items() if k.startswith(("research/l02_b3a/", "research/l02_b3b/")) and k.endswith(".md")
    }
    info = dict(
        utc=datetime.now(timezone.utc).isoformat(),
        owner=ZIP,
        public_B3ab=ARCHIVE,
        zip_entries=203,
        git_files=200,
        commit=OLD,
        B1=B1,
        documents=docs,
        files=files,
    )
    (root / "setup/intake.json").write_text(
        json.dumps(info, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n"
    )
    print("203 Owner entries, 200 Git files, B1 source tree unchanged, SHA-256 verified")


if __name__ == "__main__":
    inspect(*map(Path, sys.argv[1:]))
