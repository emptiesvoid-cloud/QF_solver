"""Recover from an I4 run with an imposed engine double, never a global solve."""

from dataclasses import replace
import csv
import io
import json
import sys

import numpy as np
import pytest

from solveur.experimental.shells import results, solver
from solveur.experimental.shells.exports import native_export_bundle
from solveur.experimental.shells.contracts import NativeField
from solveur.experimental.shells.recovery import _recovery_digest
from test_experimental_shell_native import RESOURCE, plate, shell


def test_native_recovery_fixed_state_double(monkeypatch, tmp_path):
    calls = []

    def imposed(store, matrix, rhs):
        calls.append("imposed, no solve or factorization")
        options = store.record("engine/options", {"engine": "TEST DOUBLE", "nrhs": 0})
        m = store.matrix("engine/B", store.unpack(matrix), "1")
        b = store.array("engine/b", store.values(rhs), "sqrt(J)")
        z = store.array("engine/z", np.cos(0.7 * np.arange(rhs.shape[0])) * 1e-5, "sqrt(J)")
        return solver.Capture(m, b, options, (), z)

    monkeypatch.setattr(solver, "binary_engine", imposed)
    for variant in ("N", "D"):
        model, authority = shell(variant)
        run = results.execute_native(model, allow_experimental=True, authority=authority)
        original_store = run.solution.reduction.assembly.store
        before = original_store.inventory()
        recovered = run.recover([(0, 0), (0, 1), (0, 5)])
        recovered.verify()
        assert original_store.inventory() == before
        assert recovered.result.system == run.result.system
        assert recovered.result.checks == run.result.checks
        assert recovered.result.reactions == run.result.reactions
        assert recovered.result.warnings == run.result.warnings
        assert len(recovered.result.fields) == 54
        assert {field.site.kind for field in recovered.result.fields} == {
            "ELEMENT_CENTER", "ELEMENT_CORNER", "INTEGRATION_POINT"
        }
        assert all(field.diagnostic for field in recovered.result.fields if field.site.kind != "ELEMENT_CENTER")
        energies = run.element_energies()
        lifted = original_store.values(run.result.system.lifted_solution)
        stored = original_store.unpack(run.result.system.stored)
        np.testing.assert_allclose(sum(row[2] for row in energies), 0.5 * (lifted @ stored @ lifted), rtol=1e-12)
        assert len(energies) == 2 and all(len(row[1]) == 5 for row in energies)
        incomplete = recovered.nodal_averages("center")
        assert incomplete[0]["status"] == "defined"
        assert incomplete[1]["values"] is None and "incomplete_parent_fields" in incomplete[1]["status"]
        complete = run.recover([(p, j) for p in (0, 1) for j in range(5)])
        for mode in ("center", "corner"):
            averaged = complete.nodal_averages(mode)
            assert all(row["status"] == "defined" for row in averaged)
            assert averaged[1]["parents"] == [0, 1]
            assert [v["weight"] for v in averaged[1]["locations"]] == [0.5, 0.5]
            assert set(averaged[1]["values"]) == {"membrane_strain", "curvature", "shear_strain",
                                                    "shell_top_von_mises", "shell_bottom_von_mises"}
        frame_reads = []
        read_frame = complete.store.json

        def observe_frame(ref):
            if sys._getframe(1).f_code.co_name == "native_export_bundle":
                frame_reads.append(ref)
            return read_frame(ref)

        monkeypatch.setattr(complete.store, "json", observe_frame)
        bundle = native_export_bundle(complete)
        expected_reads = []
        for field in complete.result.fields:
            if not expected_reads or expected_reads[-1] != field.site.frame:
                expected_reads.append(field.site.frame)
        assert frame_reads == expected_reads
        assert len(frame_reads) < len(complete.result.fields)
        document = json.loads(bundle["recovery.json"])
        rows = list(csv.DictReader(io.StringIO(bundle["fields.csv"].decode())))
        mean_rows = list(csv.DictReader(io.StringIO(bundle["nodal_averages.csv"].decode())))
        assert len(mean_rows) == 12 and all(row["present"] == "1" for row in mean_rows)
        assert document["source_lifted"]["sha256"] == run.result.system.lifted_solution.sha256
        assert len(document["addresses"]) == len(document["lifted_dofs"]) == 36
        import vtk
        from vtk.util.numpy_support import vtk_to_numpy

        for name in ("mesh.vtu", "samples.vtu"):
            path = tmp_path / (variant + name)
            path.write_bytes(bundle[name])
            reader = vtk.vtkXMLUnstructuredGridReader()
            reader.SetFileName(str(path))
            reader.Update()
            grid = reader.GetOutput()
            if name == "mesh.vtu":
                assert grid.GetNumberOfPoints() == 6 and grid.GetNumberOfCells() == 2
                assert [grid.GetCell(0).GetPointId(i) for i in range(4)] == [0, 1, 2, 3]
                assert all(grid.GetPointData().GetArray(mode + "_available").GetValue(i) == 1
                           for mode in ("center", "corner") for i in range(6))
            else:
                assert grid.GetNumberOfPoints() == grid.GetNumberOfCells() == len(rows)
                p = grid.GetPointData()
                numeric = vtk_to_numpy(p.GetArray("value"))
                present = vtk_to_numpy(p.GetArray("present"))
                ids = vtk_to_numpy(p.GetArray("field_id"))
                for i, row in enumerate(rows):
                    assert present[i] == int(row["present"]) == 1
                    assert ids[i] == int(row["field_id"])
                    assert numeric[i] == float(row["value"])
                    np.testing.assert_array_equal(grid.GetPoint(i), [float(row[k]) for k in ("x_m", "y_m", "z_m")])
        missing = NativeField(complete.store.scope, "unsupported", complete.result.fields[0].site,
                              None, "NOT_IMPLEMENTED", True)
        missing_result = replace(complete.result, fields=(missing,))
        masked = replace(complete, result=missing_result, digest=_recovery_digest(run, missing_result.fields))
        masked_bundle = native_export_bundle(masked)
        masked_row = next(csv.DictReader(io.StringIO(masked_bundle["fields.csv"].decode())))
        assert masked_row["present"] == "0" and masked_row["value"] == ""
        assert json.loads(masked_bundle["recovery.json"])["fields"][0]["values"] is None
        path = tmp_path / (variant + "masked.vtu")
        path.write_bytes(masked_bundle["samples.vtu"])
        reader = vtk.vtkXMLUnstructuredGridReader()
        reader.SetFileName(str(path))
        reader.Update()
        data = reader.GetOutput().GetPointData()
        assert data.GetArray("present").GetValue(0) == 0
        assert data.GetArray("value").GetValue(0) == 0.0  # Masked fill, never an available result.
        with pytest.raises(ValueError, match="Changed recovery evidence"):
            replace(recovered, digest="0" * 64).verify()
        with pytest.raises(ValueError):
            run.recover([(0, 0), (0, 0)])
        import solveur.experimental.shells.exports as export_module

        def fail_export(*args, **kwargs):
            raise MemoryError("export failure witness")

        with monkeypatch.context() as context:
            context.setattr(export_module, "_vtu", fail_export)
            with pytest.raises(MemoryError, match="export failure witness"):
                native_export_bundle(complete)
        with monkeypatch.context() as context:
            context.setattr(complete.store, "json", fail_export)
            with pytest.raises(MemoryError, match="export failure witness"):
                native_export_bundle(complete)
    assert calls == ["imposed, no solve or factorization"] * 2


def test_native_hct3_recovery_fixed_state_double(monkeypatch, tmp_path):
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
    recovered = run.recover([(0, 1), (0, 2)])
    recovered.verify()
    assert original_store.inventory() == before
    assert recovered.result.system == run.result.system
    assert recovered.result.reactions == run.result.reactions
    assert len(recovered.result.fields) == 28
    assert {field.site.kind for field in recovered.result.fields} == {"ELEMENT_CENTER", "ELEMENT_CORNER"}
    integration = run.hct3_integration_sites(0)
    assert len(integration) == 192 and all(s.weight_physical > 0 and s.weight_reference > 0 for s in integration)
    gauss_result = run.recover([integration[0]])
    assert len(gauss_result.result.fields) == 14 and all(f.diagnostic for f in gauss_result.result.fields)
    with pytest.raises(ValueError, match="Unrecognized integration site"):
        run.recover([replace(integration[0], weight_physical=integration[0].weight_physical * 2)])
    bundle = native_export_bundle(recovered)
    doc = json.loads(bundle["recovery.json"])
    assert any(address["dof"] == "m" and address["edge"] is not None for address in doc["addresses"])
    assert len(doc["addresses"]) == len(doc["lifted_dofs"])
    import vtk

    path = tmp_path / "hct3-mesh.vtu"
    path.write_bytes(bundle["mesh.vtu"])
    reader = vtk.vtkXMLUnstructuredGridReader()
    reader.SetFileName(str(path))
    reader.Update()
    mesh = reader.GetOutput()
    assert mesh.GetNumberOfCells() == 160
    assert mesh.GetCell(0).GetNumberOfPoints() == 3
    assert calls == ["imposed, no solve or factorization"]
