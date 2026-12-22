"""Write deterministic public and Owner ZIPs from the fixed campaign. No product installation."""

import hashlib
import json
from pathlib import Path
import shutil
import sys
import zipfile

sys.path.insert(0, str(Path(__file__).parent))
from publish import HERE, read, sha

home, out = map(Path, sys.argv[1:3])
files = {}


def add(f):
    name = f.relative_to(home).as_posix()
    assert name not in files
    files[name] = f


def tree(root):
    for f in root.rglob("*"):
        if f.is_file() and "__pycache__" not in f.parts and f.suffix not in (".pyc", ".pyo"):
            add(f)


def archive(name):
    path = out / ("L02-B4d-" + name + ".zip")
    manifest = {}
    with zipfile.ZipFile(path, "x") as z:
        for key, f in sorted(files.items()):
            manifest[key] = {"bytes": f.stat().st_size, "sha256": sha(f)}
            item = zipfile.ZipInfo(key, (2026, 12, 15, 0, 0, 0))
            item.create_system = 3
            item.external_attr = 0o100644 << 16
            item.compress_type = (
                zipfile.ZIP_STORED if f.suffix in (".whl", ".zip", ".npz", ".png") else zipfile.ZIP_DEFLATED
            )
            with z.open(item, "w") as w, f.open("rb") as stream:
                shutil.copyfileobj(stream, w, length=1024**2)
        item = zipfile.ZipInfo("SHA256.json", (2026, 12, 15, 0, 0, 0))
        item.create_system = 3
        item.external_attr = 0o100644 << 16
        z.writestr(item, json.dumps(manifest, sort_keys=True, indent=2) + "\n")
    with zipfile.ZipFile(path) as z:
        assert json.loads(z.read("SHA256.json")) == manifest and len(z.namelist()) == 1 + len(manifest)
        for key, rec in manifest.items():
            assert z.getinfo(key).file_size == rec["bytes"]
            with z.open(key) as stream:
                assert hashlib.file_digest(stream, "sha256").hexdigest() == rec["sha256"]
    print(path.name, len(files), path.stat().st_size, sha(path), flush=True)


for rel in (
    "inputs",
    "study",
    "spectral",
    "b4c",
    "checkdata",
    "spectrum",
    "analysis",
    "review",
    "figures-proof",
    "figures-localize",
    "figures-doublet",
    "figures",
):
    tree(home / rel)
for f in home.glob("LU*.lock.json"):
    add(f)
for f in HERE.rglob("*"):
    if (
        f.is_file()
        and "__pycache__" not in f.parts
        and f.name not in ("SHA256SUMS", "DELIVERY.json", "L02-B4d-public.zip")
    ):
        add(f)
for record in read(HERE / "RECEIPTS.json")["jobs"]:
    job = home / "jobs" / record["receipt"]["label"]
    for f in (job / "command.json", job / "receipt.json", *sorted((job / "logs").glob("*.log"))):
        add(f)
for key, digest in read(HERE / "freeze.json")["files"].items():
    assert sha(home / key) == digest
    assert key in files or key.startswith("objects/")
archive("public")
for name, digest in read(HERE / "execution.json")["sha"].items():
    assert sha(home / "objects" / (name + (".whl" if name in ("new", "old") else ".zip"))) == digest
for rel in ("objects",):
    tree(home / rel)
archive("full")
