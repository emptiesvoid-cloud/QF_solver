"""B3c Windows supervision. One global budget from the first check, including idle time."""

import contextlib
import msvcrt
import os
import shutil
import sys
import time
from datetime import datetime
from pathlib import Path

import psutil
from development_autonomous_l01_windows import run
from l02_b1_job import LIMITS, THREADS, git, load, require, sha, utc, write

ROOT = Path(__file__).resolve().parents[1]
HOME = ROOT.parent
DATA = HOME / "campaign"
PY = HOME / "venv/Scripts/python.exe"
B1 = ROOT / "research/l02_b1"
B3 = ROOT / "research/l02_b3c"
BRANCH = "emptiesvoids-cloud/l02-b3c-mitc3-edge-refinement"
START = "cf06504fc3f75ce771b2a365560e60e4cb986da1"
WHEEL = "0559e9c321dc8b21c8e7b94bf174a6a335a778d8759c7dcf305301ab243480f2"
WHEELPATH = HOME / "setup/dist/qf_solver-0.3.0-py3-none-any.whl"
ARCHIVE = "ece99a88307cff843d2425a4fa504c777dabcf380cf20c441ac8ccb65b1ea541"
ADAPTER = ROOT / "scripts/development_autonomous_l01_windows.py"


def elapsed():
    clock = load(HOME / "clock.json")
    return max(time.time() - clock["epoch"], time.monotonic() - clock["tick"])


def guard():
    require(
        ROOT == Path(git("rev-parse", "--show-toplevel")).resolve() and git("branch", "--show-current") == BRANCH,
        "checkout",
    )
    git("merge-base", "--is-ancestor", START, "HEAD")
    require(
        not git("diff", "--name-only", START, "--", "src", "qualification", "research/l02_b1"),
        "product or history change",
    )
    require(sha(ADAPTER) == "b87e9acfdc96fe808cc0ed80214e64dc73db318afa1d3a064bfe688f4a3ec1f1", "supervisor")
    for key in [
        "QF_SOLVER_NO_NATIVE_EXECUTION",
        "WPC01_NO_NATIVE_EXECUTION",
        "WPC01_SPATIAL_NO_FEM_TEST",
        "WPC01_SPATIAL_TERMINAL_REHEARSAL",
    ]:
        require(os.environ.get(key, "") in ("", "0", "false", "False"), f"execution guard {key}")
    require(psutil.virtual_memory().available >= 2**32 and shutil.disk_usage(HOME).free >= 2**31, "resources")


@contextlib.contextmanager
def locked():
    with (HOME / "campaign.lock").open("a+b") as lock:
        if not lock.tell():
            lock.write(b"0")
            lock.flush()
        lock.seek(0)
        msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        try:
            yield
        finally:
            lock.seek(0)
            msvcrt.locking(lock.fileno(), msvcrt.LK_UNLCK, 1)


def job(name, args, *, cwd=HOME, archive=None, extra=None, seconds=1800):
    guard()
    seconds = min(seconds, 1800, int(7200 - elapsed()) - 12)
    require(0 < seconds <= 1800, "wall exhausted")
    folder = HOME / "jobs" / name
    folder.mkdir(exist_ok=False, parents=True)
    logs = folder / "logs"
    tmp = folder / "tmp"
    logs.mkdir()
    tmp.mkdir()
    controls = dict(
        **THREADS,
        TMP=str(tmp),
        TEMP=str(tmp),
        TMPDIR=str(tmp),
        MPLBACKEND="Agg",
        MPLCONFIGDIR=str(tmp / "mpl"),
        PYTHONNOUSERSITE="1",
        PYTEST_DISABLE_PLUGIN_AUTOLOAD="1",
        PIP_DISABLE_PIP_VERSION_CHECK="1",
        PIP_RETRIES="0",
    )
    controls.update(extra or {})
    env = {k: v for k, v in os.environ.items() if k.upper() not in ("PYTHONPATH", "PYTHONHOME", "VIRTUAL_ENV")}
    env.update(controls)
    cmd = list(map(str, args))
    write(
        folder / "command.json",
        dict(
            utc=utc(),
            argv=cmd,
            cwd=str(cwd),
            elapsed=elapsed(),
            environment=controls,
            limits=dict(**LIMITS, seconds=seconds),
            supervisor=sha(ADAPTER),
            head=git("rev-parse", "HEAD"),
            available=psutil.virtual_memory().available,
        ),
    )
    try:
        rec = run(
            cmd,
            cwd=cwd,
            environment=env,
            output_dir=logs,
            disk_paths=[ROOT, HOME],
            seconds=seconds,
            temporary_dirs=[tmp],
            archive_dirs=[archive] if archive else [],
            **LIMITS,
        )
    except BaseException as e:
        write(folder / "exception.json", dict(utc=utc(), error=repr(e)))
        raise
    rec.update(
        utc=utc(),
        elapsed=elapsed(),
        command_sha256=sha(folder / "command.json"),
        files={p.name: sha(p) for p in logs.glob("*.log")},
    )
    write(folder / "receipt.json", rec)
    print(
        name,
        rec["exit_code"],
        rec["stop_reason"],
        rec["elapsed_seconds"],
        rec["peak_job_commit_bytes"],
        elapsed(),
        flush=True,
    )
    require(rec["job_commit_limit_bytes"] == 2**32 and rec["active_processes_after"] == 0, "job accounting")
    return not rec["exit_code"] and not rec["stop_reason"]


def provision():
    setup = HOME / "setup"
    require(sha(B1 / "evidence.tar.xz") == ARCHIVE, "B1 archive")
    require(
        job("intake", [sys.executable, "-I", "-B", B3 / "intake.py", HOME, Path(sys.argv[2])], archive=HOME / "intake"),
        "Owner package",
    )
    require(
        job(
            "archive", [sys.executable, "-I", "-B", B1 / "verify_archive.py", B1 / "evidence.tar.xz", HOME / "history"]
        ),
        "archive",
    )
    require(
        job(
            "archive-b3",
            [
                sys.executable,
                "-I",
                "-B",
                HOME / "intake/owner/research/l02_b3b/verify_archive.py",
                HOME / "prior",
                "--history",
                HOME / "history",
            ],
        ),
        "B3 archive",
    )
    (setup / "dist").mkdir(exist_ok=False)
    for name in ["source.json", "wheel.json", "dist/" + WHEELPATH.name]:
        shutil.copyfile(HOME / "history/setup" / name, setup / name)
    require(sha(WHEELPATH) == WHEEL, "wheel")
    versions = load(HOME / "history/setup/versions/logs/stdout.log")
    deps = [x["name"] + "==" + x["version"] for x in versions if x["name"] not in ["pip", "qf-solver"]]
    (setup / "requirements.txt").write_text("\n".join(deps) + "\n", encoding="utf8")
    require(job("venv", [sys.executable, "-I", "-B", "-m", "venv", HOME / "venv"]), "venv")
    pip = [PY, "-I", "-B", "-m", "pip"]
    require(
        job("deps", [*pip, "install", "--only-binary=:all:", "--no-cache-dir", "-r", setup / "requirements.txt"]),
        "dependencies",
    )
    require(job("wheel", [*pip, "install", "--no-deps", "--no-index", WHEELPATH]), "installation")
    require(job("check", [*pip, "check"]) and job("versions", [*pip, "list", "--format=json"]), "environment")


if __name__ == "__main__":
    with locked():
        start = datetime.fromisoformat(sys.argv[1]).timestamp()
        write(
            HOME / "clock.json",
            dict(utc=sys.argv[1], epoch=start, tick=time.monotonic() - (time.time() - start), seconds=7200),
        )
        guard()
        provision()
        require(
            load(HOME / "jobs/versions/logs/stdout.log") == load(HOME / "history/setup/versions/logs/stdout.log"),
            "B1 versions",
        )
