"""Read the five Git identities and their archived evidence. No numerical evaluation."""

import hashlib
import io
import json
from pathlib import Path
import shutil
import subprocess
import sys
import zipfile

home = Path(sys.argv[1])
repo = home / "repo"
here = Path(__file__).parent
config = json.loads((here / "execution.json").read_bytes())
refs = config["git"]
objects = home / "objects"
objects.mkdir()
inp = home / "data"


def git(*args):
    return subprocess.check_output(["git", *args], cwd=repo)


def sha(f):
    with f.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def export(f, data):
    f.parent.mkdir(parents=True, exist_ok=True)
    with f.open("xb") as stream:
        stream.write(data)


def check(z):
    m = json.loads(z.read("SHA256.json"))
    assert set(z.namelist()) == set(m) | {"SHA256.json"} and len(z.namelist()) == 1 + len(m)
    for k, item in m.items():
        with z.open(k) as f:
            assert hashlib.file_digest(f, "sha256").hexdigest() == item["sha256"]
    return len(m)


proof = dict(git={}, archives={}, modules={}, inputs={}, comparisons=[])
for k, v in refs.items():
    record = git("show", "-s", "--format=%H %T %P", v).decode().strip()
    assert record.split()[0] == v
    proof["git"][k] = record
for k in ("b4", "b4a", "b4b", "b4c", "b4d"):
    file = objects / (k + ".zip")
    blob = git("show", refs[k] + ":research/l02_" + k + "/L02-B4" + k[2:] + "-public.zip")
    export(file, blob)
    assert sha(file) == config["sha"][k]
    with zipfile.ZipFile(file) as z:
        if k == "b4a":
            assert z.testzip() is None
            count = len(z.namelist())
        else:
            count = check(z)
        proof["archives"][k] = dict(sha256=sha(file), bytes=len(blob), members=count)
    for name in ("REPORT.md", "DERIVATION.md") if k != "b4" else ("REPORT.md", "contract.json"):
        path = "research/l02_" + k + "/" + name
        content = git("show", refs[k] + ":" + path)
        export(inp / "sources" / k / name, content)
owner = Path("E:/qf_l02_b4d_20261215/delivery/L02-B4d-full.zip")
assert sha(owner) == config["sha"]["b4d_full"]
shutil.copyfile(owner, objects / "b4d_full.zip")
assert sha(objects / "b4d_full.zip") == config["sha"]["b4d_full"]
with zipfile.ZipFile(objects / "b4d_full.zip") as full, zipfile.ZipFile(objects / "b4d.zip") as d:
    proof["archives"]["b4d_full"] = dict(sha256=sha(owner), bytes=owner.stat().st_size, members=check(full))
    for k in ("b4", "b4a", "b4b", "b4c"):
        assert full.read("objects/" + k + ".zip") == (objects / (k + ".zip")).read_bytes()
    for k in ("old", "new", "full", "b4c_full"):
        path = "objects/" + k + (".whl" if k in ("old", "new") else ".zip")
        with full.open(path) as f:
            assert hashlib.file_digest(f, "sha256").hexdigest() == config["sha"][k]
        proof["archives"][k] = dict(sha256=config["sha"][k], member=path)
    for n in d.namelist():
        if n != "SHA256.json":
            assert d.read(n) == full.read(n)
    for k in ("old", "new"):
        with zipfile.ZipFile(io.BytesIO(full.read("objects/" + k + ".whl"))) as wheel:
            for n in ("element.py", "constants.py", "material.py"):
                member = "solveur/elements/shell/mitc4/" + n
                raw = wheel.read(member)
                assert (
                    raw
                    == git("show", refs[k] + ":src/" + member)
                    == d.read("inputs/K" + str(int(k == "new")) + "/" + n)
                )
                proof["modules"][k + "/" + n] = hashlib.sha256(raw).hexdigest()
    for k in (
        "spectrum/pairs0.npz",
        "spectrum/pairs1.npz",
        "figures-doublet/doublet.npz",
        "figures-doublet/DOUBLET.csv",
        "figures-doublet/DOUBLET_FACETS.csv",
        "analysis/ANGLES.csv",
        "analysis/LOAD_PARTICIPATION.csv",
        "analysis/SPECTRAL_RESULTS.csv",
        "figures-localize/SIGNED_SPLIT.csv",
        "study/geometry.npz",
        "study/results.json",
        "study/COMPLIANCE_ATTRIBUTION.csv",
        "study/CROSS_ENERGY_MATRIX.csv",
        "inputs/contract.json",
        "inputs/references.json",
        "checkdata/archive.json",
    ):
        export(inp / k, d.read(k))
    for n in (
        "doublet.py",
        "analysis.py",
        "DERIVATION.md",
        "PROTOCOL.md",
        "REPORT.md",
        "DOUBLET.csv",
        "DOUBLET_FACETS.csv",
        "SIGNED_SPLIT.csv",
        "SPECTRAL_RESULTS.csv",
    ):
        key = "research/l02_b4d/" + n
        assert d.read("repo/" + key) == git("show", refs["b4d"] + ":" + key)
    for n in ("doublet.py", "analysis.py", "PROTOCOL.md"):
        export(inp / "sources/b4d" / n, d.read("repo/research/l02_b4d/" + n))
    with (
        zipfile.ZipFile(objects / "b4.zip") as z,
        zipfile.ZipFile(objects / "b4a.zip") as a,
        zipfile.ZipFile(objects / "b4b.zip") as b,
        zipfile.ZipFile(objects / "b4c.zip") as c,
    ):
        for case in ("FY", "FZ"):
            folder = "inputs/" + case + "/"
            for name in ("model.json", "preflight.npz"):
                k = folder + name
                assert (
                    d.read(k)
                    == c.read(k)
                    == z.read("campaign/models/MITC4-M2-" + case + "/" + name)
                    == b.read("prepare/" + case + "/" + name)
                )
                export(inp / k, d.read(k))
            k = folder + "B4a.npz"
            assert d.read(k) == a.read("data/MITC4-M2-" + case + ".npz") == c.read(k)
            export(inp / k, d.read(k))
            for o in ("K0", "K1"):
                for name in ("K.npz", "reduced.npz", "elements.npz", "primary.npz", "api.json"):
                    k = folder + o + "/" + name
                    prior = (
                        z.read("campaign/MITC4-M2-" + case + "/" + name)
                        if o == "K0"
                        else b.read("states/" + case + "/" + name)
                    )
                    assert prior == c.read(k) == d.read(k)
                    export(inp / k, prior)
            export(inp / folder / "local.npz", b.read("verify-" + case + "/local.npz"))
        for k in (
            "study/results.json",
            "study/geometry.npz",
            "study/COMPLIANCE_ATTRIBUTION.csv",
            "study/CROSS_ENERGY_MATRIX.csv",
        ):
            assert c.read(k) == d.read(k)
        for k in ("DOUBLET.csv", "DOUBLET_FACETS.csv"):
            assert d.read("figures-doublet/" + k) == d.read("repo/research/l02_b4d/" + k)
proof["comparisons"] = [
    "Five immutable Git archives, full B4d and nested hashes",
    "K, reduced, Ke, native DOFs, B4a projections, B4b maps, B4c cross work and B4d vectors",
    "Six original wheel modules identical to Git",
]
proof["inputs"] = {
    f.relative_to(inp).as_posix(): dict(sha256=sha(f), bytes=f.stat().st_size) for f in inp.rglob("*") if f.is_file()
}
proof["status"] = "AUTHENTICATED"
export(home / "provenance.json", (json.dumps(proof, indent=2, sort_keys=True) + "\n").encode())
print("Authenticated", len(proof["inputs"]), "operands")
