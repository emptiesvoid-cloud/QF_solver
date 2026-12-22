"""Verify the bounded Owner decision on the installed wheel, without solving."""
import argparse
from copy import deepcopy
from hashlib import sha256
from importlib.resources import files
import json
from pathlib import Path
from runpy import run_path
import subprocess
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from zipfile import ZipFile

import numpy
import scipy
import solveur
from solveur.api.public import load_model
from solveur.compatibility import preflight_model
from solveur.core.qualification import qualification_summary
from solveur.verification.traceability import model_traceability_summary


def digest(data):
    return sha256(data).hexdigest()


def verify_wheels(original, wheel, record):
    assert digest(original.read_bytes()) == record["public_execution"]["wheel_sha256"]
    with ZipFile(original) as before, ZipFile(wheel) as after:
        def payload(z):
            return {name: z.read(name) for name in z.namelist()
                    if name.startswith(("solveur/", "qf_solver/")) and not name.endswith("/")}
        old, new = payload(before), payload(after)
    expected_changes = {"solveur/compatibility/preflight.py", "solveur/verification/traceability.py"}
    expected_additions = {"solveur/compatibility/" + name for name in (
        "mitc3_modal_public_scope.py", "mitc3_modal_030_owner_promotion.json",
    )}
    assert not old.keys() - new.keys()
    assert new.keys() - old.keys() == expected_additions
    changed = {name for name in old if old[name] != new[name]}
    assert changed == expected_changes
    site = Path(solveur.__file__).resolve().parents[1]
    assert site.is_relative_to(Path(sys.prefix).resolve())
    for name, data in new.items():
        assert (site / name).read_bytes() == data, name
    return {"unchanged_package_files": len(old) - len(changed),
            "changed_package_files": sorted(changed), "added_package_files": sorted(expected_additions)}


def verify_scope(capture, scratch, scope):
    source = json.loads((capture / "model.json").read_bytes())
    variants = {"frozen": source}
    edits = {
        "guard_disabled": ("analysis.parameters.experimental_exact_mitc3_modal_guard", False),
        "guard_removed": ("analysis.parameters.experimental_exact_mitc3_modal_guard", None),
        "guard_string": ("analysis.parameters.experimental_exact_mitc3_modal_guard", "true"),
        "six_pairs": ("analysis.parameters.modes", 6),
        "eight_pairs": ("analysis.parameters.modes", 8),
        "refinement": ("analysis.parameters.modal_eigenpair_refinement_iterations", 1),
        "tolerance": ("analysis.parameters.modal_residual_failure_tolerance", 2e-7),
        "method": ("analysis.method", "eigsh"),
        "profile": ("verification_profile", "engineering"),
    }
    for name, (path, value) in edits.items():
        modified = deepcopy(source)
        target = modified
        *parents, key = path.split(".")
        for parent in parents:
            target = target[parent]
        if value is None:
            del target[key]
        else:
            target[key] = value
        variants[name] = modified
    modified = deepcopy(source)
    modified["nodes"][-1][0] += 0.001
    variants["mesh"] = modified
    modified = deepcopy(source)
    next(iter(modified["materials"].values()))["E"] *= 1.01
    variants["material"] = modified
    results = {}
    cli = Path(sys.executable).with_name("qf-solver.exe")
    for name, raw in variants.items():
        path = scratch / f"{name}.json"
        path.write_text(json.dumps(raw), encoding="utf-8")
        model = load_model(path)
        api = preflight_model(model)
        readiness = model_traceability_summary(model)
        run = subprocess.run([cli, "qualification-scope", "--input", path],
                             capture_output=True, text=True, check=False)
        result = json.loads(run.stdout)
        expected = scope if name == "frozen" else None
        assert api.qualified_scope == result["qualified_scope"] == expected, name
        assert api.status == result["route_status"], name
        assert run.returncode == (0 if expected else 1), name
        assert result["verdict"] == ("QUALIFIED_BOUNDED" if expected else "NOT_QUALIFIED_BY_SCOPE")
        assert (readiness["scope"] == scope) == bool(expected), name
        results[name] = {"cli": result, "api_scope": api.qualified_scope, "readiness": readiness}
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("archive", "reference", "harness", "original", "wheel", "output"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    args = parser.parse_args()
    record = json.loads(files("solveur.compatibility").joinpath(
        "mitc3_modal_030_owner_promotion.json").read_bytes())
    approved = record["public_execution"]
    assert digest(args.archive.read_bytes()) == approved["archive_sha256"]
    assert digest(args.reference.read_bytes()) == record["reference"]["archive_sha256"]
    wheel_checks = verify_wheels(args.original, args.wheel, record)
    with TemporaryDirectory() as work, ZipFile(args.archive) as z:
        scratch = Path(work)
        assert z.testzip() is None
        # The complete archive hash is bound to the Owner record above.
        z.extractall(scratch)
        trial = scratch / "physical" / approved["lot"]
        capture = trial / "capture"
        replay = trial / "replay"
        receipt = json.loads((trial / "receipt.json").read_bytes())
        assert digest((trial / "receipt.json").read_bytes()) == approved["receipt_sha256"]
        assert digest(args.harness.read_bytes()) == receipt["binding"]["harness_sha256"]
        ledger = (scratch / "linked/node-attempt-ledger.json").read_bytes()
        assert digest(ledger) == approved["ledger_sha256"] == receipt["ledger_sha256_after"]
        entries = json.loads(ledger)["entries"][receipt["attempt"][0]]
        assert [(entry["series_id"], entry["attempt"], entry["state"]) for entry in entries] == [
            (approved["lot"], 1, "EXECUTED")]
        for kind, directory in (("inventory", capture), ("replay_inventory", replay)):
            for item in receipt[kind]:
                data = (directory / item["path"]).read_bytes()
                assert len(data) == item["bytes"] and digest(data) == item["sha256"]
        manifest_bytes = (capture / "manifest.json").read_bytes()
        assert digest(manifest_bytes) == approved["manifest_sha256"]
        manifest = json.loads(manifest_bytes)
        assert digest((capture / "aster-r2.json").read_bytes()) == record["reference"]["capture_sha256"]
        with ZipFile(args.reference) as reference:
            name = manifest["r2_members"]["aster"]["path"]
            assert reference.read(name) == (capture / "aster-r2.json").read_bytes()
        historical = (replay / "metrics.json").read_bytes()
        assert digest(historical) == approved["replay_metrics_sha256"]
        (replay / "metrics.json").unlink()
        assert run_path(str(args.harness))["assess"](manifest, capture, replay, "execute") == 0
        assert (replay / "metrics.json").read_bytes() == historical
        metrics = json.loads(historical)
        assert metrics["operator_sha256"] == record["reduced_operator_digests"]
        assert metrics["coverage"] == approved["coverage"]
        assert len(metrics["guard"]["checks"]) == 7
        assert all(check["status"] == "PASS_CERTIFIED" for check in metrics["guard"]["checks"])
        assert metrics["mechanics"]["diagnostic_verdict"] == "PASS"
        assert not metrics["mechanics"]["group_reaches_guard"]
        native_bytes = (capture / "native.json").read_bytes()
        assert digest(native_bytes) == approved["native_result_sha256"]
        native = json.loads(native_bytes)
        assert native["run_verdict"] == approved["run_verdict"] == "WARNING"
        assert native["qualification_summary"]["warnings"] == approved["warnings"]
        scope = verify_scope(capture, scratch, record["scope_id"])
        model = load_model(capture / "model.json")
        current = qualification_summary(SimpleNamespace(to_dict=lambda: native["audit"]), model)
        assert scope["frozen"]["readiness"]["status"] == "PASS"
        assert current["run_verdict"] == "WARNING"
        assert current["warnings"] == ["Maturity 'experimental' is used under profile 'quick'."]
        assert not current["blocking_errors"]
    result = {
        "status": "PASS", "lot": approved["lot"], "archive_sha256": approved["archive_sha256"],
        "wheel_sha256": digest(args.wheel.read_bytes()), "executed_wheel_sha256": approved["wheel_sha256"],
        "wheel_comparison": wheel_checks, "scope_checks": scope,
        "runtime": {"python": sys.executable, "solveur": solveur.__file__,
                    "numpy": [numpy.__version__, numpy.__file__], "scipy": [scipy.__version__, scipy.__file__]},
        "ledger_sha256": approved["ledger_sha256"], "ledger_attempts": "1/1",
        "historical_run_verdict": native["run_verdict"], "historical_warnings": approved["warnings"],
        "recomputed_public_summary": current, "metrics": metrics,
    }
    args.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
