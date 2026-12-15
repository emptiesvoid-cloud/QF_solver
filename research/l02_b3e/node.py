"""Isolated test collection, observer check or reserved single-node invocation."""

import os
import sys
import json
from pathlib import Path
import pytest


def main(mode, node, target):
    root = Path.cwd()
    observer = "research/l02_b1/test_observer.py::test_observer_round_trip"
    allowed = [c["nodeid"] for c in json.loads((root / "preflight01/preflight.json").read_bytes())["models"]]
    result = root / target
    if mode == "observer":
        assert node == observer
        cwd = root / "input/campaign/frozen"
    else:
        assert mode in ("collect", "reserved") and node in allowed
        cwd = root / "repo"
    assert "B3E_RESERVATION" not in os.environ
    if mode == "reserved":
        token = result.parent / "reservation.json"
        assert json.loads(token.read_bytes())["nodeid"] == node and not (result.parent / "started.json").exists()
        os.environ["B3E_RESERVATION"] = str(token)
    os.chdir(cwd)
    cfg = root / "input/campaign/frozen/research/l02_b1/pytest.ini"
    args = ["-q", "-s", "-c", str(cfg), "--rootdir", str(cwd), "--junitxml", str(result)]
    if mode == "collect":
        args.append("--collect-only")
    return pytest.main([*args, node])


if __name__ == "__main__":
    raise SystemExit(main(*sys.argv[1:]))
