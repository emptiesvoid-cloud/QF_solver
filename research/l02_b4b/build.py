"""Build a clean wheel from the A commit, then check every installed product file."""

from hashlib import sha256
from pathlib import Path
import json
import os
import tomllib
import subprocess
import sys
import zipfile

home, out = map(Path, sys.argv[1:3])
repo = Path(__file__).resolve().parents[2]
commit = "a334b82235fde9315cbe4e9a9be98cfd1b4004b7"
assert json.loads((home / "counter/gateA.json").read_bytes())["passed"]
source = out / "source"
source.mkdir()


def git(*args):
    return subprocess.check_output(["git", *args], cwd=repo)


def run(*args):
    print(*args, flush=True)
    subprocess.run([sys.executable, "-I", "-B", "-m", "pip", *args], cwd=source, check=True)


paths = [
    "src",
    "pyproject.toml",
    "MANIFEST.in",
    "README.md",
    "LICENSE",
    "LICENSE-DOCS",
    "NOTICE",
    "CITATION.cff",
    "CHANGELOG.md",
    "THIRD_PARTY_LICENSES.md",
]
paths += [
    row.split()[1]
    for row in (repo / "MANIFEST.in").read_text().splitlines()
    if row.startswith("include ") and "/" in row
]
data = tomllib.loads(git("show", commit + ":pyproject.toml").decode())["tool"]["setuptools"]["data-files"]
paths = sorted(set(paths).union(*data.values()))
assert not git("diff", "--name-only", commit, "--", "src", "pyproject.toml")
git("archive", "--format=zip", "--output=" + str(out / "source.zip"), commit, "--", *paths)
with zipfile.ZipFile(out / "source.zip") as z:
    assert z.comment.decode() == commit
    z.extractall(source)
inventory = {
    f.relative_to(source).as_posix(): sha256(f.read_bytes()).hexdigest()
    for f in (source / "src").rglob("*")
    if f.is_file()
}
assert set(inventory) == set(git("ls-tree", "-r", "--name-only", commit, "--", "src").decode().splitlines())
os.environ["SOURCE_DATE_EPOCH"] = git("show", "-s", "--format=%ct", commit).decode().strip()
run("wheel", "--no-deps", "--wheel-dir", str(out), "-v", ".")
(wheel,) = out.glob("*.whl")
with zipfile.ZipFile(wheel) as z:
    files = {k: sha256(z.read(k)).hexdigest() for k in z.namelist() if k.startswith(("solveur/", "qf_solver/"))}
    assert all(inventory["src/" + k] == v for k, v in files.items())
    assert all(k[4:] in files for k in inventory if k.endswith(".py"))
run("install", "--no-deps", "--force-reinstall", str(wheel))
run("check")
site = Path(sys.prefix) / "Lib/site-packages"
actual = {
    f.relative_to(site).as_posix(): sha256(f.read_bytes()).hexdigest()
    for prefix in ("solveur", "qf_solver")
    for f in (site / prefix).rglob("*")
    if f.is_file() and "__pycache__" not in f.parts
}
assert actual == files
import solveur
import numpy
import scipy.linalg
from threadpoolctl import threadpool_info

assert Path(solveur.__file__).resolve().is_relative_to(site)
pools = [{k: p[k] for k in ("internal_api", "prefix", "num_threads", "version")} for p in threadpool_info()]
assert pools and all(p["num_threads"] == 1 for p in pools)
summary = dict(
    commit=commit,
    wheel=sha256(wheel.read_bytes()).hexdigest(),
    python=sys.version,
    numpy=numpy.__version__,
    scipy=scipy.__version__,
    blas=pools,
    origin=str(Path(solveur.__file__).relative_to(home)),
    source_date_epoch=os.environ["SOURCE_DATE_EPOCH"],
)
print(summary, flush=True)
(out / "inventory.json").write_text(
    json.dumps(dict(**summary, source=inventory, installed=actual), sort_keys=True, indent=2) + "\n"
)
