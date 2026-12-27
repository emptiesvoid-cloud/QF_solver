"""Package results from one bounded Linux worker in its private scratch mount."""
from __future__ import annotations

import io
import json
import os
from pathlib import Path
import sys
import zipfile


TMP_MOUNT = Path("/mnt/qf-release-scratch")
OUTPUTS = ("supervisor.json", "node-results.jsonl", ".coverage", ".coverage.partial",
           "junit.xml", "coverage.json", "coverage.xml", "pytest.log", "results.zip", "audit.json")


def run_child(scratch: Path, argv: list[str]) -> None:
    os.environ.update({
        "TMPDIR": str(scratch),
        "TEMP": str(scratch),
        "TMP": str(scratch),
        "XDG_CACHE_HOME": str(scratch / "cache"),
        "MPLCONFIGDIR": str(scratch / "matplotlib"),
        "PYTHONDONTWRITEBYTECODE": "1",
        "PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1",
        "COVERAGE_FILE": str(scratch / ".coverage"),
        "QF_RELEASE_EVIDENCE": str(scratch),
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


def write_archive(mount: Path, scratch: Path, receipt: dict, budget: int) -> None:
    remaining = budget - 4096  # Receipt and outer ZIP headers.
    retained = {}
    omitted = []
    for name in OUTPUTS:
        path = scratch / name
        if path.is_file() and not path.is_symlink() and name not in {"supervisor.json", "results.zip"}:
            size = path.stat().st_size
            if size <= remaining:
                retained[name] = path
                remaining -= size
            else:
                omitted.append(name)

    result_archive = io.BytesIO()
    result_count = 0
    if mount != TMP_MOUNT and remaining > 22:
        with zipfile.ZipFile(result_archive, "w", compression=zipfile.ZIP_STORED) as target:
            for directory, subdirs, names in os.walk(mount):
                if Path(directory) == mount and scratch.name in subdirs:
                    subdirs.remove(scratch.name)
                subdirs.sort()
                for name in sorted(names):
                    path = Path(directory) / name
                    if path.is_symlink() or not path.is_file():
                        continue
                    member = path.relative_to(mount).as_posix()
                    # Local and central headers plus the member and possible ZIP64 fields.
                    size = path.stat().st_size + 128 + 2 * len(member.encode("utf-8"))
                    if size <= remaining - 22:
                        target.write(path, member)
                        remaining -= size
                        result_count += 1
                    else:
                        omitted.append("results")
    receipt["result_files"] = result_count
    receipt["artifact_budget_exceeded"] = bool(omitted)
    receipt["omitted_artifacts"] = sorted(set(omitted))
    with zipfile.ZipFile(sys.stdout.buffer, "w", compression=zipfile.ZIP_STORED) as target:
        target.writestr("supervisor.json", json.dumps(receipt))
        for name, path in retained.items():
            target.write(path, name)
        if result_count:
            target.writestr("results.zip", result_archive.getvalue())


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
    parser.add_argument("--scratch-mount", type=Path, default=TMP_MOUNT)
    parser.add_argument("command", nargs=argparse.REMAINDER)
    opts = parser.parse_args(args)
    if opts.command[:1] != ["--"]:
        raise ValueError("a delimited test command is required")
    mount = opts.scratch_mount
    scratch = mount / ("job" if mount == TMP_MOUNT else ".qf-ci-scratch")
    tmp_mount = [line for line in Path("/proc/self/mountinfo").read_text().splitlines()
                 if line.split()[4] == str(mount).replace(" ", r"\040")]
    if len(tmp_mount) != 1 or tmp_mount[0].split(" - ")[1].split()[0] != "tmpfs":
        raise RuntimeError("release scratch is not backed by a dedicated tmpfs")
    fs = os.statvfs(mount)
    if fs.f_blocks * fs.f_frsize > opts.scratch_bytes:
        raise RuntimeError("release scratch exceeds the approved storage cap")
    scratch.mkdir(mode=0o700)
    receipt = run([sys.executable, "-B", __file__, "--child", str(scratch), *opts.command[1:]], opts.memory_bytes,
                  opts.pids, opts.cpu_quota_us, opts.cpu_period_us, opts.seconds,
                  expected_cgroup=opts.expected_cgroup, expected_uid=os.getuid(),
                  expected_gid=os.getgid(), enable_controllers=True)
    receipt["scratch_limit_bytes"] = fs.f_blocks * fs.f_frsize
    end_usage = os.statvfs(mount)
    receipt["scratch_used_bytes_at_exit"] = (fs.f_blocks - end_usage.f_bavail) * fs.f_frsize
    receipt["scratch_exhausted"] = end_usage.f_bavail == 0
    write_archive(mount, scratch, receipt, opts.artifact_bytes)
    if receipt["timed_out"]:
        return 124
    if receipt["violation"] is not None or receipt["scratch_exhausted"] or receipt["artifact_budget_exceeded"]:
        return 125
    return receipt["exit_code"] if receipt["exit_code"] >= 0 else 128 - receipt["exit_code"]


if __name__ == "__main__":
    if sys.argv[1:2] == ["--child"]:
        run_child(Path(sys.argv[2]), sys.argv[3:])
    raise SystemExit(run_workload(sys.argv[1:]))
