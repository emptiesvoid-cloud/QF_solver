"""Source-bound convergence on supplied scalar records, with no mechanical execution."""

import hashlib
import json

import pytest

from solveur.api import run_vnv_study
from solveur.core.errors import InputValidationError
from tests.helpers.vnv import build_vnv_study


def _digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def _prepare(folder, scenario):
    study = build_vnv_study(folder, decision="accepted", include_artifacts=False, deformation_requirement="none")
    plan = json.loads(study.read_bytes())
    plan["acceptance"]["require_oracle"] = True
    plan["quantities"][0].update(metric="absolute_error", unit="m", limit=1.0)
    plan["convergence"][0].update(minimum_order=2.0)
    if scenario == "finest_only":
        plan["convergence"][0].update(minimum_order=None, require_monotonic=False)
    if scenario == "no_fit":
        plan["convergence"] = []
    for index, row in enumerate(plan["levels"]):
        size = row["characteristic_size"] = 4 >> index
        qf, ref = (folder / row[key] for key in ("qf_result", "reference_result"))
        observed = json.loads(qf.read_bytes())
        reference = json.loads(ref.read_bytes())
        observed["quantities"]["tip_uz"]["value"] = 1.0
        reference["quantities"]["tip_uz"]["value"] = 1 - (size / 8) ** 2
        reference["mesh"]["characteristic_size"] = size
        observed["mesh"]["characteristic_size"] = size
        producer = observed["producer"]
        if scenario.startswith("batch") or scenario in ("copies", "same_run", "finest_only", "no_fit"):
            producer["run_id"] = "run"
        if scenario == "copies" or index == 1 and scenario in ("missing_size", "finest_only", "no_fit", "failure"):
            observed["mesh"] = {}
        if scenario == "failure" and index == 1:
            observed["diagnostics"].update(execution_status="FAIL")
        if scenario == "conflict" and index == 1:
            observed["mesh"]["characteristic_size"] = 3
        if scenario == "mislabelled" and index == 1:
            producer["level_id"] = "h1"
        if scenario == "duplicate_mesh_id":
            producer["mesh_id"] = "unchanged"
        if scenario == "duplicate_source":
            observed["diagnostics"]["source_result_sha256"] = "a" * 64
        if scenario.startswith("batch"):
            producer["observation_id"] = "same" if scenario == "batch_alias" else f"step-{index}"
            if scenario != "batch_unbound":
                mesh = qf.with_suffix(".mesh")
                mesh.write_text("unchanged" if scenario == "batch_reused_mesh" else f"level {size}", encoding="utf-8")
                observed["artifacts"]["source_mesh"] = mesh.name
                digest = "f" * 64 if scenario == "batch_wrong_digest" else _digest(mesh)
                observed["diagnostics"]["source_mesh_sha256"] = digest
        qf.write_text(json.dumps(observed, indent=index + 1, sort_keys=bool(index % 2)), encoding="utf-8")
        ref.write_text(json.dumps(reference), encoding="utf-8")
    study.write_text(json.dumps(plan), encoding="utf-8")
    binding = {
        "protocol": "qf-vnv-reference-v1", "study_sha256": _digest(study),
        "reference_sha256": {r["id"]: _digest(folder / r["reference_result"]) for r in plan["levels"]},
    }
    digest = hashlib.sha256(json.dumps(binding, sort_keys=True, separators=(",", ":")).encode("ascii")).hexdigest()
    return study, digest


@pytest.mark.parametrize("scenario", [
    "copies", "missing_size", "same_run", "duplicate_mesh_id", "duplicate_source",
    "batch_alias", "batch_unbound", "batch_reused_mesh",
])
def test_copies_do_not_create_independent_refinements(tmp_path, scenario):
    path, pin = _prepare(tmp_path / "in", scenario)
    output = tmp_path / "out"
    run = run_vnv_study(path, output, oracle_sha256=pin)
    assert run.oracle["status"] == "PASS"
    assert run.automated_verdict == run.status == "INCONCLUSIVE"
    assert run.convergence[0]["observed_order"] is None
    assert run.convergence[0]["order_reason"] == "unverified_observations"
    assert run.convergence[0]["monotonic"] is None
    assert run.convergence[0]["status"] == "INCONCLUSIVE"
    assert "OBSERVATIONS" in run.evidence["unresolved"]
    assert not (output / "convergence.png").exists()
    assert "unverified_observations" in (output / "study_report.md").read_text(encoding="utf-8")
    archived = json.loads((output / "comparison.json").read_bytes())
    assert archived["convergence"][0]["observed_order"] is None
    assert all(r["status"] == "PASS" for r in run.comparisons)


@pytest.mark.parametrize("scenario", ["batch_ok", "separate"])
def test_batch_and_distinct_runs_preserve_equal_values(tmp_path, scenario):
    path, pin = _prepare(tmp_path / "in", scenario)
    output = tmp_path / "out"
    run = run_vnv_study(path, output, oracle_sha256=pin)
    assert run.status == "ACCEPTED" and run.convergence[0]["observed_order"] == 2
    assert {row["qf"] for row in run.comparisons} == {1}
    link = next(c for c in run.checks if c["id"] == "OBSERVATIONS")
    assert link["status"] == "PASS"
    records = link["value"]
    assert len(records) == 3
    manifest = json.loads((output / "vnv_manifest.json").read_bytes())
    assert manifest["qf_observations"] == records
    for level, identity, row in zip(run.study.levels, records, run.comparisons, strict=True):
        assert identity["level"] == row["level"] == level.identifier
        assert identity["observed_h"] == row["h"] == level.characteristic_size
        assert identity["qf_sha256"] == _digest(level.qf_result)
        assert identity["quantities"]["tip_uz"] == {"unit": "m", "value": 1.0}
        assert identity["run_id"]
        if scenario == "batch_ok":
            assert identity["mesh_sha256"] == _digest(level.qf_result.with_suffix(".mesh"))


@pytest.mark.parametrize("scenario", ["finest_only", "no_fit"])
def test_absent_links_cannot_be_approved_by_omitting_an_order(tmp_path, scenario):
    path, pin = _prepare(tmp_path / "in", scenario)
    run = run_vnv_study(path, tmp_path / "out", oracle_sha256=pin)
    assert run.status == "INCONCLUSIVE"
    assert not run.convergence or run.convergence[0]["status"] == "INCONCLUSIVE"


@pytest.mark.parametrize("scenario", ["conflict", "mislabelled", "batch_wrong_digest", "failure"])
def test_upstream_contradictions_and_physical_failures_are_not_hidden(tmp_path, scenario):
    path, pin = _prepare(tmp_path / "in", scenario)
    if scenario == "failure":
        run = run_vnv_study(path, tmp_path / "out", oracle_sha256=pin)
        assert run.status == "FAIL" and "SOURCE-h2-qf" in run.evidence["failed"]
    else:
        with pytest.raises(InputValidationError):
            run_vnv_study(path, tmp_path / "out", oracle_sha256=pin)


@pytest.mark.parametrize("scenario", ["verified", "wrong_field", "unavailable", "same_payload", "unmatched_model"])
def test_benchmark_manifest_cannot_invent_independent_field_payloads(tmp_path, scenario):
    folder = tmp_path / "in"
    path, pin = _prepare(folder, "separate")
    manifest = {"benchmark_id": "SOURCE", "levels": []}
    for i, level in enumerate(json.loads(path.read_bytes())["levels"]):
        source = folder / level["qf_result"]
        qf = json.loads(source.read_bytes())
        status_digest = hashlib.sha256(b"completed").hexdigest()
        qf["diagnostics"]["source_result_sha256"] = status_digest
        qf["artifacts"]["source_manifest"] = "manifest.json"
        payload = source.with_suffix(".vtu")
        payload.write_bytes(b"identical" if scenario == "same_payload" else str(i).encode("ascii"))
        if scenario != "unavailable":
            qf["artifacts"]["deformation_vtu"] = payload.name
        entry = {
            "id": level["id"], "source_result_sha256": status_digest, "source_vtu_sha256": _digest(payload)
        }
        if i == 1 and scenario == "wrong_field":
            payload.write_bytes(b"replaced")
        if i == 1 and scenario == "unmatched_model":
            entry["source_model_sha256"] = "a" * 64
            qf["artifacts"]["source_model"] = payload.name
        manifest["levels"].append(entry)
        source.write_text(json.dumps(qf), encoding="utf-8")
    (folder / "results" / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    if scenario in ("wrong_field", "unmatched_model"):
        with pytest.raises(InputValidationError, match="digest"):
            run_vnv_study(path, tmp_path / "out", oracle_sha256=pin)
    else:
        run = run_vnv_study(path, tmp_path / "out", oracle_sha256=pin)
        assert run.status == ("ACCEPTED" if scenario == "verified" else "INCONCLUSIVE")
        assert run.convergence[0]["observed_order"] == (2 if scenario == "verified" else None)


@pytest.mark.parametrize("scenario", [
    "repeated_pair", "nonadjacent", "opaque_pair", "reformatted", "only_field_changed", "mesh_not_delivered",
    "field_not_delivered", "unpaired_first", "unpaired_last", "repeated_gmsh", "fresh", "status_only", "opaque_index",
    "same_result_without_mesh", "mixed_numbers", "fresh_without_mesh", "duplicate_mesh_key", "duplicate_source_key",
])
def test_imported_mesh_evidence_is_independent_of_primary_format(tmp_path, scenario):
    folder = tmp_path / "in"
    path, pin = _prepare(folder, "separate")
    manifest = {"benchmark_id": "SOURCE", "levels": []}
    eligible = scenario in ("fresh", "status_only", "opaque_index", "fresh_without_mesh")
    sizes = [4, 2, 1] if eligible else [4, 4, 4]
    if scenario == "nonadjacent":
        sizes[1] = 2
    if scenario == "mixed_numbers":
        sizes[2] = 1
    for i, level in enumerate(json.loads(path.read_bytes())["levels"]):
        source = folder / level["qf_result"]
        qf = json.loads(source.read_bytes())
        result = source.with_suffix(".status.json")
        indent = None if scenario in ("opaque_index", "status_only") else i + 1
        result.write_text(json.dumps({"status": "ok", "tip_uz": 1.0}, indent=indent), encoding="utf-8")
        if scenario == "duplicate_source_key":
            result.write_bytes(b'{"status":"FAIL","status":"ok"}')
        mesh = source.with_suffix(".mesh")
        field = source.with_suffix(".vtu")
        size = sizes[i]
        content = {"nodes": [[0, 0, 0], [size, 0, 0]], "segments": [[0, 1]]}
        if scenario in ("opaque_pair", "opaque_index", "unpaired_first", "unpaired_last"):
            mesh.write_bytes(b"shared container")
        elif scenario == "repeated_gmsh":
            mesh.write_bytes(b"$Nodes\n2\n1 0 0 0\n2 4 0 0\n$EndNodes\n$Elements\n1\n1 1 0 1 2\n$EndElements\n")
        elif scenario == "duplicate_mesh_key":
            mesh.write_bytes(b'{"nodes":[0,1],"nodes":[0,4],"segments":[[0,1]]}')
        elif scenario == "mixed_numbers":
            value = [4, 4.0, 1][i]
            mesh.write_text(json.dumps({"nodes": [[0, 0, 0], [value, 0, 0]], "segments": [[0, 1]]}), encoding="utf-8")
        elif scenario == "reformatted":
            content["label"] = str(i)
            mesh.write_text(json.dumps(content, indent=i + 1, sort_keys=bool(i % 2)), encoding="utf-8")
        else:
            mesh.write_text(json.dumps(content), encoding="utf-8")
        distinct = scenario in ("reformatted", "only_field_changed", "repeated_gmsh", "unpaired_first", "unpaired_last")
        field.write_bytes(f"field {size} {i if distinct else 0}".encode("ascii"))
        row = {
            "id": level["id"], "source_result_sha256": _digest(result),
            "mesh_sha256": _digest(mesh), "source_vtu_sha256": _digest(field),
        }
        if scenario in ("same_result_without_mesh", "fresh_without_mesh"):
            row.pop("mesh_sha256")
        manifest["levels"].append(row)
        qf["diagnostics"]["source_result_sha256"] = _digest(result)
        qf["artifacts"].update(source_manifest="manifest.json", source_result=result.name)
        if scenario != "mesh_not_delivered" and "mesh_sha256" in row:
            qf["artifacts"]["source_mesh"] = mesh.name
        if not (scenario == "field_not_delivered" or (scenario, i) in {("unpaired_first", 0), ("unpaired_last", 2)}):
            qf["artifacts"]["deformation_vtu"] = field.name
        source.write_text(json.dumps(qf), encoding="utf-8")
    (folder / "results" / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    output = tmp_path / "out"
    if scenario in ("duplicate_mesh_key", "duplicate_source_key"):
        with pytest.raises(InputValidationError):
            run_vnv_study(path, output, oracle_sha256=pin)
        return
    run = run_vnv_study(path, output, oracle_sha256=pin)
    check = next(c for c in run.checks if c["id"] == "OBSERVATIONS")
    fit = run.convergence[0]
    assert run.oracle["status"] == "PASS"
    assert len({r["run_id"] for r in check["value"]}) == 3
    if eligible:
        assert check["status"] == run.automated_verdict == "PASS"
        assert run.status == "ACCEPTED" and fit["observed_order"] == 2
    else:
        assert check["status"] == run.status == run.automated_verdict == "INCONCLUSIVE"
        assert all(fit[k] is None for k in ("observed_order", "monotonic", "finest_error"))
        assert not (output / "convergence.png").exists()
