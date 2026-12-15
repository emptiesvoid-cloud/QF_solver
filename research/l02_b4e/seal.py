"""Inventory immutable operands plus prospectively committed methods from the isolated worktree."""

from pathlib import Path
import hashlib
import json
import sys

p = Path(__file__).resolve().parent
h = p.parents[2]


def sha(f):
    with f.open("rb") as r:
        return hashlib.file_digest(r, "sha256").hexdigest()


files = {}
for name, attr in json.loads((p / "PROVENANCE.json").read_bytes())["inputs"].items():
    f = h / "data" / name
    assert sha(f) == attr["sha256"]
    files[f.relative_to(h).as_posix()] = sha(f)
for name in "PROVENANCE.json execution.json requirements-windows.txt PROTOCOL.md DERIVATION.md REFERENCE_GEOMETRY.md supervise.py seal.py inputs.py gate.py measure.py independent.py precise.py summarize.py".split():
    f = p / name
    if not f.exists():
        assert name in sys.argv[1:]
        continue
    files[f.relative_to(h).as_posix()] = sha(f)
(p / "freeze.json").write_bytes((json.dumps(dict(files=files), sort_keys=True, indent=2) + "\n").encode())
