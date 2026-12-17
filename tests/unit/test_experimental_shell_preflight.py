"""Admission and future-consumer contracts. No element assembly or mechanical call."""

from __future__ import annotations

from dataclasses import replace
import hashlib
from inspect import signature
import json
import math

import pytest

import qf_solver as qf
from solveur.core.analyses.settings import SUPPORTED_METHODS
from solveur.experimental.shells import contracts as ports
from solveur.experimental.shells.model import Address

# Literal R0 catalogue, independently pinned by H3 API_ANALYSIS_CASES.csv.
METHODS = {
    "linear_static": ("auto", "direct", "spsolve", "cg", "conjugate_gradient", "gmres", "bicgstab", "minres"),
    "modal": ("eigh", "eigsh", "lanczos", "lobpcg"),
    "nonlinear_static": ("newton_raphson", "modified_newton", "newton_line_search", "arc_length"),
    "geometric_nonlinear_static": ("newton_raphson",),
    "linear_buckling": ("eigsh",),
    "transient_dynamic": ("newmark", "newmark_average_acceleration", "modal_newmark"),
    "harmonic_response": ("direct_frequency", "harmonic_direct", "modal_superposition"),
    "rotating_modal": ("dense_qep",),
    "campbell": ("complex_mac_hungarian",),
}
IDENTITIES = ("QF-HCT3", "QF-MITC4D-N", "QF-MITC4D-D")


def example(identity="QF-MITC4D-N"):
    plate = identity == "QF-HCT3"
    family = "QF-HCT3" if plate else "QF-MITC4D"
    nodes = [[0, 0, 0], [1, 0, 0], [1, 0.8, 0], [0, 0.8, 0]][: 3 if plate else 4]
    element = {"nodes": list(range(len(nodes))), "material": "skin", "type": family}
    data = {
        "format": "qf.experimental.shell/1",
        "formulation": family,
        "units": {"system": "SI"},
        "analysis": {"type": "linear_static", "method": "direct", "parameters": {}},
        "nodes": nodes,
        "elements": [element],
        "fixed_dofs": [],
        "loads": [],
        "distributed_loads": [],
        "materials": {"skin": {"type": "shell_isotropic", "E": 70e9, "nu": 0.3, "t": 0.02}},
    }
    if plate:
        data["geometry"] = {"surface": "plane", "origin": [0, 0, 0], "axes": [[1, 0, 0], [0, 1, 0], [0, 0, 1]]}
        data["trace_constraints"] = []
    else:
        data["stabilization"] = identity[-1]
        element["sector"] = "sheet"
        data["geometry"] = {
            "surface": "plane",
            "positive_face": "+d",
            "seams": [],
            "sectors": [{"id": "sheet", "source": "table:patch/v1", "directors": [[i, 0, 0, 1] for i in range(4)]}],
        }
    return data


@pytest.mark.parametrize("identity", IDENTITIES)
@pytest.mark.parametrize("analysis,method", [(a, m) for a, items in METHODS.items() for m in items])
def test_analysis_matrix(identity, analysis, method):
    assert SUPPORTED_METHODS == METHODS
    data = example(identity)
    data["analysis"].update(type=analysis, method=method)
    if (analysis, method) != ("linear_static", "direct"):
        with pytest.raises(qf.ExperimentalShellError, match="ANALYSIS"):
            qf.experimental_model_from_dict(data)
    else:
        status = qf.inspect_experimental_model(qf.experimental_model_from_dict(data))
        expected = (qf.ShellAvailability.HCT_DOMAIN_NOT_ADMITTED if identity == "QF-HCT3"
                    else qf.ShellAvailability.INDEPENDENT_ATTESTATION_REQUIRED)
        assert status.status is expected
        assert status.resolved_id.value == identity
        assert status.experimental and not status.available and not status.domain_verified
        assert status.qualification == "NONE"


@pytest.mark.parametrize("identity", IDENTITIES)
def test_closed_execution_and_cross_interface_barrier(monkeypatch, tmp_path, identity):
    from solveur.api import public
    from solveur.core.assembly.assembler import GlobalAssembler
    from solveur.elements.registry import ElementRegistry

    calls = []

    def forbidden(*args, **kwargs):
        calls.append(True)
        raise AssertionError("A passive request crossed into a legacy or mechanical path.")

    model = qf.experimental_model_from_dict(example(identity))
    monkeypatch.setattr(public, "AnalysisRouter", forbidden)
    monkeypatch.setattr(public, "MeshValidator", forbidden)
    monkeypatch.setattr(public, "ModelInspector", forbidden)
    monkeypatch.setattr(public, "JsonModelWriter", forbidden)
    monkeypatch.setattr(public, "enforce_qualification_policy", forbidden)
    monkeypatch.setattr(ElementRegistry, "get", forbidden)
    monkeypatch.setattr(GlobalAssembler, "__init__", forbidden)
    for check in (qf.inspect_model, qf.check_mesh, qf.preflight_model):
        with pytest.raises(qf.ExperimentalShellError, match="WRONG_INTERFACE"):
            check(model)
    with pytest.raises(qf.ExperimentalShellError, match="WRONG_INTERFACE"):
        qf.save_model(model, tmp_path / "legacy.json")
    assert not (tmp_path / "legacy.json").exists()
    with pytest.raises(qf.ExperimentalShellError, match="WRONG_INTERFACE"):
        qf.inspect_experimental_model(object())
    with pytest.raises(TypeError):
        qf.solve_experimental_model(model)
    for value in (1, "yes", False, None):
        with pytest.raises(qf.ExperimentalShellError, match="CONSENT_REQUIRED"):
            qf.solve_experimental_model(model, allow_experimental=value)
    code = "HCT_DOMAIN_NOT_ADMITTED" if identity == "QF-HCT3" else "INDEPENDENT_ATTESTATION_REQUIRED"
    with pytest.raises(qf.ExperimentalShellError, match=code) as refusal:
        qf.solve_experimental_model(model, allow_experimental=True)
    assert refusal.value.stage == "preflight"
    assert identity in str(refusal.value)
    assert not calls


@pytest.mark.parametrize("variant", ["N", "D"])
@pytest.mark.parametrize(
    "factor,move,rotate,cycle", [(1, 0, False, 0), (2, 19, True, 1), (0.5, -8, False, 2), (4, 1, True, 3)]
)
def test_planar_coverage_rejects_a_regime_without_identifying_a_benchmark(variant, factor, move, rotate, cycle):
    d = example("QF-MITC4D-" + variant)
    # Different dimensions, topology, numbering, locations, sections and units of scale.
    points = [[0, 0, 0], [1.5, 0, 0], [1.5, 0.6, 0], [0, 0.6, 0]]

    def transform(v):
        x, y, z = v
        return [z, x, y] if rotate else [x, y, z]

    d["nodes"] = [[v * factor + move for v in transform(p)] for p in points]
    order = [2, 0, 3, 1]
    d["nodes"] = [d["nodes"][i] for i in order]
    d["elements"][0]["nodes"] = [order.index((j + cycle) % 4) for j in range(4)]
    d["geometry"]["sectors"][0]["directors"] = [[i, *transform((0, 0, 1))] for i in reversed(range(4))]
    d["materials"]["skin"]["t"] = 0.006 * factor
    d["loads"] = [{"node": 1, "dof": "UX" if rotate else "UZ", "value": -4.2}]
    original = json.dumps(d)
    m = qf.experimental_model_from_dict(d)
    state = qf.inspect_experimental_model(m)
    assert state.status is qf.ShellAvailability.THIN_ROUTE_NOT_ADMITTED
    assert not state.available and state.qualification == "NONE"
    with pytest.raises(qf.ExperimentalShellError, match="THIN_ROUTE_NOT_ADMITTED"):
        qf.solve_experimental_model(m, allow_experimental=True)
    assert json.dumps(d) == original
    d["geometry"]["surface"] = "smooth"
    assert qf.inspect_experimental_model(qf.experimental_model_from_dict(d)).status == state.status
    d["materials"]["skin"]["t"] = 0.1 * factor
    state = qf.inspect_experimental_model(qf.experimental_model_from_dict(d))
    assert state.status is qf.ShellAvailability.INDEPENDENT_ATTESTATION_REQUIRED and not state.available


@pytest.mark.parametrize("variant", ["N", "D"])
@pytest.mark.parametrize("t,blocked", [(0.002, True), (0.01, True), (0.02, False), (0.2, False)])
def test_scope_is_an_exclusion_only(variant, t, blocked):
    d = example("QF-MITC4D-" + variant)
    d["materials"]["skin"]["t"] = t
    d["distributed_loads"] = [
        {
            "type": "surface_traction",
            "element": 0,
            "coordinate_system": "global",
            "follower": False,
            "value": [0, 0, -1],
        },
        {"type": "edge_traction", "element": 0, "coordinate_system": "global", "edge": 1, "value": [1, 0, 0]},
    ]
    model = qf.experimental_model_from_dict(d)
    assert model.to_dict() == d
    decision = qf.inspect_experimental_model(model)
    assert (decision.status is qf.ShellAvailability.THIN_ROUTE_NOT_ADMITTED) == blocked
    assert not decision.available
    d["distributed_loads"][0]["follower"] = True
    with pytest.raises(qf.ExperimentalShellError, match="TRACTION"):
        qf.experimental_model_from_dict(d)


def test_selections_remain_distinct_even_on_a_plane():
    a, b, c = [qf.experimental_model_from_dict(example("QF-MITC4D-" + v)) for v in "NDN"]
    assert a == c and a.semantic_sha256 != b.semantic_sha256
    assert a.resolved_id.value.endswith("-N") and b.resolved_id.value.endswith("-D")
    a.to_dict()["geometry"]["sectors"][0]["directors"][0][1] = 100
    assert a.request.geometry.sectors[0].directors[0][1] == (0, 0, 1)
    assert b.request.geometry == a.request.geometry
    assert all(hasattr(qf, name) for name in ("recover_experimental_shell", "save_experimental_result"))


@pytest.mark.parametrize(
    "problem",
    [
        "orientation",
        "nonunit",
        "bowtie",
        "duplicate node",
        "unknown kind",
        "no sectors",
        "no source",
        "no directors",
        "unmarked boundary",
        "opposite 1",
        "opposite 2",
        "split",
        "fold smoothed",
        "fold missing mark",
        "thickness",
        "modulus",
        "poisson",
        "mixed drilling",
        "improper frame",
        "orphan",
        "coincident",
        "no vertex",
        "not plane",
        "extra director",
        "sector conflict",
        "bad source",
        "disconnected",
        "duplicate cell",
        "same edge direction",
        "pinched vertex",
        "nonmanifold",
    ],
)
def test_geometric_and_section_refusals(problem):
    d = example()
    g = d["geometry"]
    sectors = g["sectors"]
    table = sectors[0]["directors"]
    cell = d["elements"][0]
    mat = d["materials"]["skin"]
    if problem == "orientation":
        cell["nodes"].reverse()
    if problem == "nonunit":
        table[1][3] = 0.98
    if problem == "bowtie":
        cell["nodes"] = [0, 2, 1, 3]
    if problem == "duplicate node":
        cell["nodes"][2] = 1
    if problem == "unknown kind":
        g["surface"] = "auto"
    if problem == "no sectors":
        g["sectors"] = []
    if problem == "no source":
        del sectors[0]["source"]
    if problem == "no directors":
        del sectors[0]["directors"]
    if problem == "unmarked boundary":
        cell["sector"] = "new"
    if problem == "opposite 1":
        table[0][3] = -1
    if problem == "opposite 2":
        table[2][3] = -1
    if problem == "split":
        table.append([0, 0, 0, -1])
    if problem == "fold smoothed":
        g["seams"] = [{"kind": "fold", "edge": [1, 2], "angle": 60}]
    if problem == "fold missing mark":
        g["surface"] = "folded"
    if problem == "thickness":
        mat["t"] = 0
    if problem == "modulus":
        mat["E"] = -61e9
    if problem == "poisson":
        mat["nu"] = 0.5
    if problem == "mixed drilling":
        d["stabilization"] = ["N", "D"]
    if problem == "improper frame":
        g["positive_face"] = "-d"
    if problem == "orphan":
        d["nodes"].append([5, 2, 1])
    if problem == "coincident":
        d["nodes"][2] = d["nodes"][1]
    if problem == "no vertex":
        table.pop()
    if problem == "not plane":
        d["nodes"][2][2] = 0.01
    if problem == "extra director":
        table.append([4, 0, 0, 1])
    if problem == "sector conflict":
        sectors.append(dict(sectors[0]))
    if problem == "bad source":
        sectors[0]["source"] = "../atlas.json"
    if problem == "duplicate cell":
        d["elements"].append(dict(cell))
    if problem in ("same edge direction", "pinched vertex", "nonmanifold", "disconnected"):
        d["nodes"].extend([[2, 0, 0], [2, 0.8, 0], [3, 0.8, 0], [3, 0, 0]])
        table.extend([[i, 0, 0, 1] for i in range(4, 8)])
        cells = {
            "same edge direction": [[1, 2, 5, 4], [4, 5, 6, 7]],
            "pinched vertex": [[2, 4, 5, 6], [4, 7, 6, 5]],
            "disconnected": [[4, 7, 6, 5]],
            "nonmanifold": [[1, 4, 5, 2], [1, 7, 6, 2]],
        }
        for indices in cells[problem]:
            d["elements"].append(dict(cell, nodes=indices))
    with pytest.raises(qf.ExperimentalShellError) as rejected:
        qf.experimental_model_from_dict(d)
    if problem in ("same edge direction", "nonmanifold", "disconnected", "pinched vertex"):
        assert (
            rejected.value.code
            == {
                "same edge direction": "EDGE_ORDER",
                "nonmanifold": "NONMANIFOLD",
                "pinched vertex": "PINCHED_VERTEX",
                "disconnected": "DISCONNECTED",
            }[problem]
        )


@pytest.mark.parametrize("identity", IDENTITIES)
def test_interfaces_with_passive_consumer_doubles(identity):

    model = qf.experimental_model_from_dict(example(identity))
    choice = model.request.selection
    scope = ports.Scope(choice, model.semantic_sha256, "test-kernel", "test-storage", "test-recovery")
    payload = b"example-only"
    ref = ports.OperandRef("site", hashlib.sha256(payload).hexdigest(), (len(payload),), "bytes", "1", "global")
    site = ports.Site(0, "ELEMENT_CENTER", 0, (0.0, 0.0), (0.5, 0.4, 0.0), ref)
    indices = tuple(range(choice.element_dofs))
    if choice.plate:
        addresses = tuple(
            Address(d, node=i) for tokens in (("UX", "UY", "RZ"), ("w", "px", "py")) for i in range(3) for d in tokens
        )
        addresses += tuple(Address("m", edge=e) for e in ((0, 1), (1, 2), (0, 2)))
        addresses += tuple(Address(d, node=i) for i in range(3) for d in ("gx", "gy"))
        signs = (1,) * 20 + (-1,) + (1,) * 6
    else:
        addresses = tuple(Address(d, node=i) for i in range(4) for d in choice.nodal_dofs)
        signs = (1,) * 24
    cell = ports.CellMap(0, indices, signs, ref, (site,))
    plan = ports.KinematicPlan(scope, addresses, (1.0,) * len(addresses), (cell,))
    plan.require_model(model)
    with pytest.raises(ValueError):
        replace(plan, cells=(replace(cell, signs=(0,) * len(indices)),))
    with pytest.raises(ValueError):
        replace(plan, addresses=addresses[:-1])
    with pytest.raises(ValueError):
        replace(plan, scales=(math.nan,) * len(addresses))
    with pytest.raises(ValueError):
        replace(plan, cells=(replace(cell, indices=(1,) * len(indices)),))
    other = example(identity)
    other["materials"]["skin"]["E"] = 50e9
    with pytest.raises(ValueError):
        plan.require_model(qf.experimental_model_from_dict(other))
    constraints = ports.ConstraintSet(scope, ref, ref, ref, ref, ref, ref, ())
    load = ports.GeneralizedLoad(scope, 0, "primary", "fixture", ref)
    contribution = ports.Contribution(scope, 0, "fixture", 0, ref, ref)
    assert load.scope == contribution.scope == plan.scope
    trace = ports.SystemTrace(scope, ref, ref, ref, constraints, ref, ref, ref, ref, ref, ref, (), ref, ref)
    reaction = ports.Reaction(scope, addresses[0], ref, (0.0, 0.0, 0.0))
    check = ports.CheckEvidence(scope, "fixture", (ref,), "NOT_RUN", None, None, None, None, ())
    field = ports.NativeField(scope, "fixture", site, None, "NO_NATIVE_RESULT", True)
    result = ports.ShellResult(trace, (check,), (reaction,), (field,), ())
    assert result.fields[0].value is None and result.checks[0].decision == "NOT_RUN"
    with pytest.raises(ValueError):
        replace(field, value=ref)
    with pytest.raises(ValueError):
        replace(result, fields=(replace(field, scope=replace(scope, kernel_revision="other")),))
    assert tuple(signature(ports.IndependentActionPort.evaluate).parameters) == (
        "self",
        "model",
        "plan",
        "lifted_solution",
        "independent_load",
        "rule",
    )
    with pytest.raises(ValueError):
        Address("m", edge=(2, 0))
    with pytest.raises(ValueError):
        Address("w", node=0, edge=(1, 2))


@pytest.mark.parametrize("balance", [True, False])
def test_inclined_plate_combines_force_components_before_checking_scope(balance):
    data = example()
    data["nodes"] = [[0, 0, 0], [1, 0, 1], [1, 0.8, 1], [0, 0.8, 0]]
    data["materials"]["skin"]["t"] = 0.003
    unit = 1 / math.sqrt(2)
    data["geometry"]["sectors"][0]["directors"] = [[i, -unit, 0, unit] for i in range(4)]
    data["loads"] = [{"node": 1, "dof": "UX", "value": 2}, {"node": 1, "dof": "UZ", "value": 2 if balance else -2}]
    state = qf.inspect_experimental_model(qf.experimental_model_from_dict(data))
    assert (state.status is qf.ShellAvailability.INDEPENDENT_ATTESTATION_REQUIRED) == balance
    assert not state.available


def test_two_triangles_share_one_oriented_edge_in_a_synthetic_plan():
    data = example("QF-HCT3")
    data["nodes"].append([0, 0.8, 0])
    data["elements"].append(dict(data["elements"][0], nodes=[0, 2, 3]))
    model = qf.experimental_model_from_dict(data)
    choice = model.request.selection
    scope = ports.Scope(choice, model.semantic_sha256, "test", "test", "test")
    ref = ports.OperandRef("site", "0" * 64, (3, 3), "fixture", "m", "plate")
    addresses = tuple(Address(d, node=i) for i in range(4) for d in choice.nodal_dofs)
    addresses += tuple(Address("m", edge=e) for e in ((0, 1), (1, 2), (0, 2), (2, 3), (0, 3)))
    assert len(addresses) == 37
    first = (0, 1, 2, 8, 9, 10, 16, 17, 18, 3, 4, 5, 11, 12, 13, 19, 20, 21, 32, 33, 34, 6, 7, 14, 15, 22, 23)
    second = (0, 1, 2, 16, 17, 18, 24, 25, 26, 3, 4, 5, 19, 20, 21, 27, 28, 29, 34, 35, 36, 6, 7, 22, 23, 30, 31)
    signs = (1,) * 20 + (-1,) + (1,) * 6
    cells = (ports.CellMap(0, first, signs, ref, ()), ports.CellMap(1, second, signs, ref, ()))
    plan = ports.KinematicPlan(scope, addresses, (1.0,) * 37, cells)
    plan.require_model(model)
    assert first[20] == second[18] and signs[20] == -signs[18]
    with pytest.raises(ValueError, match="columns or signs"):
        replace(plan, cells=(cells[0], replace(cells[1], signs=(1,) * 27))).require_model(model)
    with pytest.raises(ValueError, match="columns or signs"):
        replace(plan, cells=(cells[0], replace(cells[1], indices=second[::-1]))).require_model(model)
    with pytest.raises(ValueError, match="Unreferenced"):
        replace(plan, addresses=addresses + (Address("m", edge=(1, 3)),), scales=(1.0,) * 38).require_model(model)


def test_typed_selection_refuses_mismatched_metadata():
    choice = qf.experimental_model_from_dict(example()).request.selection
    with pytest.raises(ValueError, match="identity"):
        replace(choice, stabilization="D")
    with pytest.raises(ValueError, match="identity"):
        replace(choice, resolved_id=qf.ShellIdentity.HCT3)
    with pytest.raises(ValueError):
        Address("m", edge=(True, 2))
