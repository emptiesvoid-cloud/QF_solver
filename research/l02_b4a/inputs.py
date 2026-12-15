"""Pinned archive and Git provenance. Only public B4 and B2a are needed for replay."""

import hashlib
import json
from pathlib import Path
import subprocess
import sys
import zipfile

HERE = Path(__file__).resolve().parent
HOME = Path(sys.argv[1])
C = json.loads((HERE / "execution.json").read_bytes())
W = "qf_solver-0.3.0-py3-none-any.whl"


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def git(*args):
    return subprocess.check_output(["git", *args], cwd=HERE.parents[1])


def blob(rev, path):
    return git("show", rev + ":" + path)


def verify(path, expected):
    assert sha(path.read_bytes()) == expected
    with zipfile.ZipFile(path) as z:
        members = json.loads(z.read("SHA256.json"))
        assert sorted(z.namelist()) == sorted(["SHA256.json", *members])
        for key, row in members.items():
            raw = z.read(key)
            assert sha(raw) == row["sha256"] and len(raw) == row["bytes"], key
        return members


def put(name, data):
    path = HOME / name
    if path.exists():
        assert path.read_bytes() == data
    else:
        with path.open("xb") as f:
            f.write(data)


parents = {
    k: git("show", "-s", "--format=%H %P %T", C[k]).decode().split()
    for k in ("base", "b4", "b4_merge", "b4_freeze", "b2a")
}
assert parents["b4_merge"][1:3] == [C["base"], C["b4"]]
git("merge-base", "--is-ancestor", C["b4_freeze"], C["b4"])
assert not git("diff", "--name-only", C["b2a"], C["base"], "--", "src", "pyproject.toml")
prefix = "research/l02_b4/"
pub = "L02-B4-public.zip"
put(pub, blob(C["b4"], prefix + pub))
digests = {
    key: verify(HOME / key, digest)
    for key, digest in C["archives"].items()
    if key != "L02-B4-full.zip" or (HOME / key).exists()
}
with zipfile.ZipFile(HOME / "B2a.zip") as a, zipfile.ZipFile(HOME / pub) as b:
    source = json.loads(a.read("source-inventory.json"))
    assert source["candidate"] == C["b2a"]
    tree = {
        r.split("\t")[1]: r.split("\t")[0].split()[-1]
        for r in git("ls-tree", "-r", C["b2a"]).decode().splitlines()
    }
    assert all(tree[k] == v["git"] for k, v in source["files"].items())
    wheel = a.read("dist/" + W)
    assert sha(wheel) == C["wheel"] == json.loads(b.read("setup/wheel.json"))["sha256"]
    put(W, wheel)
    req = a.read("requirements-windows.txt")
    assert req == b.read("setup/requirements-windows.txt")
    put("requirements-windows.txt", req)
    paths = [
        "REPORT.md",
        "METHODS.md",
        "contract.json",
        "results.json",
        "readback/torque.json",
        "post.py",
        "read_refusals.py",
    ]
    documents = {k: sha(blob(C["b4"], prefix + k)) for k in paths}
    assert sha(b.read("campaign/supplement/summary/results.json")) == documents["results.json"]
    assert sha(b.read("campaign/supplement/torque.json")) == documents["readback/torque.json"]
    if "L02-B4-full.zip" in digests:
        with zipfile.ZipFile(HOME / "L02-B4-full.zip") as full:
            assert wheel == full.read("setup/dist/" + W)
            for k in b.namelist():
                if k.endswith((".npz", "/native.json", "/warping.csv", "/energy.csv")):
                    assert b.read(k) == full.read(k), k
with zipfile.ZipFile(HOME / W) as z:
    product = {k: sha(z.read(k)) for k in z.namelist() if k.startswith(("solveur/", "qf_solver/"))}
    for k, v in product.items():
        assert v == source["files"]["src/" + k]["sha256"], k
files = ["elements/shell/mitc4/" + s + ".py" for s in ("constants", "element", "material")]
files += ["post/stress.py", "post/audit.py", "post/shell_nodal_frames.py", "core/audit.py"]
for k in files:
    assert product["solveur/" + k] == sha(blob(C["b2a"], "src/solveur/" + k))
inventory = dict(
    git_sha_parents_tree=parents,
    documents=documents,
    git_blobs=len(source["files"]),
    archives={k: dict(sha256=C["archives"][k], members=len(v)) for k, v in digests.items()},
    wheel=sha(wheel),
    product_files=len(product),
    source={k: product["solveur/" + k] for k in files},
)
put("inputs.json", (json.dumps(inventory, indent=2, sort_keys=True) + "\n").encode())
print(json.dumps(inventory))
