"""Short affine systems and a passive two-parent handoff. No global stiffness."""

from dataclasses import replace
from fractions import Fraction as Q
import json

import numpy as np
import pytest

import qf_solver as qf
from solveur.experimental.shells.contracts import Scope, NativeField
from solveur.experimental.shells.hct3 import dofs, geometry, traces, operators
from solveur.experimental.shells.model import Address, TraceEquation

pytestmark = pytest.mark.numerical_unit


class Memory:
    """Test double for the read-only I4 protocol and an externally injected writer."""

    def __init__(self):
        self.data = {}
        self.reads = []

    def write(self, ref, raw):
        assert self.data.setdefault(ref, raw) == raw

    def read(self, ref):
        self.reads.append(ref)
        raw = self.data[ref]
        return raw[:10], raw[10:]


def small(kind=geometry.PRESSURE, *, one=False):
    """Two extracted triangles on a short edge. Deliberately outside full plate admission."""
    xy = ((0.0, 0.0), (0.1, 0.0), (0.1, 0.1), (0.0, 0.1))
    faces = ((0, 1, 2), (0, 2, 3))
    if one:
        xy, faces = xy[:3], faces[:1]
    pressure = kind == geometry.PRESSURE
    data = dict(
        format="qf.experimental.shell/1",
        formulation="QF-HCT3",
        units=dict(system="SI"),
        analysis=dict(type="linear_static", method="direct", parameters={}),
        materials=dict(skin=dict(type="shell_isotropic", E=70e9, nu=0.3, t=0.002 if pressure else 0.02)),
        geometry=dict(surface="plane", origin=[0, 0, 0], axes=np.eye(3).tolist()),
        elements=[dict(type="QF-HCT3", nodes=list(f), material="skin") for f in faces],
        nodes=[[*p, 0] for p in xy],
        trace_constraints=[],
        loads=[],
        fixed_dofs=[],
        distributed_loads=[
            dict(
                type=kind,
                support="surface" if pressure else "surface_and_natural_boundary",
                coordinate_system="plate",
                amplitude=-1 if pressure else 1e-4,
                spans=[1.0, 0.8],
            )
        ],
    )
    cells = tuple(
        geometry.CellGeometry(
            geometry.Triangle.from_points([xy[i] for i in f], f),
            (0.0, 0.0),
            (i,),
            ((True, True, False) if i == 0 else (False, True, True)),
        )
        for i, f in enumerate(faces)
    )
    plate = geometry.Plate(kind, xy, ((0, 0), (1, 0), (1, 1), (0, 1))[: len(xy)], cells, 1, 1, False)
    model = qf.experimental_model_from_dict(data)
    keys = dofs.addresses(model.request)
    for pivot, (value, deps) in dofs.prescribed(plate, keys).items():
        terms = []
        for i, v in [(pivot, 1.0), *((k, -x) for k, x in deps.items())]:
            a = keys[i]
            term = dict(dof=a.dof, coefficient=v)
            if a.node is None:
                term["edge"] = list(a.edge)
            else:
                term["node"] = a.node
            terms.append(term)
        data["trace_constraints"].append(dict(terms=terms, value=value))
    model = qf.experimental_model_from_dict(data)
    scope = Scope(
        model.request.selection, model.semantic_sha256, dofs.KERNEL_REVISION, "passive-I2", dofs.RECOVERY_REVISION
    )
    memory = Memory()
    port = dofs.Port(scope, memory.write, memory)
    plan = dofs.make_plan(model, plate, port)
    return model, plate, plan, port, memory


def patch(kind, reverse=False):
    # Three P0 gauge locations and the seven CL3 edge vertices, independent of the interior mesh.
    lat = [(0, j) for j in range(7)] + [(8, 0)]
    if reverse:
        lat.reverse()
    xy = tuple((i / 8, j * 0.8 / 6) for i, j in lat)
    keys = tuple(Address(d, node=i) for i in range(len(xy)) for d in dofs.PLATE_DOFS)
    keys += tuple(Address("m", edge=tuple(sorted((lat.index((0, j)), lat.index((0, j + 1)))))) for j in range(6))
    plate = geometry.Plate(kind, xy, tuple(lat), (), 8, 6, True)
    return plate, keys, dofs.prescribed(plate, keys)


def test_p0_quadratic_prescribed_values():
    plate, keys, rows = patch(geometry.QUADRATIC)
    assert len(rows) == 6
    assert rows[keys.index(Address("UY", node=7))] == (-0.2e-4, {})
    for i in (0, 6, 7):
        x, y = plate.xy[i]
        value = rows[keys.index(Address("w", node=i))][0]
        assert value == 1e-4 * (x * x + 0.4 * x * y - 0.7 * y * y)
    assert sum(v != 0 for v, _ in rows.values()) == 3


def test_p0_cubic_linked_edge():
    for reverse in (False, True):
        _, keys, rows = patch(geometry.CUBIC, reverse)
        assert len(rows) == 37
        for i, key in enumerate(keys):
            if key.dof == "m":
                assert rows[i] == (
                    0.0,
                    {keys.index(Address("gx", node=j)): (0.5 if reverse else -0.5) for j in key.edge},
                )
            elif key.node != (0 if reverse else 7):
                if key.dof == "px":
                    assert rows[i] == (0.0, {keys.index(Address("gx", node=key.node)): 1.0})
                if key.dof in ("py", "w", "gy"):
                    assert rows[i] == (0.0, {})
                if key.dof in ("RZ", "gx"):
                    assert i not in rows
    model, plate, plan, port, _ = small(geometry.CUBIC)
    affine = dofs.constraints(model.request, plate, plan.addresses)
    assert len(affine.pivots) == 12
    bad = TraceEquation(((Address("px", node=0), 1.0),), 0.0)
    with pytest.raises(ValueError):
        dofs.constraints(
            replace(model.request, trace_constraints=model.request.trace_constraints + (bad,)), plate, plan.addresses
        )
    cs = dofs.constraint_set(plan, plate, affine, port)
    sides = json.loads(port.read(cs.natural_boundaries[0], "boundary", (), "json/1", "SI"))
    assert [1, 2, "excluded"] in sides and len(sides) == 4


def test_mixed_plate_support():
    model, plate, plan, port, _ = small()
    system = dofs.constraints(model.request, plate, plan.addresses)
    assert len(system.pivots) == 23
    assert all(plan.addresses[k].dof not in ("m", "RZ") for k in system.pivots)
    assert all(
        any(plan.addresses[k] == Address(d, node=i) for k in system.pivots)
        for i in range(4)
        for d in ("w", "px", "py", "gx", "gy")
    )
    cs = dofs.constraint_set(plan, plate, system, port)
    assert all(x[2] == "Mnn" for x in json.loads(port.read(cs.natural_boundaries[0], "boundary", (), "json/1", "SI")))
    assert sorted(dofs.permutation(plan, plate, system)) == list(range(14))
    for k in (0, 1):
        state = np.zeros(27)
        state[18 + k] = 1
        f = traces.fields(plate.cells[0].triangle, 0.002, False, state, k, [[0.5, 0.5, 0]])
        assert abs(f["w"][0]) < 1e-8 and abs(f["p"][0, k]) < 1e-8 and not f["g"].any()


def test_affine_lift_and_rigid_rank():
    for kind in (geometry.QUADRATIC, geometry.CUBIC, geometry.PRESSURE):
        model, plate, plan, _, _ = small(kind)
        aff = dofs.constraints(model.request, plate, plan.addresses)
        for pivot, row in zip(aff.pivots, aff.equations):
            assert sum(Q(v) * Q(aff.lift[i]) for i, v in row) == Q(aff.lift[pivot])
            for j in range(len(aff.free)):
                assert sum(Q(v) * Q(dict(aff.rows[i]).get(j, 0)) for i, v in row) == 0
        assert all(aff.rows[k] == ((i, 1.0),) for i, k in enumerate(aff.free))
        R = np.zeros((len(plan.addresses), 6))
        for cell, geo in zip(plan.cells, plate.cells):
            R[list(cell.indices)] = operators.rigid(geo.triangle)
        CR = np.array([sum(v * R[i] for i, v in row) for row in aff.equations])
        assert np.linalg.matrix_rank(CR) == 6
    with pytest.raises(ValueError):
        dofs.Affine.from_rows(4, {0: (0.0, {1: 1.0}), 1: (0.0, {0: 1.0})})


def test_reaction_dual_and_work():
    affine = dofs.Affine.from_rows(5, {0: (0.125, {2: 1.0}), 1: (0.0, {2: -0.5, 3: -0.5})})
    reactions = affine.reactions([7, -4, 0, 0, 0])
    assert reactions == [7, -4, -9, -2, 0]
    assert not any(affine.project(reactions))
    assert sum(r * x for r, x in zip(reactions, affine.lift)) == Q(7, 8)
    assert sum(r * x for r, x in zip(reactions, [2, -3, 2, 4, 0])) == 0


def test_native_sites_and_moment_sides():
    model, plate, plan, port, memory = small()
    state = np.zeros(37)
    state[33] = 0.1
    state[11] = 0.02
    sol = port.array("lifted", state, "m,1")
    sites = [
        plan.cells[0].sites[8],
        plan.cells[1].sites[0],
        traces.physical_site(model, plan, plate, 0, 100, 2, (0.2, 0.3, 0.5)),
    ]
    assert sites[0].position == sites[1].position and sites[0].parent != sites[1].parent
    service = traces.Recovery(port, plate)
    result = list(service.sample(model, plan, sol, sites))

    def data(name):
        return [np.frombuffer(memory.data[t.value], dtype="<f8") for t in result if t.name == name]

    assert len(result) == 3 * len(traces.UNITS)
    assert not np.allclose(*data("M")[:2])
    for key in ("w", "p", "g", "v"):
        assert np.max(abs(data(key)[0] - data(key)[1])) < 1e-10
    for v, rot in zip(data("v"), data("RX_RY")):
        assert np.array_equal(rot, [-v[1], v[0]])
    assert not data("N")[0].any()
    assert all(t.value is not None and t.unavailable_reason is None for t in result)
    with pytest.raises(ValueError):
        NativeField(plan.scope, "M", sites[0], None, None, False)
    with pytest.raises(ValueError):
        list(service.sample(model, plan, sol, [replace(sites[0], position=(0.0, 0.0, 0.0))]))


def test_uniform_translations_at_trace_sites():
    # REC-T at the midpoint of side 01, plus both in-plane translations.
    tri = geometry.Triangle.from_points(((0, 0), (1 / 80, 0), (1 / 80, 1 / 80)))
    sites = [[0.5, 0.5, 0], [1, 0, 0], [0, 0, 1], [0.25, 0.25, 0.5]]
    for mode in operators.rigid(tri).T[:3]:
        for amplitude in (2.0**-20, 1e-6, 1.0, 2.0**20, 2.0**50):
            state = mode * amplitude
            state.flags.writeable = False
            for k in range(3):
                result = traces.fields(tri, 0.002, False, state, k, sites)
                assert np.all(result.pop("U") == state[:2])
                assert np.all(result.pop("w") == state[9])
                assert all(not values.any() for values in result.values())


def test_translation_through_native_port():
    model, plate, plan, port, memory = small(one=True)
    state = np.zeros(len(plan.addresses))
    state[[3, 11, 19]] = 2.0**20
    sol = port.array("lifted", state, "m,1")
    site = plan.cells[0].sites[0]
    fields = traces.Recovery(port, plate).sample(model, plan, sol, [site])
    values = {v.name: np.frombuffer(memory.data[v.value], "<f8") for v in fields}
    assert values.keys() == traces.UNITS.keys()
    assert values.pop("w").item() == 2.0**20
    assert all(not data.any() for data in values.values())
    assert memory.data[sol] == state.astype("<f8").tobytes()


def test_translation_superposed_on_nonzero_strains():
    tri = geometry.Triangle.from_points(((-0.25, 0.125), (0.75, -0.125), (1.125, 0.875)))
    state = np.arange(27, dtype=float) / 128
    state[21:] = [0.25, -0.375] * 3
    offset = np.array([2.0**20, -(2.0**19), 2.0**18])
    translated = state + operators.rigid(tri)[:, :3] @ offset
    for k in range(3):
        sites = [[0.5, 0.5, 0], [0.25, 0.25, 0.5]]
        base = traces.fields(tri, 0.002, False, state, k, sites)
        result = traces.fields(tri, 0.002, False, translated, k, sites)
        assert all(base[name].any() for name in ("p", "eps", "chi", "N", "M", "Q", "energy_density"))
        for name in base.keys() - {"U", "w"}:
            assert np.array_equal(base[name], result[name])
        for name, shift in (("U", offset[:2]), ("w", offset[2])):
            expected = base[name] + shift
            assert np.all(abs(result[name] - expected) <= 4 * np.spacing(abs(expected)))
