"""Git-bound archival extraction. No product import or numerical analysis."""

import hashlib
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


def git(*args):
    return subprocess.check_output(["git", *args], cwd=repo)


def sha(f):
    with f.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def export(f, data):
    f.parent.mkdir(parents=True, exist_ok=True)
    with f.open("xb") as stream:
        stream.write(data)


def check(zipfile0):
    m = json.loads(zipfile0.read("SHA256.json"))
    assert set(zipfile0.namelist()) == set(m) | {"SHA256.json"}
    for k, item in m.items():
        with zipfile0.open(k) as f:
            assert hashlib.file_digest(f, "sha256").hexdigest() == item["sha256"]
    return len(m)


prefix = "research/l02_b4c/"
proof = {"git": {}, "archives": {}, "modules": {}, "read": {}}
for k in ("b4", "b4a", "b4b", "b4c", "old", "new", "sync"):
    data = git("show", "-s", "--format=%H %T %P", refs[k]).decode().strip()
    assert data.split()[0] == refs[k]
    proof["git"][k] = data
source = Path("E:/qf_l02_b4c_20261215/delivery/L02-B4c-full.zip")
assert sha(source) == config["sha"]["b4c_full"]
shutil.copyfile(source, objects / "b4c_full.zip")
with zipfile.ZipFile(objects / "b4c_full.zip") as full:
    for key in ("b4", "b4a", "b4b", "full", "old", "new"):
        n = key + (".whl" if key in ("old", "new") else ".zip")
        with full.open("objects/" + n) as inp, (objects / n).open("xb") as w:
            shutil.copyfileobj(inp, w)
for k in ("b4", "b4a", "b4b", "b4c"):
    f = objects / (k + ".zip")
    blob = git("show", refs[k] + ":research/l02_" + k + "/L02-B4" + k[2:] + "-public.zip")
    if k == "b4c":
        export(f, blob)
    else:
        assert blob == f.read_bytes()
for k, digest in config["sha"].items():
    f = objects / (k + (".whl" if k in ("old", "new") else ".zip"))
    assert sha(f) == digest
    with zipfile.ZipFile(f) as z:
        if k == "b4a":
            assert z.testzip() is None and len(z.namelist()) == 53
        count = check(z) if f.suffix == ".zip" and k != "b4a" else len(z.namelist())
        proof["archives"][k] = {"sha256": digest, "bytes": f.stat().st_size, "members": count}
with zipfile.ZipFile(objects / "b4c.zip") as z, zipfile.ZipFile(objects / "b4c_full.zip") as full:
    for n in z.namelist():
        if n == "SHA256.json":
            continue
        data = z.read(n)
        assert data == full.read(n)
        if n.startswith(("inputs/", "study/", "spectral/", "independent/")):
            export(home / n, data)
    repo_prefix = "repo/" + prefix
    names = "REPORT.md DERIVATION.md PROTOCOL.md METHODS.md SPECTRAL_DIAGNOSTICS.md LIMITATIONS.md HYPOTHESES.json COMPLIANCE_ATTRIBUTION.csv CROSS_ENERGY_MATRIX.csv RITZ_HISTORY.csv RAYLEIGH.csv spectral.json".split()
    manifest = {s[66:]: s[:64] for s in git("show", refs["b4c"] + ":" + prefix + "SHA256SUMS").decode().splitlines()}
    for n in names:
        b = z.read(repo_prefix + n)
        assert hashlib.sha256(b).hexdigest() == manifest[n]
        proof["read"][n] = {"lines": len(b.splitlines()), "sha256": manifest[n]}
        export(home / "b4c" / n, b)
    for k, d in json.loads(z.read(repo_prefix + "freeze.json"))["files"].items():
        if k.startswith("objects/"):
            assert sha(home / k) == d
        else:
            assert hashlib.sha256(z.read(k)).hexdigest() == d
for op, k in enumerate(("old", "new")):
    with zipfile.ZipFile(objects / (k + ".whl")) as z:
        for name in ("material.py", "constants.py", "element.py"):
            member = "solveur/elements/shell/mitc4/" + name
            f = home / "inputs" / ("K" + str(op)) / name
            assert f.read_bytes() == z.read(member) == git("show", refs[k] + ":src/" + member)
            proof["modules"][f"K{op}/" + name] = sha(f)
for case in ("FY", "FZ"):
    with (
        zipfile.ZipFile(objects / "b4.zip") as a,
        zipfile.ZipFile(objects / "b4b.zip") as b,
        zipfile.ZipFile(objects / "b4a.zip") as d,
    ):
        path = home / "inputs" / case
        for n in ("primary.npz", "K.npz", "reduced.npz", "elements.npz", "api.json"):
            assert (path / "K0" / n).read_bytes() == a.read("campaign/MITC4-M2-" + case + "/" + n)
            assert (path / "K1" / n).read_bytes() == b.read("states/" + case + "/" + n)
        assert (path / "B4a.npz").read_bytes() == d.read("data/MITC4-M2-" + case + ".npz")
        assert (
            (path / "model.json").read_bytes()
            == a.read("campaign/models/MITC4-M2-" + case + "/model.json")
            == b.read("prepare/" + case + "/model.json")
        )
proof["status"] = "AUTHENTICATED"
export(home / "provenance.json", (json.dumps(proof, indent=2, sort_keys=True) + "\n").encode())
print("Git, six ZIPs, two wheels, modules and both M2 archives authenticated.")
