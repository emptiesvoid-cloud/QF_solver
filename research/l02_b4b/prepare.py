"""Authenticate the eight archived inputs. No assembly or solver calls."""

import hashlib
import json
from pathlib import Path
import sys
import tarfile
import zipfile

import numpy as np
from solveur.api.public import load_model
from solveur.compatibility.mitc3_public_scope import model_sha256

home, out = map(Path, sys.argv[1:3])
here = Path(__file__).parent
cfg = json.loads((here / "execution.json").read_bytes())
cases = dict(
    NR1="MITC4-P-R",
    NR2="MITC4-P-D",
    NR3="MITC4-T2-N3",
    NR4="MITC4-T200-N3",
    NR5="MITC4-T20-D-N3",
    NR6="MITC4-40",
    FY="MITC4-M2-FY",
    FZ="MITC4-M2-FZ",
)
files = [
    "primary.npz",
    "K.npz",
    "reduced.npz",
    "native.json",
    "product.json",
    "api.json",
    "receipt.json",
    "native-fields.npz",
    "metrics.json",
]


def archive(key, name):
    f = home / name
    assert hashlib.sha256(f.read_bytes()).hexdigest() == cfg["archives"][key]
    return f


def write(dest, b):
    dest.parent.mkdir(exist_ok=True, parents=True)
    with dest.open("xb") as f:
        f.write(b)


def mapping(cell, old):
    return {
        **{"campaign/" + old + "/" + k: out / cell / k for k in files},
        **{"campaign/models/" + old + "/" + k: out / cell / k for k in ("model.json", "preflight.npz", "checks.json")},
    }


wanted = {}
for cell, old in list(cases.items())[:4]:
    wanted.update(mapping(cell, old))
with tarfile.open(archive("b1", "evidence.tar.xz"), "r|xz") as z:
    digests = {}
    for m in z:
        if not m.isfile():
            continue
        b = z.extractfile(m).read()
        if m.name == "SHA256.json":
            index = json.loads(b)["files"]
            continue
        digests[m.name] = hashlib.sha256(b).hexdigest()
        if m.name in wanted:
            write(wanted[m.name], b)
    assert all(digests[k] == v["sha256"] for k, v in index.items())
    print("B1", len(index), flush=True)
with zipfile.ZipFile(archive("q2", "E1-public.zip")) as z:
    assert z.read("model.json") == z.read("models/" + cases["NR5"] + "/model.json")
    for k in ("model.json", "preflight.npz"):
        write(out / "NR5" / k, z.read(k))
    write(out / "NR5/checks.json", json.dumps(json.loads(z.read("preflight.json"))["candidate"]).encode())
    for k in files:
        if "state/" + k in z.namelist():
            write(out / "NR5" / k, z.read("state/" + k))
    write(out / "NR5/receipt.json", z.read("jobs/e1/receipt.json"))
for key, filename, selected in (("b2b", "L02-B2b-public.zip", ["NR6"]), ("b4", "L02-B4-public.zip", ["FY", "FZ"])):
    with zipfile.ZipFile(archive(key, filename)) as z:
        for cell in selected:
            for k, dest in mapping(cell, cases[cell]).items():
                if k in z.namelist():
                    write(dest, z.read(k))
        if key == "b4":
            for k in ("contract.json", "references.json"):
                write(out / k, z.read("campaign/frozen/research/l02_b4/" + k))
refs = json.loads((out / "references.json").read_bytes())
assert refs["units"] == "inches, signed positive in direction of force at midpoint A"
manifest = {}
for cell, old in cases.items():
    d = out / cell
    c = json.loads((d / "checks.json").read_bytes())
    model = load_model(d / "model.json")
    raw = hashlib.sha256((d / "model.json").read_bytes()).hexdigest()
    api = json.loads((d / "api.json").read_bytes())
    generated = model_sha256(model)
    print(
        cell,
        old,
        c.get("id"),
        c.get("total"),
        c["free"],
        raw,
        generated,
        c.get("loaded_sha256"),
        api["state"],
        flush=True,
    )
    assert raw == c["model_sha256"] and generated == c["loaded_sha256"] and c["compatible"]
    assert (model.verification_profile, model.analysis.type, model.analysis.method, model.analysis.parameters) == (
        "engineering",
        "linear_static",
        "direct",
        {},
    )
    assert all(e.type == "MITC4" for e in model.elements)
    with np.load(d / "primary.npz") as p:
        assert np.array_equal(model.nodes, p["xyz"]) and np.array_equal([el.nodes for el in model.elements], p["conn"])
        assert len(p["free"]) == c["free"] and len(p["f"]) == c["total"]
    band = None
    if cell in ("FY", "FZ"):
        assert c["tip"] == 242 and c["load"] == cell and c["mesh"] == "M2" and api["state"] == "REFUSED_OR_ERROR"
        j = ["FY", "FZ"].index(cell)
        band = sorted(float(refs["table10"][k][j]) for k in ("S3", "S4"))
        assert band == refs["bands_in"][cell]
        band = [v * 0.0254 for v in band]
    else:
        assert api["state"] == "RETURNED"
    manifest[cell] = dict(
        historical=old,
        source=raw,
        loaded=generated,
        ndof=c["total"],
        free=c["free"],
        band_m=band,
        api=api["state"],
        nodeid="research/l02_b4b/native.py::test_state[" + cell + "]",
    )
write(out / "models.json", (json.dumps(manifest, indent=2, sort_keys=True) + "\n").encode())
