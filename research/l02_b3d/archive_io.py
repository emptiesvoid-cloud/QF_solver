"""Public package, safe extraction, hash inventory and independent replay."""
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
from pathlib import Path, PurePosixPath

BASE=Path.cwd()
CODE=Path(__file__).resolve().parent
SCIENTIFIC=Path("source/public/research/l02_b3c")
EXCERPTS={"history/review.json","intake.json","clock.json","gate.json","gate-v1.json"}
DOCS={"algebra.py","common.py","history.py","intake.py","job.py","propagate.py","readback.py",
      "post_driver.py","operator_audit.py","deliver.py","archive_io.py","PROTOCOL.md","EXECUTION_MANIFEST.json"}

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def checksum(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest()

def encode(value):
    return (json.dumps(value,ensure_ascii=False,indent=2,sort_keys=True)+"\n").encode()

def entries(root):
    for k in ("archive.json","evidence.tar.xz","verify_archive.py"):
        yield "B3c/"+k,root/SCIENTIFIC/k
    for name in sorted(EXCERPTS):
        yield name,root/name
    for k in sorted(DOCS):
        yield "scripts/"+k,CODE/k
    for name in ("audits","solves","fields"):
        for p in (root/name).rglob("*"):
            if p.is_file(): yield p.relative_to(root).as_posix(),p
    for case in ("AC80","DAM80"):
        for n in ("check.json","operators.json"):
            name=f"check/{case}/{n}"
            yield name,root/name
    for d in (root/"jobs").iterdir():
        if d.name.startswith(("package","public-replay","owner","html")): continue
        for n in ("command.json","receipt.json","logs/stdout.log","logs/stderr.log"):
            yield f"jobs/{d.name}/{n}",d/n
    for p in (root/"delivery").iterdir():
        if p.suffix in (".csv",".json",".png"):
            yield "delivery/"+p.name,p

def public(name,raw):
    if Path(name).suffix in (".npz",".png",".xz",".py",".md"):
        return raw
    for suffix in ("qf_l02_b3d_20261215","qf_l02_b3c_20261215","Python313"):
        pattern=rb"(?i)\b[a-z]:[\\/]+"+suffix.encode()
        raw=re.sub(pattern,suffix.encode(),raw)
    for var in ("USERNAME","COMPUTERNAME"):
        val=os.environ.get(var,"").encode()
        if val:
            assert not re.search(rb"(?i)(?<![a-z0-9])"+re.escape(val)+rb"(?![a-z0-9])",raw),name
    assert not re.search(rb"(?i)\b[a-z]:[\\/]+[a-z0-9_]",raw),name
    assert not re.search(rb"(?:gh[pousr]_[a-zA-Z0-9]{28,}|github_pat_[a-zA-Z0-9_]{35,})",raw),name
    if name.endswith(".json"): json.loads(raw)
    return raw

def member(tar,name,raw):
    info=tarfile.TarInfo(name)
    info.mode=0o644
    info.size=len(raw)
    info.mtime=0
    tar.addfile(info,io.BytesIO(raw))

def package(root,destination):
    destination.mkdir(exist_ok=False)
    receipt={}
    path=destination/"evidence.tar.xz"
    idx={}
    with tarfile.open(path,"w:xz",preset=2,format=tarfile.PAX_FORMAT) as tar:
        for name,pathobj in sorted(entries(root)):
            assert name not in idx and pathobj.is_file() and not pathobj.is_symlink(),name
            raw=pathobj.read_bytes()
            data=public(name,raw)
            idx[name]=dict(size=len(data),sha256=sha(data),original=sha(raw))
            member(tar,name,data)
        inv=encode(dict(format="L02-B3d-public-v1",files=idx))
        member(tar,"SHA256.json",inv)
    receipt.update(sha256=checksum(path),bytes=path.stat().st_size,members=len(idx),inventory=sha(inv),
        aliases=[n for n,v in idx.items() if v["original"]!=v["sha256"]])
    assert receipt["bytes"]<100*2**20
    (destination/"archive.json").write_bytes(encode(receipt))
    print("B3d public proof",receipt["bytes"],receipt["sha256"],len(idx),len(receipt["aliases"]))

def unpack(path,out):
    info=json.loads(path.with_name("archive.json").read_bytes())
    assert checksum(path)==info["sha256"] and path.stat().st_size==info["bytes"]
    out.mkdir(exist_ok=False,parents=True)
    observed={}
    with tarfile.open(path,"r|xz") as a:
        for m in a:
            name=m.name
            rel=PurePosixPath(name)
            assert m.isfile() and rel.as_posix()==name and not rel.is_absolute() and ".." not in rel.parts
            assert name not in observed and "\\" not in name and ":" not in name and 0<=m.size<=100*2**20
            p=out.joinpath(*rel.parts)
            assert p.resolve().is_relative_to(out.resolve())
            p.parent.mkdir(parents=True,exist_ok=True)
            data=a.extractfile(m).read()
            assert len(data)==m.size
            with p.open("xb") as f:
                f.write(data)
            observed[name]=(len(data),sha(data))
    assert observed.pop("SHA256.json")[1]==info["inventory"]
    expected=json.loads((out/"SHA256.json").read_bytes())["files"]
    assert observed=={k:(v["size"],v["sha256"]) for k,v in expected.items()} and len(observed)==info["members"]
    inputs=json.loads((out/"gate.json").read_bytes())["inputs"]
    for key in ("intake.json","history/review.json","clock.json"):
        assert expected[key]["original"]==inputs[key]
    reg=json.loads((out/"gate.json").read_bytes())["sources"]
    assert all(checksum(out/"scripts"/p)==v for p,v in reg.items())
    print("Verified",len(observed),"B3d members",flush=True)

def replay(extracted,target):
    # The outcome archives are read-only. Build a fresh input tree for the check.
    target.mkdir(exist_ok=False,parents=True)
    subprocess.run([sys.executable,"-I","-B",str(extracted/"B3c/verify_archive.py"),
        str(extracted/"B3c/evidence.tar.xz"),str(target/"input")],cwd=target,check=True)
    for folder in ("solves","fields"):
        shutil.copytree(extracted/folder,target/folder)
    for script in ("readback.py","operator_audit.py"):
        cmd=[sys.executable,"-I","-B"]
        if script=="readback.py":
            cmd.extend([str(extracted/"scripts/post_driver.py"),script])
        else:
            cmd.append(str(extracted/"scripts"/script))
        subprocess.run(cmd,cwd=target,check=True)
    for tag in ("AC80","DAM80"):
        for n in ("check.json","operators.json"):
            left,right=[json.loads((root/"check"/tag/n).read_bytes()) for root in (extracted,target)]
            left.pop("seconds")
            right.pop("seconds")
            for key,expected in left.items():
                actual=right[key]
                if isinstance(expected,(int,float)) and not isinstance(expected,bool):
                    assert abs(actual-expected)<=1e-12*max(abs(expected),abs(actual),1e-200),(tag,n,key)
                else:
                    assert actual==expected,(tag,n,key)
    print("Public package reference reproduced, zero factorizations",flush=True)

if __name__=="__main__":
    mode,*args=sys.argv[1:]
    paths=[Path(v).resolve() for v in args]
    {"package":package,"unpack":unpack,"replay":replay}[mode](*paths)
