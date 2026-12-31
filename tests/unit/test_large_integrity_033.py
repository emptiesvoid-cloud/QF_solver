"""Format contracts only. No assembly, solution or scientific qualification."""

from copy import deepcopy
from dataclasses import fields
import json

import numpy as np
import pytest

from solveur.core.errors import InputValidationError
from solveur.core.model import FiniteElementModel
from solveur.large import io


def tetra():
    return dict(
        nodes=[[0, 0, 0], [1, 0, 0], [0, 1, 0], [0, 0, 1]],
        elements=[dict(type="TET4", nodes=[0, 1, 2, 3], material="m")],
        materials={"m": dict(type="isotropic_3d", E=1000.0, nu=0.25, density=10.0)},
        fixed_dofs=[dict(node=0, dofs=["UX", "UY", "UZ"])],
        loads=[dict(node=3, dof="UX", value=1.0)],
        units={"system": "SI"},
        verification_profile="strict",
        schema_version=1,
    )


ENTITIES = {
    "springs": dict(node_a=1, node_b=3, dofs=["UX"], stiffness=40.0),
    "multipoint_constraints": dict(
        terms=[dict(node=1, dof="UX", coefficient=1.0), dict(node=2, dof="UX", coefficient=-1.0)]
    ),
    "rbe2": dict(master=1, slaves=[2]),
    "rbe3": dict(reference=3, independents=[dict(node=i, weight=1.0) for i in [0, 1, 2]]),
    "contacts": dict(slave_node=3, master_nodes=[0, 1, 2]),
    "concentrated_masses": dict(node=1, mass=2.0),
    "disk": dict(
        type="rotating_disk", node=1, mass=3.0, diametral_inertia=2.0, polar_inertia=3.0, axis_global=[0.0, 0.0, 1.0]
    ),
}


@pytest.mark.parametrize("kind", list(ENTITIES))
@pytest.mark.parametrize("route", ["python", ".npz", ".h5"])
def test_conversion_rejects_unrepresentable_entities(tmp_path, kind, route):
    key = "concentrated_masses" if kind == "disk" else kind
    payload = tetra() | {key: [ENTITIES[kind]]}
    if route == "python":
        model = FiniteElementModel.from_raw(**payload)
        before = repr(model)
        with pytest.raises(InputValidationError, match=key):
            io.from_finite_element_model(model)
        assert repr(model) == before
    else:
        source, target = tmp_path / "in.json", tmp_path / ("out" + route)
        original = json.dumps(payload).encode()
        source.write_bytes(original)
        # Ensure the observation reaches conversion, not a prior schema refusal.
        assert getattr(io.JsonModelReader().read(source), key)
        with pytest.raises(InputValidationError, match=key):
            io.convert_model_to_large(source, target)
        assert not target.exists() and source.read_bytes() == original


def test_source_scope_is_explicit(tmp_path):
    represented = {
        "nodes",
        "elements",
        "materials",
        "analysis",
        "schema_version",
        "units",
        "verification_profile",
        "fixed_dofs",
        "loads",
    }
    assert {f.name for f in fields(FiniteElementModel)} == represented | (set(io._UNREPRESENTED) - {"connectors"})
    mod = FiniteElementModel.from_raw(**tetra())
    mod.connectors = [object()]
    with pytest.raises(InputValidationError, match="connectors"):
        io.from_finite_element_model(mod)
    f = tmp_path / "in.npz"
    f.write_text(json.dumps(tetra() | {"connectors": [{"node": 1}]}))
    data = f.read_bytes()
    with pytest.raises(InputValidationError, match="connectors"):
        io.convert_model_to_large(f, tmp_path / "out.npz")
    with pytest.raises(InputValidationError, match="destination"):
        io.convert_model_to_large(f, f)
    assert f.read_bytes() == data


@pytest.mark.parametrize("ext", [".h5", ".hdf5", ".npz", ".NPZ"])
def test_compatible_data_and_source_independence(tmp_path, ext):
    if ext.lower() != ".npz":
        pytest.importorskip("h5py")
    raw = tetra()
    raw["analysis"] = {"type": "linear_static", "method": "cg", "parameters": {"rtol": 1.0e-10}}
    mod = FiniteElementModel.from_raw(**deepcopy(raw))
    source = tmp_path / "in.json"
    source.write_text(json.dumps(raw))
    target = tmp_path / ("model" + ext)
    io.convert_model_to_large(source, target)
    loaded = io.load_large_model(target)
    assert loaded.analysis == raw["analysis"]
    assert loaded.material_names == ("m",) and loaded.materials == raw["materials"]
    assert loaded.units == raw["units"] and loaded.schema_version == 1 and loaded.verification_profile == "strict"
    for name, expected in dict(
        nodes=raw["nodes"],
        tet4=[[0, 1, 2, 3]],
        material_ids=[0],
        fixed_nodes=[0, 0, 0],
        fixed_components=[0, 1, 2],
        load_nodes=[3],
        load_components=[0],
        load_values=[1.0],
    ).items():
        np.testing.assert_array_equal(getattr(loaded, name), expected)
    result = io.from_finite_element_model(mod)
    result.nodes[0, 0] = 99
    result.materials["m"]["E"] = 22
    result.analysis["parameters"].clear()
    result.units.clear()
    np.testing.assert_array_equal(mod.nodes, raw["nodes"])
    assert (
        mod.materials == raw["materials"] and mod.units == raw["units"] and mod.analysis.parameters == {"rtol": 1.0e-10}
    )


@pytest.mark.parametrize("ext,writer", [(".npz", "_save_npz"), (".h5", "_save_hdf5")])
@pytest.mark.parametrize("existing", [False, True])
def test_failure_never_commits_partial_output(tmp_path, monkeypatch, ext, writer, existing):
    dest = tmp_path / ("out" + ext)
    if existing:
        dest.write_bytes(b"old")

    def fail(model, path):
        path.write_bytes(b"truncated")
        raise OSError("incomplete write")

    monkeypatch.setattr(io, writer, fail)
    with pytest.raises(OSError, match="incomplete write"):
        io.save_large_model(io.from_finite_element_model(FiniteElementModel.from_raw(**tetra())), dest)
    assert list(tmp_path.iterdir()) == ([dest] if existing else [])
    if existing:
        assert dest.read_bytes() == b"old"


class SingleRank:
    size = 1
    rank = 0

    def allreduce(self, value, op=None):
        return value


def fixture_model():
    return io.from_finite_element_model(FiniteElementModel.from_raw(**tetra()))


@pytest.mark.parametrize("value", [np.nan, np.inf, -np.inf], ids=["nan", "inf", "minus_inf"])
@pytest.mark.parametrize("key", ["nodes", "load_values", "materials", "analysis"])
def test_nonfinite_data_on_save(tmp_path, key, value):
    from dataclasses import replace

    model = fixture_model()
    if key == "nodes":
        model.nodes[1, 2] = value
    elif key == "load_values":
        model.load_values[0] = value
    elif key == "materials":
        model.materials["m"]["E"] = value
    else:
        model.analysis["parameters"]["nested"] = [1.0, value]
    with pytest.raises(InputValidationError, match=key):
        replace(model)
    for ext in (".npz", ".h5"):
        target = tmp_path / ("out" + ext)
        target.write_bytes(b"untouched")
        with pytest.raises(InputValidationError, match=key):
            io.save_large_model(model, target)
        assert target.read_bytes() == b"untouched"


@pytest.mark.parametrize("value", [np.nan, np.inf, -np.inf], ids=["nan", "inf", "minus_inf"])
@pytest.mark.parametrize("key", ["nodes", "loads", "materials", "analysis"])
def test_nonfinite_standard_input(tmp_path, key, value):
    raw = tetra()
    if key == "nodes":
        raw["nodes"][0][2] = value
    elif key == "loads":
        raw["loads"][0]["value"] = value
    elif key == "materials":
        raw["materials"]["m"]["nu"] = value
    else:
        raw["analysis"] = {"type": "linear_static", "method": "cg", "parameters": {"rtol": value}}
    with pytest.raises(ValueError):
        io.from_finite_element_model(FiniteElementModel.from_raw(**deepcopy(raw)))
    source = tmp_path / "in.json"
    source.write_text(json.dumps(raw))
    dest = tmp_path / "out.npz"
    with pytest.raises(ValueError):
        io.convert_model_to_large(source, dest)
    assert not dest.exists()


def altered_archive(path, key, bad):
    model = fixture_model()
    arrays = {
        name: getattr(model, name)
        for name in ("nodes", "tet4", "material_ids", "load_nodes", "fixed_nodes", "load_values")
    }
    arrays.update(fixed_dofs=model.fixed_components, load_dofs=model.load_components)
    meta = io._metadata(model)
    if key in arrays:
        arrays[key] = arrays[key].astype(float)
        arrays[key].flat[0] = bad
    elif key == "materials":
        meta["materials"]["m"]["density"] = bad
    elif key == "analysis":
        meta["analysis"]["parameters"]["nested"] = {"tolerance": [bad]}
    else:
        meta[key] = bad
    text = json.dumps(meta)
    if key == "duplicate":
        text = '{"schema_version":2,' + text[1:]
    if path.suffix == ".npz":
        np.savez(path, **arrays, metadata_json=np.asarray(text))
    else:
        h5py = pytest.importorskip("h5py")
        with h5py.File(path, "w") as f:
            for name, array in arrays.items():
                f[name] = array
            f.attrs["metadata_json"] = text


@pytest.mark.parametrize("ext", [".h5", ".npz"])
@pytest.mark.parametrize(
    "key,bad",
    [
        (k, v)
        for k in (
            "nodes",
            "load_values",
            "materials",
            "analysis",
            "fixed_nodes",
            "load_nodes",
            "fixed_dofs",
            "load_dofs",
            "tet4",
            "material_ids",
        )
        for v in (np.nan, np.inf, -np.inf)
    ]
    + [
        ("load_dofs", 256),
        ("load_nodes", 4),
        ("fixed_nodes", -1),
        ("load_dofs", 3),
        ("fixed_dofs", -1),
        ("material_ids", 1),
        ("tet4", -1),
        ("tet4", 0.7),
        ("units", []),
        ("material_names", ["x"]),
        ("verification_profile", None),
        ("schema_version", 1.3),
        ("duplicate", 1),
    ],
)
def test_malformed_binary_input(tmp_path, ext, key, bad):
    from solveur.large.distributed_model import load_distributed_large_model

    path = tmp_path / ("raw" + ext)
    altered_archive(path, key, bad)
    with pytest.raises(InputValidationError, match="Invalid or corrupted"):
        io.load_large_model(path)
    if ext == ".h5":
        with pytest.raises(InputValidationError, match="Invalid distributed"):
            load_distributed_large_model(path, SingleRank())


def test_rank_agreement_and_valid_generator(tmp_path):
    pytest.importorskip("h5py")
    from solveur.large.distributed_model import load_distributed_large_model
    from solveur.large.generator import generate_tet4_block

    path = tmp_path / "positive.h5"
    m = generate_tet4_block(path, nx=2, ny=1, nz=1)
    part = load_distributed_large_model(path, SingleRank())
    np.testing.assert_array_equal(part.nodes, m.nodes)
    np.testing.assert_array_equal(part.global_tet4, m.tet4)
    assert io.load_large_model(path).analysis == m.analysis

    class RemoteFailure(SingleRank):
        size = 2

        def allgather(self, value):
            assert value == ""
            return [value, "nodes on rank 1: nonfinite"]

    with pytest.raises(InputValidationError, match="nodes on rank 1"):
        load_distributed_large_model(path, RemoteFailure())


@pytest.mark.parametrize("name", ["nodes", "load_values", "materials", "analysis"])
def test_audit_catches_mutation_before_assembly(tmp_path, name):
    from solveur.large.audit import inspect_large_model
    from solveur.large.distributed_model import inspect_distributed_large_model, load_distributed_large_model

    pytest.importorskip("h5py")
    ordinary = fixture_model()
    path = io.save_large_model(ordinary, tmp_path / "ok.h5")
    part = load_distributed_large_model(path, SingleRank())
    for model in [ordinary, part]:
        if name == "nodes":
            model.nodes[1, 0] = np.nan
        elif name == "load_values":
            model.load_values[0] = np.inf
        elif name == "materials":
            model.materials["m"]["E"] = -np.inf
        else:
            model.analysis["parameters"]["rtol"] = np.nan
    for report in [inspect_large_model(ordinary), inspect_distributed_large_model(part, SingleRank())]:
        assert report.status == "FAIL" and name in report.errors[0]


@pytest.mark.parametrize("where", ["attribute", "metadata", "dataset", "hdf_attribute"])
@pytest.mark.parametrize("ext", [".npz", ".h5"])
def test_unsupported_records_in_binary_formats(tmp_path, where, ext):
    from solveur.large.distributed_model import load_distributed_large_model

    model = fixture_model()
    dest = tmp_path / ("record" + ext)
    if where == "attribute":
        model.springs = [ENTITIES["springs"]]
        with pytest.raises(InputValidationError, match="springs"):
            io.save_large_model(model, dest)
        assert not dest.exists()
        return
    if ext == ".h5":
        h5py = pytest.importorskip("h5py")
    io.save_large_model(model, dest)
    meta = json.dumps(io._metadata(model) | {"springs": [ENTITIES["springs"]]})
    if ext == ".npz":
        with np.load(dest, allow_pickle=False) as arrays:
            data = dict(arrays)
        if where == "metadata":
            data["metadata_json"] = np.asarray(meta)
        elif where == "dataset":
            data["springs"] = np.array([3.0])
        else:
            data["contacts"] = np.array([4.0])
        np.savez(dest, **data)
    else:
        with h5py.File(dest, "r+") as h:
            if where == "metadata":
                h.attrs["metadata_json"] = meta
            elif where == "dataset":
                h["springs"] = [3.0]
            else:
                h.attrs["contacts"] = 3.0
        with pytest.raises(InputValidationError, match="springs|contacts"):
            load_distributed_large_model(dest, SingleRank())
    with pytest.raises(InputValidationError, match="springs|contacts"):
        io.load_large_model(dest)


@pytest.mark.parametrize("key", ["loads", "displacement", "stiffness", "derived", "valid"])
def test_audit_supplied_observations(key):
    from scipy.sparse import eye
    from solveur.large.audit import inspect_large_model

    supplied = {}
    if key == "loads":
        supplied["loads"] = np.full(12, np.nan)
    elif key == "displacement":
        supplied["displacement"] = np.full(12, np.inf)
    elif key == "stiffness":
        matrix = eye(12, format="csr")
        matrix.data[0] = -np.inf
        supplied["stiffness"] = matrix
    else:
        supplied["loads"] = np.full(12, 1.0e307 if key == "derived" else 1.0)
    with np.errstate(all="ignore"):
        report = inspect_large_model(fixture_model(), **supplied)
    assert report.status == ("PASS" if key == "valid" else "FAIL")
    json.dumps(report.to_dict(), allow_nan=False)


@pytest.mark.parametrize("key", ["E", "density", "rtol"])
@pytest.mark.parametrize("bad", ["NaN", "-inf", "1e900"])
def test_numeric_text_at_conversion(key, bad):
    model = FiniteElementModel.from_raw(**tetra())
    block = model.analysis.parameters if key == "rtol" else model.materials["m"]
    block[key] = bad
    with pytest.raises(InputValidationError, match=key):
        io.from_finite_element_model(model)
    block[key] = "1000" if key == "E" else "1.e-3"
    model.analysis.parameters["title"] = "NaN"
    assert io.from_finite_element_model(model).analysis["parameters"]["title"] == "NaN"


def test_invalid_partition_metric(tmp_path):
    from solveur.large.distributed_model import inspect_distributed_large_model, load_distributed_large_model

    pytest.importorskip("h5py")
    path = io.save_large_model(fixture_model(), tmp_path / "ok.h5")
    part = load_distributed_large_model(path, SingleRank())
    report = inspect_distributed_large_model(part, SingleRank(), solution_metrics={"residual": np.nan})
    assert report.status == "FAIL" and "solution_metrics.residual" in report.errors[0]
    json.dumps(report.to_dict(), allow_nan=False)


@pytest.mark.parametrize("key", ["load_values", "fixed_dofs", "tet4", "nodes", "material_ids"])
def test_partition_checks_shapes_before_routing(tmp_path, key):
    from solveur.large.distributed_model import load_distributed_large_model

    h5py = pytest.importorskip("h5py")
    path = io.save_large_model(fixture_model(), tmp_path / "layout.h5")
    with h5py.File(path, "r+") as data:
        del data[key]
        data[key] = [1.0, 2.0]
    with pytest.raises(InputValidationError, match="Invalid distributed"):
        load_distributed_large_model(path, SingleRank())
    with pytest.raises(InputValidationError, match="Invalid or corrupted"):
        io.load_large_model(path)
