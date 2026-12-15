"""Owner-registered continuation for six previously uninvoked VV3D cells."""

import argparse
from hashlib import sha256
import json
import msvcrt
import os
from pathlib import Path
import shutil
import subprocess
import time
import zipfile

from development_autonomous_l01_windows import run as windows_run

ROOT = Path(__file__).resolve().parents[1]
BASE = "9221c810d1b25f668c22eb4ef34606a7672dfaad"
EVIDENCE_HEAD = "a9dd9ad234e576aa2b8f4b5cb0ba26c699b06e6b"
BRANCH = "emptiesvoids-cloud/l02-a3-bis"
PRIOR = Path("E:/qf_l02_a3_20261214/campaign")
SERIES_BUDGET = 6260
PYTHON = Path("E:/qf_l02_a3_20261214/venv/Scripts/python.exe").resolve()
WHEEL = Path("E:/qf_l02_a3_20261214/wheel/qf_solver-0.3.0-py3-none-any.whl").resolve()
WHEEL_SHA = "1345ad2eb9ec1ae5c7f722d7e55d5bfdceba0f7d3d21709fa40e5350d8a9fce8"
HIST = "research/l02_a3/family/experiments/wp12_vv3d_adaptive/"
FILES = [
    "research/l02_a3/vector_math.py",
    "research/l02_a3/preflight.py",
    "research/l02_a3/case.py",
    "research/l02_a3/review.py",
    "tests/l02_a3/test_native.py",
    "research/l02_a1/pytest.ini",
    "scripts/development_autonomous.py",
    "scripts/development_autonomous_l02_a3.py",
    "scripts/development_autonomous_l02_a3_bis.py",
    "scripts/development_autonomous_l01_windows.py",
    "scripts/ci_windows_job_synthetic.py",
    "research/l02_a3_bis/case.py",
    "research/l02_a3_bis/preflight.py",
    "research/l02_a3_bis/aggregate.py",
    "research/l02_a3_bis/independent_review.py",
    "research/l02_a3_bis/wheel_inventory.py",
    "research/l02_a3_bis/evidence.py",
    "tests/l02_a3_bis/test_native.py",
    "tests/unit/test_l01_sampled_size.py",
]
FILES += [
    HIST + name
    for name in ("basis.py", "mesh.py", "oracle.py", "quadrature.py", "field_error_draft.py", "load_assembly_draft.py")
]
FILES += [HIST + "prepared_20261029/MATRIX_NOT_AUTHORIZED.json"]
FILES += [
    HIST + f"prepared_20261029/mesh_{family.lower()}_l{level}.json"
    for level in (1, 2, 3)
    for family in ("TET4", "TET10", "HEX8", "HEX20")
]
ORDER = [("TET4", 1), ("TET10", 1), ("HEX8", 1), ("HEX20", 1), ("TET4", 2), ("HEX8", 2)]
NODES = {
    f"{family}-{level}": f"tests/l02_a3_bis/test_native.py::test_{family.lower()}_l{level}" for family, level in ORDER
}
THRESHOLDS = {
    "TET4": [0.10, 0.35, 0.05, 0.35, 1.2, 0.7],
    "TET10": [0.03, 0.15, 0.05, 0.15, 2.1, 1.4],
    "HEX8": [0.10, 0.35, 0.05, 0.35, 1.2, 0.7],
    "HEX20": [0.03, 0.15, 0.05, 0.15, 2.1, 1.4],
}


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
    require(Path(git("rev-parse", "--show-toplevel")).resolve() == ROOT, "canonical Git root")
    require(
        git("rev-parse", "HEAD") == EVIDENCE_HEAD and git("branch", "--show-current") == BRANCH,
        "baseline or branch identity",
    )
    require(
        not git("diff", "--name-only", BASE, "HEAD", "--", "src", "pyproject.toml"), "product changed since baseline"
    )
    require(not git("status", "--porcelain", "--", "src", "pyproject.toml"), "product checkout modified")
    require(digest(WHEEL) == WHEEL_SHA and PYTHON.is_file(), "wheel or interpreter identity")
    site = PYTHON.parent.parent / "Lib/site-packages"
    with zipfile.ZipFile(WHEEL) as archive:
        names = [n for n in archive.namelist() if n.startswith(("qf_solver/", "solveur/")) and not n.endswith("/")]
        for name in names:
            require(
                (site / name).is_file() and digest(site / name) == sha256(archive.read(name)).hexdigest(),
                "installed wheel changed: " + name,
            )
        for package in ("qf_solver", "solveur"):
            actual = {
                p.relative_to(site).as_posix()
                for p in (site / package).rglob("*")
                if p.is_file() and "__pycache__" not in p.parts
            }
            require(actual == {n for n in names if n.startswith(package + "/")}, "installed package inventory mismatch")
    for key in ("QF_SOLVER_NO_NATIVE_EXECUTION", "WPC01_NO_NATIVE_EXECUTION", "WPC01_SPATIAL_NO_FEM_TEST"):
        require(os.environ.get(key, "") in ("", "0", "false", "False"), "native guard active: " + key)
    old = json.loads((PRIOR / "manifest.json").read_bytes())
    require(
        old["baseline"] == BASE and old["wheel_sha256"] == WHEEL_SHA and old["thresholds"] == THRESHOLDS,
        "prior manifest identity or scientific thresholds",
    )
    for name, old_sha in old["sources"].items():
        if name.startswith("research/l02_a3/") or name == "tests/l02_a3/test_native.py":
            require(digest(ROOT / name) == old_sha, "frozen A3 scientific source differs: " + name)
    for key in NODES:
        prior_receipt = json.loads((PRIOR / key / "receipt.json").read_bytes())
        require(
            prior_receipt.get("state") == "NOT_EXECUTED_NATIVE_DENSE" and prior_receipt.get("attempts") == 0,
            "cell already invoked in prior campaign: " + key,
        )
    prior_seconds = json.loads((PRIOR / "history/receipt.json").read_bytes())["series_seconds"]
    require(0 < prior_seconds and prior_seconds + SERIES_BUDGET <= 7200, "cumulative scientific budget")
    subprocess.check_call([str(PYTHON), "-I", "-m", "pip", "check"], stdout=subprocess.DEVNULL)


def freeze(root):
    check_product()
    root.mkdir(exist_ok=False)
    frozen = root / "frozen"
    for name in FILES:
        target = frozen / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / name, target)
    sources = {name: digest(frozen / name) for name in FILES}
    require(all(digest(ROOT / name) == value for name, value in sources.items()), "source freeze mismatch")
    manifest = {
        "schema": "l02-a3-bis-development-v1",
        "baseline": BASE,
        "evidence_head": EVIDENCE_HEAD,
        "branch": BRANCH,
        "wheel_sha256": WHEEL_SHA,
        "python_sha256": digest(PYTHON),
        "package_versions": subprocess.check_output([str(PYTHON), "-I", "-m", "pip", "freeze"], text=True).splitlines(),
        "sources": sources,
        "nodeids": NODES,
        "order": ORDER,
        "prior_manifest_sha256": digest(PRIOR / "manifest.json"),
        "prior_last_scientific_receipt_sha256": digest(PRIOR / "history/receipt.json"),
        "prior_elapsed_seconds": json.loads((PRIOR / "history/receipt.json").read_bytes())["series_seconds"],
        "native_small_dense_diagnostics": "authorized on the six listed cells only; no added dense conversion",
        "prior_source": {
            "family": "ac0f1855a88cc66e48e629eadc4f0e681d1d719d",
            "tet4_l12": "ba36860a156468dd7c54ee435a809222e227205a",
            "tet4_l3": "096857b890353c8cf1c8e02007fe97c5455cb50a",
        },
        "budgets": {
            "seconds_case": 1200,
            "seconds_series": SERIES_BUDGET,
            "job_commit_bytes": 4294967296,
            "process_limit": 256,
            "dofs_limit": 375,
            "free_dofs_limit": 81,
            "blas_threads": 1,
            "max_native_calls": 6,
        },
        "thresholds": THRESHOLDS,
        "qualification": "NOT_PROMOTED",
        "retries": 0,
    }
    write(root / "manifest.json", manifest)
    with zipfile.ZipFile(root / "frozen-sources.zip", "x", zipfile.ZIP_DEFLATED) as z:
        for name in FILES:
            z.write(frozen / name, name)
        z.write(root / "manifest.json", "manifest.json")
    with zipfile.ZipFile(root / "frozen-sources.zip") as z:
        require(all(sha256(z.read(name)).hexdigest() == h for name, h in sources.items()), "frozen ZIP mismatch")
    print("manifest", digest(root / "manifest.json"), flush=True)


def verify(root):
    check_product()
    m = json.loads((root / "manifest.json").read_bytes())
    require(
        m["baseline"] == BASE
        and m["wheel_sha256"] == WHEEL_SHA
        and m["nodeids"] == NODES
        and m["evidence_head"] == EVIDENCE_HEAD
        and m["thresholds"] == THRESHOLDS,
        "manifest identity",
    )
    require(
        all(digest(root / "frozen" / n) == v and digest(ROOT / n) == v for n, v in m["sources"].items()),
        "source identity",
    )
    require(shutil.disk_usage(ROOT).free >= 1024**3 and shutil.disk_usage(root).free >= 1024**3, "free disk")
    return m


def env(temp):
    data = {k: v for k, v in os.environ.items() if k not in ("PYTHONPATH", "PYTHONHOME") and not k.startswith("L02A3_")}
    for k in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS", "BLIS_NUM_THREADS"):
        data[k] = "1"
    data.update(
        TEMP=str(temp),
        TMP=str(temp),
        TMPDIR=str(temp),
        MPLCONFIGDIR=str(temp),
        PYTHONDONTWRITEBYTECODE="1",
        PYTEST_DISABLE_PLUGIN_AUTOLOAD="1",
    )
    return data


def supervised(root, name, command, extra, remaining, native_budget=0):
    attempt = root / name
    attempt.mkdir(exist_ok=False)
    logs = attempt / "logs"
    logs.mkdir()
    tmp = attempt / "tmp"
    tmp.mkdir()
    child = env(tmp)
    child.update(extra)
    write(
        attempt / "reservation.json",
        {
            "case": name,
            "attempt": 1,
            "manifest_sha256": digest(root / "manifest.json"),
            "command": command,
            "native_invocation_budget": native_budget,
        },
    )
    try:
        observation = windows_run(
            command,
            cwd=root,
            environment=child,
            output_dir=logs,
            disk_paths=[ROOT, root],
            seconds=min(1200, remaining),
            memory=4294967296,
            processes=256,
            stream_limit=8388608,
            total_limit=16777216,
            disk_floor=1073741824,
            temporary_dirs=[tmp],
            archive_dirs=[attempt],
            archive_limit=268435456,
        )
    except Exception as exc:
        write(
            attempt / "supervisor-error.json",
            {
                "case": name,
                "exception_type": type(exc).__name__,
                "message": str(exc),
                "native_started": (attempt / "native-started.json").is_file(),
                "manifest_sha256": digest(root / "manifest.json"),
            },
        )
        raise
    series = json.loads((root / "series.json").read_bytes())
    elapsed_series = time.monotonic() - series["start_monotonic"]
    write(
        attempt / "receipt.json",
        {
            "case": name,
            "command": command,
            "supervisor": observation,
            "manifest_sha256": digest(root / "manifest.json"),
            "native_started": (attempt / "native-started.json").is_file(),
            "series_seconds": elapsed_series,
            "series_seconds_remaining": max(0.0, SERIES_BUDGET - elapsed_series),
            "files_sha256": {p.relative_to(attempt).as_posix(): digest(p) for p in attempt.rglob("*") if p.is_file()},
        },
    )
    print(
        json.dumps(
            {
                "case": name,
                "exit_code": observation["exit_code"],
                "stop_reason": observation["stop_reason"],
                "native_started": (attempt / "native-started.json").is_file(),
            }
        ),
        flush=True,
    )
    return observation


def _main(argv):
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["freeze", "preflight", "inventory", "campaign", "aggregate", "review"])
    parser.add_argument("--worktree", required=True, choices=["l02_a3_bis"])
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    root = args.output.resolve()
    if args.action == "freeze":
        freeze(root)
        return 0
    verify(root)
    frozen = root / "frozen"
    if args.action == "preflight":
        require(not (root / "series.json").exists(), "preflight already attempted")
        write(
            root / "series.json",
            {"start_monotonic": time.monotonic(), "start_wall": time.time(), "budget_seconds": SERIES_BUDGET},
        )
        output = root / "preflight" / "preflight.json"
        command = [str(PYTHON), "-I", "-B", str(frozen / "research/l02_a3_bis/preflight.py"), str(output)]
        obs = supervised(root, "preflight", command, {}, 1200)
        require(
            obs["exit_code"] == 0
            and not obs["stop_reason"]
            and obs["active_processes_after"] == 0
            and output.is_file(),
            "preflight failed; consult receipt",
        )
        return 0
    report = root / "preflight/preflight.json"
    receipt = json.loads((root / "preflight/receipt.json").read_bytes())
    require(
        receipt["supervisor"]["exit_code"] == 0 and receipt["files_sha256"]["preflight.json"] == digest(report),
        "preflight not valid",
    )
    start = json.loads((root / "series.json").read_bytes())["start_monotonic"]
    if args.action == "inventory":
        remaining = SERIES_BUDGET - (time.monotonic() - start)
        require(0 < remaining <= SERIES_BUDGET, "series budget exhausted or monotonic clock changed")
        command = [
            str(PYTHON),
            "-I",
            "-B",
            str(frozen / "research/l02_a3_bis/wheel_inventory.py"),
            str(ROOT),
            str(WHEEL),
            str(root / "inventory" / "wheel-inventory.json"),
        ]
        obs = supervised(root, "inventory", command, {}, remaining)
        require(
            obs["exit_code"] == 0 and not obs["stop_reason"] and obs["active_processes_after"] == 0,
            "wheel/source inventory failed; consult receipt",
        )
        return 0
    if args.action == "aggregate":
        remaining = SERIES_BUDGET - (time.monotonic() - start)
        require(0 < remaining <= SERIES_BUDGET, "series budget exhausted or monotonic clock changed")
        command = [
            str(PYTHON),
            "-I",
            "-B",
            str(frozen / "research/l02_a3_bis/aggregate.py"),
            str(PRIOR),
            str(root),
            str(root / "summary"),
        ]
        obs = supervised(root, "summary", command, {}, remaining)
        require(
            obs["exit_code"] == 0 and not obs["stop_reason"] and obs["active_processes_after"] == 0,
            "aggregate failed; consult receipt",
        )
        return 0
    if args.action == "review":
        for family, level in ORDER:
            key = f"{family}-{level}"
            if not (root / key / "metrics.json").is_file():
                continue
            remaining = SERIES_BUDGET - (time.monotonic() - start)
            require(0 < remaining <= SERIES_BUDGET, "series budget exhausted or monotonic clock changed")
            name = "review-" + key
            command = [
                str(PYTHON),
                "-I",
                "-B",
                str(frozen / "research/l02_a3/review.py"),
                str(root),
                key,
                str(root / name / "review.json"),
            ]
            obs = supervised(root, name, command, {}, remaining)
            require(
                obs["exit_code"] == 0 and not obs["stop_reason"] and obs["active_processes_after"] == 0,
                "scalar review failed; consult receipt",
            )
        remaining = SERIES_BUDGET - (time.monotonic() - start)
        require(0 < remaining <= SERIES_BUDGET, "series budget exhausted or monotonic clock changed")
        command = [
            str(PYTHON),
            "-I",
            "-B",
            str(frozen / "research/l02_a3_bis/independent_review.py"),
            "--campaign",
            str(PRIOR),
            "--campaign",
            str(root),
        ]
        obs = supervised(root, "review-arithmetic", command, {}, remaining)
        require(
            obs["exit_code"] == 0 and not obs["stop_reason"] and obs["active_processes_after"] == 0,
            "arithmetic review failed; consult receipt",
        )
        return 0
    inventory = json.loads((root / "inventory/receipt.json").read_bytes())
    require(
        inventory["supervisor"]["exit_code"] == 0
        and inventory["files_sha256"]["wheel-inventory.json"] == digest(root / "inventory/wheel-inventory.json"),
        "wheel/source inventory is not valid",
    )
    for family, level in ORDER:
        key = f"{family}-{level}"
        if (root / key).exists():
            print(json.dumps({"case": key, "state": "ALREADY_RESERVED_NO_RETRY"}), flush=True)
            continue
        remaining = SERIES_BUDGET - (time.monotonic() - start)
        require(0 < remaining <= SERIES_BUDGET, "series budget exhausted or monotonic clock changed")
        verify(root)
        file, func = NODES[key].split("::")
        dest = root / key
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
            "--junitxml",
            str(dest / "junit.xml"),
            str(frozen / file) + "::" + func,
        ]
        obs = supervised(root, key, command, {"L02A3BIS_CASE": key, "L02A3BIS_OUTPUT": str(dest)}, remaining, 1)
        if obs["active_processes_after"] != 0 or (
            obs["exit_code"] != 0 and not (dest / "native-started.json").exists()
        ):
            raise ValueError("common input/oracle or supervision failure; stop remaining cells")
    return 0


def main(argv):
    path = Path("E:/qf_l02_a3_bis_20261214/l02-a3-bis.lock")
    with path.open("a+b") as lock:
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
