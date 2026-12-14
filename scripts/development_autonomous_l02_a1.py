"""Owner-registered L02-A1 development scope. Separate from L01 CI and qualification."""

from contextlib import contextmanager
from hashlib import sha256
import json
import msvcrt
import os
from pathlib import Path
import shutil
import subprocess
import time
import xml.etree.ElementTree as ET

from development_autonomous_l01_windows import run as windows_run

ROOT = Path(__file__).resolve().parents[1]
BENCH = ROOT / "research/l02_a1"
BASE = "7414c468825078ca72c53fbd93d98589c7af1df2"
TREE = "ebe19c6a0802b9865b3dc417a39b2829f3581943"
BRANCH = "research/l02-a1-j7-controlled"
NODEIDS = {
    "A": "tests/l02_a1/test_cases.py::test_l02_a1_A_l1_16",
    "B": "tests/l02_a1/test_cases.py::test_l02_a1_B_hex8_16",
    "C": "tests/l02_a1/test_cases.py::test_l02_a1_C_mean_4",
    "D": "tests/l02_a1/test_cases.py::test_l02_a1_D_hex8_4",
}
THREADS = (
    "OPENBLAS_NUM_THREADS",
    "OMP_NUM_THREADS",
    "MKL_NUM_THREADS",
    "NUMEXPR_NUM_THREADS",
    "VECLIB_MAXIMUM_THREADS",
    "BLIS_NUM_THREADS",
)
GUARDS = (
    "QF_SOLVER_NO_NATIVE_EXECUTION",
    "WPC01_NO_NATIVE_EXECUTION",
    "WPC01_SPATIAL_NO_FEM_TEST",
    "WPC01_SPATIAL_TERMINAL_REHEARSAL",
)
FILES = [
    "scripts/development_autonomous.py",
    "scripts/development_autonomous_l02_a1.py",
    "scripts/development_autonomous_l01_windows.py",
    "scripts/ci_windows_job_synthetic.py",
    "research/l02_a1/CONTRACT.md",
    "research/l02_a1/compare.py",
    "research/l02_a1/preflight.py",
    "research/l02_a1/reader.py",
    "research/l02_a1/run_case.py",
    "research/l02_a1/microchecks.py",
    "research/l02_a1/pytest.ini",
    "research/l02_a1/models/l1_16.json",
    "research/l02_a1/models/hex8_16.json",
    "research/l02_a1/models/j7_4.json",
    "tests/l02_a1/test_cases.py",
]


def digest(path):
    return sha256(Path(path).read_bytes()).hexdigest()


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def write(path, value):
    p = Path(path)
    p.write_text(json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n", encoding="utf-8")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT, text=True).strip()


def registration(python, wheel, output):
    return {
        "schema": "qf-l02-a1-development-v1",
        "baseline_commit": BASE,
        "baseline_tree": TREE,
        "branch": BRANCH,
        "root": str(ROOT),
        "python": str(Path(python).resolve()),
        "wheel": str(Path(wheel).resolve()),
        "wheel_sha256": digest(wheel),
        "output_root": str(Path(output).resolve()),
        "nodeids": NODEIDS,
        "max_attempts_each": 1,
        "global_solves": 4,
        "automatic_retries": 0,
        "budgets": {
            "seconds_per_case": 600,
            "series_seconds": 3600,
            "job_commit_bytes": 4 * 1024**3,
            "job_processes": 256,
            "blas_threads": 1,
            "minimum_free_bytes": 1024**3,
            "stream_bytes": 8 * 1024**2,
            "total_output_bytes": 16 * 1024**2,
            "temporary_soft_bytes": 256 * 1024**2,
            "archive_soft_bytes": 64 * 1024**2,
        },
        "files_sha256": {name: digest(ROOT / name) for name in FILES},
        "qualification": "development only; no promotion",
        "mechanics_reference": "J7-DX-TRACTION-REPARTIE-FLECHE-V1",
    }


def verify(manifest):
    m = read(manifest)
    expected = registration(m["python"], m["wheel"], m["output_root"])
    require(m == expected, "registration or source/wheel digest mismatch")
    require(
        git("rev-parse", "--show-toplevel").replace("\\", "/").lower() == str(ROOT).replace("\\", "/").lower(),
        "canonical checkout",
    )
    require(
        git("branch", "--show-current") == BRANCH
        and git("rev-parse", "HEAD") == BASE
        and git("rev-parse", "HEAD^{tree}") == TREE,
        "baseline/branch identity",
    )
    status = subprocess.run(
        ["git", "status", "--porcelain", "--", "src", "pyproject.toml"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    require(not status, "product source is modified or untracked")
    require(Path(m["output_root"]).is_dir() and Path(m["python"]).is_file(), "execution paths")
    require(
        shutil.disk_usage(ROOT).free >= m["budgets"]["minimum_free_bytes"]
        and shutil.disk_usage(m["output_root"]).free >= m["budgets"]["minimum_free_bytes"],
        "insufficient space",
    )
    for key in GUARDS:
        require(os.environ.get(key, "") in ("", "0", "false", "False"), "native execution guard active: " + key)
    return m


def environment(m, temp):
    env = {k: v for k, v in os.environ.items() if not (k.startswith("QF_CI_L01_") or k in ("PYTHONPATH", "PYTHONHOME"))}
    for name in THREADS:
        env[name] = "1"
    env.update(
        TEMP=str(temp),
        TMP=str(temp),
        TMPDIR=str(temp),
        MPLCONFIGDIR=str(temp),
        PYTHONDONTWRITEBYTECODE="1",
        PYTEST_DISABLE_PLUGIN_AUTOLOAD="1",
    )
    return env


def command(m, node, collect=False, junit=None, temp=None):
    file, func = node.split("::")
    args = [
        m["python"],
        "-I",
        "-B",
        "-m",
        "pytest",
        "-c",
        str(BENCH / "pytest.ini"),
        "--rootdir",
        str(ROOT),
        "--import-mode=importlib",
        "-q",
    ]
    if collect:
        args += ["--collect-only"]
    if temp is not None:
        args += ["--basetemp", str(temp)]
    if junit is not None:
        args += ["--junitxml", str(junit)]
    return args + [str(ROOT / file) + "::" + func]


def preflight(manifest, m):
    output = Path(m["output_root"])
    report = output / "preflight.json"
    require(not report.exists(), "preflight already exists")
    temp = output / "preflight-tmp"
    temp.mkdir(exist_ok=False)
    env = environment(m, temp)
    cmd = [m["python"], "-I", "-B", str(BENCH / "preflight.py"), m["wheel"]]
    result = subprocess.run(cmd, cwd=output, env=env, capture_output=True, text=True, timeout=120)
    require(result.returncode == 0, "physical preflight failed: " + result.stderr[-3000:])
    physical = json.loads(result.stdout)
    collections = {}
    for case, node in NODEIDS.items():
        c = command(m, node, collect=True)
        r = subprocess.run(c, cwd=output, env=env, capture_output=True, text=True, timeout=60)
        lines = [s.strip() for s in r.stdout.splitlines() if "::test_l02_a1_" in s]
        require(
            r.returncode == 0 and lines == [node],
            "node is not uniquely collectable: " + node + " " + r.stdout + r.stderr,
        )
        collections[case] = {"nodeid": node, "command": c, "stdout": r.stdout}
    synthetic_nodes = [
        "tests/l02_a1/test_cases.py::test_comparator_and_identity_refusals",
        "tests/l02_a1/test_cases.py::test_registration_refusals",
        "tests/l02_a1/test_cases.py::test_bench_imports_without_solve",
        "tests/l01/test_controller_synthetic.py::test_job_timeout_kills_descendant_and_produces_receipt",
        "tests/l01/test_controller_synthetic.py::test_job_enforces_memory_limit",
        "tests/l01/test_controller_synthetic.py::test_job_enforces_process_limit",
    ]
    synthetic_reports = []
    for index, testnode in enumerate(synthetic_nodes):
        synthetic = subprocess.run(
            command(m, testnode, temp=temp / ("pytest-" + str(index))),
            cwd=output,
            env=env,
            capture_output=True,
            text=True,
            timeout=60,
        )
        require(synthetic.returncode == 0, "synthetic preflight failed: " + synthetic.stdout + synthetic.stderr)
        synthetic_reports.append({"nodeid": testnode, "stdout": synthetic.stdout, "stderr": synthetic.stderr})
    data = {
        "state": "PREFLIGHT_PASS",
        "manifest_sha256": digest(manifest),
        "physical_and_wheel": physical,
        "collections": collections,
        "synthetic_checks": synthetic_reports,
        "free_disk_bytes": shutil.disk_usage(output).free,
        "global_solves": 0,
    }
    write(report, data)
    print(json.dumps({"state": "PREFLIGHT_PASS", "receipt": str(report)}))


@contextmanager
def exclusive(path):
    f = open(path, "a+b")
    f.seek(0, 2)
    if f.tell() == 0:
        f.write(b"0")
        f.flush()
    f.seek(0)
    try:
        msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
    except OSError:
        f.close()
        raise ValueError("another L02-A1 case holds the lock")
    try:
        yield
    finally:
        f.seek(0)
        msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)
        f.close()


def check_ready(manifest, m):
    p = Path(m["output_root"]) / "preflight.json"
    v = read(p)
    require(v["state"] == "PREFLIGHT_PASS" and v["manifest_sha256"] == digest(manifest), "missing or stale preflight")
    return p


def supervised(m, cmd, env, attempt, seconds):
    limits = m["budgets"]
    logs = attempt / "logs"
    logs.mkdir()
    return windows_run(
        cmd,
        cwd=Path(m["output_root"]),
        environment=env,
        output_dir=logs,
        disk_paths=[ROOT, attempt, Path(m["output_root"])],
        seconds=seconds,
        memory=limits["job_commit_bytes"],
        processes=limits["job_processes"],
        stream_limit=limits["stream_bytes"],
        total_limit=limits["total_output_bytes"],
        disk_floor=limits["minimum_free_bytes"],
        temporary_dirs=[attempt / "tmp"],
        temporary_limit=limits["temporary_soft_bytes"],
        archive_dirs=[attempt / "primary"],
        archive_limit=limits["archive_soft_bytes"],
        rss_soft_limit=limits["job_commit_bytes"],
    )


def series_remaining(m, output):
    path = output / "series.json"
    if not path.exists():
        write(
            path,
            {
                "series_started_monotonic": time.monotonic(),
                "series_started_wall": time.time(),
                "budget_seconds": m["budgets"]["series_seconds"],
            },
        )
    start = read(path)
    elapsed = time.monotonic() - start["series_started_monotonic"]
    require(0 <= elapsed < m["budgets"]["series_seconds"], "series deadline expired or clock changed")
    return m["budgets"]["series_seconds"] - elapsed


def run_one(manifest, m, target, reason):
    require(target in NODEIDS.values(), "unregistered nodeid")
    require(len(reason.strip()) >= 8, "diagnostic reason required")
    case = next(k for k, v in NODEIDS.items() if v == target)
    output = Path(m["output_root"])
    check_ready(manifest, m)
    with exclusive(output / "l02-a1.lock"):
        remaining = series_remaining(m, output)
        attempt = output / case
        attempt.mkdir(exist_ok=False)
        primary = attempt / "primary"
        primary.mkdir()
        temp = attempt / "tmp"
        temp.mkdir()
        reservation = {
            "case": case,
            "nodeid": target,
            "manifest_sha256": digest(manifest),
            "attempt": 1,
            "maximum": 1,
            "retries": 0,
            "reason": reason,
            "preflight_sha256": digest(output / "preflight.json"),
        }
        write(primary / "reservation.json", reservation)
        env = environment(m, temp)
        env.update(
            L02_CASE=case, L02_OUTPUT=str(primary), L02_MANIFEST=str(Path(manifest).resolve()), L02_NODEID=target
        )
        junit = attempt / "junit.xml"
        cmd = command(m, target, junit=junit, temp=temp / "pytest")
        failure = None
        observation = None
        try:
            observation = supervised(m, cmd, env, attempt, min(m["budgets"]["seconds_per_case"], remaining))
            require(
                observation["job_commit_limit_bytes"] == m["budgets"]["job_commit_bytes"]
                and observation["active_process_limit"] == m["budgets"]["job_processes"]
                and observation["active_processes_after"] == 0
                and not observation["stop_reason"]
                and observation["exit_code"] == 0,
                "supervisor or child failed",
            )
            root = ET.parse(junit).getroot()
            cases = list(root.iter("testcase"))
            require(
                len(cases) == 1
                and cases[0].get("name") == target.split("::")[1]
                and all(cases[0].find(k) is None for k in ("error", "failure", "skipped")),
                "JUnit failed or skipped",
            )
            require((primary / "readback.json").is_file(), "missing fresh readback")
            verify(manifest)
        except Exception as exc:
            failure = type(exc).__name__ + ": " + str(exc)
        files = {p.relative_to(attempt).as_posix(): digest(p) for p in attempt.rglob("*") if p.is_file()}
        record = {
            "case": case,
            "nodeid": target,
            "process_state": "COMPLETED" if failure is None else "FAILED",
            "failure": failure,
            "command": cmd,
            "supervisor": observation,
            "files_sha256": files,
            "manifest_sha256": digest(manifest),
            "qualification": "NOT_PROMOTED",
            "no_automatic_retry": True,
        }
        write(attempt / "receipt.json", record)
        print(json.dumps({"case": case, "state": record["process_state"], "receipt": str(attempt / "receipt.json")}))
        return 0 if failure is None else 1


def micro(manifest, m):
    output = Path(m["output_root"])
    check_ready(manifest, m)
    with exclusive(output / "l02-a1.lock"):
        remaining = series_remaining(m, output)
        require(
            all((output / k / "receipt.json").exists() for k in NODEIDS), "four case attempts must be recorded first"
        )
        attempt = output / "microchecks"
        attempt.mkdir(exist_ok=False)
        primary = attempt / "primary"
        primary.mkdir()
        temp = attempt / "tmp"
        temp.mkdir()
        cmd = [m["python"], "-I", "-B", str(BENCH / "microchecks.py"), str(primary / "microchecks.json")]
        failure = None
        observation = None
        try:
            observation = supervised(m, cmd, environment(m, temp), attempt, min(600, remaining))
            require(
                observation["exit_code"] == 0
                and not observation["stop_reason"]
                and observation["active_processes_after"] == 0,
                "microcheck supervisor or child failed",
            )
            require(read(primary / "microchecks.json")["global_solves"] == 0, "unexpected global solve")
        except Exception as exc:
            failure = type(exc).__name__ + ": " + str(exc)
        record = {
            "state": "COMPLETED" if failure is None else "FAILED",
            "failure": failure,
            "command": cmd,
            "supervisor": observation,
            "files_sha256": {p.relative_to(attempt).as_posix(): digest(p) for p in attempt.rglob("*") if p.is_file()},
            "series_seconds_used": time.monotonic() - read(output / "series.json")["series_started_monotonic"],
        }
        write(attempt / "receipt.json", record)
        print(json.dumps({"microchecks": record["state"], "receipt": str(attempt / "receipt.json")}))
        return 0 if failure is None else 1


def main(argv):
    import argparse

    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("action", choices=["preflight", "run", "micro"])
    p.add_argument("--worktree", required=True, choices=["l02_a1"])
    p.add_argument("--manifest", required=True, type=Path)
    p.add_argument("--target")
    p.add_argument("--reason")
    args = p.parse_args(argv)
    m = verify(args.manifest)
    if args.action == "preflight":
        preflight(args.manifest, m)
        return 0
    if args.action == "run":
        return run_one(args.manifest, m, args.target or "", args.reason or "")
    return micro(args.manifest, m)
