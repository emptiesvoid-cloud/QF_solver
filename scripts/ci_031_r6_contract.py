"""Frozen source, off-runner budget verification and GitHub event binding for 0.3.1."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import subprocess

from ci_031_admission import AUDITED_BASE, BUDGET, HISTORICAL_BUDGET_SHA256, REPOSITORY, describe, digest, git
from ci_main_release_reference import REVIEWED_LIMITS
from ci_main_reviewed_suite import SCOPE, validate_scope_entry
from ci_verify_pr_identity import authenticate_manifest

ROOT = Path(__file__).resolve().parents[1]
PLAN = Path(".github/release-data/0.3.1/serial-r11.json")
PIN = "567663561b95afbea69753f11fb9458d34bb37ea9b6c6193fcce118a8f6f464a"
SCIENCE = "1cd48479690333c1036b704ea1fe8b142201ae54"
TESTS = "c3e17a874e7db60fb887a75a57405c8e6226b02d"
PRIOR_GOVERNANCE = "09dd6bb1236e2c513a2ae69631a2910b038d535b"
PREVIOUS_HEAD = "212ccf74282d7a514b1afb5725a89e007abebfbe"
TET4_REPAIR = "81454baf51a2b313daf1d84935649184f699fdb8"
PREVIOUS_PREFLIGHT = 52106912667
PR_BASE = "98eaf8069e66f4328f7823b25fccd2b16d3e4770"
REGISTERED_PR = 231
GOVERNANCE = "ci/qf-031-post-audit"
WORKFLOW = ".github/workflows/qf-031-r6.yml"
WP13 = "qualification/0_2_12/wp13_compatibility_nodeids.json"
GROUPS = {"reference": (0, 7), "docs": (7, 11), "linux310": (11, 12),
          "win310": (12, 13), "win313": (13, 14), "finish": (14, 16)}
OWNER = REPOSITORY.split("/")[0]


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def equal(actual, expected, reason):
    require(canonical(actual) == canonical(expected), reason)


def read(path):
    return json.loads(path.read_bytes())


def save(path, obj):
    with path.open("xb") as stream:
        stream.write(canonical(obj) + b"\n")


def sha(path):
    with path.open("rb") as stream:
        h = hashlib.sha256()
        for data in iter(lambda: stream.read(1024**2), b""):
            h.update(data)
        return h.hexdigest()


def contract():
    raw = (ROOT / PLAN).read_bytes()
    require(digest(raw) == PIN, "unreviewed execution plan")
    obj = json.loads(raw)
    equal(obj["binding"]["proposed_budget"], BUDGET, "budget envelope differs")
    require(obj["historical"]["sha256"] == obj["binding"]["historical_budget_sha256"]
            == HISTORICAL_BUDGET_SHA256 and len(HISTORICAL_BUDGET_SHA256) == 64, "historical digest")
    require(obj["source"]["commit"] == SCIENCE and obj["tests"]["commit"] == obj["binding"]["commit"] == TESTS
            and obj["tests"]["tree"] == obj["binding"]["tree"] and obj["tests"]["src"] == obj["source"]["src"],
            "release identity drift")
    equal(obj["cumulative_limit_seconds"], 5000, "residual time envelope")
    stages = obj["stages"]
    require([s["stage"] for s in stages] == list(BUDGET["stage_seconds"])
            and len(stages) == 16 and sum(s["limits"]["seconds"] for s in stages) == 8400
            and sum(s["limits"]["artifact_bytes"] for s in stages) == BUDGET["retained_bytes"],
            "stage order, total time or total evidence allowance")
    return obj


def verify_original(raw, plan):
    """Run on the Owner PC before signing. Never publish the private budget."""
    require(digest(raw) == plan["historical"]["sha256"] == HISTORICAL_BUDGET_SHA256, "original budget bytes")
    hist = json.loads(raw)
    old = plan["historical"]
    require(hist["source"]["commit"] == old["source"] and hist["source"]["tree"] == old["tree"]
            and hist["source"]["remote_integrated_commit"] == AUDITED_BASE
            and hist["catalogue_sha256"] == old["catalogue"]
            and digest(git(ROOT, "show", f"{AUDITED_BASE}:{SCOPE.as_posix()}")) == old["catalogue"],
            "original source or historical catalogue")
    require(hist["total"]["minutes"] == 140 and hist["total"]["seconds"] == 8400
            and hist["total"]["M2_J_credits"] == 0 and hist["total"]["attempts_per_stage"] == 1
            and hist["total"]["max_concurrent_stages"] == 1 and len(hist["stages"]) == 16, "original totals")
    current = selections(ROOT, plan)
    for old_stage, stage in zip(hist["stages"], plan["stages"], strict=True):
        name = stage["stage"]
        limits = old_stage["limits"].copy()
        if name in {"tet4", "packaging-tet4"}:
            limits["pids"] = min(32, limits["pids"])
        equal(limits, stage["limits"], name + ": limit drift")
        require(name == old_stage["stage"], "stage order")
        ids = old_stage["nodeids"]
        if ids:
            require(node_digest(ids) == old_stage["nodeids_sha256"], "old selection digest")
        removed = sorted(set(ids) - set(current[name]))
        equal(removed, old["docs_delta"] if name == "docs-tests" else [], name + ": historic case loss")
        if name == "static-quality":
            equal(stage["selection"]["checks"], old_stage["checks"], "static checks")
    return digest(raw)


def node_digest(nodes):
    return digest(("\n".join(sorted(nodes)) + "\n").encode())


def selections(source, plan):
    require(sha(source / SCOPE) == plan["binding"]["catalogue_sha256"], "catalogue hash")
    profiles = read(source / SCOPE)["profiles"]
    selected = {}
    for entry in plan["stages"]:
        spec, name = entry["selection"], entry["stage"]
        if "profile" in spec:
            p = profiles[spec["profile"]]
            nodes = p["partitions"][name] if spec["partition"] else p["nodeids"]
        elif name.startswith("wp13-"):
            raw = git(source, "show", f"{SCIENCE}:{WP13}")
            require(digest(raw) == spec["sha256"], "WP13 pin")
            nodes = json.loads(raw)["nodeids"]
        else:
            nodes = spec.get("nodeids", [])
        require(len(nodes) == len(set(nodes)) == spec["count"], name + ": count")
        if nodes:
            require(node_digest(nodes) == spec["sorted_lf_sha256"]
                    and digest(json.dumps(nodes, ensure_ascii=False, separators=(",", ":")).encode())
                    == spec["ordered_json_sha256"], name + ": selection")
        selected[name] = nodes
    union = [n for name in REVIEWED_LIMITS for n in selected[name]]
    require(len(union) == len(set(union)) == 5326 and set(union) == set(profiles["quality-reference"]["nodeids"])
            and set(selected["audit-supplemental"]) <= set(union), "reference selection")
    return selected


def rev(root, field):
    return git(root, "rev-parse", field).decode().strip()


def clean(root):
    require(not git(root, "status", "--porcelain", "--untracked-files=all"), "dirty checkout")


# The reviewed RBE2 module is bound directly in the current catalogue.
MODULE = "tests/integration/test_api_and_cli.py"
ORIGINAL = "b069a6331ddd19f38fed9590ed9228d34ee35547fe88ea6ea133b9bf002aaad0"
REVIEWED = "3858ba9f4939b44d41300a0de077e77af6c8f442928a578612450e216475ddac"


def reviewed_scope(root, profile, expected_digest):
    raw = (root / SCOPE).read_bytes()
    require(digest(raw) == expected_digest == contract()["binding"]["catalogue_sha256"],
            "unreviewed embedded catalogue")
    scope = json.loads(raw)
    modules = scope["profiles"]["quality-reference"]["module_sha256"]
    require(modules[MODULE] == REVIEWED == sha(root / MODULE), "RBE2 test binding")
    return validate_scope_entry(root, profile, scope)


def check_source(source, plan, *, detached=True):
    require(source.resolve() != ROOT and rev(source, "HEAD") == TESTS
            and rev(source, "HEAD^{tree}") == plan["tests"]["tree"]
            and rev(source, SCIENCE + "^{tree}") == plan["source"]["tree"]
            and rev(source, SCIENCE + ":src") == plan["source"]["src"]
            and rev(source, "HEAD:src") == plan["source"]["src"], "scientific checkout")
    git(source, "merge-base", "--is-ancestor", SCIENCE, TESTS)
    equal(git(source, "diff", "--name-only", SCIENCE, TESTS).decode().splitlines(),
          plan["tests"]["allowed_delta"], "unreviewed changes to release inputs")
    if detached:
        require(subprocess.run(["git", "symbolic-ref", "-q", "HEAD"], cwd=source).returncode == 1,
                "release checkout must be detached")
    clean(source)
    equal(describe(source, scope_reader=reviewed_scope), plan["binding"], "scientific binding differs from the accepted source")
    return selections(source, plan)


def campaign_identity(governance, tree, head, number, run_id, workflow_digest, review_digest, mandate_digest):
    return dict(schema="qf-031-owner/1", repository=REPOSITORY, event="pull_request", action="synchronize",
                before=PREVIOUS_HEAD, tests=TESTS, tests_tree=contract()["tests"]["tree"], previous_run=52107399259,
                previous_preflight=PREVIOUS_PREFLIGHT,
                ref=f"refs/pull/{number}/merge", pr=number, base=PR_BASE, base_ref="working_0.3.1",
                head_ref=GOVERNANCE, head=head, parents=[PR_BASE, head], sha=governance, tree=tree,
                workflow=WORKFLOW, workflow_sha256=workflow_digest, run_id=run_id, run_attempt=1,
                science=SCIENCE, module_binding=[MODULE, ORIGINAL, REVIEWED], plan_sha256=PIN, historical_budget_sha256=HISTORICAL_BUDGET_SHA256,
                seconds=5000, m2j_credits=0, zero_m2j_scope_review_sha256=review_digest,
                effective_mandate_sha256=mandate_digest, state="APPROVED_EXACT_DEVELOPMENT_SCOPE")


def verify_event(manifest, event, env, root=ROOT):
    pr = event["pull_request"]
    for key in ("zero_m2j_scope_review_sha256", "effective_mandate_sha256"):
        h = manifest[key]
        require(isinstance(h, str) and len(h) == 64 and all(c in "0123456789abcdef" for c in h), key)
    head, number = pr["head"]["sha"], event["number"]
    run_id = int(env["GITHUB_RUN_ID"])
    require(type(number) is int and number == REGISTERED_PR and number > 0 and run_id > 0
            and run_id not in (51941923397, 51948026189, 51956526881, 51974492479, 51981602832,
                               52053725363, 52055520113, 52059707061, 52066780498, 52069562599, 52069562583,
                               52073273376, 52073273320, 52106912681, PREVIOUS_PREFLIGHT, 52107399255, 52107399259)
            and pr["head"]["ref"] == GOVERNANCE
            and pr["base"]["sha"] == PR_BASE and pr["base"]["ref"] == "working_0.3.1"
            and pr["head"]["repo"]["full_name"] == pr["base"]["repo"]["full_name"]
            == event["repository"]["full_name"] == REPOSITORY and event["action"] == "synchronize"
            and event["before"] == PREVIOUS_HEAD and event["after"] == head,
            "wrong PR origin or event")
    commit = rev(root, "HEAD")
    expected = campaign_identity(commit, rev(root, "HEAD^{tree}"), head, number, run_id,
                                 digest(git(root, "show", f"HEAD:{WORKFLOW}")),
                                 manifest["zero_m2j_scope_review_sha256"], manifest["effective_mandate_sha256"])
    equal(manifest, expected, "mismatched signed PR")
    require(env["GITHUB_ACTIONS"] == "true" and env["GITHUB_REPOSITORY"] == REPOSITORY
            and env["GITHUB_EVENT_NAME"] == "pull_request" and env["GITHUB_RUN_ATTEMPT"] == "1"
            and env["GITHUB_SHA"] == env["GITHUB_WORKFLOW_SHA"] == commit and env["GITHUB_REF"] == expected["ref"]
            and env["GITHUB_WORKFLOW_REF"] == f"{REPOSITORY}/{WORKFLOW}@{expected['ref']}"
            and env["GITHUB_ACTOR"] == env["GITHUB_TRIGGERING_ACTOR"] == OWNER, "wrong GitHub runtime")
    require(sha(root / WORKFLOW) == expected["workflow_sha256"], "workflow checkout bytes")
    require(git(root, "show", "-s", "--format=%P", commit).decode().split() == expected["parents"]
            and rev(root, head + "^{tree}") == expected["tree"]
            and git(root, "show", "-s", "--format=%P", head).decode().split() == [TESTS]
            and git(root, "show", "-s", "--format=%P", TESTS).decode().split() == [SCIENCE]
            and git(root, "show", "-s", "--format=%P", SCIENCE).decode().split() == [TET4_REPAIR]
            and git(root, "show", "-s", "--format=%P", TET4_REPAIR).decode().split() == [PREVIOUS_HEAD]
            and git(root, "merge-base", "--is-ancestor", TESTS, head) == b""
            and rev(root, head + ":src") == contract()["source"]["src"]
            and rev(root, head + ":tests") == rev(root, TESTS + ":tests"),
            "unreviewed integration or governance parent")
    clean(root)


def admitted(source):
    raw = os.environ.pop("QF_APPROVED_IDENTITY_MANIFEST_JSON").encode()
    manifest = authenticate_manifest(raw, os.environ.pop("QF_MANIFEST_AUTH_SECRET"),
                                     os.environ.pop("QF_MANIFEST_SIGNATURE"))
    verify_event(manifest, read(Path(os.environ["GITHUB_EVENT_PATH"])), os.environ)
    hashes = {manifest["zero_m2j_scope_review_sha256"], manifest["effective_mandate_sha256"]}
    require(len(hashes) == 2 and "0" * 64 not in hashes, "missing independent review or mandate")
    plan = contract()
    nodes = check_source(source, plan)
    return plan, nodes, manifest
