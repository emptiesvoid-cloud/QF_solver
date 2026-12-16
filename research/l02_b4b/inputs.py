"""Materialize only authenticated inputs from Git, without a solver import."""

import hashlib
import json
from pathlib import Path
import subprocess
import sys
import zipfile

home = Path(sys.argv[1])
repo = Path(__file__).resolve().parents[2]
cfg = json.loads(Path(__file__).with_name("execution.json").read_bytes())
for name, path in dict(
    b2a="L02-B2a-public.zip",
    b4a="L02-B4a-public.zip",
    b4="L02-B4-public.zip",
    b1="evidence.tar.xz",
    q2="E1-public.zip",
    b2b="L02-B2b-public.zip",
).items():
    source = f"research/l02_{name}/{path}"
    data = (
        subprocess.check_output(["git", "show", cfg.get(name, cfg["base"]) + ":" + source], cwd=repo)
        if name in ("b4", "b4a")
        else (repo / source).read_bytes()
    )
    assert hashlib.sha256(data).hexdigest() == cfg["archives"][name], name
    dest = home / path
    if not dest.exists():
        dest.write_bytes(data)
    assert dest.read_bytes() == data
    print(name, len(data), cfg["archives"][name], flush=True)
    if name == "b2a":
        wheel = "qf_solver-0.3.0-py3-none-any.whl"
        with zipfile.ZipFile(dest) as z:
            b = z.read("dist/" + wheel)
            assert hashlib.sha256(b).hexdigest() == cfg["wheel"]
            (home / wheel).write_bytes(b)
    if name == "b4a":
        with zipfile.ZipFile(dest) as z:
            assert z.testzip() is None
            for key in z.namelist():
                f = (home / "B4a" / key).resolve()
                assert f.is_relative_to(home / "B4a")
                f.parent.mkdir(exist_ok=True, parents=True)
                f.write_bytes(z.read(key))
            print(z.namelist()[:8])
