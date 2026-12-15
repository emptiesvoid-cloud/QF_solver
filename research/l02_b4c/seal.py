"""Record the prospective protocol, both implementations and immutable inputs before numerical comparison."""

import hashlib
import json
from pathlib import Path
import subprocess

here = Path(__file__).parent.resolve()
home = here.parents[2]
assert not (home / "study").exists()
files = [
    *here.glob("*.py"),
    here / "PROTOCOL.md",
    here / "execution.json",
    here / "PROVENANCE.json",
    here / "requirements-windows.txt",
]
files.extend(p for p in (home / "inputs").rglob("*") if p.is_file())
files.extend((home / "objects").glob("*.whl"))


def digest(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


record = dict(
    protocol_commit=subprocess.check_output(["git", "rev-parse", "HEAD"], encoding="ascii").strip(),
    files={p.relative_to(home).as_posix(): digest(p) for p in files},
)
with (here / "freeze.json").open("x", encoding="utf-8", newline="\n") as f:
    json.dump(record, f, sort_keys=True, indent=2)
    f.write("\n")
print(len(files), digest(here / "freeze.json"))
