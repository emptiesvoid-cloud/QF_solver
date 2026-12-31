"""Offline provenance witnesses. No assembly, solution or external runner."""

import hashlib
import json
from pathlib import Path
import xml.etree.ElementTree as ET

import pytest

from solveur.api import run_vnv_study
from solveur.core.errors import InputValidationError
from tests.helpers.vnv import build_vnv_study
from tests.helpers.vnv_benchmark import _model, build_cantilever_benchmark_source, build_torsion_benchmark_source


def _digest(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


@pytest.mark.parametrize("scenario", [
    "identical", "first_last", "reformatted", "renumbered", "material_only", "opaque_model",
    "mesh_and_model", "swap_roles", "missing_path", "missing_torsion_path", "missing_both",
    "missing_claimed_model", "conflict", "manifest_conflict", "duplicate_key", "same_primary",
    "same_level_alias", "fresh", "upstream_failure", "untyped_benchmark",
])
def test_model_identifies_the_spatial_support_across_levels(tmp_path, scenario):
    folder = tmp_path / "input"
    study = build_vnv_study(folder, decision="accepted", include_artifacts=False, deformation_requirement="none")
    positive = scenario in ("same_primary", "same_level_alias", "fresh")
    manifest = {"benchmark_id": "BM-SOL-CANTILEVER-001", "levels": []}
    for i, level in enumerate(json.loads(study.read_bytes())["levels"]):
        source = folder / level["qf_result"]
        qf = json.loads(source.read_bytes())
        field = source.with_suffix(".vtu")
        field.write_bytes(f"distinct field {i}".encode())
        primary = b"ok" if scenario == "same_primary" else f"result {i}".encode()
        model = source.with_suffix(".model.json")
        data = _model(i + 1 if positive or (scenario == "first_last" and i == 1) else 1)
        if positive:
            from tests.helpers.vnv_benchmark import _write_tiny_vtu

            tip = qf["quantities"]["tip_uz"]["value"]
            _write_tiny_vtu(field, data, [(0., 0., tip*x/0.4) for x, _, _ in data["nodes"]])
            qf["mesh"].update(nodes=len(data["nodes"]), elements=len(data["elements"]), dofs=3*len(data["nodes"]))
            primary = json.dumps({"status": "ok"}, indent=1 if scenario == "same_primary" else i).encode()
            result = source.with_suffix(".raw.json")
            result.write_bytes(primary)
            qf["artifacts"]["source_result"] = result.name
        if scenario == "renumbered":
            count = len(data["nodes"])
            data["nodes"] = data["nodes"][i:] + data["nodes"][:i]
            for elem in data["elements"]:
                elem["nodes"] = [(j - i) % count for j in elem["nodes"]]
            data["elements"].reverse()
        if scenario == "material_only":
            for elem in data["elements"]:
                elem["material"] = str(i)
        if scenario == "reformatted":
            data["metadata"] = {"order": i}
            data["nodes"][0][0] = 0 if i == 1 else -0.0
        model.write_text(json.dumps(data, indent=i + 1 if scenario == "reformatted" else None), encoding="utf-8")
        if scenario == "opaque_model":
            model.write_text("model without nodes", encoding="utf-8")
        if scenario == "duplicate_key":
            model.write_bytes(b'{"nodes":[],"nodes":[[1,2,3]]}')
        qf["artifacts"].update(source_manifest="manifest.json", deformation_vtu=field.name, source_model=model.name)
        row = dict(id=level["id"], source_result_sha256=hashlib.sha256(primary).hexdigest(),
                   source_vtu_sha256=_digest(field), source_model_sha256=_digest(model))
        if scenario in ("same_level_alias", "mesh_and_model"):
            mesh = source.with_suffix(".mesh")
            mesh.write_bytes(model.read_bytes() if positive else json.dumps(_model(i + 1)).encode())
            qf["artifacts"]["source_mesh"] = mesh.name
            row["mesh_sha256"] = _digest(mesh)
        if scenario == "swap_roles":
            manifest["benchmark_id"] = "CUSTOM"
            if i:
                qf["artifacts"]["source_mesh"] = qf["artifacts"].pop("source_model")
                row["mesh_sha256"] = row.pop("source_model_sha256")
            if i == 2:
                # The last level really is distinct, leaving only a cross-role collision.
                model.write_text(json.dumps(_model(3)), encoding="utf-8")
                row["mesh_sha256"] = _digest(model)
        if scenario.startswith("missing"):
            del qf["artifacts"]["source_model"]
            if scenario == "missing_torsion_path":
                manifest["benchmark_id"] = "BM-SOL-TET4-TORSION-001"
                row["model_sha256"] = row.pop("source_model_sha256")
            if scenario in ("missing_both", "missing_claimed_model"):
                del row["source_model_sha256"]
            if scenario == "missing_claimed_model":
                manifest["benchmark_id"] = "CUSTOM"
                qf["producer"]["source_model_sha256"] = _digest(model)
        if scenario == "conflict":
            qf["diagnostics"]["source_model_sha256"] = "a" * 64
        if scenario == "manifest_conflict":
            row["model_sha256"] = "b" * 64
        if scenario == "upstream_failure" and i == 2:
            qf["diagnostics"]["execution_status"] = "FAIL"
        manifest["levels"].append(row)
        source.write_text(json.dumps(qf), encoding="utf-8")
    if scenario == "untyped_benchmark":
        manifest["benchmark_id"] = ["BM-SOL-CANTILEVER-001"]
    (folder / "results" / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    output = tmp_path / "out"
    if scenario in ("manifest_conflict", "conflict", "duplicate_key", "untyped_benchmark"):
        with pytest.raises(InputValidationError):
            run_vnv_study(study, output)
        return
    run = run_vnv_study(study, output)
    obs = next(row for row in run.checks if row["id"] == "OBSERVATIONS")
    fit = run.convergence[0]
    if positive:
        assert obs["status"] == run.automated_verdict == "PASS"
        assert len({row["model_support_sha256"] for row in obs["value"]}) == 3
        assert fit["observed_order"] == pytest.approx(2)
    else:
        assert obs["status"] == "INCONCLUSIVE"
        assert run.automated_verdict == ("FAIL" if scenario == "upstream_failure" else "INCONCLUSIVE")
        assert all(fit[key] is None for key in ("observed_order", "monotonic", "finest_error"))
        assert not (output / "convergence.png").exists()


@pytest.mark.parametrize("family", ["cantilever", "torsion"])
def test_import_fixtures_have_distinct_meshes_with_the_reported_axial_steps(tmp_path, family):
    torsion = family == "torsion"
    source = (build_torsion_benchmark_source if torsion else build_cantilever_benchmark_source)(tmp_path)
    rows = json.loads((source / "benchmark_summary.json").read_bytes())["metrics"]
    primary = set()
    for row in rows["torsion_h_convergence" if torsion else "tet4_h_convergence"]:
        prefix = source / ("h" if torsion else "tet4_h")
        base = prefix.with_name(prefix.name + str(row["level"]))
        primary.add(_digest(base.with_suffix(".json")))
        model = json.loads(base.with_suffix(".model.json").read_bytes())
        nodes = model["nodes"]
        field = ET.parse(base.with_suffix(".vtu"))
        xyz = field.find(".//Points/DataArray")
        ids = field.find('.//Cells/DataArray[@Name="connectivity"]')
        assert [x for node in nodes for x in node] == list(map(float, xyz.text.split()))
        assert [i for cell in model["elements"] for i in cell["nodes"]] == list(map(int, ids.text.split()))
        assert {min(n[0] for n in nodes), max(n[0] for n in nodes)} == {0.0, 0.4}
        assert len(nodes) == row["node_count"] and len(model["elements"]) == row["element_count"]
        for cell in model["elements"]:
            x = [nodes[i][0] for i in cell["nodes"]]
            assert max(x) - min(x) == pytest.approx(row["mesh_size"])
    assert len(primary) == (1 if torsion else 4)
