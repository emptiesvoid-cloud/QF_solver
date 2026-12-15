"""Bounded Windows reader for the fixed, two-state B5a study."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import msvcrt
import os
from pathlib import Path
import shutil
import sys
import time

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
ROOT = REPO.parent
sys.path.insert(0, str(REPO/"scripts"))
from development_autonomous_l01_windows import run

SEAL = "6b18da2dcfc1eb9c715b04a11f433ecc494492217fa4860c22688021ecefc8df"


def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def write(path, data):
    with path.open("x", encoding="utf-8", newline="\n") as f:
        json.dump(data, f, sort_keys=True, indent=2, allow_nan=False)
        f.write("\n")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("name")
    parser.add_argument("phase", choices=["replay","audit","mechanics","projection","check","figures","verify"])
    args = parser.parse_args()
    assert args.name.replace("-","").isalnum()
    assert Path(sys.prefix).resolve() == (ROOT/"venv").resolve() and not sys.flags.optimize
    registration = HERE/"PREREGISTRATION.json"
    assert sha(registration) == SEAL
    manifest = json.loads(registration.read_bytes())
    for name, digest in manifest["sha256"].items():
        assert sha((ROOT if name.startswith("B5/") else HERE)/name) == digest
    historical = json.loads((ROOT/"B5/sources.json").read_bytes())
    for name in ("development_autonomous_l01_windows.py", "ci_windows_job_synthetic.py"):
        assert sha(REPO/"scripts"/name) == historical["frozen/scripts/"+name]
    start = datetime.fromisoformat(manifest["start"]).timestamp()
    elapsed = time.time() - start
    assert 0 < elapsed < 3500
    seconds = min(300,int(3595-elapsed))
    b5 = ROOT/"B5"
    output = ROOT/"output"
    output.mkdir(exist_ok=True)
    job = ROOT/"jobs"/args.name
    job.mkdir(parents=True)
    logs = job/"logs"
    tmp = job/"tmp"
    logs.mkdir()
    tmp.mkdir()
    script = HERE/(args.phase+".py")
    argv = [ROOT,output]
    if args.phase == "replay":
        script = b5/"replay.py"
        assert sha(script)==next(line.split()[0] for line in (b5/"SHA256SUMS").read_text().splitlines()
                                 if line.endswith("  replay.py"))
        argv = [b5/"L02-B5-public.zip",ROOT/"archive"]
    program = [sys.executable,"-I","-B",str(script),*map(str,argv)]
    env = {k:v for k,v in os.environ.items() if k.upper() not in ("PYTHONPATH","PYTHONHOME","VIRTUAL_ENV")}
    env.update(dict.fromkeys(("OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","BLIS_NUM_THREADS",
                              "OMP_NUM_THREADS","VECLIB_MAXIMUM_THREADS","GOTO_NUM_THREADS","NUMEXPR_NUM_THREADS"),"1"))
    env.update(TEMP=str(tmp),TMP=str(tmp),MPLBACKEND="Agg",MPLCONFIGDIR=str(tmp/"mpl"),
               QF_SOLVER_NO_NATIVE_EXECUTION="1")
    hashes = {p.name:sha(p) for p in HERE.glob("*.py")}
    write(job/"command.json",dict(utc=datetime.now(timezone.utc).isoformat(),name=args.name,
          phase=args.phase,seconds=seconds,threads=1,prior_wall_s=elapsed,source=hashes,
          script_sha256=sha(script),manifest_sha256=SEAL,job_limit=2**31))
    with (ROOT/"offline.lock").open("a+b") as lock:
        if lock.tell()==0:
            lock.write(b"0")
            lock.flush()
        lock.seek(0)
        msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
        try:
            result = run(program,cwd=ROOT,environment=env,output_dir=logs,disk_paths=[ROOT],
                         seconds=seconds,memory=2**31,processes=12,stream_limit=8*2**20,total_limit=16*2**20,
                         disk_floor=2**31,temporary_dirs=[tmp],temporary_limit=512*2**20,
                         archive_dirs=[output],archive_limit=2**30,rss_soft_limit=2**31)
        finally:
            lock.seek(0)
            msvcrt.locking(lock.fileno(),msvcrt.LK_UNLCK,1)
    result.update(utc=datetime.now(timezone.utc).isoformat(),wall_s=time.time()-start,
                  command=sha(job/"command.json"),logs={p.name:sha(p) for p in logs.glob("*.log")})
    write(job/"receipt.json",result)
    print(args.name,result["elapsed_seconds"],result["peak_job_commit_bytes"],result["active_processes_after"])
    assert result["job_commit_limit_bytes"]==2**31 and result["active_processes_after"]==0
    assert result["wall_s"]<3600 and not result["stop_reason"] and result["exit_code"]==0


if __name__=="__main__":
    main()
