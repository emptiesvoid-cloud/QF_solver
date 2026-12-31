"""Synthetic data only. No assembly, solution or external runner."""
import hashlib
import json
from types import SimpleNamespace
from xml.etree import ElementTree as ET

import pytest

from solveur.verification.vnv_field_support import binding_issue
from tests.helpers.vnv_benchmark import _model, _result, _write_tiny_vtu


@pytest.mark.parametrize("variant", [
    "valid", "renumbered", "even", "reordered", "writer", "same_json", "stale", "same_counts",
    "wrong_connectivity", "inverted", "wrong_type", "offsets", "duplicate_id", "element_id",
    "conflict", "units", "field", "missing", "unknown", "incomplete", "aliased", "NaN",
    "duplicate_field", "bad_run", "digest", "wrong_h", "truncated", "source_failure", "reported",
])
def test_spatial_evidence(tmp_path, variant):
    data = _model(2)
    u = [(0., 0., -x/0.4) for x, _, _ in data["nodes"]]
    result = _result(u)
    art = {k: tmp_path/k for k in ("source_model", "source_result", "deformation_vtu")}
    field = art["deformation_vtu"]
    _write_tiny_vtu(field, data, u)
    doc = ET.parse(field)
    root = doc.getroot()
    conn = root.find(".//Cells/DataArray")
    values = conn.text.split()
    disp = root.find(".//PointData/DataArray")
    if variant == "renumbered":
        for a in (disp, root.find(".//Points/DataArray")):
            v = a.text.split()
            a.text = " ".join(v[3:]+v[:3])
        conn.text = " ".join(str((int(t)-1) % len(u)) for t in values)
        result["displacements"].reverse()
    elif variant == "reordered":
        conn.text = " ".join(values[4:]+values[:4])
    elif variant == "even":
        conn.text = " ".join(values[1:3]+values[:1]+values[3:])
    elif variant == "inverted":
        conn.text = " ".join(values[1::-1]+values[2:])
    elif variant == "writer":
        result["displacements"][1]["dofs"]["UX"] = 1.23456789012345
        v = disp.text.split()
        v[3] = "1.23456789012"
        disp.text = " ".join(v)
    elif variant == "wrong_connectivity":
        conn.text = " ".join(["7"] + values[1:])
    elif variant == "aliased":
        data["nodes"][1] = data["nodes"][0]
    elif variant == "stale":
        data = _model(3)
    elif variant == "same_counts":
        data["nodes"][0][1] = 0.03125
    elif variant == "duplicate_id":
        result["displacements"][1]["node"] = 0
    elif variant == "element_id":
        data["elements"][1]["id"] = 0
    elif variant == "conflict":
        ET.SubElement(root.find(".//PointData"), "DataArray", type="Int32", Name="NodeId",
                      format="ascii").text = "0 1 2 3 4 5 6 7 0"
    elif variant == "units":
        disp.set("unit", "mm")
    elif variant == "bad_run":
        result["run_id"] = "alien"
    elif variant == "field":
        result["displacements"][1]["dofs"]["UX"] = 1.
    elif variant == "source_failure":
        result["diagnostics"] = {"execution_status": "FAIL"}
    elif variant == "same_json":
        result = {"status": "ok"}
    elif variant == "duplicate_field":
        root.find(".//PointData").append(disp)
    elif variant == "NaN":
        disp.text = "nan " + " ".join(disp.text.split()[1:])
    elif variant == "incomplete":
        result["displacements"].pop()
    elif variant == "unknown":
        result["displacements"][0]["node"] = -1
    elif variant == "wrong_type":
        root.find(".//Cells/DataArray[@Name='types']").text = "12 10 10 10 10 10"
    elif variant == "offsets":
        root.find(".//Cells/DataArray[@Name='offsets']").text = "3 8 12 16 20 24"
    doc.write(field)
    if variant == "truncated":
        field.write_bytes(field.read_bytes()[:-10])
    art["source_model"].write_text(json.dumps(data))
    art["source_result"].write_text(json.dumps(result))
    if variant == "missing":
        del art["deformation_vtu"]
    sha = {k: hashlib.sha256(p.read_bytes()).hexdigest() for k, p in art.items()}
    if variant == "digest":
        sha["deformation_vtu"] = "1"*64
    qf = SimpleNamespace(artifacts=art, producer={"run_id": "native"}, units_system="SI",
                         mesh=dict(nodes=len(data["nodes"]), elements=len(data["elements"]),
                                   dofs=3*len(data["nodes"]), characteristic_size=.1 if variant == "wrong_h" else .2),
                         quantities={"tip_uz": SimpleNamespace(value=-2 if variant == "reported" else -1, unit="m")})
    issue = binding_issue(qf, sha, False)
    assert (issue is None) == (variant in ("valid", "renumbered", "even", "reordered", "writer", "same_json")), issue


def test_public_import_of_stale_fields_never_establishes_order(tmp_path):
    from solveur.api import import_cantilever_vnv_study, run_vnv_study
    from tests.helpers.vnv_benchmark import build_cantilever_benchmark_source

    source = build_cantilever_benchmark_source(tmp_path)
    for i in (2, 3, 4):
        # The submitted model and the scalar trend look correct. Only the
        # actual solution and field use the original coarse support.
        path = source / f"tet4_h{i}.json"
        tip = json.loads(path.read_bytes())["displacements"][-1]["dofs"]["UZ"]
        coarse = _model(1)
        vectors = [(0., 0., tip*x/0.4) for x, _, _ in coarse["nodes"]]
        path.write_text(json.dumps(_result(vectors)))
        _write_tiny_vtu(path.with_suffix(".vtu"), coarse, vectors)
    study = import_cantilever_vnv_study(tmp_path/"imported", source_dir=source)
    run = run_vnv_study(study, tmp_path/"review")
    assert run.automated_verdict == "INCONCLUSIVE"
    assert run.convergence[0]["observed_order"] is None
    assert next(r for r in run.checks if r["id"] == "OBSERVATIONS")["status"] == "INCONCLUSIVE"


@pytest.mark.parametrize("old,new", [
    ("", ""), ("10 40", "10 30"), ("20\n30", "20\n20"), ("1 0 0", "2 0 0"),
    ("1 8 8", "1 8 9"), ("3 2 4 1", "3 2 5 1"), ("10 20 30 40", "20 10 30 40"),
    ("4.1 0 8", "4.1 1 8"), ("$EndNodes", "$Nodes"), ("1 4 10 40", "1 5 10 40"),
])
def test_native_ascii_mesh_identity(old, new):
    from solveur.verification.vnv_field_support import _gmsh

    raw = """$MeshFormat
4.1 0 8
$EndMeshFormat
$Nodes
1 4 10 40
3 2 0 4
10
20
30
40
0 0 0
1 0 0
0 1 0
0 0 1
$EndNodes
$Elements
1 1 8 8
3 2 4 1
8 10 20 30 40
$EndElements
"""
    args = ([[0, 0, 0], [1, 0, 0], [0, 1, 0], [0, 0, 1]], [[0, 1, 2, 3]])
    if old:
        assert old in raw
        with pytest.raises(ValueError):
            _gmsh(raw.replace(old, new).encode(), *args)
    else:
        _gmsh(raw.encode(), *args)


@pytest.mark.parametrize("variant", ["shift", "bad_station", "rounded_twist", "wrong_twist"])
def test_declared_precision_witness(tmp_path, variant):
    from tests.helpers.vnv_benchmark import _write_gmsh

    model = _model(3)
    torsion = "twist" in variant
    angle = 0.00007123456789012345
    if torsion:
        vectors = [(0., -angle*x/.4*z, angle*x/.4*y) for x, y, z in model["nodes"]]
        vectors = [tuple(float(format(v, ".12g")) for v in vector) for vector in vectors]
        quantity = {"end_twist": SimpleNamespace(value=angle if variant == "rounded_twist" else angle*1.001,
                                                unit="rad")}
    else:
        vectors = [(0., 0., -x/.4) for x, _, _ in model["nodes"]]
        for point in model["nodes"]:
            point[0] += 100.
            if variant == "bad_station" and point[0] == 100.1:
                point[0] += 1.e-7
        quantity = {"tip_uz": SimpleNamespace(value=-1., unit="m")}
    art = {k: tmp_path/k for k in ("source_model", "source_result", "deformation_vtu")}
    if torsion:
        art["source_mesh"] = tmp_path/"mesh.msh"
        _write_gmsh(art["source_mesh"], model)
    art["source_result"].write_text('{"status":"ok"}')
    art["source_model"].write_text(json.dumps(model))
    _write_tiny_vtu(art["deformation_vtu"], model, vectors)
    hashes = {k: hashlib.sha256(f.read_bytes()).hexdigest() for k, f in art.items()}
    qf = SimpleNamespace(artifacts=art, producer={"run_id": "native"}, units_system="SI",
                         mesh=dict(nodes=15, elements=12, dofs=45, characteristic_size=.1),
                         quantities=quantity)
    issue = binding_issue(qf, hashes, torsion)
    assert (issue is None) == (variant in ("shift", "rounded_twist")), issue
