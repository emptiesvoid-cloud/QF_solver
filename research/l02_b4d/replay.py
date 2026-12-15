"""Validate and independently re-read an archived B4d bundle in a fresh directory, without a solver."""

from pathlib import Path, PurePosixPath
import json
import hashlib
import os
import shutil
import subprocess
import sys
import zipfile

source, dest = map(Path, sys.argv[1:3])
assert __debug__ and sys.flags.dont_write_bytecode
path = source if source.is_file() else source / "package/L02-B4d-public.zip"
dest.mkdir(exist_ok=True)
assert not any(dest.iterdir())
here = Path(__file__).resolve().parent
local = here / "review.py"
with zipfile.ZipFile(path) as z:
    manifest = json.loads(z.read("SHA256.json"))
    assert len(z.namelist()) == len(manifest) + 1 and set(z.namelist()) == set(manifest) | {"SHA256.json"}
    for name, info in manifest.items():
        key = PurePosixPath(name)
        assert not key.is_absolute() and ".." not in key.parts and ":" not in name and "\\" not in name
        assert z.getinfo(name).file_size == info["bytes"]
        with z.open(name) as f:
            assert hashlib.file_digest(f, "sha256").hexdigest() == info["sha256"], name
        if key.parts[0] in ("inputs", "study", "spectrum", "analysis", "checkdata", "review"):
            p = dest / name
            assert p.resolve().is_relative_to(dest.resolve())
            p.parent.mkdir(parents=True, exist_ok=True)
            with p.open("xb") as w, z.open(name) as f:
                shutil.copyfileobj(f, w)
    assert z.read("repo/research/l02_b4d/review.py") == local.read_bytes()
    freeze = json.loads(z.read("repo/research/l02_b4d/freeze.json"))
    for name, digest in freeze["files"].items():
        if not name.startswith("objects/"):
            assert manifest[name]["sha256"] == digest
review = dest / "rechecked"
review.mkdir()
env = os.environ.copy()
for key in (
    "OPENBLAS_NUM_THREADS",
    "MKL_NUM_THREADS",
    "OMP_NUM_THREADS",
    "BLIS_NUM_THREADS",
    "NUMEXPR_NUM_THREADS",
    "GOTO_NUM_THREADS",
    "VECLIB_MAXIMUM_THREADS",
):
    env[key] = "1"
subprocess.run(
    [sys.executable, "-I", "-B", str(local), str(dest.resolve()), str(review.resolve())], env=env, check=True
)
r = review / "review.json"
assert json.loads(r.read_bytes())["passed"]
identical = r.read_bytes() == (dest / "review/review.json").read_bytes()
print("ZIP verified", len(manifest), "members. Independent decision PASS. Byte-identical readback", identical)
