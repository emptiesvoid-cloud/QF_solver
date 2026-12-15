"""Read the authenticated archives and select historical read-only arithmetic."""

import hashlib
import sys
from pathlib import Path

import numpy as np
from threadpoolctl import threadpool_info

HOME = Path.cwd()
DATA = HOME / "input"
CODE = DATA / "campaign/frozen/research"
sys.path.insert(0, str(CODE / "l02_b3c"))
sys.path.insert(1, str(CODE / "l02_b1"))
import diagnostic as dg
import regions as regions
import rotations as rotations
from evidence import inf as inf, load as load, save as save

__all__ = ['dg', 'regions', 'rotations', 'inf', 'load', 'save']

STATES = ("AC40", "AC80", "DAM40", "DAM80", "COL40")
FINE = ("AC80", "DAM80")


def read(path):
    with np.load(path, allow_pickle=False) as f:
        return dict(f)


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def origin(tag):
    if tag in FINE:
        base, name = DATA / "campaign", tag
        prior = base / "phaseB" / tag
        jobs = DATA / "jobs" / tag
    elif tag == "DAM40":
        base, name = DATA / "history/campaign", "MITC3-T2-N3"
        prior = DATA / "campaign/phaseA" / tag
        jobs = base / "jobs" / name
    else:
        base, name = DATA / "prior/campaign", tag[:3] if tag == "COL40" else tag[:2]
        prior = DATA / "campaign/phaseA" / tag
        jobs = DATA / "prior/jobs" / name
    return base, name, prior, jobs


def no_product():
    assert not any(n.split(".")[0] in ("solveur", "qf_solver") for n in sys.modules)
    assert all(p["num_threads"] == 1 for p in threadpool_info())
    assert sys.flags.isolated and sys.flags.dont_write_bytecode and __debug__


def registered_inputs():
    man = load(HOME / "gate.json")
    assert man["owner_sha256"] == load(HOME / "intake.json")["owner"]
    for name, value in man["inputs"].items():
        assert digest(HOME / name) == value, name
    for name, value in man["sources"].items():
        assert digest(Path(__file__).parent / name) == value, name
    return man
