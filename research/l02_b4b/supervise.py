"""Serial Windows supervision for the local B4b development campaign. Exclusive reservations per native node."""

from __future__ import annotations

import hashlib
import json
import msvcrt
import os
from pathlib import Path
import subprocess
import sys
import time
from datetime import datetime, timezone

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
CONFIG = json.loads((HERE / "execution.json").read_bytes())
WHEEL = "qf_solver-0.3.0-py3-none-any.whl"


def sha(path):
    with open(path, "rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def write(path, value):
    with path.open("x", encoding="utf-8", newline="\n") as f:
        json.dump(value, f, sort_keys=True, indent=2, allow_nan=False)
        f.write("\n")


def git(*args):
    return subprocess.check_output(["git", *args], cwd=REPO, encoding="utf-8").strip()


def utc():
    return datetime.now(timezone.utc).isoformat()


def execute(home, stage, label, reservation=None):
    assert __debug__ and sys.flags.dont_write_bytecode
    assert Path(git("rev-parse", "--show-toplevel")).resolve() == REPO
    git("merge-base", "--is-ancestor", CONFIG["base"], "HEAD")
    assert git("branch", "--show-current") == CONFIG["branch"] and home / "repo" == REPO
    for name in (
        "QF_SOLVER_NO_NATIVE_EXECUTION",
        "WPC01_NO_NATIVE_EXECUTION",
        "WPC01_SPATIAL_NO_FEM_TEST",
        "WPC01_SPATIAL_TERMINAL_REHEARSAL",
    ):
        assert os.getenv(name, "") in ("", "0", "false", "False")
    for name, digest in CONFIG["adapter"].items():
        assert sha(REPO / "scripts" / name) == digest
    sys.path.insert(0, str(REPO / "scripts"))
    from development_autonomous_l01_windows import run

    jobs = home / "jobs"
    jobs.mkdir(exist_ok=True)
    used = 0.0
    for file in jobs.glob("*/command.json"):
        receipt = file.with_name("receipt.json")
        used += (
            json.loads(receipt.read_bytes())["charged_s"]
            if receipt.exists()
            else json.loads(file.read_bytes())["seconds"] + 10
        )
    seconds = min(1200, int(CONFIG["limits"]["seconds"] - used) - 10)
    assert seconds > 0 and label.replace("-", "").isalnum()
    job = jobs / label
    job.mkdir()
    temp, logs = job / "temp", job / "logs"
    temp.mkdir()
    logs.mkdir()
    env = {k: v for k, v in os.environ.items() if k.upper() not in ("PYTHONHOME", "PYTHONPATH", "VIRTUAL_ENV")}
    controls = {
        k: "1"
        for k in (
            "OPENBLAS_NUM_THREADS",
            "MKL_NUM_THREADS",
            "OMP_NUM_THREADS",
            "BLIS_NUM_THREADS",
            "NUMEXPR_NUM_THREADS",
            "GOTO_NUM_THREADS",
            "VECLIB_MAXIMUM_THREADS",
            "PYTHONNOUSERSITE",
            "PIP_DISABLE_PIP_VERSION_CHECK",
        )
    }
    controls.update(TEMP=str(temp), TMP=str(temp), TMPDIR=str(temp), MPLCONFIGDIR=str(temp / "mpl"), MPLBACKEND="Agg")
    env.update(controls)
    py = home / "venv/Scripts/python.exe"
    commands = {
        "inputs": [sys.executable, "-I", "-B", HERE / "inputs.py", home],
        "venv": [sys.executable, "-I", "-B", "-m", "venv", home / "venv"],
        "install": [
            py,
            "-I",
            "-B",
            "-m",
            "pip",
            "install",
            "--no-deps",
            "--only-binary=:all:",
            "-r",
            HERE / "requirements-windows.txt",
            home / WHEEL,
        ],
        "collect": [
            py,
            "-I",
            "-B",
            "-m",
            "pytest",
            "--collect-only",
            "-q",
            "--noconftest",
            "--rootdir",
            REPO,
            "-c",
            HERE / "pytest.ini",
            str(REPO) + "/research/l02_b4b/native.py::test_state[NR3]",
        ],
        "check": [py, "-I", "-B", "-m", "pip", "check"],
    }
    out = None
    if reservation is not None:
        assert stage == "native" and reservation["cell"] == label
        out = home / "states" / label
        out.mkdir(parents=True)
        token = out / "reservation.json"
        write(token, reservation)
        env.update(B4B_RESERVATION=str(token), PYTEST_DISABLE_PLUGIN_AUTOLOAD="1")
        commands[stage] = [
            py,
            "-I",
            "-B",
            "-m",
            "pytest",
            "-q",
            "--noconftest",
            "--rootdir",
            REPO,
            "-c",
            HERE / "pytest.ini",
            "--junitxml",
            out / "junit.xml",
            str(REPO) + "/" + reservation["nodeid"],
        ]
    elif stage not in commands:
        assert stage in ("historical", "elementary", "counter", "prepare", "build", "verify", "review", "package")
        out = home / label
        out.mkdir()
        commands[stage] = [py, "-I", "-B", HERE / (stage + ".py"), home, out]
    if stage in ("install", "historical"):
        assert sha(home / WHEEL) == CONFIG["wheel"]
    args = list(map(str, commands[stage]))
    limits = dict(
        memory=2**32,
        processes=32,
        stream_limit=8 * 2**20,
        total_limit=16 * 2**20,
        disk_floor=2**32,
        temporary_limit=2**30,
        archive_limit=2**30,
        rss_soft_limit=2**32,
    )
    record = dict(
        label=label,
        stage=stage,
        reservation=reservation,
        utc=utc(),
        seconds=seconds,
        prior_s=used,
        command=args,
        limits=limits,
        controlled=controls,
        adapter=CONFIG["adapter"],
        head=git("rev-parse", "HEAD"),
        branch=git("branch", "--show-current"),
        source_sha256=sha(__file__),
        seal=sha(HERE / "freeze.json") if (HERE / "freeze.json").exists() else None,
    )
    write(job / "command.json", record)
    start = time.monotonic()
    try:
        result = run(
            args,
            cwd=home,
            environment=env,
            output_dir=logs,
            disk_paths=[home, REPO],
            seconds=seconds,
            temporary_dirs=[temp],
            archive_dirs=[out] if out else [],
            **limits,
        )
    except BaseException as exc:
        write(job / "failure.json", dict(error=repr(exc), utc=utc()))
        raise
    elapsed = time.monotonic() - start
    result.update(
        label=label,
        stage=stage,
        finished=utc(),
        charged_s=elapsed,
        cumulative_s=used + elapsed,
        command_sha256=sha(job / "command.json"),
        logs={f.name: sha(f) for f in logs.glob("*.log")},
    )
    write(job / "receipt.json", result)
    print(
        label,
        result["exit_code"],
        result["stop_reason"],
        "seconds",
        elapsed,
        "total",
        used + elapsed,
        "peak bytes",
        result["peak_job_commit_bytes"],
        flush=True,
    )
    assert result["active_processes_after"] == 0 and result["job_commit_limit_bytes"] == 2**32
    assert used + elapsed <= CONFIG["limits"]["seconds"]
    if result["exit_code"] or result["stop_reason"]:
        print((logs / "stderr.log").read_text(errors="replace")[-2000:])
        raise SystemExit(1)


def registered_case(argv):
    """The sole native entry point, called by scripts/development_autonomous.py."""
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("--worktree-id", required=True, choices=["l02-b4b"])
    parser.add_argument("--nodeid", required=True)
    parser.add_argument("--reason", required=True)
    args = parser.parse_args(argv)
    if not __debug__ or not args.reason.strip() or len(args.reason) > 180:
        raise ValueError("assertions and a short reason are required")
    root = REPO.parent
    assert REPO == Path("E:/qf_l02_b4b_20261215/repo").resolve()
    assert not git("status", "--porcelain")
    frozen = json.loads((HERE / "freeze.json").read_bytes())
    nodeids = {r["nodeid"]: k for k, r in frozen["models"].items()}
    assert len(nodeids) == 8 and args.nodeid in nodeids
    cell = nodeids[args.nodeid]
    with (root / "campaign.lock").open("r+b") as lock:
        msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        try:
            assert not git("diff", "--name-only", frozen["commit"], "--", "src", "pyproject.toml")
            for k, v in frozen["files"].items():
                assert sha(root / k) == v, k
            assert json.loads((root / "counter/gateA.json").read_bytes())["passed"]
            assert cell not in ("NR1", "NR2") or frozen["native_small_diagnostics_authorized"]
            done = set()
            for name in frozen["models"]:
                folder = root / "states" / name
                if folder.exists():
                    assert name != cell and (folder / "started.json").is_file()
                    for job in (name, "verify-" + name, "review-" + name):
                        r = json.loads((root / "jobs" / job / "receipt.json").read_bytes())
                        assert not r["exit_code"] and not r["stop_reason"] and not r["active_processes_after"]
                    for stage in ("verify", "review"):
                        result = json.loads((root / (stage + "-" + name) / "result.json").read_bytes())
                        if name.startswith("NR"):
                            assert result["passed"], "closed after a regression"
                    done.add(name)
            assert len(done) < 8
            if cell in ("FY", "FZ"):
                assert set("NR" + str(i) for i in range(1, 7)) <= done
                if cell == "FZ":
                    assert "FY" in done
            token = dict(
                cell=cell,
                nodeid=args.nodeid,
                worktree_id=args.worktree_id,
                reason=args.reason,
                prior=sorted(done),
                freeze=sha(HERE / "freeze.json"),
                wheel=frozen["wheel"],
                utc=utc(),
            )
            execute(root, "native", cell, token)
        finally:
            lock.seek(0)
            msvcrt.locking(lock.fileno(), msvcrt.LK_UNLCK, 1)
    return 0


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("assertions required")
    root = Path(sys.argv[1]).resolve(strict=True)
    with (root / "campaign.lock").open("a+b") as lock:
        if not lock.tell():
            lock.write(b"1")
            lock.flush()
        lock.seek(0)
        msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        try:
            for task in sys.argv[2:]:
                execute(root, task.split("-")[0], task)
        finally:
            lock.seek(0)
            msvcrt.locking(lock.fileno(), msvcrt.LK_UNLCK, 1)
