"""Recheck the installed MITC4 bounded Owner scope and sealed R2 without FEM."""

import argparse
from copy import deepcopy
from hashlib import sha256
from importlib.metadata import distribution
from importlib.resources import files
import json
import os
from pathlib import Path
from runpy import run_path
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

import numpy as np
import scipy
import solveur
from solveur.api import load_model, preflight_model
from solveur.compatibility.mitc3_public_scope import model_sha256
from solveur.core.analyses.mitc4_modal_exact import OPTION, SCOPE, TOLERANCE, witness_requested
from solveur.core.analyses.modal_residual_validation import MAX_DIMENSION

CASE = "MITC4-MODAL-030-16x4-WHEEL-EXACT"
REGISTRY = "solveur/compatibility/mitc4_modal_030_owner_promotion.json"


def digest(data):
    return sha256(data).hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def check_bytes(data, expected):
    assert digest(data) == expected
    return json.loads(data)


def check_attempt(bundle, entry, state):
    receipt = check_bytes(bundle.read("attempt/receipt.json"), entry["receipt_sha256"])
    ledger = check_bytes(bundle.read("ledger.json"), entry["ledger_sha256"])
    key, number = receipt["attempt"]
    assert number == 1 and len(ledger["entries"]) == 1
    [attempt] = ledger["entries"][key]
    assert receipt["state"] == attempt["state"] == state
    assert attempt["attempt"] == 1 and attempt["series_id"] == entry["lot"]
    return receipt


def check_wheels(original, wheel, record):
    original_bytes = original.read_bytes()
    wheel_hash = digest(wheel.read_bytes())
    assert digest(original_bytes) == record["public_execution"]["wheel_sha256"]
    dist = distribution("qf-solver")
    site = Path(dist.locate_file("")).resolve()
    assert site.is_relative_to(Path(sys.prefix).resolve())
    assert Path(solveur.__file__).resolve().is_relative_to(site)
    origin = json.loads(dist.read_text("direct_url.json"))
    assert origin["archive_info"]["hashes"]["sha256"] == wheel_hash
    with ZipFile(original) as a, ZipFile(wheel) as b:
        def payload(zip_file):
            return {name for name in zip_file.namelist()
                    if not name.endswith("/") and ".dist-info/" not in name}
        before, after = payload(a), payload(b)
        added = after - before
        changed = {name for name in before & after if a.read(name) != b.read(name)}
        assert before <= after
        assert added == {REGISTRY, "solveur/compatibility/mitc4_public_scope.py"}
        assert changed == {"solveur/compatibility/preflight.py"}
        for name in after:
            if name.startswith(("solveur/", "qf_solver/")):
                assert (site / name).read_bytes() == b.read(name), name
    return {"candidate_wheel_sha256": wheel_hash, "installed_origin": solveur.__file__,
            "unchanged_payload_files": len(before - changed),
            "added": sorted(added), "changed": sorted(changed)}


def replay(evidence, controller, original, model_path, record):
    approved = record["public_execution"]
    stem = evidence / CASE
    old = record["historical_outcome"]
    old_zip = stem.with_name(CASE + "-R1.zip")
    assert digest(old_zip.read_bytes()) == old["archive_sha256"]
    with ZipFile(old_zip) as bundle:
        assert bundle.testzip() is None
        check_attempt(bundle, old, "TECHNICAL_STOP")
    r1_seal = read(stem.with_name(CASE + "-R1.archive-receipt.json"))
    assert digest(Path(r1_seal["attempt_receipt"]).read_bytes()) == old["receipt_sha256"]
    ledgers = controller.parents[1] / ".codex/development-runs"
    ledger_name = "node-attempt-ledger-mitc4-modal-030-16x4-wheel-exact-{}.json"
    for suffix, entry in (("r1", old), ("r2", approved)):
        assert digest((ledgers / ledger_name.format(suffix)).read_bytes()) == entry["ledger_sha256"]

    validation = check_bytes(stem.with_name(CASE + "-R2-offline-validation-receipt.json").read_bytes(),
                             approved["offline_validation_receipt_sha256"])
    assert validation["state"] == "OFFLINE_VALIDATED"
    assert validation["archive"]["sha256"] == approved["archive_sha256"]
    assert validation["attempt"]["receipt_sha256"] == approved["receipt_sha256"]
    assert validation["ledger"]["sha256"] == approved["ledger_sha256"]
    path = stem.with_name(CASE + "-R2.zip")
    assert digest(path.read_bytes()) == approved["archive_sha256"]
    with ZipFile(path) as bundle, TemporaryDirectory() as output:
        assert bundle.testzip() is None
        manifest = check_bytes(bundle.read("manifest.json"), approved["manifest_sha256"])
        assert manifest["input"]["input_json_sha256"] == record["input_json_sha256"]
        assert manifest["candidate"]["scientific_source_sha"] == approved["candidate"]
        assert manifest["candidate"]["wheel_sha256"] == approved["wheel_sha256"]
        assert manifest["case"] == approved["case"]
        assert manifest["installed_environment"]["numpy"] == np.__version__
        assert manifest["installed_environment"]["scipy"] == scipy.__version__
        assert manifest["installed_environment"]["python"] == sys.version.split()[0]
        receipt = check_attempt(bundle, approved, "EXECUTED")
        assert receipt["binding"]["wheel_sha256"] == approved["wheel_sha256"]
        assert receipt["preflight_id"] == approved["preflight_id"]
        assert receipt["preflight_receipt_sha256"] == approved["preflight_receipt_sha256"]
        preflight = ledgers / "worktrees/mitc4_modal_wheel/preflight" / approved["preflight_id"] / "receipt.json"
        pf = check_bytes(preflight.read_bytes(), approved["preflight_receipt_sha256"])
        assert pf["state"] == "PREFLIGHT_PASS" and pf["binding"] == receipt["binding"]
        assert receipt["coverage"]["complete"]
        assert receipt["physical_attempts"] == 1 and receipt["retries"] == 0
        assert digest(controller.read_bytes()) == receipt["binding"]["controller_script_sha256"]
        assert digest(model_path.read_bytes()) == record["input_json_sha256"]
        assert Path(manifest["candidate"]["wheel_path"]).resolve() == original.resolve()

        capture = Path(output)
        prefix = "attempt/capture/"
        for item in receipt["capture_inventory"]:
            data = bundle.read(prefix + item["path"])
            assert len(data) == item["bytes"] and digest(data) == item["sha256"]
            target = capture / item["path"]
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
        native = check_bytes((capture / "case/native.json").read_bytes(), approved["native_result_sha256"])
        assert len(native["modes"]) == approved["coverage"]
        captured = read(capture / "case/capture-record.json")
        assert captured["injected_arrays_or_replaced_solver_functions"] is False
        assert captured["refinement_calls_observed"] == captured["iterations_performed"] == 1
        assessor = run_path(str(controller))
        assert digest(assessor["MANIFEST"].read_bytes()) == approved["manifest_sha256"]
        metrics = assessor["assess_capture"](capture / "case", receipt["capture_inventory"])
        assert metrics["operator_hashes"] == record["reduced_operator_digests"]
        assert metrics["public_result_status"] == approved["public_result"]
        assert metrics["native_public_validation"]["status"] == approved["exact_guard_result"]
        assert metrics["mechanical_verdict"] == approved["mechanical_verdict"]
        assert metrics["mechanics_after"]["all_frozen_mechanical_criteria"]
        assert [p["residual_after_native"]["residual_ratio_squared"] for p in metrics["pairs"]] == [
            c["residual_ratio_squared"] for c in receipt["metrics"]["native_public_validation"]["checks"]
        ]
        return metrics


def check_scope(input_path, record):
    frozen = read(input_path)
    cli = Path(sys.executable).with_name("qf-solver.exe" if os.name == "nt" else "qf-solver")
    assert record["scope_id"] == SCOPE and record["exact_guard_tolerance"] == TOLERANCE
    assert MAX_DIMENSION == 128
    baseline = load_model(input_path)
    assert witness_requested(baseline) and model_sha256(baseline) == record["loaded_model_sha256"]
    parameter_cases = [
        ("guard_disabled", OPTION, False),
        ("guard_not_boolean", OPTION, 1),
        ("mode_count", "modes", 5),
        ("refinement_count", "modal_eigenpair_refinement_iterations", 0),
        ("residual_threshold", "modal_residual_failure_tolerance", 2e-6),
        ("damping_parameter", "rayleigh_alpha", 0.1),
    ]
    variants = [("frozen", frozen)]
    for name, key, value in parameter_cases:
        model = deepcopy(frozen)
        model["analysis"]["parameters"][key] = value
        variants.append((name, model))
    model = deepcopy(frozen)
    del model["analysis"]["parameters"][OPTION]
    variants.append(("guard_omitted", model))
    for name, keys, value in [
        ("method", ("analysis", "method"), "eigsh"),
        ("analysis", ("analysis",), {"type": "linear_static", "method": "direct", "parameters": {}}),
        ("load", ("loads",), [{"node": 84, "dof": "UZ", "value": -1.0}]),
        ("mesh_coordinates", ("nodes", -1, 0), 1.001),
        ("mesh_connectivity", ("elements", -1, "nodes"), frozen["elements"][-1]["nodes"][1:]
         + frozen["elements"][-1]["nodes"][:1]),
        ("material", ("materials", "skin", "E"), 71e9),
        ("supports", ("fixed_dofs", 0, "dofs"), ["UX", "UY", "UZ", "RX", "RY"]),
    ]:
        model = deepcopy(frozen)
        target = model
        for key in keys[:-1]:
            target = target[key]
        target[keys[-1]] = value
        variants.append((name, model))

    results = {}
    with TemporaryDirectory() as output:
        for name, model in variants:
            path = Path(output) / (name + ".json")
            path.write_text(json.dumps(model), encoding="utf-8")
            report = preflight_model(load_model(path))
            process = subprocess.run([cli, "qualification-scope", "--input", path],
                                     capture_output=True, text=True, check=False)
            cli_result = json.loads(process.stdout)
            expected = SCOPE if name == "frozen" else None
            verdict = "QUALIFIED_BOUNDED" if expected else "NOT_QUALIFIED_BY_SCOPE"
            maturity = sorted({row.registry_maturity for row in report.results if row.registry_maturity})
            assert ("QUALIFIED_BOUNDED" in maturity) == bool(expected), name
            assert report.qualified_scope == cli_result["qualified_scope"] == expected, name
            assert report.status == cli_result["route_status"], name
            assert cli_result["verdict"] == verdict and process.returncode == (0 if expected else 1), name
            results[name] = {"api_maturity": maturity, "cli": cli_result, "cli_exit_code": process.returncode}
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("evidence", "controller", "original", "wheel", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    record_data = files("solveur").joinpath("compatibility", Path(REGISTRY).name).read_bytes()
    record = json.loads(record_data)
    model = args.evidence / "mitc4-modal-16x4-exact.json"
    assert digest(model.read_bytes()) == record["input_json_sha256"]
    result = {
        "state": "OFFLINE_VERIFIED",
        "checkout_commit": subprocess.check_output(
            ["git", "-C", str(Path(__file__).resolve().parent), "rev-parse", "HEAD"], text=True
        ).strip(),
        "scope": record["scope_id"],
        "execution_lot": record["public_execution"]["lot"],
        "registry_sha256": digest(record_data),
        "wheel_identity": check_wheels(args.original, args.wheel, record),
        "scope_checks": check_scope(model, record),
        "archive_replay": replay(args.evidence, args.controller, args.original, model, record),
        "historical_outcome_verified": record["historical_outcome"],
    }
    with args.output.open("x", encoding="utf-8") as output:
        json.dump(result, output, indent=2, allow_nan=False)
        output.write("\n")


if __name__ == "__main__":
    main()
