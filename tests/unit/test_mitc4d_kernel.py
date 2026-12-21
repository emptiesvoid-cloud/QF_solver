"""BIS V3 exchange using a synthetic external producer and a scope-local store double."""

import base64
from dataclasses import asdict, replace
import hashlib
import json

import numpy as np
import pytest

from solveur.experimental.shells.catalog import ExperimentalShellError, SHELL_DOFS
from solveur.experimental.shells.contracts import (
    DirectorBinding,
    NodalSupport,
    OperandRef,
    Scope,
    require_nodal_coverage,
)
from solveur.experimental.shells.mitc4d import FLOAT64, KERNEL_REVISION, RECOVERY_REVISION, MITC4DKernel, read_bytes
from solveur.experimental.shells.mitc4d.directors import ApprovedInput
from solveur.experimental.shells.mitc4d.geometry import DomainError, SITES, transport, pull_effort
from solveur.experimental.shells.mitc4d.loads import traction, wrench
from solveur.experimental.shells.model_io import experimental_model_from_dict as parse
from solveur.experimental.shells.preflight import inspect_experimental_model


def _bytes(value):
    return json.dumps(value, ensure_ascii=False, allow_nan=False, sort_keys=True, separators=(",", ":")).encode()


def _sha(data):
    return hashlib.sha256(data).hexdigest()


class Double:
    def __init__(self):
        self.buffers: dict[OperandRef, bytes] = {}

    def write(self, ref, payload):
        assert _sha(payload) == ref.sha256
        assert self.buffers.setdefault(ref, payload) == payload

    def read(self, ref):
        data = self.buffers[ref]
        yield data[:7]
        yield data[7:]

    def values(self, ref):
        assert ref.representation == FLOAT64
        return np.frombuffer(read_bytes(self, ref), dtype="<f8").reshape(ref.shape)

    def json(self, ref):
        return json.loads(read_bytes(self, ref))


def _specimen(option):
    return dict(
        format="qf.experimental.shell/1",
        formulation="QF-MITC4D",
        stabilization=option,
        analysis=dict(type="linear_static", method="direct", parameters={}),
        units=dict(system="SI"),
        nodes=[[0.0, 0.0, 0.0], [1.0, 0.0, 0.0], [1.0, 1.0, 0.0], [0.0, 1.0, 0.0], [2.0, 0.0, 0.0], [2.0, 1.0, 0.0]],
        elements=[dict(type="QF-MITC4D", material="s", sector="a", nodes=ids) for ids in ([0, 1, 2, 3], [1, 4, 5, 2])],
        materials={"s": dict(type="shell_isotropic", E=61e9, nu=0.27, t=0.1)},
        geometry=dict(
            surface="plane",
            positive_face="+d",
            seams=[],
            sectors=[dict(id="a", source="table:synthetic/v1", directors=[[i, 0.0, 0.0, 1.0] for i in range(6)])],
        ),
        fixed_dofs=[dict(node=n, dofs=list(SHELL_DOFS)) for n in (0, 3)],
        loads=[
            dict(node=n, dof=d, value=v)
            for n, d, v in (
                (1, "UZ", 1e20),
                (2, "UX", -2.0),
                (1, "UZ", 1.0),
                (1, "UZ", -1e20),
                (2, "UX", 2.0),
                (1, "UY", 3.0),
            )
        ],
        distributed_loads=[
            dict(type="edge_traction", element=1, coordinate_system="global", edge=1, value=[0.0, 2.0, -4.0]),
            dict(
                type="surface_traction", element=0, coordinate_system="global", follower=False, value=[0.0, 0.0, -8.0]
            ),
        ],
    )


def _producer(option, producer_doc=_specimen, origin=(0.0, 0.0, 0.0)):
    # This fixture is external to the inspected model. Its exact bytes are fixed
    # before mutations. The producer's physical review is simulated only.
    doc = producer_doc(option)
    local = tuple(map(tuple, doc["nodes"]))
    doc["nodes"] = (np.array(local) + origin).tolist()
    mesh = {k: doc[k] for k in ("units", "nodes", "elements")}
    atlas = doc["geometry"]
    source = _bytes(
        dict(
            mesh=mesh,
            atlas=atlas,
            axes="global",
            units="SI",
            map="translation",
            local=local,
            origin=origin,
            precision="source binary64",
            seam="one smooth sector",
        )
    )
    binding = DirectorBinding("table:synthetic/v1", _sha(source), _sha(_bytes(mesh)), _sha(_bytes(atlas)))
    scope = Scope(parse(doc).request.selection, _sha(_bytes(doc)), KERNEL_REVISION, "double/1", RECOVERY_REVISION)
    return ApprovedInput(scope, binding, source, local, origin)


def _solution(store, q):
    data = np.asarray(q, dtype="<f8").tobytes()
    ref = OperandRef("lifted_solution", _sha(data), (36,), FLOAT64, "m,rad", "global")
    store.write(ref, data)
    return ref



@pytest.fixture(autouse=True)
def _synthetic_i3_trust_for_local_kernel_tests(monkeypatch):
    """The historical double/1 harness simulates trust, never an Owner/D visa.

    This is test-process-only: production assembly and registry guards remain
    tested separately with the actual campaign authority implementation.
    """
    from solveur.experimental.shells import campaign_authority
    monkeypatch.setattr(campaign_authority, "require_campaign_input", lambda model, approved: None)


def test_ports_full_trace_and_recovery(tmp_path):
    for option in ("N", "D"):
        doc = _specimen(option)
        model = parse(doc)
        approval = _producer(option)
        store = Double()
        kernel = MITC4DKernel(approval, store.write, store)
        plan = kernel.plan(model)
        plan.require_model(model)
        assert plan.scope == approval.scope
        blocks = list(kernel.contributions(model, plan))
        loads = list(kernel.loads(model, plan))
        constraints = kernel.constraints(model, plan)
        assert len(plan.addresses) == 36 and len(blocks) == 10
        for parent, cell in enumerate(plan.cells):
            chart = store.json(cell.reference_coordinates)
            assert chart["nodes"] == doc["elements"][parent]["nodes"]
            assert chart["sector"] == "a" and chart["source"] == asdict(approval.expected)
            assert chart["spectrum"]["gram_null"] == 6 and np.shape(chart["margin"]) == (4, 4)
            assert len(chart["actions"]) == 1
            assert cell.indices == tuple(6 * i + j for i in chart["nodes"] for j in range(6))
            assert cell.signs == (1,) * 24
            assert all(site.sector == "a" and site.face is None for site in cell.sites)
            np.testing.assert_array_equal([site.natural for site in cell.sites], SITES)
            np.testing.assert_allclose(
                [site.position for site in cell.sites],
                np.c_[(SITES + 1) / 2 + [parent, 0], np.zeros(9)],
                rtol=0,
                atol=1e-12,
            )
            assert all(site.weight_physical is site.weight_reference is None for site in cell.sites[:5])
            for site in cell.sites[5:]:
                assert site.weight_reference == 1 and site.weight_physical == pytest.approx(0.25, abs=1e-12, rel=0)
            for block, width, index in zip(blocks[5 * parent : 5 * parent + 5], (3, 2, 1, 2, 1), range(5)):
                assert block.parent == parent and block.sequence == index
                assert store.values(block.operator).shape == (4, 24, width)
                assert store.values(block.stiffness).shape == (24, 24)
        require_nodal_coverage(model, plan.scope, loads)
        assert len(loads) == 4
        assert [f.support for f in loads[:2]] == [NodalSupport(1, (0, 2, 3, 5)), NodalSupport(2, (1, 4))]
        assert loads[0].parent is loads[1].parent is None
        np.testing.assert_array_equal(store.values(loads[0].values), [0.0, 3.0, 1.0])
        np.testing.assert_array_equal(store.values(loads[1].values), np.zeros(3))
        for load, expected in zip(loads[2:], ([0, 2, -4, -2, 8, 4], [0, 0, -8, -4, 4, 0])):
            cell = plan.cells[load.parent]
            x = np.array(store.json(cell.reference_coordinates)["X_m"])
            f = store.values(load.values)
            np.testing.assert_allclose(wrench(x, f, np.zeros(3)), expected, rtol=0, atol=1e-12)
        fixed = [0, 1, 2, 3, 4, 5, 18, 19, 20, 21, 22, 23]
        assert store.json(constraints.prescribed) == dict(indices=fixed, value=0.0)
        free = sorted(set(range(36)) - set(fixed))
        assert store.json(constraints.free_basis)["scatter"] == store.json(constraints.dual)["gather"] == free
        # Manufactured field in the global frame, not an equilibrium solution.
        x = np.array(doc["nodes"])[:, 0]
        q = np.zeros((6, 6))
        q[:, 0] = 0.001 * x
        q[:, 4] = 0.002 * x
        solution = _solution(store, q)
        sites = tuple(site for cell in plan.cells for site in cell.sites)
        fields = list(kernel.sample(model, plan, solution, sites))
        assert len(fields) == 18 * 16
        assert all(obj.scope == plan.scope for obj in [*blocks, *loads, constraints, *fields])
        for item in fields:
            site = item.site
            spatial = item.name in ("surface_spin", "director_variation", "director_variation_gradient")
            assert item.unavailable_reason is None and item.value.frame == ("global" if spatial else site.frame.sha256)
            assert item.diagnostic == (
                site.kind != "ELEMENT_CENTER"
                or spatial
                or item.name in ("raw_shear", "drilling_rotation", "drilling_stress")
            )
            if site.face:
                sign = {"+d": 1, "-d": -1}[site.face]
                assert site.position[2] == sign * 0.05 and item.value.unit == "Pa"
                s = 61e9 / (1 - 0.27**2) * (0.001 + sign * 0.05 * 0.002)
                target = [s, 0.27 * s, 0.0] if item.name == "face_stress" else s * np.sqrt(1 - 0.27 + 0.27**2)
                # BIS_LOCAL_ANALYTICAL_TESTS: 1e-5 Pa absolute on both faces,
                # including the analytically zero shear component.
                actual = store.values(item.value)
                np.testing.assert_allclose(actual, target, rtol=0.0, atol=1e-5)
                if item.name == "face_stress":
                    np.testing.assert_allclose(actual[:2], target[:2], rtol=1e-10, atol=0.0)
                else:
                    np.testing.assert_allclose(actual, target, rtol=1e-10, atol=0.0)
        trace = dict(
            document=doc,
            approval=asdict(approval.expected),
            plan=asdict(plan),
            contributions=list(map(asdict, blocks)),
            loads=list(map(asdict, loads)),
            constraints=asdict(constraints),
            solution=asdict(solution),
            fields=list(map(asdict, fields)),
            buffers=[
                dict(ref=asdict(ref), base64=base64.b64encode(raw).decode()) for ref, raw in store.buffers.items()
            ],
        )
        (tmp_path / f"trace-{option}.json").write_bytes(_bytes(trace))
        print("trace", option, plan.scope.semantic_sha256, len(store.buffers), len(fields))


def test_approval_scope_binding_and_corruption():
    doc = _specimen("N")
    model = parse(doc)
    a = _producer("N")
    store = Double()
    for bad in (
        replace(a, source_record=b""),
        replace(a, source_record=a.source_record + b"x"),
        *(
            replace(a, expected=replace(a.expected, **{key: "f" * 64}))
            for key in ("source", "mesh_sha256", "atlas_sha256", "source_record_sha256")
        ),
        replace(a, local_nodes=a.local_nodes[:-1]),
        replace(a, origin=(0.1, 0.0, 0.0)),
        replace(a, scope=replace(a.scope, recovery_revision="wrong")),
        replace(a, scope=replace(a.scope, domain_revision="shell-input/1")),
    ):
        with pytest.raises(ValueError):
            MITC4DKernel(bad, store.write, store).plan(model)
    for field in ("mesh", "atlas", "source", "action", "support"):
        trial = _specimen("N")
        sector = trial["geometry"]["sectors"][0]
        if field == "mesh":
            trial["nodes"][4][0] = 2.125
        if field == "atlas":
            sector["directors"].reverse()
        if field == "source":
            sector["source"] = "table:synthetic/v2"
        if field == "action":
            trial["loads"][2]["value"] = 2.0
        if field == "support":
            trial["fixed_dofs"].pop()
        other = parse(trial)
        with pytest.raises(DomainError, match="UNAPPROVED_REQUEST"):
            MITC4DKernel(a, store.write, store).plan(other)
        if field in ("mesh", "atlas", "source"):
            with pytest.raises(ValueError, match="atlas mismatch"):
                a.expected.require_model(other, a.source_record)
    assert not store.buffers
    kernel = MITC4DKernel(a, store.write, store)
    plan = kernel.plan(model)
    cell = plan.cells[0]
    for wrong in (replace(cell, signs=(-1,) + (1,) * 23), replace(cell, indices=cell.indices[::-1])):
        with pytest.raises(ValueError, match="columns or signs"):
            list(kernel.contributions(model, replace(plan, cells=(wrong, plan.cells[1]))))
    with pytest.raises(ValueError):
        kernel.loads(parse(_specimen("D")), plan)
    with pytest.raises(DomainError, match="PLAN_MISMATCH"):
        kernel.constraints(model, replace(plan, scope=replace(plan.scope, storage_revision="other")))
    loads = list(kernel.loads(model, plan))
    for corrupt in (loads[1:], loads + loads[:1], [replace(loads[0], support=NodalSupport(1, (2,))), *loads[1:]]):
        with pytest.raises(ValueError):
            require_nodal_coverage(model, plan.scope, corrupt)
    ref = _solution(store, np.zeros(36))
    with pytest.raises(DomainError, match="SOLUTION_METADATA"):
        list(kernel.sample(model, plan, replace(ref, unit="mm"), cell.sites))
    with pytest.raises(DomainError, match="SITE"):
        list(kernel.sample(model, plan, ref, (replace(cell.sites[0], sector="wrong"),)))
    for ref0 in (
        ref,
        cell.reference_coordinates,
        loads[0].values,
        cell.sites[1].frame,
        next(r for r in store.buffers if r.role == "director_source"),
    ):
        data = store.buffers[ref0]
        store.buffers[ref0] = data + b"x"
        with pytest.raises(DomainError, match="OPERAND_DIGEST"):
            list(kernel.sample(model, plan, ref, cell.sites))
        store.buffers[ref0] = data


def test_no_defaults_and_negative_coverage_only():
    for value in (None, "", "C/n", "ND", "n", ["N", "D"]):
        doc = _specimen(value)
        if value is None:
            del doc["stabilization"]
        with pytest.raises(ExperimentalShellError, match="SELECTION_REQUIRED"):
            parse(doc)
    for option in ("N", "D"):
        doc = _specimen(option)
        thin = ("THIN_ROUTE_NOT_ADMITTED", "INDEPENDENT_ATTESTATION_REQUIRED")
        ordinary = ("MITC4D_PUBLIC_EXCLUDED",)
        store = Double()
        k = MITC4DKernel(_producer(option), store.write, store)
        for surface in ("plane", "smooth", "warped"):
            for support in ("nodal", "edge", "area", "cancel", "in_plane"):
                doc = _specimen(option)
                doc["geometry"]["surface"] = surface
                doc["materials"]["s"]["t"] = 0.002
                if support in ("edge", "area"):
                    doc["loads"] = []
                    doc["distributed_loads"] = [doc["distributed_loads"][int(support == "area")]]
                else:
                    doc["distributed_loads"] = []
                    if support == "cancel":
                        doc["loads"].append(dict(node=1, dof="UZ", value=-1.0))
                    if support == "in_plane":
                        doc["loads"] = [dict(node=1, dof="UX", value=10.0)]
                model = parse(doc)
                report = inspect_experimental_model(model)
                expected = ordinary if support in ("cancel", "in_plane") else thin
                assert tuple(c.value for c in report.causes) == expected
                assert not report.available and not report.domain_verified and report.qualification == "NONE"
                if expected == thin:
                    with pytest.raises(ExperimentalShellError) as refusal:
                        k.plan(model)
                    assert refusal.value.causes == thin and refusal.value.stage == "preflight"
                else:
                    with pytest.raises(DomainError, match="UNAPPROVED_REQUEST"):
                        k.plan(model)
        # Exact G external span, 1 by .8. Equality gives no positive admission.
        for t, expected in ((0.002, thin), (0.02, ordinary)):
            doc = _specimen(option)
            doc["nodes"] = [[x * 0.5, y * 0.8, z] for x, y, z in doc["nodes"]]
            doc["materials"]["s"]["t"] = t
            model = parse(doc)
            assert tuple(c.value for c in inspect_experimental_model(model).causes) == expected
            with pytest.raises((ExperimentalShellError, DomainError)):
                k.plan(model)
            print("span", option, t, expected)
        assert not store.buffers


def test_edge_reversal_frame_and_twist_work():
    model = parse(_specimen("D"))
    edge, area = model.request.distributed_loads
    x = np.array([[0.0, 0.0, 0.0], [1, 0, 0.2], [1, 1, 0.4], [0, 1, 0.2]])
    f = traction(x, edge)
    surface = traction(x, area)
    q = np.sin(np.arange(24)).reshape(4, 6)
    for first in (np.arange(4), np.array([0, 3, 2, 1])):
        for i in range(4):
            order = np.roll(first, i)
            j = next(j for j in range(4) if {order[j], order[(j + 1) % 4]} == {1, 2})
            new = traction(x[order], replace(edge, edge=j))
            np.testing.assert_allclose(new, f[order], rtol=1e-12, atol=0.0)
            np.testing.assert_allclose(traction(x[order], area), surface[order], rtol=1e-12, atol=0.0)
            np.testing.assert_allclose(np.sum(new * q[order]), np.sum(f * q), rtol=1e-12, atol=0.0)
    frame = np.array([[0.0, 1.0, 0.0], [0.0, 0.0, 1.0], [1.0, 0.0, 0.0]])
    origin = np.array([0.5, -2.0, 1.0])
    combined = f + surface
    combined[:, 3:] = q[:, 3:]
    local = transport(combined, frame)
    np.testing.assert_array_equal(pull_effort(local, frame), combined)
    np.testing.assert_allclose(np.sum(transport(q, frame) * local), np.sum(q * combined), rtol=1e-12, atol=0.0)
    r = wrench(x, combined, origin)
    np.testing.assert_allclose(
        wrench(transport(x, frame), local, frame @ origin), transport(r, frame), rtol=1e-12, atol=0.0
    )
    rigid = np.tile(q[0], (4, 1))
    rigid[:, :3] += np.cross(q[0, 3:], x - origin)
    np.testing.assert_allclose(np.sum(rigid * combined), q[0] @ r, rtol=1e-12, atol=0.0)
    x[2, 2] += 0.01
    with pytest.raises(DomainError, match="UNATTESTED_SURFACE_RULE"):
        traction(x, area)


def _curved(option):
    doc = _specimen(option)
    doc["distributed_loads"] = doc["distributed_loads"][:1]
    doc["geometry"]["surface"] = "warped"
    table = doc["geometry"]["sectors"][0]["directors"]
    for node, (x, y, _) in enumerate(doc["nodes"]):
        doc["nodes"][node][2] = 0.12 * x * y + 0.02 * x**2
        direction = np.array([-0.12 * y - 0.04 * x, -0.12 * x, 1.0])
        table[node] = [node, *(direction / np.linalg.norm(direction)).tolist()]
    table.reverse()
    return doc


def test_curved_port_and_origin_rejection():
    operators = []
    for option in ("N", "D"):
        doc = _curved(option)
        model = parse(doc)
        approval = _producer(option, _curved)
        store = Double()
        k = MITC4DKernel(approval, store.write, store)
        plan = k.plan(model)
        blocks = list(k.contributions(model, plan))
        operators.append([store.values(c.operator) for c in blocks])
        q = np.cos(np.arange(36)) * 0.001
        ref = _solution(store, q)
        # Shared vertex 1, two parents, two incidences and unequal facet normals.
        a, b = plan.cells
        sites = (a.sites[2], b.sites[1])
        assert sites[0].position == sites[1].position and sites[0].parent != sites[1].parent
        frames = [store.json(site.frame) for site in sites]
        np.testing.assert_array_equal(frames[0]["director"], frames[1]["director"])
        assert frames[0]["axes"] != frames[1]["axes"]
        fields = list(k.sample(model, plan, ref, sites))
        v = [store.values(item.value) for item in fields if item.name == "director_variation"]
        np.testing.assert_allclose(v[0], v[1], rtol=0.0, atol=2e-13)
        plus = [f for f in fields if f.name == "face_stress" and f.site.face == "+d"]
        assert len(plus) == 2 and all(f.diagnostic for f in fields)
        for f in plus:
            np.testing.assert_allclose(
                f.site.position,
                np.array(sites[0].position) + 0.05 * np.array(frames[0]["director"]),
                rtol=0.0,
                atol=1e-12,
            )
        with pytest.raises(DomainError, match="SITE"):
            list(k.sample(model, plan, ref, (replace(sites[0], face="-d"),)))
        # Signed producer chart BEFORE global rounding. A post-hoc shift cannot restore it.
        origin = (1e6, -2e6, 1e6)
        far = _producer(option, _curved, origin)
        doc["nodes"] = (np.array(doc["nodes"]) + origin).tolist()
        other = Double()
        with pytest.raises(DomainError, match="ORIGIN_PRECISION"):
            MITC4DKernel(far, other.write, other).plan(parse(doc))
        assert not other.buffers
    for i, (left, right) in enumerate(zip(*operators)):
        if i % 5 == 4:
            assert not np.array_equal(left, right)
        else:
            np.testing.assert_array_equal(left, right)


def test_topology_sectors_and_negative_inputs():
    def invalid(doc, code):
        with pytest.raises(ExperimentalShellError) as err:
            parse(doc)
        assert err.value.code == code

    doc = _specimen("N")
    doc["nodes"][4] = doc["nodes"][1]
    invalid(doc, "COINCIDENT_VERTEX")
    doc = _specimen("D")
    doc["elements"][1]["sector"] = "b"
    invalid(doc, "SECTOR_LINK")
    doc = _specimen("N")
    doc["geometry"]["seams"] = [[1, 2]]
    invalid(doc, "UNRESOLVED_FOLD")
    doc = _specimen("D")
    doc["geometry"]["sectors"][0]["source"] = "table:synthetic"
    invalid(doc, "MISSING_DIRECTOR")
    for cells, n, code in (
        ([[0, 1, 2, 3], [2, 5, 4, 1]], 6, "EDGE_ORDER"),
        ([[0, 1, 2, 3], [1, 4, 5, 2], [1, 6, 7, 2]], 8, "NONMANIFOLD"),
        ([[0, 1, 2, 3], [2, 4, 5, 6]], 7, "PINCHED_VERTEX"),
        ([[0, 1, 2, 3], [4, 5, 6, 7]], 8, "DISCONNECTED"),
        ([[0, 1, 2, 3], [1, 4, 5, 2]], 7, "ORPHAN"),
        ([[0, 1, 2, 3], [1, 4, 5, 2], [3, 0, 1, 2]], 6, "DUPLICATE_CELL"),
    ):
        doc = _specimen("N")
        doc["nodes"].extend([[3.0, float(i), 0.0] for i in range(n - 6)])
        doc["geometry"]["sectors"][0]["directors"].extend([[i, 0.0, 0.0, 1.0] for i in range(6, n)])
        doc["elements"] = [dict(doc["elements"][0], nodes=ids) for ids in cells]
        invalid(doc, code)
