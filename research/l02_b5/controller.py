"""Local exact L02-B5 registration and Windows Job supervision."""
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
DATA = ROOT / "campaign"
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
    cwd = ROOT
    if name.startswith("B5-"):
        cwd = DATA / "frozen"
        isolated["B5_RESERVATION"] = str(DATA / name / "reservation.json")
        cmd = [sys.executable, "-I", "-B", "-m", "pytest", "-c", str(script.parent/"pytest.ini"),
               "--rootdir", str(cwd), "--junitxml", str(DATA/name/"junit.xml"), "-q", args[0]]
    record = dict(utc=iso(), job=name, script=script.name, argument_names=[
        Path(str(a)).name if Path(str(a)).is_absolute() else str(a) for a in args
    ], seconds=seconds, commit_limit=gib * 2**30, threads=controls,
                  script_sha256=sha(script))
    write(dest / "command.json", record)
    try:
        receipt = run(
            cmd, cwd=cwd, environment=isolated, output_dir=logs,
            disk_paths=[ROOT, REPO], seconds=seconds, memory=gib * 2**30, processes=48,
            stream_limit=8 * 2**20, total_limit=16 * 2**20, disk_floor=2 * 2**30,
            temporary_dirs=[tmp], temporary_limit=512 * 2**20,
            archive_dirs=[DATA / name] if name.startswith("B5-") else [],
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
    pre = read(DATA/"preflight.json")
    require(pre["admissible"] and len(pre["cases"])==2,"preflight")
    for name in ("probe","preflight1"):
        receipt = read(ROOT/"jobs"/name/"receipt.json")
        require(receipt["exit_code"]==0 and not receipt["stop_reason"],"preflight receipt")
    require(read(ROOT/"jobs/probe/command.json")["script_sha256"]==sha(HERE/"probe.py"),"probe drift")
    require(read(ROOT/"jobs/preflight1/command.json")["script_sha256"]==sha(HERE/"preflight.py"),"geometry drift")
    sources = {}
    files = list(HERE.glob("*.py"))+[HERE/name for name in
             ("contract.json","REFERENCES.md","pytest.ini","requirements-windows.txt")]
    files += [REPO/"scripts"/name for name in ("development_autonomous.py",
              "development_autonomous_l01_windows.py","ci_windows_job_synthetic.py")]
    for src in files:
        dest = DATA/"frozen"/src.relative_to(REPO)
        dest.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(src,dest)
        sources[dest.relative_to(DATA).as_posix()] = sha(dest)
    for path in [DATA/"probe.json",DATA/"preflight.json",*sorted((DATA/"models").glob("*/*"))]:
        sources[path.relative_to(DATA).as_posix()] = sha(path)
    write(DATA/"sources.json",sources)
    write(DATA/"manifest.json",dict(utc=iso(),baseline=contract["baseline"],git=contract["target_git"],
        wheel=contract["wheel_sha256"],limits=contract["limits"],cases=pre["cases"],
        source_sha256=sha(DATA/"sources.json"),contract_sha256=sha(HERE/"contract.json"),
        inventory_members_sha256=hashlib.sha256(json.dumps(read(DATA/"inventory.json")["members"],
                                          sort_keys=True).encode()).hexdigest()))
    print("B5 manifest",sha(DATA/"manifest.json"))


def execute(contract,args):
    manifest = read(DATA/"manifest.json")
    require(sha(HERE/"contract.json")==manifest["contract_sha256"],"contract drift")
    require(sha(DATA/"sources.json")==manifest["source_sha256"],"source index")
    for path,digest in read(DATA/"sources.json").items():
        require(sha(DATA/path)==digest,"seal failure "+path)
        if path.startswith("frozen/"):
            require(sha(REPO/path[7:])==digest,"live source drift "+path)
    require(manifest["inventory_members_sha256"]==hashlib.sha256(json.dumps(
            read(DATA/"inventory.json")["members"],sort_keys=True).encode()).hexdigest(),"product drift")
    require(sha(ROOT/"setup/dist/qf_solver-0.3.0-py3-none-any.whl")==manifest["wheel"],"wheel")
    require(not any(os.environ.get(k,"").lower() not in ("","0","false") for k in GUARDS),"upstream guard")
    require(psutil.virtual_memory().available>=5*2**30 and shutil.disk_usage(ROOT).free>=3*2**30,"resources")
    for proc in psutil.process_iter(("pid","cmdline")):
        try:
            cmd = " ".join(proc.info["cmdline"] or ()).lower()
            parallel = any(s in cmd for s in ("l02_b3c","l02-b3c","l02_b4a","l02-b4a"))
            require(not (parallel and ("::test_" in cmd or "test_native.py" in cmd)),"parallel native job")
        except (psutil.NoSuchProcess,psutil.AccessDenied):
            continue
    case, = [c for c in manifest["cases"] if c["nodeid"]==args.nodeid]
    key = case["id"]
    if key=="B5-N2":
        require(read(DATA/"B5-N1/metrics.json")["continue_allowed"],"mechanical stop")
        for task in ("B5-N1","measure-N1"):
            r = read(ROOT/"jobs"/task/"receipt.json")
            require(r["exit_code"]==0 and not r["stop_reason"] and not r["active_processes_after"],"N1 incomplete")
    folder = DATA/key
    folder.mkdir(exist_ok=False)
    write(folder/"reservation.json",dict(id=key,nodeid=args.nodeid,worktree_id=args.worktree_id,
          manifest=sha(DATA/"manifest.json"),attempt=1,reason=args.reason,utc=iso(),
          wheel=manifest["wheel"],available_bytes=psutil.virtual_memory().available))
    receipt = job(key,DATA/"frozen/research/l02_b5/test_native.py",[args.nodeid],180,4)
    require(receipt["exit_code"]==0 and not receipt["stop_reason"],"Native call stopped. No retry.")
    return 0


def main(argv):
    parser = argparse.ArgumentParser()
    parser.add_argument("phase",choices=["freeze","case"])
    parser.add_argument("--worktree-id",required=True,choices=["l02-b5"])
    parser.add_argument("--nodeid")
    parser.add_argument("--reason")
    args = parser.parse_args(argv)
    contract = read(HERE/"contract.json")
    elapsed = time.time()-datetime.fromisoformat(contract["start_utc"]).timestamp()
    require(0<=elapsed<3600-190,"cumulative budget")
    require(Path(sys.prefix).resolve()==(ROOT/"venv").resolve(),"dedicated venv")
    require(Path(git("rev-parse","--show-toplevel").decode().strip()).resolve()==REPO,"worktree")
    require(git("rev-parse","HEAD").decode().strip()==contract["target_git"],"baseline")
    require(not git("diff","--name-only","HEAD","--","src","pyproject.toml","qualification"),"product")
    with (ROOT/"campaign.lock").open("a+b") as lock:
        if not lock.tell():
            lock.write(b"0")
            lock.flush()
        lock.seek(0)
        msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
        try:
            if args.phase=="freeze":
                freeze(contract)
                return 0
            require(args.nodeid and args.reason and args.reason.strip(),"exact nodeid and reason")
            return execute(contract,args)
        finally:
            lock.seek(0)
            msvcrt.locking(lock.fileno(),msvcrt.LK_UNLCK,1)
