"""Offline replay of a freshly extracted B5a public ZIP. Does not call a solver."""
from pathlib import Path
import hashlib
import json
import os
import sys
import time

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
B5=ROOT/"B5"
START=time.monotonic()

def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest()

def validate():
    if sys.flags.optimize:
        raise RuntimeError("Enable assertions")
    index=json.loads((ROOT/"INDEX.json").read_bytes())
    for name,expected in index.items():
        p=(ROOT/name).resolve()
        assert p.is_relative_to(ROOT) and digest(p)==expected,name
    assert digest(HERE/"PREREGISTRATION.json")=="6b18da2dcfc1eb9c715b04a11f433ecc494492217fa4860c22688021ecefc8df"
    for name,expected in json.loads((HERE/"PREREGISTRATION.json").read_bytes())["sha256"].items():
        assert digest((ROOT if name.startswith("B5/") else HERE)/name)==expected
    frozen=json.loads((B5/"sources.json").read_bytes())
    for name in ("development_autonomous_l01_windows.py","ci_windows_job_synthetic.py"):
        assert digest(ROOT/"supervisor"/name)==frozen["frozen/scripts/"+name]
    print("Validated files",len(index))

def replay():
    import msvcrt
    import numpy as np
    sys.path.insert(0,str(ROOT/"supervisor"))
    from development_autonomous_l01_windows import run
    assert sys.prefix!=sys.base_prefix
    assert not (ROOT/"archive").exists()
    output=ROOT/"output"
    output.mkdir()
    with (ROOT/"offline.lock").open("xb") as lock:
        lock.write(b"0")
        lock.flush()
        lock.seek(0)
        msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
        for name in ("replay","audit","mechanics","projection","verify","check","figures"):
            path=ROOT/"jobs"/name
            logs=path/"logs"
            tmp=path/"tmp"
            logs.mkdir(parents=True)
            tmp.mkdir()
            env={k:v for k,v in os.environ.items() if k.upper() not in ("PYTHONPATH","PYTHONHOME","VIRTUAL_ENV")}
            env.update(dict.fromkeys(("OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","BLIS_NUM_THREADS",
                 "OMP_NUM_THREADS","VECLIB_MAXIMUM_THREADS","GOTO_NUM_THREADS","NUMEXPR_NUM_THREADS"),"1"))
            env.update(TEMP=str(tmp),TMP=str(tmp),MPLBACKEND="Agg",MPLCONFIGDIR=str(tmp/"mpl"),
                       QF_SOLVER_NO_NATIVE_EXECUTION="1")
            args=[B5/"replay.py",B5/"L02-B5-public.zip",ROOT/"archive"] if name=="replay" else [
                   HERE/(name+".py"),ROOT,output]
            remaining=int(300-(time.monotonic()-START))
            assert remaining>1
            r=run([sys.executable,"-I","-B",*map(str,args)],cwd=ROOT,environment=env,
                  output_dir=logs,disk_paths=[ROOT],seconds=remaining,memory=2**31,processes=12,
                  stream_limit=8*2**20,total_limit=16*2**20,disk_floor=2**31,
                  temporary_dirs=[tmp],temporary_limit=512*2**20,archive_dirs=[output],
                  archive_limit=2**30,rss_soft_limit=2**31)
            (path/"receipt.json").write_text(json.dumps(r,indent=2)+"\n",encoding="utf-8",newline="\n")
            print(name,r["elapsed_seconds"],r["peak_job_commit_bytes"],r["active_processes_after"])
            assert r["job_commit_limit_bytes"]==2**31 and r["active_processes_after"]==0
            assert not r["stop_reason"] and r["exit_code"]==0
    compared={}
    for p in sorted(output.rglob("*")):
        if p.is_dir():
            continue
        rel=p.relative_to(output).as_posix()
        if p.suffix==".npz":
            with np.load(ROOT/"arrays"/rel) as a,np.load(p) as b:
                assert a.files==b.files and all(np.array_equal(a[k],b[k]) for k in a.files),rel
            compared[rel]="identical arrays"
        elif p.suffix==".png":
            compared[rel]="identical bytes" if digest(p)==digest(HERE/rel) else "rendering differs"
        else:
            assert digest(p)==digest(HERE/rel),rel
            compared[rel]="identical bytes"
    (ROOT/"comparison.json").write_text(json.dumps(compared,indent=2)+"\n",encoding="utf-8",newline="\n")
    print("Compared",len(compared),"files in",time.monotonic()-START,"s")

if __name__=="__main__":
    validate()
    if sys.argv[1:]==["--replay"]:
        replay()
    elif sys.argv[1:]:
        raise SystemExit("Use no argument to validate, or --replay to read the archived states")
