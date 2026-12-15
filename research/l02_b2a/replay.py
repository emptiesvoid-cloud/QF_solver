"""Recompute the real public recovery on sealed B1 states without solving."""

import argparse
import csv
from collections import Counter
import hashlib
import importlib.metadata
import json
from pathlib import Path
import sys
import xml.etree.ElementTree as ET
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np
from threadpoolctl import threadpool_info

sys.path.insert(0, str(Path(__file__).resolve().parent))
from b1_input import BASE, FIELDS, WHEEL, check_state, digest, oracle, read, write

CONTRACT = read(Path(__file__).with_name("contract.json"))
FACES = ("top", "bottom")


def canonical(value):
    return json.dumps(value, sort_keys=True, allow_nan=False, separators=(",", ":")).encode()


def numeric_difference(actual, target, scale, tolerance):
    scale = float(scale)
    absolute = float(np.max(np.abs(actual - target)))
    relative = absolute / scale if scale else None
    return dict(
        absolute=absolute,
        relative=relative,
        scale=scale,
        zero_scale=not bool(scale),
        passed=absolute <= tolerance * scale,
    )


def verify_exports(result, model, where, original, nodes):
    from solveur.api.public import save_result, save_result_csv, save_result_vtu

    save_result(result, where / "result.json")
    csv_files = save_result_csv(result, where / "csv", model)
    save_result_vtu(result, model, where / "result.vtu")
    saved = read(where / "result.json")
    assert canonical(saved) == canonical(result.to_dict())
    assert canonical({k: v for k, v in saved.items() if k != "nodal_results"}) == canonical(
        {k: v for k, v in original.items() if k != "nodal_results"}
    )
    with csv_files["nodal_results"].open(newline="", encoding="utf-8") as file:
        csv_rows = list(csv.DictReader(file))
    assert len(csv_rows) == len(nodes)
    for row, parsed in zip(nodes, csv_rows, strict=True):
        assert int(parsed["node"]) == row["node"]
        meta = row["shell_recovery"]
        for key in ("status", "frame", "method", "face_scalar_method"):
            assert parsed["shell_recovery_" + key] == meta[key]
        assert int(parsed["shell_recovery_contributing_element_count"]) == meta["contributing_element_count"]
        assert json.loads(parsed["shell_recovery_axes"]) == meta["axes"]
        for field in FIELDS:
            assert parsed["shell_recovery_shear_convention_" + field] == meta["shear_convention"][field]
            assert [float(parsed[f"{field}_{i}"]) for i in range(len(row[field]))] == row[field]
    root = ET.parse(where / "result.vtu")
    limit = CONTRACT["vtu"]["relative_max"]
    for tag, labels in (("PointData", nodes), ("CellData", saved["element_results"])):
        arrays = {e.attrib["Name"]: np.fromstring(e.text, sep=" ") for e in root.findall(f".//{tag}/DataArray")}
        for face in FACES:
            if tag == "PointData":
                name = f"Shell{face.title()}NodalVonMises"
                values = [n.get(f"shell_{face}_von_mises") for n in labels]
            else:
                name = f"Shell{face.title()}VonMises"
                values = [next(r["von_mises"] for r in e["shell_faces"] if r["face"] == face) for e in labels]
            assert np.array_equal(arrays["Has" + name], [v is not None for v in values])
            np.testing.assert_allclose(arrays[name], [0.0 if v is None else v for v in values], rtol=limit, atol=0.0)
    return {p.relative_to(where).as_posix(): digest(p) for p in where.rglob("*") if p.is_file()}


def replay_case(base, out, case):
    from solveur.post.stress import StressPostProcessor

    cell = case["id"]
    folder = base / cell
    model, dofs, native, u = check_state(base, case)
    original_elements = native["element_results"]
    processor = StressPostProcessor()
    elements = processor.element_results(model, dofs, u)
    old_bytes, new_bytes = canonical(original_elements), canonical(elements)
    assert old_bytes == new_bytes, (cell, "element/centers/faces differ")
    nodes = processor.nodal_results(model, elements)
    old = native["nodal_results"]
    assert len(nodes) == len(old) == model.node_count
    raw, xy, scales = oracle(original_elements, model.node_count)
    assert all(
        n["node"] == p["node"]
        and n["shell_recovery"]["status"] == "defined"
        and n["shell_recovery"]["axes"] == np.eye(3).tolist()
        for n, p in zip(nodes, old, strict=True)
    )
    for after, before in zip(nodes, old, strict=True):
        assert {k: v for k, v in after.items() if k not in {*FIELDS, "shell_recovery"}} == {
            k: v for k, v in before.items() if k not in FIELDS
        }
    diffs = {}
    witness = {}
    for field in FIELDS:
        observed = np.asarray([n[field] for n in nodes])
        assert np.array_equal(raw[field], [n[field] for n in old]), (cell, field, "historical average")
        tol = CONTRACT["average_oracle_relative_max"]
        diffs[field] = {
            "before": numeric_difference(raw[field], xy[field], scales[field], tol),
            "after": numeric_difference(observed, xy[field], scales[field], tol),
            "reference_array_identically_zero": not bool(np.any(xy[field])),
        }
        assert diffs[field]["after"]["passed"], (cell, field, diffs[field])
        witness[field] = dict(
            before=raw[field][12].tolist(), after=observed[12].tolist(), oracle=xy[field][12].tolist()
        )
    patch_error = None
    if case["kind"] == "patch":
        target = np.asarray(CONTRACT["patch_membrane"]["target"])
        scale = np.max(np.abs(target))
        tol = CONTRACT["patch_membrane"]["relative_max"]
        patch_error = {
            "raw": numeric_difference(raw["membrane_strain"], target, scale, tol),
            "corrected": numeric_difference(np.asarray([n["membrane_strain"] for n in nodes]), target, scale, tol),
        }
        assert patch_error["corrected"]["passed"]
    export_hashes = None
    if cell in CONTRACT["witnesses"]:
        where = out / cell
        where.mkdir(exist_ok=False)
        rebuilt = SimpleNamespace(
            displacements=u,
            dofs=dofs,
            element_results=elements,
            nodal_results=nodes,
            solver=native["solver"],
            to_dict=lambda: {**native, "element_results": elements, "nodal_results": nodes},
        )
        export_hashes = verify_exports(rebuilt, model, where, native, nodes)
        write(
            where / "witness.json",
            dict(node=12, fields=witness, patch=patch_error, differences=diffs, before=old[12], after=nodes[12]),
        )
    files = ("primary.npz", "native-fields.npz", "native.json", "metrics.json", "recovered.npz", "receipt.json")
    state_receipt = read(folder / "receipt.json")["files"]
    inputs = {name: digest(folder / name) for name in files}
    assert all(inputs[k] == state_receipt[k] for k in files if k != "receipt.json")
    return dict(
        case=cell,
        kind=case["kind"],
        fields=diffs,
        patch=patch_error,
        elements=len(elements),
        nodes=len(nodes),
        element_digest=hashlib.sha256(new_bytes).hexdigest(),
        exact_element_match=True,
        model=case["model_sha256"],
        loaded_model=case["loaded_sha256"],
        inputs=inputs,
        export_hashes=export_hashes,
        face_scalars_exact=True,
        global_calls=0,
        distributed_native=CONTRACT["distributed_native_Q12"],
    )


def forbidden(*args, **kwargs):
    raise AssertionError("B2a uses fixed states only")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive_directory", type=Path)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    import solveur
    import solveur.api
    import solveur.api.public
    import solveur.post.stress
    import solveur.post.shell_nodal_frames
    import solveur.io.vtu_writer

    args.out.mkdir(exist_ok=False, parents=True)
    base = args.archive_directory / "campaign"
    manifest = read(base / "manifest.json")
    assert manifest["baseline"] == BASE and manifest["wheel_sha256"] == WHEEL
    assert digest(base / "manifest.json") == read(args.archive_directory / "model-seal.json")["sha256"]
    modules = (solveur, solveur.api.public, solveur.post.stress, solveur.post.shell_nodal_frames, solveur.io.vtu_writer)
    paths = {m.__name__: str(Path(m.__file__).relative_to(sys.prefix)) for m in modules}
    assert all(s.replace("\\", "/").startswith("Lib/site-packages/") for s in paths.values())
    with (
        patch.object(solveur.api, "solve_model", forbidden),
        patch.object(solveur.api.public, "solve_model", forbidden),
    ):
        rows = [replay_case(base, args.out, case) for case in manifest["cases"]]
    pools = threadpool_info()
    assert pools and all(p["num_threads"] == 1 for p in pools if p["user_api"] == "blas")
    write(
        args.out / "replay.json",
        dict(
            rows=rows,
            counts=dict(Counter(r["kind"] for r in rows)),
            exports=sum(r["export_hashes"] is not None for r in rows),
            globals_invoked=0,
            origins=paths,
            libraries={p["prefix"]: p["num_threads"] for p in pools},
            environment={m.name: m.version for m in importlib.metadata.distributions()},
        ),
    )
    print("B2a states", len(rows), "fixed-state JSON/CSV/VTU witnesses", sum(bool(r["export_hashes"]) for r in rows))


if __name__ == "__main__":
    main()
