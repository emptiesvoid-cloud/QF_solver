"""Constrained offline reader. Only the listed entry points can be invoked."""
from datetime import datetime, timezone
from pathlib import Path
import hashlib
import json
import msvcrt
import os
import sys
import time

HERE = Path(__file__).resolve().parent
PUBLIC = HERE.name == "study"
ROOT = HERE.parent if PUBLIC else HERE.parents[2]
SCRIPTS = ROOT/"supervisor" if PUBLIC else ROOT/"repo/scripts"
STAGES = ("prepare", "oracle", "independent", "native", "review", "illustrate")
START = datetime.fromisoformat("2026-12-15T15:48:53+00:00").timestamp()
LIMIT = 2**31
JOB_HASHES = {"development_autonomous_l01_windows.py":"b87e9acfdc96fe808cc0ed80214e64dc73db318afa1d3a064bfe688f4a3ec1f1",
              "ci_windows_job_synthetic.py":"d4a4366efa60b711e80e58ee885ed5f73e3630325213bb9736e03ec398702584"}

def sha(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest()

def save(path,data):
    with path.open("x",encoding="utf-8",newline="\n") as f:
        json.dump(data,f,indent=2,sort_keys=True,allow_nan=False)
        f.write("\n")

def verify_seal(stage):
    if stage=="prepare":
        return None
    p=HERE/"FREEZE.json"
    h=sha(p)
    assert h==(HERE/"FREEZE.sha256").read_text().split()[0]
    for k,v in json.loads(p.read_bytes())["files"].items():
        assert sha(HERE/k)==v,k
    if stage in ("native","independent","review","illustrate"):
        assert sha(ROOT/"output/ORACLE.json")==json.loads((HERE/"ORACLE_SEAL.json").read_bytes())["sha256"]
        assert sha(ROOT/"output/ANALYTIC.npz")==json.loads((ROOT/"output/ORACLE.json").read_bytes())["analytic_sha256"]
    if stage in ('native','review','illustrate'):
        assert sha(ROOT/'output/SECOND.json')==json.loads((HERE/'SECOND_SEAL.json').read_bytes())['sha256']
        assert sha(ROOT/"output/INDEPENDENT.npz")==json.loads((ROOT/"output/SECOND.json").read_bytes())["independent_sha256"]
        for k,v in json.loads((HERE/"READER_SEAL.json").read_bytes())["files"].items():
            assert sha(HERE/k)==v,k
    return h

def job(name,stage):
    assert name.replace("-","").isalnum() and stage in STAGES
    assert all(sha(SCRIPTS/k)==v for k,v in JOB_HASHES.items())
    sys.path.insert(0,str(SCRIPTS))
    from development_autonomous_l01_windows import run
    h=verify_seal(stage)
    directory=ROOT/"jobs"/name
    directory.mkdir(parents=True,exist_ok=False)
    logs=directory/"logs"
    tmp=directory/"tmp"
    logs.mkdir()
    tmp.mkdir()
    out=ROOT/"output"
    out.mkdir(exist_ok=True)
    env={k:v for k,v in os.environ.items() if k.upper() not in ("PYTHONPATH","PYTHONHOME","VIRTUAL_ENV")}
    env.update(dict.fromkeys(("OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","BLIS_NUM_THREADS",
        "OMP_NUM_THREADS","VECLIB_MAXIMUM_THREADS","GOTO_NUM_THREADS","NUMEXPR_NUM_THREADS"),"1"))
    env.update(TEMP=str(tmp),TMP=str(tmp),MPLBACKEND="Agg",MPLCONFIGDIR=str(tmp/"mpl"),
               PYTHONUTF8="1",QF_SOLVER_NO_NATIVE_EXECUTION="1")
    previous=sum(json.loads(p.read_bytes())["elapsed_seconds"] for p in (ROOT/"jobs").glob("*/receipt.json"))
    elapsed=time.time()-START
    assert previous<1790
    seconds=min(120,int(1795-previous))
    command=[sys.executable,"-I","-B",str(HERE/(stage+".py")),str(ROOT),str(out)]
    save(directory/"command.json",dict(utc=datetime.now(timezone.utc).isoformat(),name=name,stage=stage,
        previous_seconds=previous,elapsed_s=elapsed,time_limit=seconds,job_commit_limit=LIMIT,blas_threads=1,
        seal=h,supervisor=JOB_HASHES,source={p.name:sha(p) for p in HERE.glob("*.py")}))
    with (ROOT/"b5c.lock").open("a+b") as lock:
        if not lock.tell():
            lock.write(b"0")
            lock.flush()
        lock.seek(0)
        msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
        try:
            r=run(command,cwd=ROOT,environment=env,output_dir=logs,disk_paths=[ROOT],
                seconds=seconds,memory=LIMIT,processes=8,stream_limit=8*2**20,total_limit=16*2**20,
                disk_floor=2**31,temporary_dirs=[tmp],temporary_limit=512*2**20,
                archive_dirs=[out],archive_limit=2**30,rss_soft_limit=LIMIT)
        finally:
            lock.seek(0)
            msvcrt.locking(lock.fileno(),msvcrt.LK_UNLCK,1)
    r.update(utc=datetime.now(timezone.utc).isoformat(),wall_s=time.time()-START,
             command=sha(directory/"command.json"),logs={p.name:sha(p) for p in logs.glob("*.log")})
    save(directory/"receipt.json",r)
    print(name,r["elapsed_seconds"],r["peak_job_commit_bytes"],r["active_processes_after"],flush=True)
    assert r["job_commit_limit_bytes"]==LIMIT and r["active_processes_after"]==0
    assert previous+r["elapsed_seconds"]<1800
    assert not r["stop_reason"] and r["exit_code"]==0

if __name__=="__main__":
    if sys.flags.optimize or sys.prefix==sys.base_prefix:
        raise RuntimeError("Use an isolated virtual environment with assertions")
    if PUBLIC:
        START=time.time()
        assert sys.argv[1:] in ([],["--replay"])
        idx=json.loads((ROOT/"INDEX.json").read_bytes())
        for key,h in idx.items():
            assert (ROOT/key).resolve().is_relative_to(ROOT) and sha(ROOT/key)==h,key
        print("Verified",len(idx),"entries")
        if sys.argv[1:]:
            os.environ.update(dict.fromkeys(("OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","OMP_NUM_THREADS","BLIS_NUM_THREADS"),"1"))
            assert not (ROOT/"jobs").exists() and not (ROOT/"output").exists()
            for s in STAGES[1:]:
                job(s,s)
            import numpy as np
            comparison={}
            for p in sorted((ROOT/"output").rglob("*")):
                if not p.is_file():
                    continue
                name=p.relative_to(ROOT/"output").as_posix()
                check=HERE/name
                if p.suffix==".npz":
                    with np.load(p) as x,np.load(check) as y:
                        assert x.files==y.files and all(np.array_equal(x[k],y[k]) for k in x.files),name
                    comparison[name]="identical arrays"
                elif p.suffix in (".png",".html"):
                    comparison[name]="identical bytes" if sha(p)==sha(check) else "different rendering"
                else:
                    assert sha(p)==sha(check),name
                    comparison[name]="identical bytes"
            save(ROOT/"comparison.json",comparison)
            print("Compared",len(comparison),"outputs")
    else:
        assert Path(sys.prefix).resolve()==(ROOT/"venv").resolve()
        job(*sys.argv[1:])
