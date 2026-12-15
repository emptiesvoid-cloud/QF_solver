"""Confirm preflight and imposed-field numbers with the formatted, frozen bench."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from bench import H, TAGS, load, save, sha

sys.path.insert(0, str(Path(__file__).parent))
import preflight
import imposed


def run():
    preflight.main(H / "preflight03")
    checks = {}
    for tag in TAGS:
        for name in ("model.json", "prescription.npz", "checks.json"):
            path = f"models/{tag}/{name}"
            assert sha(H / "preflight01" / path) == sha(H / "preflight03" / path), path
        imposed.main(tag, "imposed03")
        checks[tag] = {}
        for name in (
            "phaseC.json",
            "I_MIXTE.json",
            "assembly.json",
            "consistency.json",
            "probe.json",
            "regions.csv",
            "distance.csv",
            "fields.npz",
            "triangle.npz",
        ):
            a, b = [sha(H / f"imposed0{k}" / tag / name) for k in (1, 3)]
            assert a == b, (tag, name)
            checks[tag][name] = a
    assert load(H / "preflight03/oracle.json") == load(H / "preflight01/oracle.json")
    save(H / "readiness.json", dict(public_calls=0, cases=checks))
    print("Preflight and imposed-field replay identical.")


if __name__ == "__main__":
    run()
