"""Check recorded gates, produce compact exact field extracts and re-read all archives."""

from pathlib import Path
import hashlib
import json
import sys

home, out = map(Path, sys.argv[1:3])
here = Path(__file__).parent


def read(p):
    return json.loads(p.read_bytes())


def sha(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


sealed = read(here / "freeze.json")
for k, h in sealed["files"].items():
    assert sha(home / k) == h, k
entries = {}
for src in (home / "states").iterdir():
    name = src.name
    seal = "freeze.json" if name in sealed["remaining_in_order"] else "blocked/freeze.json"
    assert read(src / "reservation.json")["freeze"] == sha(here / seal)
    if name in sealed["remaining_in_order"]:
        trace = read(src / "dense.json")
        assert trace["active"] and (
            trace["calls"] == []
            if name in ("FY", "FZ")
            else trace == read(here / "gateB.json")["checks"][name]["dense"]
        )
    assert read(src / "started.json")["public_calls"] == 1
    assert read(src / "observation.json")["reductions"] == read(src / "observation.json")["audits"] == 1
    assert read(src / "imports.json")["wheel"] == sealed["wheel"]
    assert sha(src / "native.json") == read(src / "export.json")["export_sha256"]
    raw = read(src / "native.json")
    slim = {k: raw[k] for k in ("status", "run_verdict", "element_results", "nodal_results", "displacements")}
    del raw
    dest = out / (name + ".json")
    dest.write_text(
        json.dumps(slim, sort_keys=True, allow_nan=False, separators=(",", ":")) + "\n", encoding="utf-8", newline="\n"
    )
    assert slim == read(dest)
    entries[name] = dict(
        raw_sha256=sha(src / "native.json"),
        extract_sha256=sha(dest),
        kept=list(slim),
        elements=len(slim["element_results"]),
        nodes=len(slim["nodal_results"]),
    )
    assert read(home / ("review-" + name) / "result.json")["agrees"]
    print(name, entries[name], flush=True)
gate = read(here / "gateB.json")
assert gate["public_calls"] == len(gate["required"]) == 6 and len(entries) == 8
assert gate["passed"] or not set(entries).intersection({"FY", "FZ"})
(out / "exports.json").write_text(json.dumps(entries, sort_keys=True, indent=2) + "\n")
