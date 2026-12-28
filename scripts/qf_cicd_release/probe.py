"""Exercise the platform controls and emit a non-authorizing event observation."""
from __future__ import annotations

import os
from pathlib import Path
import subprocess
import sys
import zipfile

from ci_031_r6_contract import read, require, save
from ci_031_r6_probe import PROBE
from ci_031_r6_serial import linux_args, windows
from qf_cicd_release.contract import decode, event_identity, load_request


def probe():
    source = Path(os.environ["GITHUB_WORKSPACE"]).resolve(strict=True) / "science"
    destination = Path(os.environ["RUNNER_TEMP"]).resolve(strict=True) / "qf-reference-probe"
    (plan, nodes, profiles), request_hash = load_request(source)
    event = decode(Path(os.environ["GITHUB_EVENT_PATH"]).read_bytes())
    identity = event_identity(plan, request_hash, event, os.environ)
    stage = plan["stages"][12 if sys.platform == "win32" else 0]
    stage["limits"]["seconds"] = 5
    command = [sys.executable, "-B", "-c", PROBE]
    if sys.platform == "win32":
        status = windows(stage, destination, command, source)
        info = read(destination / "supervisor.json")
        require(status == 125 and info["stop_reason"] == "WALL_TIMEOUT_EXCEEDED" and info["exit_code"] == 124
                and info["active_processes_after"] == 0 and info["peak_sampled_process_count"] >= 2
                and info["cpu_affinity"].bit_count() == 2 and info["cpu_rate"] == 20000 // info["logical_processors"],
                "Windows CPU, descendant termination or timeout probe failed")
    else:
        results = source / "results"
        results.mkdir()
        try:
            status = subprocess.run(linux_args(stage, destination, command), cwd=source, check=False).returncode
        finally:
            results.rmdir()
        info = read(destination / "supervisor.json")
        require(status == 124 and info["timed_out"] and not info["artifact_budget_exceeded"]
                and info["remaining_processes"] == 0 and info["cpu_max"] == "200000 100000"
                and info["pids_limit"] == 32 and info["memory_limit_bytes"] == 2**31
                and info["scratch_limit_bytes"] <= 512 * 1024**2, "cgroup termination or scratch probe failed")
        with zipfile.ZipFile(destination / "results.zip") as archive:
            require(archive.read("probe.txt") == b"bounded", "partial result lost")
        from coverage import CoverageData
        partial = CoverageData(basename=str(destination / ".coverage.partial"))
        partial.read()
        require(partial.arcs("probe.py") == [(1, 2)], "checkpoint lost")
    require(read(destination / "node-results.jsonl") == {"nodeid": "synthetic"}, "missing terminal record")
    save(destination / "verified.json", dict(status="SUPERVISION_ONLY", solver_calls=0,
         observation=identity, platform=sys.platform, python=sys.version, counts={k: len(v) for k, v in nodes.items()}))
