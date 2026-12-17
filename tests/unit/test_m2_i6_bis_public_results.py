"""Synthetic sealed-run boundary doubles; no global assembly or solve."""
from types import SimpleNamespace
import hashlib
import json

import pytest

import qf_solver as qf
from test_experimental_shell_native import plate, shell


def fake_run(monkeypatch, model, decision="PASS"):
    from solveur.experimental.shells.results import NativeRun

    monkeypatch.setattr(NativeRun, "verify", lambda self: None)
    sites = tuple(SimpleNamespace(kind=kind) for kind in ("EDGE_TRACE", "ELEMENT_CENTER", "ELEMENT_CORNER", "ELEMENT_CENTER"))
    store = SimpleNamespace(inventory=lambda: (), bytes=lambda ref: pytest.fail("unexpected original"))
    assembly = SimpleNamespace(model=model, plan=SimpleNamespace(cells=(SimpleNamespace(sites=sites),)), store=store)
    run = object.__new__(NativeRun)
    object.__setattr__(run, "solution", SimpleNamespace(reduction=SimpleNamespace(assembly=assembly)))
    object.__setattr__(run, "decision", decision)
    object.__setattr__(run, "seal", SimpleNamespace(sha256="1" * 64))
    return run


def test_recovery_keeps_each_hct_trace_and_never_resolves(monkeypatch):
    from solveur.experimental.shells.results import NativeRun

    run = fake_run(monkeypatch, plate())
    calls = []
    monkeypatch.setattr(NativeRun, "recover", lambda self, sites: calls.append(sites) or "recovered")
    assert qf.recover_experimental_shell(run, mode="ELEMENT_CENTER", parents=[0]) == "recovered"
    assert calls == [[(0, 1), (0, 3)]]
    assert qf.recover_experimental_shell(run, mode="ELEMENT_CORNER", parents=(0,)) == "recovered"
    assert calls[-1] == [(0, 2)]
    for bad in ([True], [0, 0], [-1], [1], [], "0"):
        with pytest.raises(qf.ExperimentalShellError, match="RECOVERY_PARENTS"):
            qf.recover_experimental_shell(run, mode="ELEMENT_CENTER", parents=bad)
    with pytest.raises(qf.ExperimentalShellError, match="RECOVERY_MODE"):
        qf.recover_experimental_shell(run, mode="AUTO")
    assert len(calls) == 2


def test_recovery_refuses_adverse_and_unadmitted_runs(monkeypatch):
    failed = fake_run(monkeypatch, plate(), "FAIL")
    with pytest.raises(qf.ExperimentalShellError, match="NUMERICAL_GUARD_REFUSED"):
        qf.recover_experimental_shell(failed, mode="ELEMENT_CENTER")
    model, _ = shell("N")
    unadmitted = fake_run(monkeypatch, model)
    with pytest.raises(qf.ExperimentalShellError, match="INDEPENDENT_ATTESTATION_REQUIRED"):
        qf.recover_experimental_shell(unadmitted, mode="ELEMENT_CENTER")


def test_export_readback_preserves_zero_absence_and_provenance(tmp_path, monkeypatch):
    from solveur.experimental.shells import exports, public_results, recovery

    model = plate()
    run = fake_run(monkeypatch, model)
    recovered = object.__new__(recovery.RecoveredNativeRun)
    object.__setattr__(recovered, "source", run)
    monkeypatch.setattr(recovery.RecoveredNativeRun, "verify", lambda self: None)
    document = {"format": "qf.experimental.shell.native-recovery/1", "model": model.to_dict(),
                "scope": {"semantic_sha256": model.semantic_sha256}, "decision": "PASS", "qualification": "NONE",
                "fields": [{"field_id": 0, "present": True, "values": [0.0]},
                           {"field_id": 1, "present": False, "values": None}]}
    xml = b'<VTKFile><UnstructuredGrid><Piece NumberOfPoints="2"><PointData><DataArray Name="field_id">0 1</DataArray><DataArray Name="component">0 0</DataArray><DataArray Name="present">1 0</DataArray><DataArray Name="value">0.0 0.0</DataArray></PointData></Piece></UnstructuredGrid></VTKFile>'
    mesh = f'<VTKFile><UnstructuredGrid><Piece NumberOfPoints="{len(model.request.nodes)}" NumberOfCells="{len(model.request.elements)}" /></UnstructuredGrid></VTKFile>'.encode()
    bundle = {"recovery.json": json.dumps(document).encode(), "fields.csv": b"field_id,component,present,value\n0,0,1,0.0\n1,0,0,\n",
              "nodal_averages.csv": b"node,present\n", "mesh.vtu": mesh, "samples.vtu": xml}
    monkeypatch.setattr(exports, "native_export_bundle", lambda result: bundle)
    target = tmp_path / "export"
    manifest = qf.save_experimental_result(recovered, target, format="vtu")
    assert manifest["source_kind"] == "memory" and manifest["source_sha256"] is None
    assert manifest["semantic_sha256"] == model.semantic_sha256 and manifest["qualification"] == "NONE"
    assert set(manifest["files"]) == set(bundle)
    with pytest.raises(qf.ExperimentalShellError, match="WRITE"):
        qf.save_experimental_result(recovered, target, format="json")
    # Even if the checksum manifest is recomputed, an inconsistent value is refused.
    changed = bundle["fields.csv"].replace(b"1,0,0,", b"1,0,1,2.0")
    (target / "fields.csv").write_bytes(changed)
    manifest["files"]["fields.csv"] = hashlib.sha256(changed).hexdigest()
    (target / "provenance.json").write_text(json.dumps(manifest), encoding="utf-8")
    with pytest.raises(qf.ExperimentalShellError, match="EXPORT_READBACK"):
        public_results._readback(target, manifest, model)
