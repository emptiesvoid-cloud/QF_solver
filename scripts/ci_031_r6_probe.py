"""Interrupt a synthetic child tree on the actual runner, without importing product code."""
from __future__ import annotations

import os
from pathlib import Path
import subprocess
import sys
import zipfile

from ci_031_r6_contract import (ROOT, WORKFLOW, campaign_identity, check_source, contract, read, require, rev,
                             save, sha, verify_event)
from ci_031_r6_serial import linux_args, windows

PROBE = """
from pathlib import Path
import os, subprocess, sys, time
from coverage import CoverageData
d = Path(os.environ["QF_RELEASE_EVIDENCE"])
data = CoverageData(basename=str(d/".coverage.partial"))
data.add_arcs({"probe.py": [(1, 2)]})
data.write()
(d/"node-results.jsonl").write_text('{"nodeid":"synthetic"}\\n')
if sys.platform == "linux":
    Path("results/probe.txt").write_text("bounded")
subprocess.Popen([sys.executable, "-B", "-c", "import time; time.sleep(60)"])
print("partial log", flush=True)
time.sleep(60)
"""


def main():
    require(os.environ["GITHUB_RUN_ATTEMPT"] == "1", "probe rerun")
    source = Path(os.environ["GITHUB_WORKSPACE"]).resolve(strict=True) / "science"
    destination = Path(os.environ["RUNNER_TEMP"]).resolve(strict=True) / "qf031-probe"
    plan = contract()
    nodes = check_source(source, plan)
    event = read(Path(os.environ["GITHUB_EVENT_PATH"]))
    # Exercise the actual GitHub binding before the environment is released.
    identity = campaign_identity(rev(ROOT, "HEAD"), rev(ROOT, "HEAD^{tree}"), event["pull_request"]["head"]["sha"],
                                 event["number"], int(os.environ["GITHUB_RUN_ID"]), sha(ROOT / WORKFLOW),
                                 "0"*64, "0"*64)
    verify_event(identity, event, os.environ)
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
    save(destination / "verified.json", dict(source=plan["source"], tests=plan["tests"],
                                             stage_counts={n: len(ids) for n, ids in nodes.items()},
                                             status="SUPERVISION_ONLY", run_id=os.environ["GITHUB_RUN_ID"],
                                             sha=os.environ["GITHUB_SHA"], platform=sys.platform,
                                             python=sys.version, head=identity["head"], tree=identity["tree"], workflow=identity["workflow_sha256"], solver_calls=0))


if __name__ == "__main__":
    main()
