"""Materialize only authenticated historical operands, without executing the solver."""

from pathlib import Path
import hashlib
import json
import shutil
import subprocess
import sys
import zipfile


def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def git(*args):
    return subprocess.check_output(["git", *args], cwd=repo)


def export(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as f:
        f.write(data)


home = Path(sys.argv[1])
repo = home / "repo"
here = Path(__file__).parent
config = json.loads((here / "execution.json").read_bytes())
commits, expected = config["git"], config["sha"]
out = home / "inputs"
objects = home / "objects"
out.mkdir()
objects.mkdir()
proof = dict(git={}, archives={}, wheel_modules={}, status="AUTHENTICATED")
for key, commit in commits.items():
    line = git("show", "-s", "--format=%H %T", commit).decode().strip()
    assert line.split()[0] == commit
    proof["git"][key] = line
for key, folder, archive in (("b4", "l02_b4", "L02-B4"), ("b4a", "l02_b4a", "L02-B4a"), ("b4b", "l02_b4b", "L02-B4b")):
    path = objects / (key + ".zip")
    export(path, git("show", commits[key] + ":research/" + folder + "/" + archive + "-public.zip"))
    assert sha(path) == expected[key]
    proof["archives"][key] = dict(name=path.name, bytes=path.stat().st_size, sha256=sha(path))
src = Path("E:/qf_l02_b4b_20261215/delivery/L02-B4b-full.zip")
assert sha(src) == expected["full"]
shutil.copyfile(src, objects / "full.zip")
assert sha(objects / "full.zip") == expected["full"]
proof["archives"]["full"] = dict(name=src.name, bytes=src.stat().st_size, sha256=sha(src))
assert not git("diff", "--name-only", commits["b4b"], commits["sync"], "--", "src", "research/l02_b4b")
assert not git("diff", "--name-only", commits["new"], commits["b4b"], "--", "src", "pyproject.toml")
assert not git("diff", "--name-only", commits["b4"], config["base"], "--", "research/l02_b4")
with (
    zipfile.ZipFile(objects / "full.zip") as full,
    zipfile.ZipFile(objects / "b4b.zip") as zb,
    zipfile.ZipFile(objects / "b4a.zip") as za,
    zipfile.ZipFile(objects / "b4.zip") as z0,
):
    for key, z in (("b4b", zb), ("full", full)):
        manifest = json.loads(z.read("SHA256.json"))
        assert set(z.namelist()) == set(manifest) | {"SHA256.json"}
        for k, r in manifest.items():
            with z.open(k) as f:
                assert hashlib.file_digest(f, "sha256").hexdigest() == r["sha256"]
        proof["archives"][key]["members"] = len(manifest)
    filename = "qf_solver-0.3.0-py3-none-any.whl"
    for i, key in enumerate(("old", "new")):
        name = ("" if not i else "build-data/") + filename
        obj = objects / (key + ".whl")
        export(obj, full.read(name))
        assert sha(obj) == expected[key]
        if i:
            assert zb.read(name) == obj.read_bytes()
        proof["archives"][key] = dict(name=filename, bytes=obj.stat().st_size, sha256=sha(obj))
        with zipfile.ZipFile(obj) as package:
            for filename2 in ("element.py", "constants.py", "material.py"):
                k = "solveur/elements/shell/mitc4/" + filename2
                dat = package.read(k)
                source = git("show", commits[key] + ":src/" + k)
                assert dat.replace(b"\r\n", b"\n") == source.replace(b"\r\n", b"\n")
                file = out / ("K" + str(i)) / filename2
                export(file, dat)
                proof["wheel_modules"][file.relative_to(out).as_posix()] = dict(
                    wheel=key, sha256=sha(file), git_raw_equal=dat == source
                )
    for case in ("FY", "FZ"):
        name = "MITC4-M2-" + case
        for k in ("K.npz", "reduced.npz", "primary.npz", "elements.npz", "api.json", "product.json", "imports.json"):
            src0 = z0.read("campaign/" + name + "/" + k)
            if k not in ("elements.npz", "imports.json"):
                assert src0 == full.read("prepare/" + case + "/" + k), k
            export(out / case / "K0" / k, src0)
            src1 = zb.read("states/" + case + "/" + k)
            assert src1 == full.read("states/" + case + "/" + k)
            export(out / case / "K1" / k, src1)
        for k in ("model.json", "checks.json", "preflight.npz"):
            dat = z0.read("campaign/models/" + name + "/" + k)
            assert dat == zb.read("prepare/" + case + "/" + k)
            export(out / case / k, dat)
        for key, z, k in (
            ("K0", z0, "campaign/" + name + "/native.json"),
            ("K1", full, "states/" + case + "/native.json"),
        ):
            native = json.loads(z.read(k))
            audit = native["audit"]
            facts = dict(
                sha256=hashlib.sha256(z.read(k)).hexdigest(),
                verdict=native["run_verdict"],
                status=native["status"],
                checks=[v for v in audit["checks"] if v["name"].startswith("equilibrium:")],
                frames=[v["local_frame"] for v in native["element_results"]],
                displacements=native["displacements"],
            )
            export(
                out / case / key / "native_extract.json", json.dumps(facts, sort_keys=True, allow_nan=False).encode()
            )
            del native, audit
        export(out / case / "B4a.npz", za.read("data/" + name + ".npz"))
        for k in ("local.npz", "result.json"):
            export(out / case / k, zb.read("verify-" + case + "/" + k))
    for k in ("contract.json", "references.json"):
        export(out / k, zb.read("prepare/" + k))
    export(out / "history.json", za.read("data/history.json"))
    export(out / "B4b-readback.json", zb.read("repo/research/l02_b4b/readback.json"))
    export(out / "B4b-freeze.json", zb.read("repo/research/l02_b4b/freeze.json"))
proof["operands"] = {p.relative_to(out).as_posix(): sha(p) for p in out.rglob("*") if p.is_file()}
export(out / "provenance.json", (json.dumps(proof, indent=2, sort_keys=True) + "\n").encode())
print("Authenticated", len(proof["operands"]), "members, two wheels, four archives, no solver")
