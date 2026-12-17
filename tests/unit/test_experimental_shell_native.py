"""Synthetic I4 fixtures, real BIS producers and storage. No equilibrium solve."""

from dataclasses import replace
import hashlib
import json
from pathlib import Path
import sys

import numpy as np
import pytest
from scipy import sparse
from solveur.experimental.shells import assembly
from solveur.experimental.shells.catalog import ExperimentalShellError
from solveur.experimental.shells.hct3 import geometry
from solveur.experimental.shells.model_io import experimental_model_from_dict as parse
from test_hct3_q12 import RESOURCE
from test_mitc4d_kernel import _producer, _specimen

# Pinned independently from the I3 trace-N / trace-D source envelopes with
# storage revision native-i4/1. This authority covers only that synthetic patch.
PINS = {
    "N": "6005856d9a49cf3600f023e8215d1f0f6d510be6f75be5fafac61697a504eb55",
    "D": "df5aa54dfe61af52b1efdb11094080668ca01bd0a85de6f069bc78573a6bd055",
}


def shell(option):
    source = _producer(option)
    a = replace(source, scope=replace(source.scope, storage_revision=assembly.STORAGE))
    return parse(_specimen(option)), assembly.SourceAuthority(a, PINS[option])


def plate(kind=geometry.PRESSURE):
    wave = kind == geometry.PRESSURE
    nx, ny = (10, 8) if wave else (8, 6)
    points, faces, rows = [], [], []
    for i in range(nx + 1):
        for j in range(ny + 1):
            x, y = i / nx, j * 0.8 / ny
            if not wave and 0 < i < nx and 0 < j < ny:
                x += (0.1 / nx) * (-1) ** (i + j)
                y += (0.1 * 0.8 / ny) * (-1) ** i
            a = len(points)
            points.append([x, y, 0.0])
            if i < nx and j < ny:
                b, c, d = a + ny + 1, a + ny + 2, a + 1
                faces.extend(([a, b, c], [a, c, d]) if wave or (i + j) % 2 == 0 else ([a, b, d], [b, c, d]))
            if wave:
                dofs = set()
                if i in (0, nx):
                    dofs.update(("w", "py", "gy"))
                if j in (0, ny):
                    dofs.update(("w", "px", "gx"))
                for token in sorted(dofs):
                    rows.append((a, token, 0.0))
    corner = nx * (ny + 1)
    rows += [(0, "UX", 0.0), (0, "UY", 0.0), (corner, "UY", -0.2 * 1e-4 if kind == geometry.QUADRATIC else 0.0)]
    trace = []
    if kind == geometry.QUADRATIC:
        for i in (0, corner, ny):
            x, y, _ = points[i]
            rows.append((i, "w", 1e-4 * (x * x + 0.4 * x * y - 0.7 * y * y)))
    elif kind == geometry.CUBIC:
        for j in range(ny + 1):
            rows.extend((j, d, 0.0) for d in ("w", "py", "gy"))
            trace.append(
                dict(terms=[dict(node=j, dof="px", coefficient=1), dict(node=j, dof="gx", coefficient=-1)], value=0)
            )
            if j:
                trace.append(
                    dict(
                        terms=[
                            dict(edge=[j - 1, j], dof="m", coefficient=1),
                            dict(node=j - 1, dof="gx", coefficient=0.5),
                            dict(node=j, dof="gx", coefficient=0.5),
                        ],
                        value=0,
                    )
                )
    trace.extend(dict(terms=[dict(node=i, dof=d, coefficient=1)], value=v) for i, d, v in rows)
    return parse(
        dict(
            format="qf.experimental.shell/1",
            formulation="QF-HCT3",
            units=dict(system="SI"),
            analysis=dict(type="linear_static", method="direct", parameters={}),
            materials=dict(skin=dict(type="shell_isotropic", E=70e9, nu=0.3, t=0.002 if wave else 0.02)),
            geometry=dict(surface="plane", origin=[0, 0, 0], axes=np.eye(3).tolist()),
            elements=[dict(type="QF-HCT3", nodes=f, material="skin") for f in faces],
            nodes=points,
            trace_constraints=trace,
            loads=[],
            fixed_dofs=[],
            distributed_loads=[
                dict(
                    type=kind,
                    support="surface" if wave else "surface_and_natural_boundary",
                    coordinate_system="plate",
                    amplitude=-1 if wave else 1e-4,
                    spans=[1, 0.8],
                )
            ],
        )
    )


def test_native_q4_scatter():
    systems = []
    for choice in ("N", "D"):
        model, authority = shell(choice)
        a = assembly.assemble(model, authority=authority)
        assert len(a.blocks) == 10 and len(a.plan.addresses) == 36
        h = a.store.unpack(a.stored)
        expected = {}
        for cell in a.plan.cells:
            blocks = [a.store.values(b.stiffness) for b in a.blocks if b.parent == cell.parent]
            assert len(blocks) == 5
            local = sum(blocks[:4]) + blocks[4]
            for i, r in enumerate(cell.indices):
                for j, c in enumerate(cell.indices):
                    expected[r, c] = expected.get((r, c), 0.0) + 0.5 * (local[i, j] + local[j, i])
        assert all(h[i, j] == x for (i, j), x in expected.items())
        assert sum(x != 0 for x in expected.values()) == h.nnz
        f = a.store.values(a.load).reshape(6, 6)
        np.testing.assert_array_equal(f[:, 2], [-2, -1, -2, -2, -2, -2])
        np.testing.assert_array_equal(f[:, 1], [0, 3, 0, 0, 1, 1])
        assert not f[:, [0, 3, 4, 5]].any()
        assert a.loads[1].support.rows == (1, 4) and not a.store.values(a.loads[1].values).any()
        assert a.store.json(a.stream)["emitted"] == 600
        print(
            choice,
            model.semantic_sha256,
            a.seal.sha256,
            h.shape,
            h.nnz,
            a.store.json(a.stored)["sha256"],
            a.load.sha256,
        )
        a.store.commit()
        systems.append(a)
    assert systems[0].stored == systems[1].stored and systems[0].seal != systems[1].seal


def test_native_plate_scatter():
    model = plate()
    called = set()

    def observe(frame, event, arg):
        if event == "call" and frame.f_globals.get("__name__", "").endswith("hct3.traces"):
            called.add(frame.f_code.co_name)

    previous = sys.getprofile()
    try:
        sys.setprofile(observe)
        a = assembly.assemble(model, q12=RESOURCE)
    finally:
        sys.setprofile(previous)
    assert not called
    assert len(a.plan.addresses) == 1050 and len(a.blocks) == 320
    h = a.store.unpack(a.stored)
    rows, cols, data = [], [], []
    signs = {}
    for b in a.blocks:
        cell = a.plan.cells[b.parent]
        sl = slice(9) if b.mechanism == "plane_drill" else slice(9, 27)
        local = a.store.values(b.stiffness)
        ids = cell.indices[sl]
        s = cell.signs[sl]
        for i, j in zip(*local.nonzero()):
            rows.append(ids[i])
            cols.append(ids[j])
            data.append(local[i, j] * s[i] * s[j])
        if sl.start == 9:
            for index, sign in zip(ids[9:12], s[9:12]):
                signs.setdefault(index, []).append(sign)
    assert len(signs) == 258 and sum(sorted(v) == [-1, 1] for v in signs.values()) == 222
    raw = sparse.coo_matrix((data, (rows, cols)), shape=h.shape).tocsr()
    raw.eliminate_zeros()
    assert assembly.sparse_digest(raw) == a.store.json(a.raw)["sha256"]
    assert assembly.sparse_digest(((raw + raw.T) * 0.5).tocsr()) == a.store.json(a.stored)["sha256"]
    for channel, ref in (("primary", a.load), ("independent", a.f12)):
        f = np.zeros(1050)
        for load in a.loads:
            if load.channel == channel:
                cell = a.plan.cells[load.parent]
                for i, x, s in zip(cell.indices, a.store.values(load.values), cell.signs):
                    f[i] += s * x
        np.testing.assert_array_equal(f, a.store.values(ref))
        assert abs(f[3:792:8].sum() + 3.2 / np.pi**2) < 1e-12
        assert np.any(f[792:])
    print(
        a.seal.sha256, h.shape, h.nnz, a.store.json(a.stored)["sha256"], a.load.sha256, a.f12.sha256, "traces", called
    )
    a.store.commit()


def test_source_and_stream_fail_closed():
    model, authority = shell("N")
    for bad in (
        None,
        replace(authority, expected_sha256="0" * 64),
        shell("D")[1],
        replace(authority, approved=replace(authority.approved, source_record=b"changed")),
        replace(authority, approved=replace(authority.approved, origin=(1.0, 0.0, 0.0))),
    ):
        with pytest.raises(ValueError):
            assembly.assemble(model, authority=bad)
    doc = model.to_dict()
    doc["loads"][1]["value"] += 1
    with pytest.raises(ValueError):
        assembly.assemble(parse(doc), authority=authority)
    a = assembly.assemble(model, authority=authority)
    with pytest.raises(ValueError):
        assembly._assemble_matrix(a.store, a.plan, a.blocks[:-1], None, None)
    with pytest.raises(ValueError):
        assembly._assemble_matrix(a.store, a.plan, a.blocks[::-1], None, None)
    with pytest.raises(ValueError):
        assembly._shell_loads(model, a.store, a.plan, a.loads[:-1])
    with pytest.raises(ValueError):
        replace(a, blocks=a.blocks[:-1]).verify()
    a.store.abort()
    with pytest.raises(RuntimeError):
        a.store.unpack(a.stored)


def n03(option):
    path = (
        Path(__file__).resolve().parents[2]
        / "qualification/studies/mitc4_static_030_sinus_t20_lot07/fixtures/inputs/plate2mm_40x32/model.json"
    )
    raw = path.read_bytes()
    assert hashlib.sha256(raw).hexdigest() == "a20a5140cd2ec133d37efeb0a576c1af620ddd88a3e43ca2edb4c8c4c28db7e8"
    source = json.loads(raw)
    doc = _specimen(option)
    for k in ("nodes", "loads", "fixed_dofs", "distributed_loads"):
        doc[k] = source[k]
    doc["elements"] = [dict(e, type="QF-MITC4D", sector="a") for e in source["elements"]]
    doc["materials"] = {
        "shell": {k: v for k, v in source["materials"]["shell"].items() if k in ("type", "E", "nu", "t")}
    }
    doc["geometry"]["sectors"][0]["directors"] = [[i, 0, 0, 1] for i in range(len(doc["nodes"]))]
    return parse(doc)


def test_native_n03_preflight():
    for option in ("N", "D"):
        model = n03(option)
        with pytest.raises(ExperimentalShellError) as err:
            assembly.assemble(model)
        assert err.value.code == "THIN_ROUTE_NOT_ADMITTED" and err.value.stage == "preflight"
        assert model.resolved_id.value in str(err.value)
        print(option, model.semantic_sha256, err.value)
