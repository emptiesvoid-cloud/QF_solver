"""Independent supplement to the supervisor. Never launches or charges a job."""
from pathlib import Path

from . import audit
from .native import read, sha, require, observe


def conclude(root, manifest_pin, receipt_pin, ledger):
    f = root / "P1"
    m = read(root / "manifest.json")
    require(sha(root / "manifest.json") == manifest_pin and
            sha(f / "verified.json") == receipt_pin, "authority")
    clear = read(root.parent / "reviews/clear-P1.json")
    require(clear["audit"] == sha(Path(audit.__file__)), "independent controls")
    require(clear["manifest"] == manifest_pin and clear["verified_by_operator"] is True
            and clear["registration"] == sha(root / "reservation.json"), "operator")
    inventory = read(f / "verified.json")["hashes"]
    terminal = read(f / "terminal.json")
    require(set(terminal["files"]) == set(inventory) - {
        "terminal.json", "outer.json", "inner.json", "charge.json"}, "terminal inventory")
    require(terminal["peak_processes"] <= m["limits"]["processes"]
            and terminal["peak_rss"] <= m["limits"]["rss"], "resources")
    unit = read(f / "unit.json")
    for role, name in (("report","unit.xml"), ("outcomes","outcomes.json"), ("origin","origin.json")):
        require(unit[role] == sha(f / name), role)
    origin = read(f / "origin.json")
    require(origin["head"] == m["cases"][0]["head"] and "solveur" in origin["origins"], "origin")
    audit.inspect_guards(f, m["limits"])
    fields = audit.inspect_fields(f, read(Path(m["native"]["oracle"])))
    report = observe(root, manifest_pin, receipt_pin, ledger)
    return dict(observation=report, audit=fields, official=False)
