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
