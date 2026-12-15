"""Check the public archive and repeat gate decisions without importing QF or solving."""

import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import zipfile


def read(f):
    return json.loads(f.read_bytes())


def replay(bundle, dest):
    assert not list(dest.iterdir()) and sys.flags.isolated and __debug__
    with zipfile.ZipFile(bundle) as z:
        files = json.loads(z.read("SHA256.json"))
        assert set(z.namelist()) == set(files) | {"SHA256.json"} and len(files) + 1 == len(z.namelist())
        for key, row in files.items():
            dst = (dest / key).resolve()
            assert dst.is_relative_to(dest)
            data = z.read(key)
            assert len(data) == row["bytes"] and hashlib.sha256(data).hexdigest() == row["sha256"]
            dst.parent.mkdir(exist_ok=True, parents=True)
            with dst.open("xb") as f:
                f.write(data)
    for k in (
        "OMP_NUM_THREADS",
        "OPENBLAS_NUM_THREADS",
        "MKL_NUM_THREADS",
        "BLIS_NUM_THREADS",
        "NUMEXPR_NUM_THREADS",
        "GOTO_NUM_THREADS",
        "VECLIB_MAXIMUM_THREADS",
    ):
        os.environ[k] = "1"
    here = dest / "repo/research/l02_b4b"

    def run(name, out):
        out.mkdir()
        subprocess.run([sys.executable, "-I", "-B", here / (name + ".py"), dest, out], check=True, cwd=dest)

    run("counter", dest / "reader")
    assert read(dest / "reader/gateA.json")["passed"] == read(here / "gateA.json")["passed"]
    decisions = {}
    for folder in sorted((dest / "states").iterdir()):
        cell = folder.name
        # The independent reader needs only these five unchanged public fields.
        (folder / "native.json").write_bytes((dest / "package-check-resume" / (cell + ".json")).read_bytes())
        out = dest / ("reader-" + cell)
        run("review", out)
        new, old = read(out / "result.json"), read(dest / ("review-" + cell) / "result.json")
        assert all(new[k] == old[k] for k in ("passed", "api", "precise", "mechanics", "agrees", "counts"))
        assert max(abs(v - old["accuracy"][k]) for k, v in new["accuracy"].items()) <= 1e-8
        decisions[cell] = new["passed"]
    gate = read(here / "gateB.json")
    assert gate["passed"] == all(decisions.get(name, False) for name in gate["required"])
    assert len(decisions) == 8 and gate["public_calls"] == len(gate["required"]) == 6
    assert {k for k in decisions if not decisions[k]} == {"FY", "FZ"}
    for k in ("FY", "FZ"):
        assert not read(dest / "states" / k / "dense.json")["calls"]
        decision = read(dest / ("reader-" + k) / "result.json")
        assert decision["mechanics"] and decision["recovery"] and not decision["precise"]
    print("verified", len(files), "members", decisions, "gate B", gate["passed"], "new calls", 0)


if __name__ == "__main__":
    source, output = map(Path, sys.argv[1:3])
    if source.is_dir():
        source = source / "package-archive-resume/L02-B4b-public.zip"
    replay(source, output.resolve())
