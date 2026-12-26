"""Main PR and push: authenticate the event and verify existing evidence, never dispatch science."""
from __future__ import annotations

import io
import json
import os
import re
import runpy
import subprocess
import sys
import zipfile

from ci_031_contract import (GROUPS, OWNER, PIN, PREVIOUS_HEAD, PREVIOUS_PREFLIGHT, REPOSITORY, ROOT,
                             SCIENCE, TESTS, WORKFLOW, canonical, contract, digest, equal, git, require, rev)
from ci_031_results import check_prefix
from ci_031_convergence import PRODUCER, profile, scope as check_scope, transfer
from ci_verify_pr_identity import load_approved_manifest
from ci_verify_pypi_030 import unique_keys

WP14 = "WP14 recovered evidence / targeted checks"
ENGINEERING = "Full engineering campaign"
DOCUMENTATION = "Documentation evidence / ubuntu-latest"
COMMANDS = {
    ENGINEERING: ["Full MITC4 benchmarks", "Engineering profile"],
    DOCUMENTATION: ["Controlled meshed benchmarks", "Regenerate controlled documentation evidence",
                    "Documentation Markdown and PDF checks", "Upload documentation evidence"],
    WP14: ["Run the nine previously failing evidence checks"],
}
VERIFY_ALL = [
    ["-m", "pytest", "--ignore=tests/documentation", "-m", "not benchmark and not large and not evidence"],
    ["-m", "compileall", "-q", "src", "scripts", "tests", "qf_solver.py", "mitc4_solver.py"],
    ["qf_solver.py", "verify", "--quick"], ["mitc4_solver.py", "verify", "--quick"],
    ["qf_solver.py", "verify-tet10"],
]


def api(path):
    return subprocess.check_output(["gh", "api", f"repos/{REPOSITORY}/{path}"], timeout=90)


def get(path):
    return json.loads(api(path), object_pairs_hook=unique_keys)


def positive(n):
    return type(n) is int and n > 0


def artifact(spec, job_names, steps):
    """Match signed pins with live run, attempt, step, check publisher and artifact bytes."""
    rid, aid = spec["run_id"], spec["artifact_id"]
    require(positive(rid) and positive(aid) and spec["attempt"] == 1, "invalid upstream identity")
    run = get(f"actions/runs/{rid}")
    require(run["id"] == rid and run["run_attempt"] == 1 and run["head_sha"] == spec["head"]
            and run["event"] == spec["event"] and run["path"] == spec["workflow"]
            and run["repository"]["full_name"] == run["head_repository"]["full_name"] == REPOSITORY
            and run["actor"]["login"] == run["triggering_actor"]["login"] == OWNER
            and run["status"] == "completed" and run["conclusion"] == "success", "source run rejected")
    jobs = get(f"actions/runs/{rid}/attempts/1/jobs?per_page=100")
    require(jobs["total_count"] == len(jobs["jobs"]), "truncated jobs")
    suite = get(f"check-suites/{run['check_suite_id']}/check-runs?filter=all&per_page=100")
    require(suite["total_count"] == len(suite["check_runs"]), "truncated checks")
    old = runpy.run_path(str(ROOT / ".github/gov-030/verify.py"))
    for name in job_names:
        matched = [j for j in jobs["jobs"] if j["name"] == name]
        require(len(matched) == 1, "missing or duplicate proof job: " + name)
        job = matched[0]
        require(job["run_id"] == rid and job["run_attempt"] == 1 and job["head_sha"] == spec["head"]
                and job["status"] == "completed" and job["conclusion"] == "success", "proof job did not run")
        old["verify_check_runs"](matched, suite["check_runs"], {"id": 15368, "slug": "github-actions"},
                                 run["check_suite_id"], spec["head"], "https://api.github.com/repos/" + REPOSITORY, "")
        for step in steps[name]:
            equal([s["conclusion"] for s in job["steps"] if s["name"] == step], ["success"], "unexecuted " + step)
    record = get(f"actions/artifacts/{aid}")
    require(record["expired"] is False and record["workflow_run"]["id"] == rid
            and record["workflow_run"]["head_sha"] == spec["head"] and record["name"] == spec["name"]
            and record["digest"] == "sha256:" + spec["sha256"]
            and 0 < record["size_in_bytes"] <= 96 * 1024**2, "wrong or expired evidence")
    raw = api(f"actions/artifacts/{aid}/zip")
    require(len(raw) == record["size_in_bytes"] and digest(raw) == spec["sha256"], "archive digest")
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        names = z.namelist()
        require(len(names) == len(set(names)) and sum(f.file_size for f in z.infolist()) <= 128 * 1024**2
                and all((f.external_attr >> 16 & 0o170000) != 0o120000 for f in z.infolist()), "unsafe evidence")
        return {name: z.read(name) for name in names if not name.endswith("/")}


def check_reference(spec, manifest):
    require(spec["event"] == "pull_request" and spec["workflow"] == WORKFLOW
            and spec["name"] == f"qf031-finish-{spec['run_id']}-1", "reference producer")
    equal(spec, profile()["reference"], "only original R5")
    files = artifact(spec, GROUPS, {n: ["Authenticate and execute the next serial segment"] for n in GROUPS})
    ledger = json.loads(files["ledger.json"], object_pairs_hook=unique_keys)
    origin = ledger["identity"]
    require(origin["run_id"] == spec["run_id"] and origin["run_attempt"] == 1
            and origin["head"] == spec["head"] and origin["sha"] == spec["merge_sha"]
            and origin["workflow"] == WORKFLOW and origin["event"] == "pull_request"
            and origin["action"] == "synchronize" and origin["pr"] == 228 and origin["tests"] == TESTS
            and origin["tests_tree"] == contract()["tests"]["tree"] and origin["previous_run"] == 51974492479
            and origin["previous_preflight"] == PREVIOUS_PREFLIGHT and origin["before"] == PREVIOUS_HEAD
            and origin["plan_sha256"] == PIN and origin["science"] == SCIENCE
            and origin["workflow_sha256"] == digest(git(ROOT, "show", f"{spec['head']}:{WORKFLOW}"))
            and ledger["outcome"] == "COMPLETE" and digest(canonical(origin)) == spec["admission_sha256"],
            "unrelated or incomplete reference")
    check_prefix(ledger, origin, contract(), 16)
    counts = ledger["coverage"]
    require(0 < counts["total"] and counts["total"] >= counts["covered"]
            and counts["covered"] * 100 >= 80 * counts["total"], "invalid combined coverage receipt")
    require(manifest["transfer"] == "ACCEPT_EXACT_SOURCE_EVIDENCE_ONLY" and manifest["science"] == SCIENCE
            and manifest["tests"] == TESTS, "unapproved transfer")
    if rev(ROOT, "HEAD^{tree}") != rev(ROOT, spec["head"] + "^{tree}"):
        equal(manifest["governance_delta"], transfer("HEAD"), "unsigned governance delta")
    git(ROOT, "merge-base", "--is-ancestor", SCIENCE, "HEAD")
    git(ROOT, "merge-base", "--is-ancestor", spec["head"], "HEAD")
    return ledger


def extended(files, spec, groups):
    """Reject bounded 0.3.0 indexes, missing originals, skips and partial engineering profiles."""
    proof = json.loads(files["controls.json"], object_pairs_hook=unique_keys)
    require(proof["science"] == SCIENCE and proof["tree"] == contract()["source"]["tree"]
            and proof["run_id"] == spec["run_id"] and proof["attempt"] == 1
            and proof["producer"] == spec["head"] and proof["m2j_credits"] == 0
            and proof["budget_sha256"] == spec["separate_budget_sha256"]
            and re.fullmatch("[0-9a-f]{64}", proof["budget_sha256"])
            and proof["budget_sha256"] != contract()["historical"]["sha256"], "extended proof scope")
    for group in groups:
        rows = proof["groups"][group]
        equal([r["name"] for r in rows], COMMANDS[group], "incomplete historical command set")
        for row in rows:
            require(row["status"] == "PASS" and row["exit_code"] == 0 and row["attempt"] == 1
                    and row["elapsed_seconds"] > 0 and row["supervisor"] == "COMPLETED_WITHIN_LIMITS"
                    and files[row["log"]] and digest(files[row["log"]]) == row["log_sha256"], "missing command evidence")
        if group == WP14:
            require(proof["archive_sha256"] == "0393475ea1e78dcae2725b4dfcd649a6353c7094a6735efbfe16033a5df58a42"
                    and proof["manifest_sha256"] == "c1f6136f031288438d94fd00fa9a4c8a8d4a429d11aee9c576e0c85ec8ce8836"
                    and proof["recovered_evidence"] is True, "WP14 evidence not verified")
            historical = git(ROOT, "show", SCIENCE + ":.github/workflows/quality.yml").decode()
            cases = re.findall(r"^ +(?P<node>tests/verification/\S+::\S+)$", historical, re.MULTILINE)
            require(len(set(cases)) == 9, "original WP14 selection")
            equal(proof["wp14_cases"], dict.fromkeys(cases, "PASS"), "nine WP14 outcomes required")
        elif group == ENGINEERING:
            report = json.loads(files["verify-all.json"], object_pairs_hook=unique_keys)
            require(report["profile"] == "engineering" and report["status"] == "PASS"
                    and report["scope"] == "tet4-linear-static" and report["passed_command_count"]
                    == report["command_count"] == len(VERIFY_ALL), "incomplete engineering report")
            equal([x["command"][1:] for x in report["commands"]], VERIFY_ALL, "wrong engineering commands")
            require(all(x["return_code"] == 0 for x in report["commands"]), "failed engineering step")
        else:
            for name in ("docs_manifest.json", "review_readiness.json"):
                require(json.loads(files[name]) and digest(files[name]) == proof["generated"][name],
                        "missing controlled document evidence")
            require(proof["engineering_docs"] is True and proof["evidence_enabled"] is True, "documentation profile")
        for scope in {WP14: [], ENGINEERING: ["engineering", "mitc4"], DOCUMENTATION: ["benchmark", "documentation"]}[group]:
            cases = proof["outcomes"][scope]
            require(cases and all(v == "PASS" for v in cases.values())
                    and digest(canonical(sorted(cases))) == spec["catalogues"][scope], "missing or non-passing " + scope)


def verify_extended(manifest, context):
    from ci_031_producer import validate_bundle
    check_scope(profile())
    specs = manifest["extended"]
    spec = specs[context]
    require(set(specs) == set(COMMANDS) and all(v == spec for v in specs.values()), "split producers")
    require(spec["event"] == "workflow_dispatch" and spec["workflow"] == PRODUCER
            and spec["name"] == f"qf031-controls-{spec['run_id']}-1"
            and spec["catalogues"] == profile()["catalogues"]
            and spec["separate_budget_sha256"] == profile()["budget_sha256"]
            and spec["run_id"] != manifest["reference"]["run_id"], "producer scope")
    equal(transfer(spec["head"]), manifest["governance_delta"], "wrong producer tree")
    git(ROOT, "merge-base", "--is-ancestor", spec["head"], "HEAD")
    steps = {k: list(v) + ["Authenticate protected dispatch"] for k, v in COMMANDS.items()}
    for k in (WP14, ENGINEERING):
        steps[k] += ["Fetch frozen WP04-C and WP04-F source revisions", "Download and verify recovered evidence archive"]
    files = artifact(spec, list(COMMANDS), steps)
    validate_bundle(files, spec)


def main(context):
    env = os.environ
    manifest = load_approved_manifest(ROOT)
    path = ".github/workflows/" + ("docs-tests" if context == "docs-tests" else "quality") + ".yml"
    require(manifest["repository"] == REPOSITORY and manifest["event"] in {"pull_request", "push"}
            and manifest["run_attempt"] == 1 and env["GITHUB_WORKFLOW_SHA"] == manifest["sha"]
            and env["GITHUB_WORKFLOW_REF"] == f"{REPOSITORY}/{path}@{manifest['ref']}"
            and manifest["workflow"] == path and manifest["plan_sha256"] == PIN, "unsupported event identity")
    if manifest["event"] == "push":
        require(manifest["ref"] == "refs/heads/main" and manifest["parents"] == [manifest["before"], manifest["head"]],
                "post-merge parents")
    else:
        require(manifest["base_ref"] == "main", "wrong PR target")
    before = manifest.get("before") or manifest["base"]
    subprocess.run([sys.executable, "-B", "scripts/check_privacy_diff.py", "--base", before], check=True)
    check_reference(manifest["reference"], manifest)
    if context in COMMANDS:
        verify_extended(manifest, context)
    else:
        require(context == "docs-tests" or context in {"reference", "linux310", "win310", "win313"}, "unknown context")
    print("Authenticated evidence verified for", context, manifest["event"], manifest["run_id"],
          "source", SCIENCE, "no scientific replay or WP14 promotion")


if __name__ == "__main__":
    main(*sys.argv[1:])
