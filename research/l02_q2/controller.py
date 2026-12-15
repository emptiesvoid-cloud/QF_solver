"""Local exact L02-Q2 registration and Windows Job supervision."""
import argparse
import hashlib
import json
import msvcrt
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
from datetime import datetime, timezone

import psutil

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
ROOT = REPO.parent
NODE = "research/l02_q2/test_e1.py::test_state"
GUARDS = (
    "QF_SOLVER_NO_NATIVE_EXECUTION",
    "WPC01_NO_NATIVE_EXECUTION",
    "WPC01_SPATIAL_NO_FEM_TEST",
    "WPC01_SPATIAL_TERMINAL_REHEARSAL",
)


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def write(path, obj):
    with path.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(obj, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")


def git(*args):
    return subprocess.check_output(["git", "-C", str(REPO), *args])


def require(condition, reason):
    if not condition:
        raise RuntimeError(reason)


def iso():
    return datetime.now(timezone.utc).isoformat()


def job(name, script, args, seconds, gib):
    from development_autonomous_l01_windows import run

    dest = ROOT / "jobs" / name
    dest.mkdir(parents=True, exist_ok=False)
    tmp = dest / "tmp"
    tmp.mkdir()
    logs = dest / "logs"
    logs.mkdir()
    isolated = {k: v for k, v in os.environ.items()
                if k.upper() not in ("PYTHONPATH", "PYTHONHOME", "VIRTUAL_ENV")}
    controls = dict.fromkeys((
        "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "BLIS_NUM_THREADS",
        "NUMEXPR_NUM_THREADS", "OMP_NUM_THREADS", "VECLIB_MAXIMUM_THREADS",
        "GOTO_NUM_THREADS",
    ), "1")
    isolated.update(controls, TEMP=str(tmp), TMP=str(tmp), MPLBACKEND="Agg",
                    MPLCONFIGDIR=str(tmp / "mpl"), PYTEST_DISABLE_PLUGIN_AUTOLOAD="1")
    cmd = [sys.executable, "-I", "-B", str(script), *map(str, args)]
    record = dict(utc=iso(), job=name, script=script.name, argument_names=[
        Path(str(a)).name if Path(str(a)).is_absolute() else str(a) for a in args
    ], seconds=seconds, commit_limit=gib * 2**30, threads=controls,
                  script_sha256=sha(script))
    write(dest / "command.json", record)
    try:
        receipt = run(
            cmd, cwd=ROOT, environment=isolated, output_dir=logs,
            disk_paths=[ROOT, REPO], seconds=seconds, memory=gib * 2**30, processes=48,
            stream_limit=8 * 2**20, total_limit=16 * 2**20, disk_floor=2 * 2**30,
            temporary_dirs=[tmp], temporary_limit=512 * 2**20,
            archive_dirs=[ROOT / "state"] if name == "e1" else [],
            archive_limit=2 * 2**30, rss_soft_limit=gib * 2**30,
        )
    except BaseException as exc:
        write(dest / "supervision-error.json", dict(utc=iso(), error_type=type(exc).__name__))
        raise
    receipt.update(utc=iso(), command_sha256=sha(dest / "command.json"),
                   logs={p.name: sha(p) for p in logs.glob("*.log")})
    write(dest / "receipt.json", receipt)
    print(name, receipt["elapsed_seconds"], receipt["exit_code"], receipt["stop_reason"], flush=True)
    require(receipt["active_processes_after"] == 0
            and receipt["job_commit_limit_bytes"] == gib * 2**30, "Job cleanup or cap")
    return receipt


def freeze(contract):
    require(not (ROOT / "freeze.json").exists(), "scientific registration already exists")
    require(read(ROOT / "i1.json")["review_pass"], "I1 quantitative review incomplete")
    require((HERE / "I1_DISPOSITION.md").is_file(), "documentary disposition missing")
    require(read(ROOT / "preflight.json")["admissible"], "preflight unfavorable")
    snapshot = ROOT / "frozen"
    snapshot.mkdir()
    files = [
        "research/l02_q2/bench.py", "research/l02_q2/independent.py",
        "research/l02_q2/test_e1.py", "research/l02_q2/controller.py",
        "research/l02_q2/contract.json", "research/l02_q2/pytest.ini",
        "research/l02_q2/I1_DISPOSITION.md", "src/solveur/post/shell_nodal_frames.py",
        "scripts/development_autonomous.py", "scripts/development_autonomous_l01_windows.py",
        "scripts/ci_windows_job_synthetic.py",
    ]
    snapshots = {}
    for name in files:
        dest = snapshot / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(REPO / name, dest)
        snapshots["frozen/" + name] = sha(dest)
    for name in ("oracle.py", "evidence.py", "preflight.py", "post.py",
                 "reconstruction.py", "crosscheck.py", "test_native.py", "contract.json",
                 "replay.py", "verify_archive.py", "micro.py"):
        relative = f"research/l02_b1/{name}"
        dest = snapshot / relative
        dest.parent.mkdir(parents=True, exist_ok=True)
        pristine = git("show", f"{contract['b1_scientific']}:{relative}")
        require(pristine == (REPO / relative).read_bytes(), f"B1 reference changed: {name}")
        dest.write_bytes(pristine)
        snapshots["frozen/" + relative] = sha(dest)
    for name in ("model.json", "preflight.npz", "preflight.json", "i1.json", "wheel-inventory.json", "analytical.json"):
        snapshots[name] = sha(ROOT / name)
    write(ROOT / "freeze.json", dict(
        utc=iso(), head=git("rev-parse", "HEAD").decode().strip(), wheel=contract["wheel_sha256"],
        loaded_model=read(ROOT / "preflight.json")["candidate"]["loaded_sha256"],
        source_sha256=snapshots, nodeid=NODE, maximum_attempts=1, job_seconds=120,
        wheel_path="qf_solver-0.3.0-py3-none-any.whl",
        documentary_receipts={name: sha(ROOT / "jobs" / name / "receipt.json") for name in ("i1", "preflight")},
    ))


def invoke(contract, reason):
    require(not any(os.environ.get(key, "").lower() not in ("", "0", "false") for key in GUARDS),
            "an upstream execution guard is active")
    require(psutil.virtual_memory().available >= 5 * 2**30, "insufficient available physical memory for E1")
    manifest = read(ROOT / "freeze.json")
    require(manifest["nodeid"] == NODE and manifest["maximum_attempts"] == 1, "wrong registration")
    require(manifest["head"] == git("rev-parse", "HEAD").decode().strip(), "worktree revision changed")
    for path, digest in manifest["source_sha256"].items():
        require(sha(ROOT / path) == digest, f"source/input changed: {path}")
    for path in ("scripts/development_autonomous.py", "scripts/development_autonomous_l01_windows.py",
                 "scripts/ci_windows_job_synthetic.py"):
        require(sha(REPO / path) == manifest["source_sha256"]["frozen/" + path], "live supervisor drift")
    require(sha(ROOT / manifest["wheel_path"]) == contract["wheel_sha256"], "wheel drift")
    for proc in psutil.process_iter(("pid", "cmdline")):
        try:
            cmd = " ".join(proc.info["cmdline"] or ()).lower()
            parallel = any(s in cmd for s in ("l02_b3c", "l02-b3c", "l02_b4a", "l02-b4a"))
            require(not (parallel and ("test_native.py::" in cmd or "native.py::test_state" in cmd
                                       or ("pytest" in cmd and "::test_" in cmd))),
                    "another local L02 mechanical job is active")
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            continue
    (ROOT / "state").mkdir(exist_ok=True)
    # Exclusive durable token. A timeout, refusal or failure consumes it as well.
    write(ROOT / "state" / "reservation.json", dict(
        utc=iso(), reason=reason, nodeid=NODE, worktree_id="l02-q2", attempt=1,
        freeze_sha256=sha(ROOT / "freeze.json"), wheel=manifest["wheel"],
        loaded_model=manifest["loaded_model"], available_before_bytes=psutil.virtual_memory().available,
    ))
    snapshot = ROOT / "frozen"
    frozen = snapshot / "research/l02_q2"
    pytest_entry = frozen / "test_e1.py"
    # Execute pytest from the frozen source root for exact nodeid collection.
    receipt = job("e1", pytest_entry, [ROOT], 120, 4)
    require(receipt["stop_reason"] is None and (ROOT / "state" / "api.json").is_file(),
            "Native job incomplete. Reservation is retained. No retry.")
    return int(receipt["exit_code"])


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=("i1", "preflight", "freeze", "case", "post"))
    parser.add_argument("--worktree-id", choices=("l02-q2",), required=True)
    parser.add_argument("--nodeid")
    parser.add_argument("--reason")
    args = parser.parse_args(argv)
    contract = read(HERE / "contract.json")
    require(Path(sys.prefix).resolve() == (ROOT / "venv").resolve(), "wrong dedicated interpreter")
    require(Path(git("rev-parse", "--show-toplevel").decode().strip()).resolve() == REPO,
            "wrong worktree")
    require(git("rev-parse", "HEAD").decode().strip() == contract["target_git"], "wrong target")
    require(not git("diff", "--name-only", "HEAD", "--", "src", "pyproject.toml", "qualification"),
            "local product source changed")
    require(shutil.disk_usage(ROOT).free >= 2 * 2**30, "disk floor")
    if args.phase == "case":
        require(args.nodeid == NODE and args.reason and args.reason.strip(), "exact nodeid and reason required")
    else:
        require(args.nodeid is None and args.reason is None, "execution-only options")

    with (ROOT / "q2.lock").open("a+b") as lock:
        if lock.tell() == 0:
            lock.write(b"0")
            lock.flush()
        lock.seek(0)
        msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        try:
            if args.phase == "freeze":
                freeze(contract)
            elif args.phase == "case":
                return invoke(contract, args.reason)
            elif args.phase == "post":
                base = ROOT / "frozen/research/l02_q2"
                for name in ("measure", "countercheck"):
                    receipt = job(name, base / ("bench.py" if name == "measure" else "independent.py"),
                                  [name, ROOT], 90, 2)
                    require(receipt["exit_code"] == 0 and not receipt["stop_reason"], f"{name} incomplete")
            else:
                script = HERE / ("independent.py" if args.phase == "i1" else "bench.py")
                receipt = job(args.phase, script, [args.phase, ROOT], 825 if args.phase == "i1" else 70, 2)
                require(receipt["exit_code"] == 0 and not receipt["stop_reason"], "No native continuation")
        finally:
            lock.seek(0)
            msvcrt.locking(lock.fileno(), msvcrt.LK_UNLCK, 1)
    return 0
