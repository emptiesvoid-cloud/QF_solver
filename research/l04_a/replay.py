"""Validate and independently re-read an archived L04-A bundle in a fresh directory, without a solver."""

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
path = source if source.is_file() else source / "package/L04-A-public.zip"
dest.mkdir(exist_ok=True)
assert not any(dest.iterdir())
here = Path(__file__).resolve().parent
stages = ("history", "local", "second", "review", "sensitivity", "summarize")
with zipfile.ZipFile(path) as z:
    manifest = json.loads(z.read("SHA256.json"))
    assert len(z.namelist()) == len(manifest) + 1 and set(z.namelist()) == set(manifest) | {"SHA256.json"}
    for name, info in manifest.items():
        key = PurePosixPath(name)
        assert not key.is_absolute() and ".." not in key.parts and ":" not in name and "\\" not in name
        assert z.getinfo(name).file_size == info["bytes"]
        with z.open(name) as f:
            assert hashlib.file_digest(f, "sha256").hexdigest() == info["sha256"], name
        if key.parts[0] in ("audit", "inputs"):
            p = dest / name
            assert p.resolve().is_relative_to(dest.resolve())
            p.parent.mkdir(parents=True, exist_ok=True)
            with p.open("xb") as w, z.open(name) as f:
                shutil.copyfileobj(f, w)
    for stage in stages:
        assert z.read("repo/research/l04_a/" + stage + ".py") == (here / (stage + ".py")).read_bytes()
    freeze = json.loads(z.read("repo/research/l04_a/freeze.json"))
    for name, digest in freeze["files"].items():
        assert manifest[name]["sha256"] == digest
# Populate the isolated source tree only with the pinned Python files of the verified git base.
repo = here.parents[1]
src = json.loads((dest / "audit/SOURCE_INVENTORY.json").read_bytes())
for name, digest in src.items():
    f = repo / "src" / name
    data = f.read_bytes().replace(b"\r\n", b"\n")
    assert hashlib.sha256(data).hexdigest() == digest, name
    target = dest / "repo/src" / name
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(data)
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
checked = []
with zipfile.ZipFile(path) as z:
    for stage in stages:
        output = dest / stage
        output.mkdir()
        result = subprocess.run(
            [sys.executable, "-I", "-B", str(here / (stage + ".py")), str(dest.resolve()), str(output.resolve())],
            env=env,
            capture_output=True,
        )
        if stage == "review":
            assert result.returncode == 1 and result.stderr.rstrip().endswith(b"AssertionError")
            print("review count discrepancy reproduced (expected exit 1)")
        else:
            assert result.returncode == 0, result.stderr[-1500:]
        names = sorted(k for k in manifest if k.startswith(stage + "/"))
        assert names == sorted(p.relative_to(dest).as_posix() for p in output.iterdir())
        for name in names:
            ref = z.read(name)
            got = (dest / name).read_bytes()
            if name.endswith(".json") and "threads" in json.loads(ref):
                a, b = json.loads(ref), json.loads(got)
                for x in (a, b):
                    threads = x.pop("threads")
                    assert all(t["num_threads"] == 1 for t in threads)
                assert a == b
            else:
                assert ref == got, name
            checked.append(name)
print(
    "ZIP verified",
    len(manifest),
    "members. Numerical readback identical",
    len(checked),
    "files. Only BLAS paths and metadata excluded from JSON comparisons.",
)
