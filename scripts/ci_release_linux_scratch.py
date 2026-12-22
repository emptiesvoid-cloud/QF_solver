"""Package results from one bounded Linux worker in its private scratch mount."""
from __future__ import annotations

import json
import os
from pathlib import Path
import sys
import zipfile


TMP_MOUNT = Path("/mnt/qf-release-scratch")
OUTPUTS = ("junit.xml", "coverage.json", "coverage.xml", ".coverage", "pytest.log", "supervisor.json")


def run_child(argv: list[str]) -> None:
    scratch = TMP_MOUNT / "job"
    os.environ.update({
        "TMPDIR": str(scratch),
        "TEMP": str(scratch),
        "TMP": str(scratch),
        "XDG_CACHE_HOME": str(scratch / "cache"),
        "MPLCONFIGDIR": str(scratch / "matplotlib"),
        "PYTHONDONTWRITEBYTECODE": "1",
        "PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1",
        "COVERAGE_FILE": str(scratch / ".coverage"),
        "OPENBLAS_NUM_THREADS": "1",
        "OMP_NUM_THREADS": "1",
    })
    arguments = []
    for arg in argv:
        if arg == "--junitxml=junit.xml":
            arg = f"--junitxml={scratch / 'junit.xml'}"
        elif arg in ("--cov-report=json:coverage.json", "--cov-report=xml:coverage.xml"):
            option, name = arg.split(":", 1)
            arg = f"{option}:{scratch / name}"
        arguments.append(arg)
    with (scratch / "pytest.log").open("xb", buffering=0) as log:
        os.dup2(log.fileno(), sys.stdout.fileno())
        os.dup2(log.fileno(), sys.stderr.fileno())
    os.execv(arguments[0], arguments)


def run_workload(args: list[str]) -> int:
    import argparse
    from ci_linux_cgroup_synthetic import run

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seconds", type=int, required=True)
    parser.add_argument("--memory-bytes", type=int, required=True)
    parser.add_argument("--pids", type=int, required=True)
    parser.add_argument("--cpu-quota-us", type=int, required=True)
    parser.add_argument("--cpu-period-us", type=int, required=True)
    parser.add_argument("--expected-cgroup", required=True)
    parser.add_argument("--artifact-bytes", type=int, required=True)
    parser.add_argument("--scratch-bytes", type=int, required=True)
    parser.add_argument("command", nargs=argparse.REMAINDER)
    opts = parser.parse_args(args)
    if opts.command[:1] != ["--"]:
        raise ValueError("a delimited test command is required")
    scratch = TMP_MOUNT / "job"
    tmp_mount = [line for line in Path("/proc/self/mountinfo").read_text().splitlines()
                 if line.split()[4] == str(TMP_MOUNT)]
    if len(tmp_mount) != 1 or tmp_mount[0].split(" - ")[1].split()[0] != "tmpfs":
        raise RuntimeError("release scratch is not backed by a dedicated tmpfs")
    fs = os.statvfs(TMP_MOUNT)
    if fs.f_blocks * fs.f_frsize > opts.scratch_bytes:
        raise RuntimeError("release scratch exceeds the approved storage cap")
    scratch.mkdir(mode=0o700)
    receipt = run([sys.executable, "-B", __file__, "--child", *opts.command[1:]], opts.memory_bytes,
                  opts.pids, opts.cpu_quota_us, opts.cpu_period_us, opts.seconds,
                  expected_cgroup=opts.expected_cgroup, expected_uid=os.getuid(),
                  expected_gid=os.getgid(), enable_controllers=True)
    receipt["scratch_limit_bytes"] = fs.f_blocks * fs.f_frsize
    receipt["scratch_exhausted"] = os.statvfs(TMP_MOUNT).f_bavail == 0
    files = [scratch / name for name in OUTPUTS if name != "supervisor.json"
             and (scratch / name).is_file() and not (scratch / name).is_symlink()]
    receipt["artifact_budget_exceeded"] = sum(path.stat().st_size for path in files) + 4096 > opts.artifact_bytes
    with zipfile.ZipFile(sys.stdout.buffer, "w", compression=zipfile.ZIP_STORED) as target:
        target.writestr("supervisor.json", json.dumps(receipt))
        if not receipt["artifact_budget_exceeded"]:
            for path in files:
                target.write(path, path.name)
    if receipt["timed_out"]:
        return 124
    if receipt["violation"] is not None or receipt["scratch_exhausted"] or receipt["artifact_budget_exceeded"]:
        return 125
    return receipt["exit_code"] if receipt["exit_code"] >= 0 else 128 - receipt["exit_code"]


if __name__ == "__main__":
    if sys.argv[1:2] == ["--child"]:
        run_child(sys.argv[2:])
    raise SystemExit(run_workload(sys.argv[1:]))
