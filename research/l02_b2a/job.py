"""Run one sequential offline job with the pinned B1 Windows supervisor.

Provide a directory containing the supervisor and its sibling
development_autonomous_l01_identity.py from the immutable B1 tree if required.
Use new output directories for each job, including post-only replays.
"""

import argparse
import hashlib
import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

SUPERVISOR_SHA256 = "b87e9acfdc96fe808cc0ed80214e64dc73db318afa1d3a064bfe688f4a3ec1f1"
LIM = dict(
    memory=4 * 2**30,
    processes=256,
    stream_limit=8 * 2**20,
    total_limit=16 * 2**20,
    disk_floor=2 * 2**30,
    temporary_limit=2 * 2**30,
    archive_limit=2 * 2**30,
    rss_soft_limit=4 * 2**30,
)
THREADS = (
    "OPENBLAS_NUM_THREADS",
    "OMP_NUM_THREADS",
    "MKL_NUM_THREADS",
    "BLIS_NUM_THREADS",
    "VECLIB_MAXIMUM_THREADS",
    "NUMEXPR_NUM_THREADS",
    "GOTO_NUM_THREADS",
)


def sha(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def write(path, data):
    with path.open("x", encoding="utf-8", newline="\n") as out:
        json.dump(data, out, sort_keys=True, indent=2, allow_nan=False)
        out.write("\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--supervisor", type=Path, required=True)
    parser.add_argument("--name", required=True)
    parser.add_argument("--setup", action="store_true")
    parser.add_argument("--seconds", type=int, default=600)
    parser.add_argument("argv", nargs=argparse.REMAINDER)
    args = parser.parse_args()
    command = args.argv[1:] if args.argv[:1] == ["--"] else args.argv
    root = args.root.resolve()
    supervisor = args.supervisor.resolve()
    if sha(supervisor) != SUPERVISOR_SHA256 or supervisor.name != "development_autonomous_l01_windows.py":
        raise RuntimeError("Unexpected B1 supervisor")
    sys.path.insert(0, str(supervisor.parent))
    from development_autonomous_l01_windows import run

    root.mkdir(exist_ok=True)
    lock = root / "active.lock"
    with lock.open("x") as handle:
        handle.write(str(os.getpid()))
    try:
        job_root = root / ("setup-jobs" if args.setup else "jobs")
        elapsed = 0.0
        for older in job_root.glob("*"):
            receipt = older / "receipt.json"
            if not receipt.is_file():
                raise RuntimeError(f"Incomplete supervision receipt at {older}")
            elapsed += json.loads(receipt.read_text(encoding="utf-8"))["charged_seconds"]
        maximum = args.seconds if args.setup else min(args.seconds, int(1800 - elapsed))
        if not (0 < maximum <= 600 and args.name.isascii() and args.name.replace("-", "").isalnum() and command):
            raise RuntimeError("Job identity or budget")
        job = job_root / args.name
        job.mkdir(parents=True, exist_ok=False)
        temporary = job / "tmp"
        temporary.mkdir()
        logs = job / "logs"
        logs.mkdir()
        controlled = dict.fromkeys(THREADS, "1")
        controlled.update(
            TEMP=str(temporary),
            TMP=str(temporary),
            PYTEST_DISABLE_PLUGIN_AUTOLOAD="1",
            PYTHONNOUSERSITE="1",
            PIP_DISABLE_PIP_VERSION_CHECK="1",
        )
        env = {k: v for k, v in os.environ.items() if k.upper() not in ("PYTHONPATH", "PYTHONHOME", "VIRTUAL_ENV")}
        env.update(controlled)
        worktree = Path(__file__).resolve().parents[2]
        write(
            job / "command.json",
            dict(
                command=command,
                cwd=str(root),
                limits=LIM,
                seconds=maximum,
                controlled=controlled,
                supervisor=SUPERVISOR_SHA256,
                utc=datetime.now(timezone.utc).isoformat(),
            ),
        )
        timer = time.monotonic()
        result = run(
            command,
            cwd=root,
            environment=env,
            output_dir=logs,
            disk_paths=[root, worktree],
            seconds=maximum,
            temporary_dirs=[temporary],
            archive_dirs=[root / "out"] if (root / "out").exists() else [],
            **LIM,
        )
        result["charged_seconds"] = time.monotonic() - timer
        result["command_sha256"] = sha(job / "command.json")
        result["logs_sha256"] = {p.name: sha(p) for p in logs.iterdir() if p.is_file()}
        write(job / "receipt.json", result)
        print(
            args.name,
            result["exit_code"],
            result["stop_reason"],
            result["charged_seconds"],
            result["active_processes_after"],
            flush=True,
        )
        if result["active_processes_after"] or result["job_commit_limit_bytes"] != LIM["memory"]:
            raise RuntimeError("Incomplete Job Object receipt")
        return 0 if result["exit_code"] == 0 and result["stop_reason"] is None else 1
    finally:
        lock.unlink()


if __name__ == "__main__":
    sys.exit(main())
