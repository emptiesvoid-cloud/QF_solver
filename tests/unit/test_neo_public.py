"""Software-only facade exercise. All physical kernels are replaced before routing."""
import json
from types import SimpleNamespace
from xml.etree import ElementTree

import numpy as np
import pytest

from solveur.api.public import load_model, solve_model, save_result, save_result_csv, save_result_vtu
from solveur.compatibility import preflight_model
from solveur.core.analyses import neo_hookean as neo
from solveur.core.model import FiniteElementModel
from solveur.verification.traceability import scope_for_model
from solveur.io.json_reader import JsonModelReader
from solveur.mesh.validation import MeshReport


def data(kind="TET4"):
    nodes = [[0,0,0], [1,0,0], [0,1,0], [0,0,1]]
    if kind == "HEX8":
        nodes = [[x,y,z] for z in (0,1) for x,y in ((0,0),(1,0),(1,1),(0,1))]
    return dict(schema_version=1, units={"system": "SI"}, verification_profile="engineering",
                nodes=nodes, elements=[dict(type=kind, nodes=list(range(len(nodes))), material="solid")],
                materials={"solid": dict(type="compressible_neo_hookean", mu=30e9, bulk_modulus=60e9)},
                fixed_dofs=[dict(node=n, dofs=["UX","UY","UZ"]) for n,p in enumerate(nodes) if p[0]==0],
                loads=[dict(node=1, dof="UX", value=100.)],
                analysis=dict(type="nonlinear_static", method="newton_raphson",
                              parameters={"load_increments": 2, "max_iterations": 12}))


@pytest.mark.parametrize("kind", ["TET4", "HEX8"])
@pytest.mark.parametrize("mode", ["python", "json"])
def test_facade(monkeypatch, tmp_path, kind, mode):
    raw = data(kind)
    # Exact net of 100 N on UX despite adverse ordering. Support load is a reaction only.
    values = (1e18, 100., -1e18) if mode == "json" else (1e18, -1e18, 100.)
    raw["loads"] = [dict(node=1, dof="UX", value=f) for f in values]
    raw["loads"].append(dict(node=0, dof="UX", value=1e15))
    if mode == "json":
        path = tmp_path / "input.json"
        path.write_text(json.dumps(raw))
        model = load_model(path)
    else:
        model = FiniteElementModel.from_raw(**raw)
    assert preflight_model(model).status == "EXPERIMENTAL_ROUTE"
    monkeypatch.setattr(neo, "MeshValidator", lambda: SimpleNamespace(
        validate=lambda m: MeshReport(status="WARNING", warnings=["software double"])))
    count = 8 if kind == "HEX8" else 1
    calls = []
    def operators(x, cells, u, law):
        eye = np.repeat(np.eye(3)[None], count, axis=0)
        return SimpleNamespace(energy=0.5, deformation=eye, first_piola=eye*3, second_piola=eye*3,
                               weights=np.ones(count)/count, force=np.zeros_like(u))
    def advance(x, cells, law, accepted, fixed, prescribed, target, *, max_steps):
        assert target[0, 0] == 0.
        calls.append(float(target[1, 0]))
        result = operators(x, cells, accepted, law)
        result.force = target.copy()
        return accepted.copy(), result, np.array([[0.,0.]])
    name = kind.lower() + "_neo_hookean"
    monkeypatch.setattr(neo, name, SimpleNamespace(increment=advance, assemble=operators))
    if mode == "python":
        model.materials["solid"].update(mu=np.float32(3e4), bulk_modulus=np.int64(60000))
    result = solve_model(model)
    assert calls == [50.,100.]
    assert result.solver["reactions"][0][0] == -1e15
    assert scope_for_model(model) is None
    from solveur.api.public import inspect_model
    with pytest.raises(ValueError, match="Operator inspection unavailable"):
        inspect_model(model)
    from solveur.api.public import save_model
    input_file = tmp_path / "roundtrip.json"
    save_model(model, input_file)
    assert load_model(input_file).materials == model.materials
    if mode == "json":
        from solveur.cli.main import main
        assert main(["solve", "--input", str(input_file), "--output", str(tmp_path / "cli.json")]) == 0
        assert json.loads((tmp_path / "cli.json").read_text())["run_verdict"] == "WARNING"
        assert calls == [50.,100.,50.,100.]
    assert result.run_verdict.value == "WARNING"
    path = tmp_path / "result.json"
    save_result(result, path)
    output = json.loads(path.read_text())
    assert output["qualification_summary"]["status"] == "WARNING"
    cell = output["element_results"][0]
    assert len(cell["integration_points"]) == count
    assert cell["stress"] == pytest.approx([3., 3., 3., 0., 0., 0.])
    assert output["nodal_results"][1]["hydrostatic_pressure"] == pytest.approx(-3.)
    paths = save_result_csv(result, tmp_path / "tables", model)
    assert "stress" in paths["element_results"].read_text()
    save_result_vtu(result, model, tmp_path / "out.vtu")
    arrays = {e.get("Name"): e.text for e in ElementTree.parse(tmp_path / "out.vtu").iter("DataArray")}
    assert not any((n or "").startswith("Shell") for n in arrays)
    assert len(arrays["GreenLagrangeEngineering"].split()) == 6
    assert list(map(float, arrays["CauchyStressPa"].split())) == pytest.approx(cell["stress"])


@pytest.mark.parametrize("failure", [
    "units", "qualification", "linear", "quasi", "negative", "nan", "bool", "typo",
    "warped", "inverted", "repeat", "fractional", "index", "unsupported", "density",
    "schema", "units_empty", "zero", "duplicate", "nodes", "mixed", "unknown", "increments",
])
def test_refusals_before_operator(failure):
    raw = data("HEX8")
    mat = raw["materials"]["solid"]
    if failure == "schema":
        raw["schema_version"] = 1.5
    elif failure == "units_empty":
        raw["units"] = {}
    elif failure == "units":
        raw["units"]["system"] = "mm"
    elif failure == "qualification":
        raw["verification_profile"] = "qualification"
    elif failure == "linear":
        raw["analysis"] = "linear_static"
    elif failure == "quasi":
        mat["bulk_modulus"] = 1e15
    elif failure == "negative":
        mat["mu"] = -3.
    elif failure == "nan":
        mat["mu"] = np.nan
    elif failure == "bool":
        mat["mu"] = True
    elif failure == "typo":
        raw["analysis"]["parameters"]["max_it"] = 3
    elif failure == "warped":
        raw["nodes"][6][2] = 1.01
    elif failure == "inverted":
        for row in raw["nodes"]:
            row[2] *= -1
    elif failure == "repeat":
        raw["elements"][0]["nodes"][0] = 1
    elif failure == "fractional":
        raw["elements"][0]["nodes"][0] = 0.1
    elif failure == "index":
        raw["loads"][0]["node"] = True
    elif failure == "unsupported":
        raw["analysis"]["method"] = "arc_length"
    elif failure == "density":
        mat["density"] = 1
    elif failure == "zero":
        mat["mu"] = 0
    elif failure == "duplicate":
        raw["analysis"]["load_increments"] = 1
    elif failure == "nodes":
        raw["nodes"][0][0] = False
    elif failure == "mixed":
        raw["elements"].append(dict(type="TET4", nodes=[0,1,3,4], material="solid"))
    elif failure == "unknown":
        raw["elements"][0]["material"] = "wrong"
    elif failure == "increments":
        raw["analysis"]["parameters"]["load_increments"] = 101
    for factory in (JsonModelReader().from_dict, lambda d: FiniteElementModel.from_raw(**d)):
        with pytest.raises(ValueError):
            preflight_model(factory(raw)).raise_for_error()


def test_typed_model_cannot_normalize_invalid_schema_or_units():
    from dataclasses import replace
    model = FiniteElementModel.from_raw(**data())
    for change in ({"units": {}}, {"schema_version": True}):
        with pytest.raises(ValueError):
            replace(model, **change)
    model.schema_version = True
    assert not preflight_model(model).ok
    raw = data()
    raw["nodes"][1][0] = 10 ** 400
    with pytest.raises(ValueError):
        FiniteElementModel.from_raw(**raw)
