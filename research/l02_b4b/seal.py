"""Make a pre-invocation source and input manifest. No solver imports."""

import hashlib
import json
from pathlib import Path

here = Path(__file__).parent.resolve()
repo = here.parents[1]
home = repo.parent
inv = json.loads((home / "build-data/inventory.json").read_bytes())
files = [
    *here.glob("*.py"),
    here / "PROTOCOL.md",
    here / "execution.json",
    here / "pytest.ini",
    here / "requirements-windows.txt",
    repo / "scripts/development_autonomous.py",
    repo / "tests/unit/test_mitc4_transport.py",
    home / "counter/gateA.json",
    home / "elementary-fixture/operators.json",
    home / "build-data/inventory.json",
    *list((home / "build-data").glob("*.whl")),
]
for name in (
    "test_native.py",
    "crosscheck.py",
    "evidence.py",
    "oracle.py",
    "post.py",
    "reconstruction.py",
    "contract.json",
):
    files.append(here.parent / "l02_b1" / name)
files.extend((home / "B4a").glob("*.py"))
files.extend(p for p in (home / "prepare").rglob("*") if p.is_file())


def digest(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


sealed = dict(
    commit=inv["commit"],
    wheel=inv["wheel"],
    models=json.loads((home / "prepare/models.json").read_bytes()),
    native_small_diagnostics_authorized=False,
    files={p.relative_to(home).as_posix(): digest(p) for p in files},
)
with (here / "freeze.json").open("x", encoding="utf-8", newline="\n") as f:
    json.dump(sealed, f, sort_keys=True, indent=2)
    f.write("\n")
