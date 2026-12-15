"""Frozen B1 identities, small serialization helpers and installed-product checks."""

import hashlib
import json
import sys
import zipfile
import platform
from datetime import datetime, timezone
from pathlib import Path
import numpy as np

NAMES = ("UX", "UY", "UZ", "RX", "RY", "RZ")
BASE = "9221c810d1b25f668c22eb4ef34606a7672dfaad"
WHEEL = "0559e9c321dc8b21c8e7b94bf174a6a335a778d8759c7dcf305301ab243480f2"
WITNESS = "051fda966c7a4ec47b4a1a64d963dd9ec7d56c2687083c9e01ba8cca38b47992"
LOT = "qualification/studies/mitc4_static_030_sinus_t20_lot07"


def sha(path):
    with open(path, "rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def utc():
    return datetime.now(timezone.utc).isoformat()


def encode(x):
    if isinstance(x, np.ndarray):
        return x.tolist()
    if isinstance(x, np.generic):
        return x.item()
    if isinstance(x, Path):
        return str(x)
    raise TypeError(type(x).__name__)


def save(path, data):
    text = json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True, allow_nan=False, default=encode)
    with Path(path).open("x", encoding="utf-8", newline="\n") as f:
        f.write(text + "\n")


def load(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def inf(v):
    return float(np.max(np.abs(v), initial=0))


def rel(a, b):
    if b == 0:
        return None
    return float(abs(a) / abs(b))


def mapping(mgr, count):
    return np.array([[mgr.index(i, k) for k in NAMES] for i in range(count)], dtype=np.int64)


def verify_product(root, full=False):
    import solveur
    import qf_solver
    import solveur.api.public as api
    import scipy.sparse.linalg
    from threadpoolctl import threadpool_info
    from importlib.metadata import version

    home = root.parent.resolve()
    setup = home / "setup"
    w = load(setup / "wheel.json")
    wheel = setup / "dist" / w["filename"]
    assert sha(wheel) == w["sha256"] == WHEEL and w["base"] == BASE
    assert sys.flags.isolated and sys.flags.optimize == 0 and sys.flags.dont_write_bytecode
    assert Path(sys.prefix).resolve() == (home / "venv").resolve()
    site = Path(sys.prefix) / "Lib/site-packages"
    mods = [solveur, qf_solver, api, scipy, np]
    origins = {m.__name__: str(Path(m.__file__).resolve()) for m in mods}
    assert all(Path(path).is_relative_to(site) for path in origins.values())
    assert version("qf-solver") == "0.3.0"
    pools = threadpool_info()
    assert pools and all(p["num_threads"] == 1 for p in pools)
    report = dict(
        utc=utc(),
        origins=origins,
        python=sys.version,
        executable=sys.executable,
        prefix=sys.prefix,
        platform=platform.platform(),
        wheel=w,
        threads=pools,
        sys_path=sys.path,
    )
    if full:
        src = load(setup / "source.json")["files"]
        records = {}
        seen = set()
        with zipfile.ZipFile(wheel) as z:
            assert z.testzip() is None
            for name in z.namelist():
                h = hashlib.sha256(z.read(name)).hexdigest()
                row = dict(wheel=h)
                key = None
                if name.startswith(("qf_solver/", "solveur/")):
                    installed = site / name
                    key = "src/" + name
                    seen.add(name)
                elif ".data/data/" in name:
                    key = name.split(".data/data/", 1)[1]
                    installed = Path(sys.prefix) / key
                if key:
                    row.update(
                        source_key=key,
                        source=src[key]["sha256"],
                        git=src[key]["git"],
                        installed=sha(installed),
                        installed_path=installed.relative_to(sys.prefix).as_posix(),
                    )
                    assert row["source"] == row["installed"] == h, (name, row)
                records[name] = row
        inventory = {
            p.relative_to(site).as_posix()
            for pkg in ("solveur", "qf_solver")
            for p in (site / pkg).rglob("*")
            if p.is_file() and "__pycache__" not in p.parts
        }
        assert inventory == seen, (inventory - seen, seen - inventory)
        source_packages = {x[4:] for x in src if x.startswith(("src/solveur/", "src/qf_solver/"))}
        assert not {x for x in source_packages - seen if x.endswith(".py")}
        report.update(product_members=len(seen), members=records, non_packaged=sorted(source_packages - seen))
    else:
        original = load(root / "inventory.json")
        for record in original["members"].values():
            if "installed_path" in record:
                assert sha(Path(sys.prefix) / record["installed_path"]) == record["installed"]
    return report
