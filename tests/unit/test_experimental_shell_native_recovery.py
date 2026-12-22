"""Separate public admission, internal fixed fields and diagnostic exports."""

from dataclasses import asdict, replace
import json
import xml.etree.ElementTree as ET

import numpy as np
import pytest

from solveur.experimental.shells import assembly, exports, preflight, recovery, results, solver
from solveur.experimental.shells.catalog import ExperimentalShellError
from solveur.experimental.shells.contracts import NativeField
from solveur.experimental.shells.hct3 import dofs, traces
from solveur.experimental.shells.mitc4d import MITC4DKernel, recovery as local_fields
from solveur.experimental.shells.recovery_archive import ArchivedState
from test_experimental_shell_native import RESOURCE, fixed_patch, plate, shell


def _check_mesh(model, width, cell_type):
    request = model.request
    cells = [(element.nodes, cell_type) for element in request.elements]
    xml = ET.fromstring(exports._vtu(request.nodes, cells, []))
    piece = xml.find("./UnstructuredGrid/Piece")
    assert int(piece.get("NumberOfCells")) == (160 if width == 3 else 2)
    assert int(piece.get("NumberOfPoints")) == len(request.nodes)
    vectors = {a.get("Name"): np.fromstring(a.text, dtype=int, sep=" ") for a in piece.findall("Cells/DataArray")}
    np.testing.assert_array_equal(vectors["types"], [cell_type] * len(cells))
    np.testing.assert_array_equal(vectors["offsets"], np.arange(1, len(cells) + 1) * width)
    np.testing.assert_array_equal(vectors["connectivity"].reshape(-1, width), [c for c, _ in cells])
    np.testing.assert_array_equal(np.fromstring(piece.find("Points/DataArray").text, sep=" ").reshape(-1, 3),
                                  request.nodes)


def _check_direct_means(patch, fields):
    from solveur.post.shell_nodal_frames import ShellRecoveryGeometry, average_shell_contributions

    request = patch.model.request
    for kind in ("ELEMENT_CENTER", "ELEMENT_CORNER"):
        for node, xyz in enumerate(request.nodes):
            contributions = []
            for parent, element in enumerate(request.elements):
                if node not in element.nodes:
                    continue
                index = 0 if kind == "ELEMENT_CENTER" else element.nodes.index(node)
                selected = [f for f in fields if (f.site.parent, f.site.kind, f.site.index) == (parent, kind, index)]
                values = {}
                for f in selected:
                    if f.name in {"membrane_strain", "curvature", "shear_strain"}:
                        values[f.name] = patch.store.values(f.value).tolist()
                    if f.name == "face_von_mises":
                        key = "shell_top_von_mises" if f.site.face == "+d" else "shell_bottom_von_mises"
                        values[key] = float(patch.store.values(f.value).item())
                assert len(values) == 5
                axes = np.array(patch.store.json(selected[0].site.frame)["axes"])
                geo = ShellRecoveryGeometry(parent, request.selection.resolved_id.value, repr(request.material),
                                            axes, np.array([request.nodes[i] for i in element.nodes]), False)
                contributions.append((geo, values))
            row = average_shell_contributions(node, np.asarray(xyz), contributions, [])
            assert row["shell_recovery"]["status"] == "defined"
            if node == 1:
                assert [g.index for g, _ in contributions] == [0, 1]
                for key in values:
                    expected = sum(0.5 * np.asarray(v[key]) for _, v in contributions)
                    np.testing.assert_allclose(row[key], expected, rtol=1e-12, atol=1e-18)


def test_native_recovery_fixed_state_double(monkeypatch):
    def forbidden(*args):
        pytest.fail("The inspection-only request reached an engine")

    monkeypatch.setattr(solver, "binary_engine", forbidden)
    for variant in ("N", "D"):
        model, authority = shell(variant)
        with pytest.raises(ExperimentalShellError, match="MITC4D_PUBLIC_EXCLUDED"):
            results.execute_native(model, allow_experimental=True, authority=authority)
        # I3 local sampling is independent of NativeRun. No invented PASS,
        # factorization, registry or recovery of an adverse native state.
        patch = fixed_patch(variant)
        plan, store = patch.plan, patch.store
        port = MITC4DKernel(replace(authority.approved, scope=plan.scope), store.write, store)
        directors = authority.approved.incidences(model)
        u = np.cos(0.7 * np.arange(36)) * 1e-5
        lifted = store.array("lifted_solution", u, "m,rad")
        energies = [0.5 * u[list(plan.cells[b.parent].indices)] @ store.values(b.stiffness)
                    @ u[list(plan.cells[b.parent].indices)] for b in patch.blocks]
        assert len(energies) == 10
        np.testing.assert_allclose(sum(energies), 0.5 * (u @ store.unpack(patch.stored) @ u), rtol=1e-12)

        def sample(sites):
            return tuple(local_fields.sample(model, plan, u, sites, directors, port._array, port._record))

        sites = tuple(plan.cells[0].sites[j] for j in (0, 1, 5))
        fields = sample(sites)
        # The I3 producer emits 12 mid-surface and 2 fields per face.
        assert len(fields) == 3 * 16
        assert {field.site.kind for field in fields} == {"ELEMENT_CENTER", "ELEMENT_CORNER", "INTEGRATION_POINT"}
        assert all(field.diagnostic for field in fields if field.site.kind != "ELEMENT_CENTER")
        with pytest.raises(ValueError, match="SITE"):
            sample((sites[0], sites[0]))
        complete = sample(tuple(site for cell in plan.cells for site in cell.sites[:5]))
        assert len(complete) == 2 * 5 * 16
        _check_direct_means(patch, complete)
        missing = NativeField(plan.scope, "unsupported", fields[0].site, None, "NOT_IMPLEMENTED", True)
        store.commit()
        before = store.inventory()
        state = ArchivedState(asdict(plan.scope), {"decision": "NOT_RUN", "warnings": ["fixed state"],
                              "solution": asdict(lifted)}, {}, {}, asdict(lifted), store.bytes(lifted),
                              {"result": None}, {})
        doc = json.loads(exports.recovery_json(state, (*fields, missing), store))
        assert not doc["validated"] and doc["decision"] == "NOT_RUN"
        assert doc["source_lifted"]["sha256"] == lifted.sha256
        assert not doc["fields"][-1]["present"] and doc["fields"][-1]["values"] is None
        for field, row in zip(fields, doc["fields"][:-1], strict=True):
            assert row["present"]
            np.testing.assert_array_equal(row["values"], store.values(field.value))
        assert store.inventory() == before and len(plan.addresses) == len(u) == 36
        _check_mesh(model, 4, 9)


def test_native_hct3_recovery_fixed_state_double(monkeypatch):
    calls = []

    def imposed(store, matrix, rhs):
        calls.append("imposed, no solve or factorization")
        options = store.record("engine/options", {"engine": "TEST DOUBLE", "nrhs": 0})
        m = store.matrix("engine/B", store.unpack(matrix), "1")
        b = store.array("engine/b", store.values(rhs), "sqrt(J)")
        z = store.array("engine/z", np.zeros(rhs.shape), "sqrt(J)")
        return solver.Capture(m, b, options, (), z)

    monkeypatch.setattr(solver, "binary_engine", imposed)
    run = results.execute_native(plate(), allow_experimental=True, q12=RESOURCE)
    original_store = run.solution.reduction.assembly.store
    before = original_store.inventory()
    model = run.solution.reduction.assembly.model
    inspection = preflight.inspect_experimental_model(model)
    assert inspection.selection.maturity == "EXPERIMENTAL"
    assert inspection.status.value == "HCT_PUBLIC_EXCLUDED" and not inspection.available
    assert run.decision != "PASS" and "NO_FACTOR_CAPTURE" in run.result.warnings
    assert {c.check: c.decision for c in run.result.checks}["factorization"] == "NOT_RUN"
    with pytest.raises(ExperimentalShellError, match="NUMERICAL_GUARD_REFUSED"):
        run.recover([(0, 1), (0, 2)])
    assert not run.result.fields and run.result.reactions
    # Adverse evidence must still survive archive replay. A detached upgrade
    # of the decision must not turn it into a recoverable result.
    from solveur.experimental.shells.recovery_archive import restore_native_run

    lifted = run.result.system.lifted_solution
    refs = {ref.role: json.loads(json.dumps(asdict(ref))) for ref in before}
    assert len(refs) == len(before)
    archived = ArchivedState(
        asdict(original_store.scope), original_store.json(run.seal), original_store.json(run.solution.seal),
        original_store.json(run.solution.reduction.assembly.seal), refs[lifted.role], original_store.bytes(lifted),
        refs, {ref.sha256: original_store.bytes(ref) for ref in before},
    )
    replay = restore_native_run(archived, model)
    assert replay.result.system == run.result.system and replay.result.reactions == run.result.reactions
    assert replay.decision == run.decision and replay.result.checks == run.result.checks
    with pytest.raises(ValueError, match="Detached archived result"):
        restore_native_run(replace(archived, result={**archived.result, "decision": "PASS"}), model)
    with pytest.raises(ExperimentalShellError, match="NUMERICAL_GUARD_REFUSED"):
        replay.recover([(0, 1)])
    integration = run.hct3_integration_sites(0)
    assert len(integration) == 192 and all(s.weight_physical > 0 and s.weight_reference > 0 for s in integration)
    with pytest.raises(ValueError, match="Unrecognized integration site"):
        changed = replace(integration[0], weight_physical=integration[0].weight_physical * 2)
        recovery._verify_archived_hct_sites(None, model, [changed], verified_run=run)
    # Independent zero-field specimen, no native result or archived solution.
    scope = original_store.scope
    local = assembly.EvidenceStore(scope)
    port = dofs.Port(scope, local.write, local)
    geometry = run.solution.reduction.assembly.plate
    plan = dofs.make_plan(model, geometry, port)
    zero = port.array("lifted", np.zeros(len(plan.addresses)), "m,1")
    assert any(address.dof == "m" and address.edge is not None for address in plan.addresses)
    assert len(plan.addresses) == len(local.values(zero))
    sampler = traces.Recovery(port, geometry)
    fields = tuple(sampler.sample(model, plan, zero, plan.cells[0].sites[1:3]))
    assert len(fields) == 28 and {f.site.kind for f in fields} == {"ELEMENT_CENTER", "ELEMENT_CORNER"}
    gauss = tuple(sampler.sample(model, plan, zero, [integration[0]]))
    assert len(gauss) == 14 and all(f.diagnostic for f in gauss)
    assert all(not local.values(f.value).any() for f in (*fields, *gauss))
    assert original_store.inventory() == before
    _check_mesh(model, 3, 5)
    assert calls == ["imposed, no solve or factorization"]
