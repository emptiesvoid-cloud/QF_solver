"""Registered L02-A2 local development supervisor with frozen source inventory."""

import argparse
from hashlib import sha256
import json
import os
import msvcrt
from pathlib import Path
import shutil
import subprocess
import time
import zipfile

from development_autonomous_l01_windows import run as windows_run

ROOT = Path(__file__).resolve().parents[1]
PYTHON = Path("E:/qf_l02_a1_20261214/venv/Scripts/python.exe").resolve()
WHEEL = Path("E:/qf_l02_a1_20261214/wheel/qf_solver-0.3.0-py3-none-any.whl").resolve()
WHEEL_SHA = "c9d77d5826e0b99c4572634b68bde8b6eb8f52e98f5cde736fd55175c7650b94"
BASE = "fb5f839d32577f8d69b5b80f685ba418cfcbdd6a"
PRODUCT = "7414c468825078ca72c53fbd93d98589c7af1df2"
BRANCH = "emptiesvoids-cloud/l02-a2-common-bench"
FILES = [
    "research/l02_a2/mesh.py",
    "research/l02_a2/operators.py",
    "research/l02_a2/fields.py",
    "research/l02_a2/preflight.py",
    "research/l02_a2/case.py",
    "research/l02_a1/microchecks.py",
    "tests/l02_a2/test_campaign.py",
    "tests/l02_a2/test_mesh.py",
    "research/l02_a1/pytest.ini",
    "scripts/development_autonomous.py",
    "scripts/development_autonomous_l02_a2.py",
    "scripts/development_autonomous_l01_windows.py",
    "scripts/ci_windows_job_synthetic.py",
]
ORDER = [(family, mesh) for mesh in ("1", "0", "2", "3") for family in ("full", "sri", "l1")]
LABELS = {"0": "m0", "1": "m1", "2": "m2", "3": "h"}
NODES = {f"{f}-{m}": f"tests/l02_a2/test_campaign.py::test_{f}_{LABELS[m]}" for f, m in ORDER}


def digest(path):
    return sha256(Path(path).read_bytes()).hexdigest()


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def write(path, data):
    path.write_text(json.dumps(data, indent=2, sort_keys=True, allow_nan=False) + "\n", encoding="utf-8")


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT, text=True).strip()


def check_product():
    require(Path(git("rev-parse", "--show-toplevel")).resolve() == ROOT, "git root mismatch")
    require(
        git("branch", "--show-current") == BRANCH and git("rev-parse", "HEAD") == BASE, "branch or baseline changed"
    )
    require(not git("diff", "--name-only", PRODUCT, "HEAD", "--", "src", "pyproject.toml"), "product differs")
    require(not git("status", "--porcelain", "--", "src", "pyproject.toml"), "modified product sources")
    require(digest(WHEEL) == WHEEL_SHA and PYTHON.is_file(), "wheel or Python identity")
    site = PYTHON.parent.parent / "Lib/site-packages"
    with zipfile.ZipFile(WHEEL) as archive:
        names = [
            name
            for name in archive.namelist()
            if name.startswith(("solveur/", "qf_solver/")) and not name.endswith("/")
        ]
        for name in names:
            require(
                (site / name).is_file() and sha256(archive.read(name)).hexdigest() == digest(site / name),
                "wheel file mismatch: " + name,
            )
        for package in ("solveur", "qf_solver"):
            actual = {
                p.relative_to(site).as_posix()
                for p in (site / package).rglob("*")
                if p.is_file() and "__pycache__" not in p.parts
            }
            require(
                actual == {name for name in names if name.startswith(package + "/")}, "installed inventory mismatch"
            )
    for key in ("QF_SOLVER_NO_NATIVE_EXECUTION", "WPC01_NO_NATIVE_EXECUTION", "WPC01_SPATIAL_NO_FEM_TEST"):
        require(os.environ.get(key, "") in ("", "0", "false", "False"), "execution guard active: " + key)


def freeze(root):
    check_product()
    root.mkdir(exist_ok=False)
    frozen = root / "frozen"
    for name in FILES:
        source = ROOT / name
        target = frozen / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)
    files = {name: digest(frozen / name) for name in FILES}
    require(all(digest(ROOT / name) == value for name, value in files.items()), "freeze failed")
    manifest = {
        "schema": "l02-a2-development-v1",
        "baseline": BASE,
        "product": PRODUCT,
        "branch": BRANCH,
        "wheel_sha256": WHEEL_SHA,
        "root": str(ROOT),
        "python": str(PYTHON),
        "sources": files,
        "nodeids": NODES,
        "order": ORDER,
        "max_global_solves": 12,
        "maximum_updates_including_initial": 8,
        "budgets": {
            "per_process_seconds": 600,
            "series_seconds": 3600,
            "job_commit_bytes": 4294967296,
            "processes": 256,
            "blas_threads": 1,
        },
        "historical_j7_threshold": "1e-10",
        "physical_scaled_threshold": "1e-10",
        "qualification": "NOT_PROMOTED",
        "automatic_retries": 0,
        "residual_convergence_limit": "1e-12",
        "factorization": "scipy.linalg.lu_factor, default pivoting",
    }
    write(root / "manifest.json", manifest)
    with zipfile.ZipFile(root / "frozen-sources.zip", "x", compression=zipfile.ZIP_DEFLATED) as archive:
        for name in FILES:
            archive.write(frozen / name, name)
        archive.write(root / "manifest.json", "manifest.json")
    with zipfile.ZipFile(root / "frozen-sources.zip") as archive:
        require(
            all(sha256(archive.read(name)).hexdigest() == value for name, value in files.items()), "archive mismatch"
        )
    print("Frozen source manifest", digest(root / "manifest.json"))


def verify(root):
    check_product()
    manifest = json.loads((root / "manifest.json").read_bytes())
    require(manifest["nodeids"] == NODES and manifest["order"] == [list(pair) for pair in ORDER], "node identity")
    require(
        all(
            digest(root / "frozen" / name) == value and digest(ROOT / name) == value
            for name, value in manifest["sources"].items()
        ),
        "frozen/current source mismatch",
    )
    require(shutil.disk_usage(root).free >= 1024**3 and shutil.disk_usage(ROOT).free >= 1024**3, "disk floor")
    return manifest


def environment(temp):
    env = {k: v for k, v in os.environ.items() if k not in ("PYTHONPATH", "PYTHONHOME") and not k.startswith("L02A2_")}
    for key in (
        "OPENBLAS_NUM_THREADS",
        "OMP_NUM_THREADS",
        "MKL_NUM_THREADS",
        "NUMEXPR_NUM_THREADS",
        "BLIS_NUM_THREADS",
    ):
        env[key] = "1"
    env.update(
        TEMP=str(temp),
        TMP=str(temp),
        TMPDIR=str(temp),
        MPLCONFIGDIR=str(temp),
        PYTHONDONTWRITEBYTECODE="1",
        PYTEST_DISABLE_PLUGIN_AUTOLOAD="1",
    )
    return env


def supervised(root, name, command, env, remaining):
    attempt = root / name
    attempt.mkdir(exist_ok=False)
    logs = attempt / "logs"
    logs.mkdir()
    temp = attempt / "tmp"
    temp.mkdir()
    env.update(environment(temp))
    observation = windows_run(
        command,
        cwd=root,
        environment=env,
        output_dir=logs,
        disk_paths=[ROOT, root],
        seconds=min(600, remaining),
        memory=4294967296,
        processes=256,
        stream_limit=8388608,
        total_limit=16777216,
        disk_floor=1073741824,
        temporary_dirs=[temp],
        archive_dirs=[attempt],
        archive_limit=268435456,
    )
    write(
        attempt / "receipt.json",
        {
            "command": command,
            "manifest_sha256": digest(root / "manifest.json"),
            "supervisor": observation,
            "files_sha256": {p.relative_to(attempt).as_posix(): digest(p) for p in attempt.rglob("*") if p.is_file()},
        },
    )
    print(
        json.dumps({"case": name, "exit_code": observation["exit_code"], "stop_reason": observation["stop_reason"]}),
        flush=True,
    )
    return observation


def _main(argv):
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["freeze", "preflight", "campaign"])
    parser.add_argument("--worktree", required=True, choices=["l02_a2"])
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    root = args.output.resolve()
    if args.action == "freeze":
        freeze(root)
        return 0
    verify(root)
    frozen = root / "frozen"
    if args.action == "preflight":
        if not (root / "series.json").exists():
            write(
                root / "series.json", {"start_monotonic": time.monotonic(), "start_wall": time.time(), "seconds": 3600}
            )
        remaining = 3600 - (time.monotonic() - json.loads((root / "series.json").read_bytes())["start_monotonic"])
        require(0 < remaining <= 3600, "series expired or monotonic clock changed")
        destination = root / "preflight" / "preflight.json"
        command = [str(PYTHON), "-I", "-B", str(frozen / "research/l02_a2/preflight.py"), str(destination)]
        obs = supervised(root, "preflight", command, {}, remaining)
        require(
            obs["exit_code"] == 0
            and not obs["stop_reason"]
            and obs["active_processes_after"] == 0
            and destination.is_file(),
            "preflight failed; consult receipt",
        )
        return 0
    preflight = root / "preflight/preflight.json"
    receipt = json.loads((root / "preflight/receipt.json").read_bytes())
    require(
        receipt["supervisor"]["exit_code"] == 0 and receipt["files_sha256"]["preflight.json"] == digest(preflight),
        "preflight evidence invalid",
    )
    series = json.loads((root / "series.json").read_bytes())
    for family, mesh in ORDER:
        remaining = 3600 - (time.monotonic() - series["start_monotonic"])
        require(0 < remaining <= 3600, "series expired or monotonic clock changed")
        verify(root)
        name = f"{family}-{mesh}"
        dest = root / name
        node = NODES[name]
        file, function = node.split("::")
        command = [
            str(PYTHON),
            "-I",
            "-B",
            "-m",
            "pytest",
            "-q",
            "-c",
            str(frozen / "research/l02_a1/pytest.ini"),
            "--rootdir",
            str(frozen),
            "--import-mode=importlib",
            str(frozen / file) + "::" + function,
        ]
        env = {"L02A2_CASE": name, "L02A2_OUTPUT": str(dest)}
        supervised(root, name, command, env, remaining)
    return 0


def main(argv):
    lock_path = Path("E:/qf_l02_a1_20261214/l02-a2-shared.lock")
    with lock_path.open("a+b") as lock:
        lock.seek(0, 2)
        if lock.tell() == 0:
            lock.write(b"0")
            lock.flush()
        lock.seek(0)
        msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        try:
            return _main(argv)
        finally:
            lock.seek(0)
            msvcrt.locking(lock.fileno(), msvcrt.LK_UNLCK, 1)
