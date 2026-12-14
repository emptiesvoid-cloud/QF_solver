"""Exercise L01 supervisors with synthetic processes only; never import the solver."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

import psutil

ROOT = Path(__file__).resolve().parents[1]
SUCCESS = "print('L01 supervisor synthetic success')"
TIMEOUT = ("import pathlib,subprocess,sys,time; "
           "p=subprocess.Popen([sys.executable,'-c','import time;time.sleep(30)']); "
           "pathlib.Path(sys.argv[1]).write_text(str(p.pid)); time.sleep(30)")


def gone(pid, *, clock=time.monotonic, sleep=time.sleep):
    deadline = clock() + 5
    while clock() < deadline:
        try:
            # A zombie has stopped executing but still retains its PID. Require
            # the OS to reap it before claiming that no descendant remains.
            psutil.Process(pid).status()
        except psutil.NoSuchProcess:
            return True
        sleep(0.05)
    return False


def windows_case(out, code, seconds):
    from development_autonomous_l01_windows import run

    out.mkdir()
    capture = out / "capture"
    capture.mkdir()
    command = [sys.executable, "-I", "-B", "-c", code, str(out / "child.pid")]
    receipt = run(command, cwd=out, environment=dict(os.environ), output_dir=capture,
                  disk_paths=[out], seconds=seconds, memory=268435456, processes=16,
                  stream_limit=65536, total_limit=131072, disk_floor=1073741824)
    receipt["command"] = command
    if receipt["job_commit_limit_bytes"] != 268435456 or receipt["active_process_limit"] != 16:
        raise ValueError("Windows smoke limits differ")
    if receipt["active_processes_after"] != 0:
        raise ValueError("Windows smoke left processes in the job")
    return receipt


def linux_case(out, code, seconds):
    out.mkdir()
    capture, primary, temporary = (out / name for name in ("capture", "primary", "temp"))
    for path in (capture, primary, temporary):
        path.mkdir()
    command = [sys.executable, "-I", "-B", str(ROOT / "scripts/l01_ci_capped_exec.py"),
               "--output", str(capture), "--primary", str(primary), "--temporary", str(temporary),
               "--stream-bytes", "65536", "--total-bytes", "131072", "--minimum-free-bytes", "1073741824",
               "--seconds", str(seconds), "--", sys.executable, "-I", "-B", "-c", code, str(out / "child.pid")]
    supervisor = [sys.executable, "-B", str(ROOT / "scripts/l01_ci_linux_bounded.py"), "--seconds", "6",
                  "--memory-bytes", "268435456", "--pids", "16", "--cpu-quota-us", "100000",
                  "--cpu-period-us", "100000", "--", *command]
    result = subprocess.run(supervisor, cwd=out, capture_output=True, text=True, timeout=30, check=False)
    (out / "supervisor-stdout.log").write_text(result.stdout, encoding="utf-8")
    (out / "supervisor-stderr.log").write_text(result.stderr, encoding="utf-8")
    lines = result.stdout.strip().splitlines()
    if not lines:
        raise ValueError("Linux smoke supervisor produced no receipt")
    report = json.loads(lines[-1])
    observation = json.loads((capture / "observation.json").read_text(encoding="utf-8"))
    if (report.get("status") != "completed" or report.get("memory_limit_bytes") != 268435456
            or report.get("pids_limit") != 16 or report.get("cpu_max") != "100000 100000"
            or report.get("remaining_processes") != 0 or report.get("cgroup_cleanup") != "removed"):
        raise ValueError(f"Linux smoke limits or cleanup differ: {report}")
    return {"command": supervisor, "exit_code": result.returncode, "hard_cgroup": report,
            "observations": observation}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    output = args.output.resolve()
    if output.exists() or output == ROOT or ROOT in output.parents:
        raise ValueError("synthetic smoke output must be new and outside checkout")
    if shutil.disk_usage(output.parent).free < 1073741824:
        raise ValueError("synthetic smoke requires at least 1 GiB free")
    output.mkdir()
    case = windows_case if os.name == "nt" else linux_case if sys.platform.startswith("linux") else None
    if case is None:
        raise ValueError("unsupported smoke platform")
    results = {}
    try:
        results["success"] = case(output / "success", SUCCESS, 3)
        if results["success"]["exit_code"] != 0:
            raise ValueError("synthetic success exited nonzero")
        results["timeout"] = case(output / "timeout", TIMEOUT, 1)
        timed = results["timeout"]
        reason = timed.get("stop_reason") if os.name == "nt" else timed["observations"]["stop_reason"]
        child_pid = int((output / "timeout" / "child.pid").read_text())
        if reason != "WALL_TIMEOUT_EXCEEDED" or not gone(child_pid):
            raise ValueError("synthetic timeout did not stop its descendant")
        results["timeout_child_pid"] = child_pid
        results["timeout_child_terminated"] = True
        state = "PASS"
    except (OSError, KeyError, ValueError, subprocess.SubprocessError) as exc:
        state = "FAIL"
        results["failure"] = f"{type(exc).__name__}: {exc}"
    receipt = {"schema": "qf-l01-ci-synthetic-supervision-v1", "state": state,
               "fem_executed": False, "platform": sys.platform, "results": results}
    (output / "receipt.json").write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({"state": state, "receipt": str(output / "receipt.json")}))
    return 0 if state == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
