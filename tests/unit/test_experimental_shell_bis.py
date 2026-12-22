"""M2-I1 BIS. Input-only contracts, without a kernel, assembly, or solution."""

from copy import deepcopy
from dataclasses import replace
from itertools import permutations
import json
import math
from pathlib import Path
import warnings

import pytest

import qf_solver as qf
from solveur.experimental.shells import contracts as ports


def sheet(variant="N", *, pair=False):
    points = [[0, 0, 0], [2, 0, 0], [2, 1, 0], [0, 1, 0]]
    cells = [[0, 1, 2, 3]]
    if pair:
        points.extend([[3, 0, 0], [3, 1, 0]])
        cells.append([1, 4, 5, 2])
    return {
        "format": "qf.experimental.shell/1",
        "formulation": "QF-MITC4D",
        "stabilization": variant,
        "analysis": {"type": "linear_static", "method": "direct", "parameters": {}},
        "units": {"system": "SI"},
        "nodes": points,
        "elements": [{"nodes": cell, "material": "s", "type": "QF-MITC4D", "sector": "a"} for cell in cells],
        "materials": {"s": {"type": "shell_isotropic", "E": 9e9, "nu": 0.25, "t": 0.005}},
        "geometry": {
            "surface": "plane",
            "seams": [],
            "positive_face": "+d",
            "sectors": [{"id": "a", "source": "table:qa/v3", "directors": [[i, 0, 0, 1] for i in range(len(points))]}],
        },
        "loads": [],
        "fixed_dofs": [],
        "distributed_loads": [],
    }


def closed(doc, *, thin, causes=("MITC4D_PUBLIC_EXCLUDED",)):
    model = qf.experimental_model_from_dict(doc)
    report = qf.inspect_experimental_model(model)
    assert not report.available and not report.domain_verified and report.qualification == "NONE"
    if thin:
        causes = ("THIN_ROUTE_NOT_ADMITTED", "INDEPENDENT_ATTESTATION_REQUIRED")
    assert tuple(c.value for c in report.causes) == causes
    assert report.status.value == causes[0]
    with pytest.raises(qf.ExperimentalShellError) as refusal:
        qf.solve_experimental_model(model, allow_experimental=True)
    assert (refusal.value.stage, refusal.value.code, refusal.value.causes) == ("preflight", causes[0], causes)
    return model


@pytest.mark.parametrize("variant", ["N", "D"])
@pytest.mark.parametrize("loaded", [1, 2])
def test_director_projection_follows_physical_support(variant, loaded):
    doc = sheet(variant)
    doc["geometry"]["sectors"][0]["directors"][1][1] = 2.0**-42
    for order in permutations(range(4)):
        current = deepcopy(doc)
        current["nodes"] = [doc["nodes"][i] for i in order]
        table = current["geometry"]["sectors"][0]["directors"]
        for row in table:
            row[0] = order.index(row[0])
        table.reverse()
        current["loads"] = [{"node": order.index(loaded), "dof": "UX", "value": 1.0}]
        for start in range(4):
            current["elements"][0]["nodes"] = [order.index((j + start) % 4) for j in range(4)]
            closed(current, thin=loaded == 1)


@pytest.mark.parametrize("variant", ["N", "D"])
@pytest.mark.parametrize("edge", [None, 0, 1, 2, 3])
def test_traction_checks_each_supported_direction_and_sums_per_support(variant, edge):
    doc = sheet(variant)
    doc["geometry"]["sectors"][0]["directors"][1][1] = 2.0**-42
    action = {"element": 0, "coordinate_system": "global", "value": [1.0, 0.0, 0.0]}
    if edge is None:
        action.update(type="surface_traction", follower=False)
    else:
        action.update(type="edge_traction", edge=edge)
    doc["distributed_loads"] = [action]
    closed(doc, thin=edge in (None, 0, 1))
    doc["distributed_loads"].append(dict(action, value=[-1.0, 0.0, 0.0]))
    closed(doc, thin=False)


@pytest.mark.parametrize("variant", ["N", "D"])
def test_disjoint_supports_and_traversal(variant):
    doc = sheet(variant, pair=True)
    doc["loads"] = [{"node": n, "dof": "UZ", "value": v} for n, v in [(1, 1e20), (1, 1), (1, -1e20), (2, -1)]]
    closed(doc, thin=True)
    doc["elements"].reverse()
    doc["loads"].reverse()
    closed(doc, thin=True)
    doc["loads"][0]["node"] = 1
    closed(doc, thin=False)


@pytest.mark.parametrize("variant", ["N", "D"])
def test_plane_certificate_has_no_privileged_vertex(variant):
    # Each extreme is close to the middle, but the extremes disagree.
    doc = sheet(variant)
    doc["geometry"]["sectors"][0]["directors"][1][1] = 7e-13
    doc["geometry"]["sectors"][0]["directors"][2][1] = -7e-13
    for _ in range(4):
        with pytest.raises(qf.ExperimentalShellError, match="FALSE_PLANE"):
            qf.experimental_model_from_dict(doc)
        doc["nodes"] = doc["nodes"][1:] + doc["nodes"][:1]
        doc["elements"][0]["nodes"] = [(j - 1) % 4 for j in doc["elements"][0]["nodes"]]
        for row in doc["geometry"]["sectors"][0]["directors"]:
            row[0] = (row[0] - 1) % 4


def plate(origin):
    doc = sheet()
    del doc["stabilization"]
    doc["formulation"] = "QF-HCT3"
    axes = [[0.6, 0.8, 0.0], [0.0, 0.0, 1.0], [0.8, -0.6, 0.0]]
    doc["geometry"] = {"surface": "plane", "origin": origin, "axes": axes}
    doc["trace_constraints"] = []
    doc["elements"] = [{"nodes": [0, 1, 2], "material": "s", "type": "QF-HCT3"}]
    doc["nodes"] = [origin.copy(), [a + 2.7 * x for a, x in zip(origin, axes[0])], [*origin[:2], origin[2] + 1]]
    return doc


@pytest.mark.parametrize("origin", [[0, 0, 0], [0, 0, 11], [4, 8, -3]])
def test_rotated_rounding_cell_has_an_actual_plane_witness(origin):
    doc = plate(origin)
    source = deepcopy(doc)
    model = closed(doc, thin=False, causes=("HCT_DOMAIN_NOT_ADMITTED",))
    assert model.to_dict() == source == doc
    doc["nodes"][1][0] = math.nextafter(doc["nodes"][1][0], math.inf)
    doc["nodes"][1][0] = math.nextafter(doc["nodes"][1][0], math.inf)
    with pytest.raises(qf.ExperimentalShellError, match="FALSE_PLANE"):
        qf.experimental_model_from_dict(doc)


def test_no_projection_or_roundoff_floor():
    doc = plate([0, 0, 0])
    doc["nodes"][1][0] = math.nextafter(1.62, math.inf)
    with pytest.raises(qf.ExperimentalShellError, match="FALSE_PLANE"):
        qf.experimental_model_from_dict(doc)
    doc["geometry"]["axes"] = [[1, 0, 0], [0, 1, 0], [0, 0, 1]]
    doc["nodes"] = [[0, 0, 0], [1, 0, math.ulp(0.0)], [0, 1, 0]]
    with pytest.raises(qf.ExperimentalShellError, match="FALSE_PLANE"):
        qf.experimental_model_from_dict(doc)
    doc["nodes"][1] = [0, 0, 0]
    with pytest.raises(qf.ExperimentalShellError, match="COINCIDENT_VERTEX"):
        qf.experimental_model_from_dict(doc)


@pytest.mark.parametrize("variant", ["N", "D"])
def test_source_binding_is_external_and_mesh_specific(variant):
    doc = sheet(variant, pair=True)
    model = closed(doc, thin=False)
    record = b"synthetic producer, table data, coordinates, SI, v3"
    receipt = ports.DirectorBinding.observed(model, record)
    receipt.require_model(model, record)
    with pytest.raises(ValueError):
        receipt.require_model(model, b"")
    with pytest.raises(ValueError):
        receipt.require_model(model, record + b"changed")
    for item in ("mesh", "atlas", "version"):
        alt = deepcopy(doc)
        if item == "mesh":
            alt["nodes"][4][0] = 3.25
        elif item == "atlas":
            alt["geometry"]["sectors"][0]["directors"][0][1] = 2.0**-42
        else:
            alt["geometry"]["sectors"][0]["source"] = "table:qa/v4"
        with pytest.raises(ValueError, match="mismatch"):
            receipt.require_model(closed(alt, thin=False), record)


@pytest.mark.parametrize("variant", ["N", "D"])
def test_shared_node_has_one_force_and_no_parent(variant):
    doc = sheet(variant, pair=True)
    doc["loads"] = [{"node": 1, "dof": "UX", "value": v} for v in (1, 5, -6)]
    model = closed(doc, thin=False)
    scope = ports.Scope(model.request.selection, model.semantic_sha256, "test", "test", "test")
    ref = ports.OperandRef("force", "0" * 64, (3,), "test", "N", "global")
    support = ports.NodalSupport(1, (0, 1, 2))
    load = ports.GeneralizedLoad(scope, None, "primary", support, ref)
    ports.require_nodal_coverage(model, scope, [load])
    for invalid in [[], [load, load], [replace(load, support=ports.NodalSupport(1, (0, 2)))]]:
        with pytest.raises(ValueError):
            ports.require_nodal_coverage(model, scope, invalid)
    for change in ({"parent": 0}, {"channel": "independent"}, {"values": replace(ref, unit="N m")}):
        with pytest.raises(ValueError):
            replace(load, **change)
    with pytest.raises(ValueError):
        ports.NodalSupport(1, (0, 0))
    with pytest.raises(ValueError):
        ports.require_nodal_coverage(model, replace(scope, domain_revision="shell-input/1"), [load])


@pytest.mark.parametrize("family", ["MITC3", "MITC4"])
def test_raw_metadata_does_not_change_type_or_defaults(family, caplog):
    path = Path(__file__).resolve().parents[2] / "examples" / (family.lower() + "_shell_static.json")
    data = json.loads(path.read_text(encoding="utf-8"))
    args = {k: data[k] for k in ("nodes", "elements", "materials")}
    raw = qf.FiniteElementModel.from_raw
    base = raw(**args)
    element = args["elements"][0]
    caplog.clear()
    for hint in [{"formulation": "legacy"}, {"stabilization": None}, {"stabilization": {"legacy": True}}]:
        trial = dict(args, elements=[dict(element, **hint), *args["elements"][1:]])
        with warnings.catch_warnings():
            warnings.simplefilter("error")
            assert raw(**trial).elements == base.elements
    assert not caplog.records
    for hint in (
        {"formulation": "QF-HCT3"},
        {"formulation": "QF-MITC4D"},
        {"stabilization": "N"},
        {"stabilization": "D"},
        {"formulation": "QF-MITC4D", "stabilization": "N"},
    ):
        trial = dict(args, elements=[dict(element, **hint), *args["elements"][1:]])
        caplog.clear()
        with warnings.catch_warnings():
            warnings.simplefilter("error")
            result = raw(**trial)
        assert len(caplog.records) == 1
        assert caplog.records[0].levelname == "WARNING"
        assert f"explicit legacy type {family}" in caplog.messages[0]
        assert result.elements == base.elements and result.analysis == base.analysis
        assert result.verification_profile == base.verification_profile
    for kind in ("QF-MITC4D", "QF-HCT3", "QF-MITC4D-N", "QF-MITC4D-D"):
        with pytest.raises(qf.InputValidationError, match="experimental model API"):
            raw(**dict(args, elements=[dict(element, type=kind), *args["elements"][1:]]))
