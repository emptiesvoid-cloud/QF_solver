"""Windows only. python -I -B run.py <ref> <new-work-dir> verify|analyse|maps|audit"""

import hashlib
import json
import msvcrt
import os
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import psutil

here = Path(__file__).resolve().parent
ref, work = map(lambda s: Path(s).resolve(), sys.argv[1:3])
phase = sys.argv[3]
sys.path.insert(0, str(ref / "scripts"))
from development_autonomous_l01_windows import run  # noqa: E402


def sha(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def save(p, obj):
    with p.open("x", encoding="utf8") as f:
        json.dump(obj, f, indent=2, default=str)


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ref, text=True).strip()


def utc():
    return datetime.now(timezone.utc).isoformat()


def require(ok):
    if not ok:
        raise RuntimeError("Precondition or job failed")


plan = json.loads((here / "plan.json").read_text())
require(
    git("rev-parse", "HEAD") == plan["reference"]
    and not git("branch", "--show-current")
    and not git("status", "--porcelain")
)
b = ref / "research/l02_b1"
if phase == "verify":
    work.mkdir(parents=True, exist_ok=False)
    save(
        work / "clock.json",
        dict(utc=utc(), epoch=time.time(), tick=time.monotonic(), plan=sha(here / "plan.json")),
    )
clock = json.loads((work / "clock.json").read_text())


def elapsed():
    return max(time.time() - clock["epoch"], time.monotonic() - clock["tick"])


require(clock["plan"] == sha(here / "plan.json"))
lock = (work / "b3a.lock").open("a+b")
if not lock.tell():
    lock.write(b"0")
    lock.flush()
lock.seek(0)
msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
require(psutil.virtual_memory().available >= 2**31)
job = work / "jobs" / (phase + "-" + str(time.time_ns()))
tmp = job / "tmp"
logs = job / "logs"
tmp.mkdir(parents=True)
logs.mkdir()
cmd = [sys.executable, "-I", "-B"]
if phase == "verify":
    cmd += [b / "verify_archive.py", b / "evidence.tar.xz", work / "input"]
else:
    require(phase in ["analyse", "maps", "audit"])
    cmd += [here / (phase + ".py"), ref, work]
cmd = list(map(str, cmd))
controls = dict.fromkeys(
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
controls.update(
    TEMP=str(tmp), TMP=str(tmp), TMPDIR=str(tmp), MPLBACKEND="Agg", MPLCONFIGDIR=str(tmp / "mpl")
)
env = {k: v for k, v in os.environ.items() if k.upper() not in ("PYTHONPATH", "PYTHONHOME", "VIRTUAL_ENV")}
env.update(controls)
limits = dict(
    seconds=min(600, int(1800 - elapsed() - 12)),
    memory=2**31,
    processes=16,
    stream_limit=2**23,
    total_limit=2**24,
    disk_floor=2**31,
    temporary_limit=2**31,
    archive_limit=2**31,
    rss_soft_limit=2**31,
)
require(limits["seconds"] > 0)
sources = {
    p.name: sha(p)
    for p in [
        *here.glob("*.py"),
        here / "plan.json",
        ref / "scripts/development_autonomous_l01_windows.py",
        ref / "scripts/ci_windows_job_synthetic.py",
        b / "verify_archive.py",
        b / "replay.py",
        b / "contract.json",
    ]
}
save(
    job / "command.json",
    dict(
        start=utc(),
        elapsed=elapsed(),
        argv=cmd,
        controls=controls,
        limits=limits,
        sha256=sources,
        commit=plan["reference"],
        free=psutil.virtual_memory().available,
    ),
)
res = run(
    cmd,
    cwd=work,
    environment=env,
    output_dir=logs,
    disk_paths=[work, ref],
    temporary_dirs=[tmp],
    archive_dirs=[work],
    **limits,
)
res.update(
    utc=utc(),
    elapsed=elapsed(),
    command=sha(job / "command.json"),
    logs={p.name: sha(p) for p in logs.glob("*.log")},
)
save(job / "receipt.json", res)
print(job, res, flush=True)
for p in logs.glob("*.log"):
    print(p.read_text(errors="replace")[-2500:])
require(
    not res["stop_reason"]
    and not res["exit_code"]
    and not res["active_processes_after"]
    and res["job_commit_limit_bytes"] == 2**31
    and elapsed() < 1800
)
