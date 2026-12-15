"""Serial Windows supervision for the local L04-A bench. No FEM entry point."""

from __future__ import annotations

import hashlib
import json
import msvcrt
import os
from pathlib import Path
import subprocess
import sys
import time
import zipfile
from datetime import datetime, timezone

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
CONFIG = json.loads((HERE / "execution.json").read_bytes())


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


def execute(home, stage, label):
    assert __debug__ and sys.flags.dont_write_bytecode
    assert Path(git("rev-parse", "--show-toplevel")).resolve() == REPO
    assert git("branch", "--show-current") == CONFIG["branch"] and home / "repo" == REPO
    git("merge-base", "--is-ancestor", CONFIG["base"], "HEAD")
    assert not git("diff", "--name-only", CONFIG["base"], "--", "src", "pyproject.toml", "scripts")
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
    seconds = min(1800, int(CONFIG["limits"]["seconds"] - used) - 10)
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
        ],
        "check": [py, "-I", "-B", "-m", "pip", "check"],
    }
    out = None
    if stage not in commands:
        assert stage in (
            "audit",
            "inputs",
            "history",
            "local",
            "second",
            "review",
            "sensitivity",
            "summarize",
            "figures",
            "primaries",
            "package",
            "replay",
        )
        archive = None
        if stage == "replay":
            # Use the same frozen inputs and negative receipt even in a fresh worktree.
            bundle = home / "package/L04-A-public.zip"
            if not bundle.is_file():
                bundle = HERE / "L04-A-public.zip"
                assert sha(bundle) == json.loads((HERE / "DELIVERY.json").read_bytes())["archives"]["public"]["sha256"]
            else:
                assert sha(bundle) == (bundle.parent / "public.sha256").read_text(encoding="ascii")
            archive = zipfile.ZipFile(bundle)

        def record_bytes(key):
            return archive.read(key) if archive else (home / key).read_bytes()

        for key, digest in json.loads((HERE / "freeze.json").read_bytes())["files"].items():
            if key.startswith("repo/"):
                assert sha(home / key) == digest, key
            else:
                assert hashlib.sha256(record_bytes(key)).hexdigest() == digest, key
        if stage != "audit":
            assert json.loads(record_bytes("audit/audit.json"))["passed"]
        if stage in ("summarize", "figures", "primaries", "package", "replay"):
            result = json.loads(record_bytes("review/review.json"))
            assert result["agree"] == 91 and not result["passed"]
            assert json.loads(record_bytes("jobs/review/receipt.json"))["exit_code"] == 1
            assert json.loads(record_bytes("sensitivity/sensitivity.json"))["review_preserved"]
        if archive:
            archive.close()
        out = home / label
        out.mkdir()
        commands[stage] = [py, "-I", "-B", HERE / (stage + ".py"), bundle if stage == "replay" else home, out]
    args = list(map(str, commands[stage]))
    limits = dict(
        memory=2**32,
        processes=32,
        stream_limit=8 * 2**20,
        total_limit=16 * 2**20,
        disk_floor=2**32,
        temporary_limit=2**30,
        archive_limit=36 * 2**30,
        rss_soft_limit=2**32,
    )
    record = dict(
        label=label,
        stage=stage,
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
        target_sha256=sha(HERE / (stage + ".py")) if (HERE / (stage + ".py")).is_file() else None,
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
