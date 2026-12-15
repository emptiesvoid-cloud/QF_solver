"""Verify the sealed archive and recompute from sparse states. No FEM entry point."""
from pathlib import Path
import hashlib
import json
import os
import subprocess
import sys
import zipfile


def digest(b):
    return hashlib.sha256(b).hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def replay(archive,dest):
    dest.mkdir(parents=True,exist_ok=False)
    with zipfile.ZipFile(archive) as z:
        index = json.loads(z.read("INDEX.json"))
        assert len(z.namelist())==len(index)+1 and set(z.namelist())==set(index)|{"INDEX.json"}
        for k,h in index.items():
            path = (dest/k).resolve()
            assert path.is_relative_to(dest)
            data = z.read(k)
            assert digest(data)==h,k
            path.parent.mkdir(parents=True,exist_ok=True)
            path.write_bytes(data)
    root = dest/"campaign"
    manifest = read(root/"manifest.json")
    assert digest((root/"sources.json").read_bytes())==manifest["source_sha256"]
    for k,h in read(root/"sources.json").items():
        assert digest((root/k).read_bytes())==h
    assert digest(next((dest/"setup/dist").glob("*.whl")).read_bytes())==manifest["wheel"]
    src = root/"frozen/research/l02_b5"
    env = dict(os.environ,OPENBLAS_NUM_THREADS="1",MKL_NUM_THREADS="1",OMP_NUM_THREADS="1")
    def run(script,*args):
        subprocess.run([sys.executable,"-I","-B",src/script,root,*args],check=True,env=env)
    for case in manifest["cases"]:
        key = case["id"]
        path = root/key
        assert read(path/"reservation.json")["manifest"]==digest((root/"manifest.json").read_bytes())
        assert read(path/"started.json")["public_calls"]==1
        assert read(path/"observation.json")["reductions"]==read(path/"observation.json")["audits"]==1
        out = dest/"recomputed"/key
        out.mkdir(parents=True)
        run("measure.py",key,out)
        for name in ("metrics.json","nodes.csv","centers.csv","strips.csv"):
            assert (out/name).read_bytes()==(path/name).read_bytes(),(key,name)
    run("independent.py",dest/"checked.json")
    assert read(dest/"checked.json")==read(root/"independent.json")
    report = dict(archive_sha256=digest(archive.read_bytes()),members=len(index),levels=2,
                  metrics_and_csv_identical=True,independent_identical=True,new_global_solves=0)
    (dest/"replay.json").write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8",newline="\n")
    print(report)


if __name__=="__main__":
    replay(Path(sys.argv[1]),Path(sys.argv[2]).resolve())
