"""Verify the immutable B1 ZIP, extract a fresh copy, and reproduce the four baseline patch exports."""

import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import shutil
import zipfile

ARCHIVE = "9c86a9112e041a3a1823acf217f5e246127ab9ea6247a413531a610e9833656e"
BASE = "9221c810d1b25f668c22eb4ef34606a7672dfaad"
WHEEL = "0559e9c321dc8b21c8e7b94bf174a6a335a778d8759c7dcf305301ab243480f2"
PATCHES = ("MITC3-P-R", "MITC3-P-D", "MITC4-P-R", "MITC4-P-D")
FIELDS = ("membrane_strain", "curvature", "shear_strain")


def digest(p):
    with p.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def read(p):
    return json.loads(p.read_bytes())


def write(p, data):
    with p.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(data, stream, indent=2, allow_nan=False)
        stream.write("\n")


def verify_unpack(archive, dest):
    assert digest(archive) == ARCHIVE, "B1 ZIP identity"
    dest.mkdir(exist_ok=False)
    with zipfile.ZipFile(archive) as source:
        original = source.read("SHA256.json")
        files = json.loads(original)["files"]
        infos = source.infolist()
        assert len(infos) == len(files) + 1 and set(source.namelist()) == set(files) | {"SHA256.json"}
        for item in infos:
            name = PurePosixPath(item.filename)
            assert not item.is_dir() and not name.is_absolute() and ".." not in name.parts
            assert not any(":" in p or "\\" in p for p in name.parts)
            if item.filename != "SHA256.json":
                assert files[item.filename]["bytes"] == item.file_size
            local = dest.joinpath(*name.parts)
            local.parent.mkdir(exist_ok=True, parents=True)
            with source.open(item) as a, local.open("xb") as b:
                shutil.copyfileobj(a, b)
            if item.filename != "SHA256.json":
                assert digest(local) == files[item.filename]["sha256"], name
    return files


def oracle(elements, nodes):
    """Expand each archived tensor into Cartesian space before averaging."""
    import numpy as np

    groups = [[] for _ in range(nodes)]
    for el in elements:
        f = np.array(el["local_frame"])
        for row in el["nodal_results"]:
            entry = {}
            for name in FIELDS:
                v = row[name]
                if name == "shear_strain":
                    entry[name] = (v[0] * f[0] + v[1] * f[1])[:2]
                else:
                    t = (
                        v[0] * np.outer(f[0], f[0])
                        + v[1] * np.outer(f[1], f[1])
                        + (v[2] / 2) * (np.outer(f[0], f[1]) + np.outer(f[1], f[0]))
                    )
                    entry[name] = np.array([t[0, 0], t[1, 1], 2 * t[0, 1]])
            groups[row["node"]].append((row, entry))
    raw = {f: np.array([np.mean([r[f] for r, _ in g], axis=0) for g in groups]) for f in FIELDS}
    xy = {f: np.array([np.mean([v[f] for _, v in g], axis=0) for g in groups]) for f in FIELDS}
    scales = {f: float(max(np.max(np.abs(v[f])) for g in groups for _, v in g)) for f in FIELDS}
    return raw, xy, scales


def check_state(base, case):
    import numpy as np
    from solveur.api.public import load_model
    from solveur.compatibility.mitc3_public_scope import model_sha256

    cell = case["id"]
    folder = base / cell
    model_path = base / "models" / cell / "model.json"
    assert digest(model_path) == case["model_sha256"], cell
    model = load_model(model_path)
    assert model_sha256(model) == case["loaded_sha256"], cell
    dofs = model.dof_manager()
    native = read(folder / "native.json")
    receipt = read(folder / "receipt.json")
    assert receipt["status"] == "RETURNED" and receipt["attempts"] == 1
    assert native["status"] == "PASS"
    assert read(folder / "export.json")["export_sha256"] == digest(folder / "native.json")
    with np.load(folder / "primary.npz", allow_pickle=False) as primary:
        u = primary["u"]
        assert u.dtype == np.dtype("float64") and u.shape == (dofs.ndof,)
        names = ("UX", "UY", "UZ", "RX", "RY", "RZ")
        mapping = [[dofs.index(i, name) for name in names] for i in range(model.node_count)]
        assert np.array_equal(primary["dofs"], mapping)
        assert np.array_equal(primary["xyz"].view("uint64"), model.nodes.view("uint64"))
        assert np.array_equal(primary["conn"], [e.nodes for e in model.elements])
        assert np.isfinite(u).all()
        rebuilt = np.empty_like(u)
        for row in native["displacements"]:
            for name, value in row["dofs"].items():
                rebuilt[dofs.index(row["node"], name)] = value
        assert np.array_equal(rebuilt.view("uint64"), u.view("uint64")), cell
    return model, dofs, native, u


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("dest", type=Path)
    parser.add_argument("output", type=Path)
    a = parser.parse_args()
    import numpy as np
    import solveur
    from solveur.post.stress import StressPostProcessor

    files = verify_unpack(a.archive, a.dest)
    base = a.dest / "campaign"
    manifest = read(base / "manifest.json")
    assert manifest["baseline"] == BASE and manifest["wheel_sha256"] == WHEEL
    assert digest(a.dest / "setup/dist/qf_solver-0.3.0-py3-none-any.whl") == WHEEL
    assert read(a.dest / "model-seal.json")["sha256"] == digest(base / "manifest.json")
    rows = []
    for case in manifest["cases"]:
        model, _, native, _ = check_state(base, case)
        if case["id"] not in PATCHES:
            continue
        exposed = native["nodal_results"]
        old = StressPostProcessor.nodal_results(model, native["element_results"])
        assert old == exposed
        raw, xy, _ = oracle(native["element_results"], model.node_count)
        target = np.array([1e-6, -2e-7, 5e-7])
        name = "membrane_strain"
        assert np.array_equal(raw[name], [n[name] for n in exposed])
        rows.append(
            dict(
                case=case["id"],
                raw_max=float(np.max(np.abs(raw[name] - target)) / 1e-6),
                xy_max=float(np.max(np.abs(xy[name] - target)) / 1e-6),
                node12_before=raw[name][12].tolist(),
                node12_xy=xy[name][12].tolist(),
            )
        )
    write(
        a.output,
        dict(
            files=len(files),
            rows=rows,
            baseline=BASE,
            sha256=ARCHIVE,
            wheel=WHEEL,
            imports=solveur.__file__,
            states_verified=len(manifest["cases"]),
        ),
    )


if __name__ == "__main__":
    main()
