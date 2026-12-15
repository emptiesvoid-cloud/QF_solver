"""Collect primary evidence and link redacted machine metadata to raw digests."""
import hashlib
import json
from pathlib import Path
import platform
import shutil
import zipfile

HERE = Path(__file__).resolve().parent
base = HERE.parents[2]
campaign = base/"campaign"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def dump(data):
    return (json.dumps(data,indent=2,sort_keys=True,ensure_ascii=False)+"\n").encode()


def read(path):
    return json.loads(path.read_bytes())


def main():
    for name in ("manifest.json","sources.json","preflight.json","probe.json","independent.json"):
        shutil.copyfile(campaign/name,HERE/name)
    jobs = {p.parent.name:read(p) for p in (base/"jobs").glob("*/receipt.json")}
    (HERE/"jobs.json").write_bytes(dump(jobs))
    parts = [p for p in campaign.rglob("*") if p.is_file()]
    parts += [p for p in (base/"setup").rglob("*") if p.is_file()]
    parts += [p for p in (base/"jobs").rglob("*") if p.is_file() and "tmp" not in p.relative_to(base).parts]
    index = {}
    redactions = {}
    path = HERE/"L02-B5-public.zip"
    with zipfile.ZipFile(path,"x",compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        def add(key,content):
            assert key not in index
            info = zipfile.ZipInfo(key,(2026,1,1,0,0,0))
            z.writestr(info,content,compress_type=zipfile.ZIP_DEFLATED,compresslevel=6)
            index[key]=digest(content)
        for p in sorted(parts):
            key = p.relative_to(base).as_posix()
            raw = p.read_bytes()
            data = raw
            if p.name in ("inventory.json","imports.json","junit.xml","stdout.log","stderr.log"):
                for value in (str(base).replace(chr(92),chr(92)*2),str(base),base.as_posix()):
                    data=data.replace(value.encode(),b"<B5_ROOT>")
                data=data.replace(platform.node().encode(),b"LOCAL-HOST")
            if raw!=data:
                redactions[key]=dict(original=digest(raw),public=digest(data))
            assert base.name.encode() not in data and platform.node().encode() not in data,key
            add(key,data)
        for name in ("publish.py","package.py","replay.py"):
            add("tools/"+name,(HERE/name).read_bytes())
        add("REDACTIONS.json",dump(redactions))
        z.writestr("INDEX.json",dump(index))
    print(len(index),path.stat().st_size,digest(path.read_bytes()))


if __name__=="__main__":
    main()
