"""Inventory protocol, frozen test operands and bench sources without evaluating them."""

from pathlib import Path
import hashlib
import json

root = Path(__file__).resolve().parent
home = root.parents[2]


def sha(f):
    with f.open("rb") as r:
        return hashlib.file_digest(r, "sha256").hexdigest()


files = {}
for f in root.iterdir():
    if f.suffix == ".py" or f.name in [
        "requirements-windows.txt",
        "execution.json",
        "PROTOCOL.md",
        "DERIVATION.md",
        "design.json",
        "NONLINEAR_CAPABILITY_MATRIX.csv",
    ]:
        files[f.relative_to(home).as_posix()] = sha(f)
for sub in ["inputs", "audit"]:
    for f in (home / sub).rglob("*"):
        if f.is_file():
            files[f.relative_to(home).as_posix()] = sha(f)
(root / "freeze.json").write_bytes((json.dumps(dict(files=files), indent=2, sort_keys=True) + "\n").encode())
