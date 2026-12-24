"""Create the second, linked pre-invocation seal, with the original eight models and four remaining slots."""

from pathlib import Path
import json
import hashlib

here = Path(__file__).parent.resolve()
home = here.parents[2]


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def read(p):
    return json.loads(p.read_bytes())


old = here / "blocked/freeze.json"
report = read(here / "preflight.json")
assert sha(old) == report["old_seal"] == sha(here / "freeze.json") and report["passed"]
frozen = read(old)
assert not frozen["native_small_diagnostics_authorized"] and frozen["wheel"] == report["wheel"]
assert sorted(p.name for p in (home / "states").iterdir()) == report["prior_calls"]
for k, v in frozen["files"].items():
    p = home / k
    if p == here / "native.py":
        original = here / "blocked/native.py.txt"
        assert sha(original) == v and p.read_bytes().startswith(original.read_bytes())
        frozen["files"][k] = sha(p)
    else:
        assert sha(p) == v
for name in (
    "blocked/freeze.json",
    "blocked/native.py.txt",
    "OWNER-2026-12-15.md",
    "github-before.json",
    "preflight.json",
    "preflight.py",
    "resumption.py",
    "gate.py",
    "package.py",
):
    p = here / name
    frozen["files"][p.relative_to(home).as_posix()] = sha(p)
frozen.update(
    previous_freeze_sha256=sha(old),
    native_small_diagnostics_authorized=True,
    native_small_diagnostics_cells=["NR1", "NR2"],
    maximum_dense_dimension=150,
    remaining_in_order=["NR1", "NR2", "FY", "FZ"],
    owner="OWNER-2026-12-15.md",
)
(here / "freeze.json").write_text(json.dumps(frozen, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
print("Seal", sha(here / "freeze.json"), len(frozen["files"]), frozen["remaining_in_order"])
