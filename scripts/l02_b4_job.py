"""Windows execution and immutable per-process receipts for the B4 development study."""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
import zipfile
import time
from datetime import datetime, timezone
from pathlib import Path

from development_autonomous_l01_windows import run

ROOT = Path(__file__).resolve().parents[1]
BASE = "0bf5612c2a99108897b9654d5383bd568d784457"
BRANCH = "emptiesvoids-cloud/l02-b4-twisted-beam"
HOME = Path("E:/qf_l02_b4_20261215")
DATA = HOME / "campaign"
FROZEN = DATA / "frozen"
PY = HOME / "venv/Scripts/python.exe"
ANALYSIS = Path("research/l02_b4")
LIMITS = dict(
    memory=4 * 2**30,
    processes=256,
    stream_limit=8 * 2**20,
    total_limit=16 * 2**20,
    disk_floor=2 * 2**30,
    temporary_limit=2 * 2**30,
    archive_limit=2 * 2**30,
    rss_soft_limit=4 * 2**30,
)
THREADS = dict.fromkeys(
    (
        "OPENBLAS_NUM_THREADS",
        "MKL_NUM_THREADS",
        "BLIS_NUM_THREADS",
        "NUMEXPR_NUM_THREADS",
        "OMP_NUM_THREADS",
        "VECLIB_MAXIMUM_THREADS",
        "GOTO_NUM_THREADS",
    ),
    "1",
)
TIME_CAP = 7200
GRACE = 12
WORKTREE = Path.home() / ".codex/worktrees/l02-b4/qf_solver"


def utc():
    return datetime.now(timezone.utc).isoformat()


def sha(path):
    with open(path, "rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def read(path):
    return Path(path).read_text(encoding="utf-8")


def load(path):
    return json.loads(read(path))


def write(path, data):
    with Path(path).open("x", encoding="utf-8", newline="\n") as dest:
        json.dump(data, dest, indent=2, ensure_ascii=False, sort_keys=True, allow_nan=False)
        dest.write("\n")


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT, text=True, encoding="utf-8").strip()


def require(test, why):
    if not test:
        raise RuntimeError(why)


def verify_checkout():
    require(
        ROOT == WORKTREE.resolve() and Path(git("rev-parse", "--show-toplevel")).resolve() == ROOT, "worktree identity"
    )
    require(git("branch", "--show-current") == BRANCH, "wrong branch")
    git("merge-base", "--is-ancestor", "0d8da2f6069dbcd718cc209435b0a96d61ecd2be", "HEAD")
    require(
        not git("diff", "--name-only", "0d8da2f6069dbcd718cc209435b0a96d61ecd2be", "--", "src", "pyproject.toml"),
        "product source changed",
    )
    for p in (ROOT, HOME):
        require(shutil.disk_usage(p).free > LIMITS["disk_floor"], "disk floor")


def wall():
    clock = load(DATA / "clock.json")
    return max(time.monotonic() - clock["monotonic"], time.time() - clock["epoch"])


def child(name, command, *, cwd=HOME, package=False, extra=None, seconds=900, archive=None):
    supervised = HOME / "setup" if package else DATA / "jobs"
    job = supervised / name
    job.mkdir(parents=True, exist_ok=False)
    tmp = job / "tmp"
    logs = job / "logs"
    tmp.mkdir()
    logs.mkdir()
    if not package:
        seconds = min(seconds, int(TIME_CAP - wall()) - GRACE)
    require(0 < seconds <= 900, "wall budget exhausted")
    args = [str(x) for x in command]
    controlled = {
        **THREADS,
        "PYTHONNOUSERSITE": "1",
        "PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1",
        "MPLCONFIGDIR": str(tmp / "mpl"),
        "MPLBACKEND": "Agg",
        "TEMP": str(tmp),
        "TMP": str(tmp),
        "TMPDIR": str(tmp),
        "PIP_DISABLE_PIP_VERSION_CHECK": "1",
        "PIP_RETRIES": "0",
        **(extra or {}),
    }
    env = {k: v for k, v in os.environ.items() if k.upper() not in ("PYTHONPATH", "PYTHONHOME", "VIRTUAL_ENV")}
    env.update(controlled)
    base = {
        "utc": utc(),
        "name": name,
        "argv": args,
        "cwd": str(cwd),
        "environment": controlled,
        "limits": {**LIMITS, "seconds": seconds},
        "disk_paths": [str(ROOT), str(HOME)],
        "adapter_sha256": sha(ROOT / "scripts/development_autonomous_l01_windows.py"),
        "science_clock_s": None if package else wall(),
    }
    write(job / "command.json", base)
    start = time.monotonic()
    print(f"{utc()} START {name} {seconds}s", flush=True)
    try:
        result = run(
            args,
            cwd=cwd,
            environment=env,
            output_dir=logs,
            disk_paths=[HOME, ROOT],
            seconds=seconds,
            temporary_dirs=[tmp],
            archive_dirs=[archive] if archive else [],
            **LIMITS,
        )
    except BaseException as exc:
        write(job / "supervision-failed.json", dict(error=repr(exc), utc=utc(), elapsed=time.monotonic() - start))
        raise
    result.update(
        finished_utc=utc(),
        name=name,
        command_sha256=sha(job / "command.json"),
        files={f.name: sha(f) for f in logs.glob("*.log")},
        science_clock_s=None if package else wall(),
    )
    write(job / "receipt.json", result)
    print(
        f"{utc()} EXIT {name} {result['exit_code']} {result['stop_reason']} {result['elapsed_seconds']:.2f}s",
        flush=True,
    )
    require(
        result["active_processes_after"] == 0 and result["job_commit_limit_bytes"] == LIMITS["memory"],
        "incomplete Job Object receipt",
    )
    return result["exit_code"] == 0 and result["stop_reason"] is None


ARCHIVE = "70085225b084ed6bc5b1795013cb2a3af987d911232c39a411f79980fa7cdaab"
WHEEL = "ee0564ed12181b5af989197f8a1e78e65be6eca7f3857d6647b9c4e810cabe39"
ADAPTER = "b87e9acfdc96fe808cc0ed80214e64dc73db318afa1d3a064bfe688f4a3ec1f1"


def provision():
    """Install only the published B2a artifact, in an empty environment."""
    verify_checkout()
    require(sha(ROOT / "scripts/development_autonomous_l01_windows.py") == ADAPTER, "Job Object identity")
    archive = HOME / "B2a.zip"
    require(sha(archive) == ARCHIVE, "archive identity")
    require(sha(HOME / "B2b.zip") == "fc590c0d01ff3a7c0a76aa795a49dba7bb20096bbe8dbf2bdb1eace953f7461a", "B2b identity")
    with zipfile.ZipFile(HOME / "B2b.zip") as previous:
        published = json.loads(previous.read("SHA256.json"))
        require(sorted(previous.namelist()) == sorted(["SHA256.json", *published]), "B2b manifest")
        for key, row in published.items():
            with previous.open(key) as f:
                require(hashlib.file_digest(f, "sha256").hexdigest() == row["sha256"], key)
        require(json.loads(previous.read("setup/wheel.json"))["sha256"] == WHEEL, "B2b wheel")
    setup = HOME / "setup"
    setup.mkdir()
    with zipfile.ZipFile(archive) as z:
        manifest = json.loads(z.read("SHA256.json"))
        require(sorted(z.namelist()) == sorted([*manifest, "SHA256.json"]), "unexpected archive members")
        for key, row in manifest.items():
            raw = z.read(key)
            require(len(raw) == row["bytes"] and hashlib.sha256(raw).hexdigest() == row["sha256"], key)
        installed = json.loads(z.read("installed.json"))
        name = "qf_solver-0.3.0-py3-none-any.whl"
        require(installed["candidate"] == BASE and installed["wheel_sha256"] == WHEEL, "installed B2a")
        for key in ["dist/" + name, "requirements-windows.txt"]:
            z.extract(key, setup)
        (setup / "source.json").write_bytes(z.read("source-inventory.json"))
    require(sha(setup / "dist" / name) == WHEEL, "wheel integrity")
    source = load(setup / "source.json")
    require(source["candidate"] == BASE and source["base"] == "9221c810d1b25f668c22eb4ef34606a7672dfaad", "provenance")
    blobs = {r.split("\t", 1)[1]: r.split("\t", 1)[0].split()[-1] for r in git("ls-tree", "-r", BASE).splitlines()}
    require(all(blobs[k] == v["git"] for k, v in source["files"].items()), "Git blobs")
    write(
        setup / "wheel.json",
        dict(
            filename=name,
            base=BASE,
            sha256=WHEEL,
            archive=ARCHIVE,
            verified_members=len(manifest),
            previous_sha256=sha(HOME / "B2b.zip"),
            previous_members=len(published),
            verified_blobs=len(source["files"]),
            script_sha256=sha(__file__),
            utc=utc(),
        ),
    )
    require(not (HOME / "venv").exists(), "not new")
    require(child("venv", [sys.executable, "-I", "-B", "-m", "venv", HOME / "venv"], package=True), "venv")
    pip = [PY, "-I", "-B", "-m", "pip"]
    require(
        child(
            "install",
            [*pip, "install", "--no-deps", "-r", setup / "requirements-windows.txt", setup / "dist" / name],
            package=True,
        ),
        "install",
    )
    require(child("dependencies", [*pip, "check"], package=True), "pip check")
    require(child("versions", [*pip, "list", "--format=json"], package=True), "pip versions")
