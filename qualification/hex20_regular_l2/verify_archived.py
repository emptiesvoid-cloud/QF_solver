"""Verify the frozen mechanical evidence and evaluate the installed policy offline."""

import argparse
from collections import Counter
from copy import deepcopy
from hashlib import file_digest
import json
from pathlib import Path
import sys
from types import SimpleNamespace

from solveur.core.qualification import enforce_qualification_policy, qualification_summary
from solveur.io.json_reader import JsonModelReader
from solveur.paths import project_path
from solveur.verification.traceability import model_traceability_summary, qualification_readiness, scope_for_model


HERE = Path(__file__).resolve().parent


def read(path):
    return json.loads(path.read_bytes())


def sha(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def load_comparator(bench, scope):
    """Load the independent benchmark only after verifying its frozen files."""
    for relative, expected in scope["reference"]["files"].items():
        assert sha(bench / relative) == expected, relative
    sys.path.append(str(bench.parents[1]))
    try:
        from research.hex20_bending import compare
    finally:
        sys.path.pop()
    assert Path(compare.__file__).resolve() == bench / "compare.py"
    assert Path(compare.exact.__file__).resolve() == bench / "reference.py"
    return compare


def assess_capture(bench, capture, scope):
    manifest_path = capture / "manifest.json"
    assert sha(manifest_path) == scope["source"]["physical_capture_manifest_sha256"]
    manifest = read(manifest_path)
    assert manifest["state"] == "COMPLETE" and manifest["scenario"] == "physical"
    identity = manifest["identity"]
    assert identity["case"] == scope["case"]
    assert identity["model_sha256"] == scope["identity"]["model_sha256"]
    assert identity["criteria_sha256"] == scope["reference"]["files"]["criteria.json"]
    assert identity["execution_manifest_sha256"] == scope["source"]["physical_execution_manifest_sha256"]
    assert identity["head"] == scope["source"]["physical_registration_commit"]
    for relative, expected in manifest["files"].items():
        assert sha(capture / relative) == expected, relative
    mechanics = read(capture / "mechanics.json")
    assert mechanics["initial_source"] == "direct_scipy" and mechanics["refinement"]["corrections_applied"] == 1
    result = read(capture / "public-result.json")
    assert result["qualification_summary"]["status"] == "WARNING"
    comparator = load_comparator(bench, scope)
    assessment = comparator.assess(scope["case"], result, "ACCEPTED")
    previous = read(capture / "assessment.json")
    criteria = read(HERE / "criteria.json")
    limits = criteria["all_cases"] | criteria["limits"]["regular"]
    assert assessment["pass"] and assessment["limits"] == limits and len(limits) == 12
    for key in ("checks", "metrics", "limits"):
        assert assessment[key] == previous[key], key
    audit = read(capture / "audit-lines.json")
    assert result["audit"]["checks"] == audit and Counter(row["status"] for row in audit) == {"PASS": 28687}
    return assessment, audit


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bench", type=Path, required=True, help="directory research/hex20_bending containing the frozen benchmark")
    parser.add_argument("--capture", type=Path, required=True, help="frozen regular-l2 physical capture directory")
    args = parser.parse_args()
    bench, capture = args.bench.resolve(), args.capture.resolve()
    scope = read(HERE / "scope.json")
    assert sha(HERE / "criteria.json") == scope["reference"]["files"]["criteria.json"]
    assert sha(project_path("qualification/hex20_regular_l2/scope.json")) == sha(HERE / "scope.json")
    model_path = bench / "models/regular-l2.json"
    assert sha(model_path) == scope["identity"]["model_sha256"]
    raw = read(model_path)
    reader = JsonModelReader()
    model = reader.from_dict(raw)
    assert model.dof_manager().ndof == scope["identity"]["fixed_dofs"] + scope["identity"]["free_dofs"]
    assert scope_for_model(model) == scope["scope"]
    assessment, audit = assess_capture(bench, capture, scope)

    raw_altered = deepcopy(raw)
    raw_altered["loads"][0]["value"] *= 1.01
    negatives = {"altered_force": reader.from_dict(raw_altered)}
    for name in ("regular-l1", "regular-l3", "distorted-l1", "distorted-l2", "distorted-l3"):
        negatives[name] = reader.read(bench / "models" / (name + ".json"))
    assert all(scope_for_model(case) is None for case in negatives.values())

    model.verification_profile = "qualification"
    readback = qualification_readiness(scope["scope"]).to_dict()
    trace = model_traceability_summary(model)
    result = SimpleNamespace(to_dict=lambda: {"checks": audit})
    summary = qualification_summary(result, model)
    assert readback["status"] == trace["status"] == summary["status"] == "PASS"
    assert enforce_qualification_policy(result, model) is result
    assert readback["scope_status"] == scope["status"]
    print(json.dumps({
        "readiness": readback, "traceability": trace, "offline_policy": summary,
        "cases_outside_scope": list(negatives), "mechanical_criteria": assessment["checks"],
        "preserved_archived_verdict": assessment["public_verdict"],
    }, indent=2))


if __name__ == "__main__":
    main()
