"""Data access and identity checks. No change to solver modules."""

import hashlib
from importlib.metadata import version
import io
import json
from pathlib import Path
import sys
import zipfile

import numpy as np
from threadpoolctl import threadpool_info

HERE = Path(__file__).resolve().parent
HOME, OUT = map(Path, sys.argv[1:3])
CFG = json.loads((HERE / "execution.json").read_bytes())
P, L = 4.4482216152605, 0.3048
PARTS = ("membrane", "bending", "shear", "drilling")
CASES = tuple("MITC4-" + m + "-" + f for m in ("M1", "M2") for f in ("FY", "FZ"))
MODES = ("TX", "TY", "TZ", "RX", "RY", "RZ", "RN")
PUBLIC = HOME / "L02-B4-public.zip"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def encode(a):
    if isinstance(a, np.ndarray):
        return a.tolist()
    if isinstance(a, np.generic):
        return a.item()
    raise TypeError(type(a).__name__)


def save(name, value):
    with (OUT / name).open("x", encoding="utf-8", newline="\n") as f:
        json.dump(value, f, default=encode, allow_nan=False, indent=2, sort_keys=True)
        f.write("\n")


def arrays(z, path):
    with np.load(io.BytesIO(z.read("campaign/" + path + ".npz")), allow_pickle=False) as store:
        return dict(store)


def check_environment():
    import solveur
    from solveur.elements.shell.mitc4 import constants, element
    import scipy.linalg

    assert sys.flags.isolated and sys.flags.dont_write_bytecode and __debug__
    assert Path(sys.prefix).resolve() == (HOME / "venv").resolve()
    site = Path(sys.prefix) / "Lib/site-packages"
    mods = (solveur, element, np, scipy)
    origins = {m.__name__: Path(m.__file__).resolve().relative_to(site).as_posix() for m in mods}
    assert [constants.UX, constants.UY, constants.UZ, constants.RX, constants.RY, constants.RZ] == list(range(6))
    wheel = HOME / "qf_solver-0.3.0-py3-none-any.whl"
    assert sha(wheel) == CFG["wheel"] and sha(PUBLIC) == CFG["archives"][PUBLIC.name]
    with zipfile.ZipFile(wheel) as z:
        names = {k for k in z.namelist() if k.startswith(("solveur/", "qf_solver/"))}
        assert names == {
            p.relative_to(site).as_posix()
            for folder in ("solveur", "qf_solver")
            for p in (site / folder).rglob("*")
            if p.is_file() and "__pycache__" not in p.parts
        }
        for k in names:
            assert (site / k).read_bytes() == z.read(k), k
    versions = {s: version(s) for s in ("numpy", "scipy", "threadpoolctl", "qf-solver")}
    assert list(versions.values()) == ["2.2.6", "1.15.2", "3.6.0", "0.3.0"]
    pools = [{k: p[k] for k in ("internal_api", "num_threads", "version", "prefix")} for p in threadpool_info()]
    assert pools and all(p["num_threads"] == 1 for p in pools)
    return dict(
        python=sys.version, origins=origins, packages=versions, wheel=sha(wheel), members=len(names), pools=pools
    )
