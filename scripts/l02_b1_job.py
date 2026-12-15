"""Windows execution and immutable per-process receipts for the B1 development study."""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
import tarfile
import time
import tomllib
from datetime import datetime, timezone
from pathlib import Path

from development_autonomous_l01_windows import run

ROOT = Path(__file__).resolve().parents[1]
BASE = "9221c810d1b25f668c22eb4ef34606a7672dfaad"
BRANCH = "emptiesvoids-cloud/l02-b1-mitc-planes"
HOME = Path("E:/qf_l02_b1_20261215")
DATA = HOME / "campaign"
FROZEN = DATA / "frozen"
PY = HOME / "venv/Scripts/python.exe"
ANALYSIS = Path("research/l02_b1")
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
WORKTREE = Path.home() / ".codex/worktrees/l02-b1/qf_solver"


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
    git("merge-base", "--is-ancestor", BASE, "HEAD")
    require(not git("diff", "--name-only", BASE, "--", "src", "pyproject.toml"), "product source changed")
    for p in (ROOT, HOME):
        require(shutil.disk_usage(p).free > LIMITS["disk_floor"], "disk floor")


def wall():
    clock = load(DATA / "clock.json")
    return max(time.monotonic() - clock["monotonic"], time.time() - clock["epoch"])


def child(name, command, *, cwd=HOME, package=False, extra=None, seconds=1200, archive=None):
    supervised = HOME / "setup" if package else DATA / "jobs"
    job = supervised / name
    job.mkdir(parents=True, exist_ok=False)
    tmp = job / "tmp"
    logs = job / "logs"
    tmp.mkdir()
    logs.mkdir()
    if not package:
        seconds = min(seconds, int(TIME_CAP - wall()) - GRACE)
    require(0 < seconds <= 1200, "wall budget exhausted")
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


def provision():
    """Package the selected Git blobs. Never install from the mutable checkout."""
    verify_checkout()
    setup = HOME / "setup"
    setup.mkdir(exist_ok=False)
    source = HOME / "baseline"
    source.mkdir()
    out = setup / "dist"
    out.mkdir()
    tar = HOME / "source.tar"
    paths = [
        "src/solveur",
        "src/qf_solver",
        "pyproject.toml",
        "README.md",
        "MANIFEST.in",
        "LICENSE",
        "LICENSE-DOCS",
        "NOTICE",
        "THIRD_PARTY_LICENSES.md",
        "CHANGELOG.md",
        "CITATION.cff",
    ]
    config = tomllib.loads(git("show", f"{BASE}:pyproject.toml"))
    for patterns in config["tool"]["setuptools"]["data-files"].values():
        for pattern in patterns:
            candidates = [p.relative_to(ROOT).as_posix() for p in ROOT.glob(pattern) if p.is_file()]
            require(bool(candidates), "missing package inputs for " + pattern)
            paths.extend(sorted(candidates))
    # Git archive is limited to the package inputs and the immutable revision.
    git("archive", "--format=tar", f"--output={tar}", BASE, "--", *paths)
    with tarfile.open(tar) as arc:
        arc.extractall(source, filter="data")
    files = {}
    for line in git("ls-tree", "-r", BASE, "--", *paths).splitlines():
        desc, name = line.split("\t")
        path = source / name
        buf = path.read_bytes()
        oid = hashlib.sha1(b"blob " + str(len(buf)).encode() + b"\0" + buf).hexdigest()
        require(oid == desc.split()[-1], "Git blob mismatch " + name)
        files[name] = dict(git=oid, sha256=sha(path))
    write(
        setup / "source.json",
        dict(
            base=BASE,
            paths=paths,
            source_tar_sha256=sha(tar),
            files=files,
            root=str(ROOT),
            head=git("rev-parse", "HEAD"),
            prepared_utc=utc(),
        ),
    )

    build_and_install()


def build_and_install():
    verify_checkout()
    setup = HOME / "setup"
    source = HOME / "baseline"
    out = setup / "dist"
    require(load(setup / "source.json")["base"] == BASE, "source identity")
    for name, item in load(setup / "source.json")["files"].items():
        require(sha(source / name) == item["sha256"], name)

    def step(tag, cmd, wd=HOME):
        require(child(tag, cmd, cwd=wd, package=True, archive=out), tag + " failed, see receipts")

    step(
        "wheel-build",
        [
            sys.executable,
            "-I",
            "-B",
            "-m",
            "pip",
            "wheel",
            ".",
            "--no-deps",
            "--no-cache-dir",
            "--verbose",
            "--wheel-dir",
            out,
        ],
        source,
    )
    [wheel] = list(out.glob("*.whl"))
    step("venv", [sys.executable, "-I", "-B", "-m", "venv", HOME / "venv"])
    step(
        "install",
        [
            PY,
            "-I",
            "-B",
            "-m",
            "pip",
            "install",
            "--no-input",
            "--only-binary=:all:",
            "--report",
            setup / "install-record.json",
            "-c",
            source / "requirements/baseline-standard.txt",
            wheel,
            "pytest",
            "psutil",
            "threadpoolctl",
        ],
    )
    step("dependencies", [PY, "-I", "-B", "-m", "pip", "check"])
    step("versions", [PY, "-I", "-B", "-m", "pip", "list", "--format=json"])
    write(
        setup / "wheel.json",
        dict(
            filename=wheel.name,
            sha256=sha(wheel),
            size=wheel.stat().st_size,
            base=BASE,
            script_sha256=sha(__file__),
            prepared_utc=utc(),
            python=sys.version,
        ),
    )
