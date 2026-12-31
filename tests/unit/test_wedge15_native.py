"""Software-only checks. No element operator, assembled system or solve."""

from copy import deepcopy
import json
from types import SimpleNamespace
import xml.etree.ElementTree as ET

import numpy as np
import pytest

from solveur.core.assembly.assembler import GlobalAssembler
from solveur.core.assembly.plan import AssemblyPlan
from solveur.core.model import ElementDefinition, FiniteElementModel
from solveur.elements.registry import ElementRegistry
from solveur.elements.solid.wedge15 import Wedge15Element
from solveur.elements.solid.wedge15_reference import EDGES, FACES, NODES
from solveur.io.json_reader import JsonModelReader
from solveur.io.model_writer import JsonModelWriter, model_to_dict
from solveur.io.vtu_writer import VtuResultWriter
from solveur.loads.entities import BodyLoad, SurfaceLoad, Wedge15NodalTraction
from solveur.loads.integration import DistributedLoadIntegrator
from solveur.mesh.validation import MeshValidator
from solveur.mesh.wedge15 import require_model, require_static


@pytest.fixture(autouse=True)
def software_only(monkeypatch):
    def forbidden(*args, **kwargs):
        pytest.fail("A physical operator was reached")

    def rank_stub(model, dofs, details, warnings):
        details["mechanical_rank"] = {"checked": False, "reason": "software-only stub"}

    for key in ("__init__", "b_matrix", "integration_data", "stiffness", "body_force_vector",
                "face_load_vector", "stress_at", "strain_at", "integration_point_results"):
        monkeypatch.setattr(Wedge15Element, key, forbidden)
    for key in vars(GlobalAssembler):
        if key.startswith(("assemble", "_assemble", "_matrix")):
            monkeypatch.setattr(GlobalAssembler, key, forbidden)
    monkeypatch.setattr(MeshValidator, "_check_mechanical_rank", staticmethod(rank_stub))


def raw():
    return dict(nodes=[list(x) for x in NODES],
                elements=[dict(type="WEDGE15", nodes=list(range(15)), material="m")],
                materials={"m": dict(type="isotropic_3d", E=120, nu=0.25)},
                fixed_dofs=[dict(node=n, dofs=["UX", "UY", "UZ"]) for n in FACES[0]])


def grid():
    data = raw()
    ids = {}
    data["elements"] = []
    for z in range(2):
        for tri in (((0, 0), (1, 0), (1, 1)), ((0, 0), (1, 1), (0, 1))):
            points = [(a, b, z + k) for k in (0, 1) for a, b in tri]
            points.extend(tuple((x + y) / 2 for x, y in zip(points[i], points[j])) for i, j in EDGES)
            cell = [ids.setdefault(p, len(ids)) for p in points]
            data["elements"].append(dict(type="WEDGE15", nodes=cell, material="m"))
    data["nodes"] = [list(p) for p in ids]
    data["fixed_dofs"] = [dict(node=n, dofs=["UX", "UY", "UZ"]) for p, n in ids.items() if not p[2]]
    return data


def rejected(data):
    for decoder in (lambda d: FiniteElementModel.from_raw(**d), JsonModelReader().from_dict):
        with pytest.raises(ValueError) as caught:
            decoder(deepcopy(data))
        assert str(caught.value).strip()


def test_registry_and_python_plan():
    data = raw()
    data["elements"][0]["nodes"] = np.arange(15, dtype=np.int32)
    model = FiniteElementModel.from_raw(**data)
    spec = ElementRegistry.get("wedge15")
    assert (spec.factory, spec.node_count, spec.dofs, spec.material_types) == (
        Wedge15Element, 15, ("UX", "UY", "UZ"), ("isotropic_3d",))
    dofs = model.dof_manager()
    plan = AssemblyPlan.build(model, dofs)
    assert plan.ndof == 45 and plan.matches(model, dofs)
    assert plan.elements[0].entry_count == 2025
    np.testing.assert_array_equal(plan.elements[0].global_dofs, np.arange(45))
    np.testing.assert_array_equal(plan.elements[0].coordinates, NODES)
    assert [dofs.index(8, d) for d in spec.dofs] == [24, 25, 26]


def test_two_layer_interfaces_and_diagnostics():
    model = JsonModelReader().from_dict(grid())
    report = MeshValidator().validate(model)
    assert not report.errors, report.errors
    assert report.details["mechanical_rank"]["checked"] is False
    assert report.details["wedge15"] == dict(shared_tri6=2, shared_quad8=2, boundary_faces=12,
                                             scope="affine_linear_static", qualified=False)
    plan = GlobalAssembler().prepare_plan(model, model.dof_manager())
    assert plan.ndof == 105
    for entry in plan.elements:
        actual = entry.global_dofs.tolist()
        assert actual == [n * 3 + d for n in entry.definition.nodes for d in range(3)]
    for i, j, count in ((0, 1, 24), (0, 2, 18)):
        assert len(set(plan.elements[i].global_dofs) & set(plan.elements[j].global_dofs)) == count


def test_six_orientations_and_reflections():
    lookup = {frozenset(pair): i + 6 for i, pair in enumerate(EDGES)}
    assert [len(f) for f in FACES] == [6, 6, 8, 8, 8]
    for f in FACES:
        ring = list(f[:len(f) // 2])
        assert tuple(lookup[frozenset(pair)] for pair in zip(ring, ring[1:] + ring[:1])) == f[len(ring):]
    for k in range(3):
        for flip in (False, True):
            bottom = [(k + i * (-1 if flip else 1)) % 3 for i in range(3)]
            top = [i + 3 for i in bottom]
            for reverse in (False, True):
                vertices = top + bottom if reverse else bottom + top
                cell = vertices + [lookup[frozenset((vertices[i], vertices[j]))] for i, j in EDGES]
                data = raw()
                data["elements"][0]["nodes"] = cell
                if reverse == flip:
                    model = JsonModelReader().from_dict(data)
                    assert model.elements[0].nodes == tuple(cell)
                else:
                    rejected(data)


def test_json_load_round_trip(tmp_path):
    data = grid()
    loads = [dict(type="pressure", element=0, face=0, value=2),
             dict(type="surface_traction", element=3, face=1, value=[1, 2, 3]),
             dict(type="body_force", value=[4, 5, 6], elements=[1, 3])]
    for f, face in enumerate(FACES):
        loads.append(dict(type="surface_traction_nodal", element=0, face=f,
                          nodal_values=[[n, f, -n] for n in face]))
    data.update(distributed_loads=loads, loads=[dict(node=12, dof="UZ", value=3.0)])
    original = deepcopy(data)
    model = FiniteElementModel.from_raw(**data)
    assert data == original
    path = tmp_path / "input.json"
    JsonModelWriter().write(model, path)
    copy = JsonModelReader().read(path)
    assert model_to_dict(copy) == model_to_dict(model)
    np.testing.assert_array_equal(copy.nodes, original["nodes"])
    for i, load in enumerate(copy.distributed_loads[3:]):
        assert isinstance(load, Wedge15NodalTraction)
        assert tuple(v[0] for v in load.nodal_values) == FACES[i]
    report = MeshValidator().validate(copy)
    assert not report.errors, report.errors


def test_reject_connectivity_before_conversion():
    for value in (True, False, 1.0, 1.1, "1", -1, 15, None, np.bool_(True)):
        data = raw()
        ids = data["elements"][0]["nodes"]
        ids[1] = value
        rejected(data)
        with pytest.raises(ValueError, match="INDEX|CONNECTIVITY"):
            if value == 15:
                FiniteElementModel.from_raw(**data)
            else:
                ElementDefinition("WEDGE15", tuple(ids), "m")
    for ids in (list(range(14)), list(range(16)), [0] * 15, list(range(14)) + [13]):
        data = raw()
        data["elements"][0]["nodes"] = ids
        rejected(data)
    data = raw()
    data["elements"].append(deepcopy(data["elements"][0]))
    rejected(data)


def test_reject_index_and_edge_aliases(tmp_path):
    for value in (True, False, "1", 1.0, 1.2, 5, -1, None):
        for key in ("face", "element"):
            item = dict(type="pressure", element=0, face=1, value=3)
            item[key] = value
            rejected(dict(raw(), distributed_loads=[item]))
            if key == "face":
                path = tmp_path / "input.json"
                path.write_text(json.dumps(dict(raw(), distributed_loads=[item])), encoding="utf-8")
                with pytest.raises(ValueError):
                    JsonModelReader().read(path)
        for kind in ("edge_traction", "line_load", "pressure"):
            item = dict(type=kind, element=0, edge=value, face=2, value=2)
            rejected(dict(raw(), distributed_loads=[item]))
    for target in ([False], [0.0], [0, 0], ["0"], [], [1]):
        rejected(dict(raw(), distributed_loads=[dict(type="body_force", elements=target, value=[1, 2, 3])]))
    for index in ("0", 0.0, False):
        rejected(dict(raw(), loads=[dict(node=index, dof="UX", value=1)]))
        rejected(dict(raw(), fixed_dofs=[dict(node=index, dofs=["UX"])]))


def test_static_scope_and_material_refusals():
    for name in ("modal", "harmonic_response", "transient_dynamic", "nonlinear_static",
                 "geometric_nonlinear_static", "linear_buckling"):
        rejected(dict(raw(), analysis=name))
    for options in (dict(kinematics="large_strain"), dict(large_deformation=True),
                    dict(method="cg"), dict(parameters={"plasticity": True})):
        rejected(dict(raw(), analysis=dict(type="linear_static", **options)))
    for kind in ("orthotropic_3d", "nonlinear_isotropic_3d", "plasticity", "neo_hookean", "hyperelastic"):
        rejected(dict(raw(), materials={"m": dict(type=kind, E=120, nu=0.25)}))
    for props in ({"nu": -1}, {"nu": 0.5}, {"E": 0}, {"E": True}, {"nu": np.nan},
                  {"density": -1}, {"E": np.inf}, {"plasticity": {}}, {"rho": 1, "density": 2}):
        data = raw()
        data["materials"]["m"].update(props)
        rejected(data)
    for profile in ("qualification", "strict", "quick"):
        rejected(dict(raw(), verification_profile=profile))
    data = raw()
    data["elements"].append(dict(type="WEDGE6", material="m", nodes=list(range(6))))
    rejected(data)
    with pytest.raises(ValueError, match="mass"):
        require_static(FiniteElementModel.from_raw(**raw()), mass=True)


def test_refuse_mutation_before_plan_and_serialization():
    model = FiniteElementModel.from_raw(**raw())
    dofs = model.dof_manager()
    model.nodes[6, 0] = np.nextafter(0.5, 1)
    for operation in (lambda: AssemblyPlan.build(model, dofs), lambda: model_to_dict(model)):
        with pytest.raises(ValueError, match="MIDPOINT"):
            operation()
    report = MeshValidator().validate(model)
    assert report.status == "FAIL" and "MIDPOINT" in report.errors[0]
    model = FiniteElementModel.from_raw(**raw())
    model.distributed_loads.append(SurfaceLoad(0, "pressure", 2, True))
    with pytest.raises(ValueError, match="INDEX"):
        require_model(model)


def test_geometry_and_shared_identity_refusals():
    for node in range(6, 15):
        data = raw()
        data["nodes"][node][1] += 2.0**-40
        rejected(data)
    for value in (0.25, 2.0**-48, np.nan, True, "0"):
        data = raw()
        data["nodes"][4][1] = value
        rejected(data)
    for factor in (0, -1, 2.0**-33):
        data = raw()
        for x in data["nodes"]:
            x[2] *= factor
        rejected(data)
    for exponent in (-30, -10, 0, 10, 30):
        data = raw()
        data["nodes"] = (np.array(NODES) * 2.0**exponent).tolist()
        assert require_model(JsonModelReader().from_dict(data))["boundary_faces"] == 5
    data = grid()
    ids = data["elements"][1]["nodes"]
    data["nodes"].append(list(data["nodes"][ids[6]]))
    ids[6] = len(data["nodes"]) - 1
    rejected(data)


def test_unsupported_loads_and_trace_dimensions():
    for f, count in ((0, 8), (1, 5), (2, 6), (3, 9), (4, 4)):
        rejected(dict(raw(), distributed_loads=[dict(type="surface_traction_nodal", element=0, face=f,
                                                      nodal_values=[[1, 0, 0]] * count)]))
    for change in (dict(follower=True), dict(coordinate_system="local"), dict(value=True),
                   dict(value=float("inf")), dict(type="gravity"), dict(edge=0), dict(type="surface_traction")):
        row = dict(type="pressure", element=0, face=0, value=1)
        row.update(change)
        rejected(dict(raw(), distributed_loads=[row]))
    with pytest.raises(ValueError, match="INDEX"):
        Wedge15NodalTraction(0, np.bool_(True), ((0, 0, 0),) * 6)


def test_anchored_nonzero_prescription():
    data = raw()
    equation = dict(terms=[dict(node=3, dof="UZ", coefficient=1),
                           dict(node=0, dof="UZ", coefficient=-1)], value=0.125)
    data["multipoint_constraints"] = [equation]
    model = JsonModelReader().from_dict(data)
    copy = JsonModelReader().from_dict(model_to_dict(model))
    assert copy.multipoint_constraints[0].value == 0.125
    assert copy.multipoint_constraints[0].dependent.node == 3
    report = MeshValidator().validate(copy)
    assert not report.errors, report.errors
    rejected(dict(data, multipoint_constraints=[equation, equation]))
    for term, name, value in ((0, "node", 0), (0, "node", 3.0), (1, "node", 4), (1, "node", False),
                              (0, "coefficient", 2), (1, "dof", "RX")):
        invalid = deepcopy(data)
        invalid["multipoint_constraints"][0]["terms"][term][name] = value
        rejected(invalid)


def test_distributed_dispatch_on_opaque_doubles(monkeypatch):
    def body(x, force):
        assert np.array_equal(x, NODES)
        return ("body", tuple(force))

    def face(x, number, **kwargs):
        assert np.array_equal(x, NODES)
        return (number, {key: np.shape(value) for key, value in kwargs.items()})

    monkeypatch.setattr(Wedge15Element, "body_force_vector", staticmethod(body))
    monkeypatch.setattr(Wedge15Element, "face_load_vector", staticmethod(face))
    rows = [dict(type="body_force", value=[4, 5, 6]), dict(type="pressure", element=0, face=0, value=2),
            dict(type="surface_traction", element=0, face=3, value=[1, 2, 3])]
    rows.extend(dict(type="surface_traction_nodal", element=0, face=f, nodal_values=[[0, 0, 1]] * len(FACES[f]))
                for f in (1, 4))
    model = FiniteElementModel.from_raw(**dict(raw(), distributed_loads=rows))
    integrator = DistributedLoadIntegrator()
    items = model.distributed_loads
    assert integrator._body_vector(model, 0, items[0]) == ("body", (4, 5, 6))
    assert [integrator._surface_vector(model, item) for item in items[1:]] == [
        (0, {"pressure": ()}), (3, {"traction": (3,)}),
        (1, {"traction": (6, 3)}), (4, {"traction": (8, 3)})]


def test_vtu_preserves_all_nodes_and_components(tmp_path):
    model = FiniteElementModel.from_raw(**raw())
    row = dict(element=0, type="WEDGE15", location="integration_average",
               stress=list(range(6)), strain=list(range(6, 12)))
    values = np.arange(45) + np.nextafter(0.5, 1)
    result = SimpleNamespace(displacements=values, dofs=model.dof_manager(),
                             element_results=[row], nodal_results=[])
    target = tmp_path / "metadata.vtu"
    VtuResultWriter().write(result, model, target)
    tree = ET.parse(target)
    piece = tree.find(".//Piece")
    assert piece.attrib == {"NumberOfPoints": "15", "NumberOfCells": "1"}
    arrays = {a.get("Name"): a.text.strip().split() for a in piece.findall(".//DataArray") if a.text}
    assert [int(x) for x in arrays["connectivity"]] == list(range(15))
    assert arrays["offsets"] == ["15"] and arrays["types"] == ["26"]
    np.testing.assert_array_equal(np.array(arrays["Displacement"], dtype=float), values)
    np.testing.assert_array_equal(np.array(arrays["AverageStress"], dtype=float), row["stress"])
    np.testing.assert_array_equal(np.array(arrays["AverageEngineeringStrain"], dtype=float), row["strain"])
    result.element_results = []
    with pytest.raises(ValueError, match="full results"):
        VtuResultWriter().write(result, model, target)


def test_other_solid_families_keep_their_own_decoders():
    for name, count, vtk in (("TET4", 4, 10), ("TET10", 10, 24), ("WEDGE6", 6, 13),
                             ("HEX8", 8, 12), ("HEX20", 20, 25)):
        spec = ElementRegistry.get(name)
        assert spec.node_count == count and spec.factory is not Wedge15Element
        data = raw()
        # Arbitrary coordinates for identity and serialization only.
        data["nodes"] = [[i, i % 3, 0] for i in range(count)]
        data["elements"] = [dict(type=name, material="m", nodes=list(range(count)))]
        data["fixed_dofs"] = []
        if name == "HEX20":
            data["distributed_loads"] = [dict(type="surface_traction_nodal", element=0, face=0,
                                              nodal_values=[[0, 1, 2]] * 8)]
        model = JsonModelReader().from_dict(data)
        assert require_model(model) is None
        expected = list(range(count))
        if name == "HEX20":
            expected = expected[:8] + [8, 11, 13, 9, 16, 18, 19, 17, 10, 12, 14, 15]
        assert VtuResultWriter._cells(model) == (expected, [count], [vtk])
        assert model_to_dict(model)["elements"] == data["elements"]
        if name == "HEX20":
            assert type(model.distributed_loads[0]).__name__ == "Quad8NodalTraction"


def test_public_load_boundary_rejects_before_dispatch():
    model = FiniteElementModel.from_raw(**raw())
    dofs = model.dof_manager()
    for item in (SurfaceLoad(0, "pressure", 2, 1.0), SurfaceLoad(0, "pressure", 1, False),
                 BodyLoad((0, 0, 0), ()), BodyLoad((0, 0, 0), (0, 0))):
        with pytest.raises(ValueError, match="WEDGE15"):
            DistributedLoadIntegrator().integrate_sparse(model, dofs, item, 0)


def test_recovery_dispatch_uses_local_order_on_doubles(monkeypatch):
    from solveur.post import stress

    def fake(index, nodes, material, coords, local):
        assert type(material).__name__ == "SolidMaterial"
        return dict(element=index, ids=nodes, coords=coords.tolist(), labels=local.tolist())

    monkeypatch.setattr(stress, "wedge15_result", fake)
    model = JsonModelReader().from_dict(grid())
    dofs = model.dof_manager()
    labels = np.arange(dofs.ndof)
    rows = stress.StressPostProcessor().element_results(model, dofs, labels)
    assert len(rows) == 4
    for i, row in enumerate(rows):
        ids = model.elements[i].nodes
        assert row["element"] == i and row["ids"] == ids
        assert row["coords"] == [model.nodes[j].tolist() for j in ids]
        assert row["labels"] == [3 * j + k for j in ids for k in range(3)]


def test_router_preflight_is_experimental_and_fail_closed():
    from solveur.compatibility.descriptors import get_element_descriptor
    from solveur.compatibility.preflight import check_compatibility, preflight_model

    descriptor = get_element_descriptor("WEDGE15")
    assert descriptor.face_topology == ("TRI6", "TRI6", "QUAD8", "QUAD8", "QUAD8")
    assert descriptor.registry_capability_refs == () and descriptor.mass_availability == "none"
    data = grid()
    data["distributed_loads"] = [dict(type="surface_traction_nodal", element=0, face=0,
                                      nodal_values=[[0, 0, 1]] * 6)]
    model = JsonModelReader().from_dict(data)
    report = preflight_model(model)
    assert report.ok and report.status == "EXPERIMENTAL_ROUTE"
    assert report.qualified_scope is None and report.mesh_quality is None
    assert len(report.results) == 4 and all(r.reason == "WEDGE15_NATIVE_PENDING" for r in report.results)
    model.nodes[6, 0] += 2**-40
    assert not preflight_model(model).ok
    for option in (dict(analysis="modal"), dict(material_model="nonlinear_isotropic_3d"),
                   dict(formulation_or_route="arc_length"), dict(backend="scipy_dense"),
                   dict(load_categories=("gravity",))):
        args = dict(element_family="WEDGE15", analysis="linear_static", material_model="isotropic_3d")
        args.update(option)
        assert not check_compatibility(**args).ok


def test_public_audit_probes_preserve_identity_before_indexing():
    # The negative fraction would target 0 under truncation. For each value
    # keep the rest of the connectivity valid under that historical cast.
    for value, position in ((-0.75, 0), (1.9, 1), (1.0, 1), ("1", 1), (False, 0),
                            (True, 1), (np.bool_(True), 1), (None, 1)):
        data = raw()
        ids = data["elements"][0]["nodes"]
        ids[position] = value
        rejected(data)
        with pytest.raises(ValueError, match="INDEX"):
            ElementDefinition("WEDGE15", tuple(ids), "m")
        for key in ("face", "edge"):
            for kind in ("pressure", "surface_traction", "surface_traction_nodal"):
                row = dict(type=kind, element=0, face=0)
                if kind == "surface_traction_nodal":
                    row["nodal_values"] = [[1, 0, 0]] * 6
                else:
                    row["value"] = 1 if kind == "pressure" else [1, 0, 0]
                row[key] = value
                rejected(dict(raw(), distributed_loads=[row]))
        model = FiniteElementModel.from_raw(**raw())
        model.distributed_loads.append(SurfaceLoad(0, "pressure", 1, value))
        report = MeshValidator().validate(model)
        assert report.status == "FAIL" and "WEDGE15_INDEX" in report.errors[0]
    for face in range(5):
        row = dict(type="pressure", element=0, face=face, value=1)
        data = dict(raw(), distributed_loads=[row])
        for model in (FiniteElementModel.from_raw(**data), JsonModelReader().from_dict(data)):
            assert model.distributed_loads[0].face == face
