"""Exercise the actual candidate reducer on synthetic arcs and outcomes. Never import the solver."""
from __future__ import annotations

import argparse
import copy
import hmac
import os
from pathlib import Path
import shutil
import sys
import tempfile
from types import SimpleNamespace
import xml.etree.ElementTree as ET
from unittest.mock import patch

import coverage

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
from ci_031_r6_contract import GROUPS, OWNER, REPOSITORY, canonical, read, require, save
from ci_031_r6_doubles import refused, supervision
from ci_031_r6_results import p0_counts, terminal, validate_supervisor
from ci_031_r6_serial import linux_args, reserve_stage
from ci_main_release_reference import REVIEWED_LIMITS
from ci_main_reviewed_suite import PartitionEvidence
from ci_verify_pr_identity import authenticate_manifest
from qf_cicd_031.coverage_gate import validate_receipts
from qf_cicd_release import contract as c
from qf_cicd_release.runner import commands, execute, validate_prefix


def events(plan, cases, root):
    version, base = plan["version"], plan["source"]["commit"]
    head, merge, tree = "a"*40, "b"*40, "c"*40
    ref = "refs/pull/42/merge"
    repo = {"full_name": REPOSITORY}
    pr = {"user": {"login": "fixture-contributor"}, "state": "open", "draft": False, "number": 42,
          "base": {"ref": "working_" + version, "sha": base, "repo": repo},
          "head": {"ref": "release/reference-" + version, "sha": head, "repo": repo}}
    event = {"action": "ready_for_review", "sender": {"login": OWNER}, "number": 42,
             "pull_request": pr, "repository": repo}
    env = dict(GITHUB_ACTIONS="true", GITHUB_RUN_ID="123", GITHUB_RUN_ATTEMPT="1", GITHUB_ACTOR=OWNER,
               GITHUB_TRIGGERING_ACTOR=OWNER, GITHUB_REPOSITORY=REPOSITORY, GITHUB_EVENT_NAME="pull_request",
               GITHUB_SHA=merge, GITHUB_WORKFLOW_SHA=merge, GITHUB_REF=ref,
               GITHUB_WORKFLOW_REF=f"{REPOSITORY}/{c.WORKFLOW}@{ref}")
    for path in (c.WORKFLOW, c.ACTION):
        (root / path).parent.mkdir(parents=True, exist_ok=True)
        (root / path).write_bytes(b"fixture")
    parents = {merge: [base, head], head: [base]}
    changes = ["A\t" + c.data_file(version)]

    def fake_git(root, *args):
        if args[0] == "diff":
            return "\n".join(changes).encode()
        if args[0] == "show" and "-s" in args:
            return " ".join(parents[args[-1]]).encode()
        if args[0] == "show":
            return b"fixture"
        raise ValueError("unrecognized synthetic operation")

    def get_rev(root, key):
        return {"HEAD": merge, "HEAD^{tree}": tree, head+"^{tree}": tree,
                base+"^{tree}": plan["source"]["tree"]}[key]

    def observe():
        return c.event_identity(plan, "e"*64, event, env, root)

    with patch.object(c, "git", fake_git), patch.object(c, "rev", get_rev), patch.object(c, "clean"):
        observed = observe()
        for k, v in (("GITHUB_RUN_ATTEMPT", "2"), ("GITHUB_EVENT_NAME", "push"),
                     ("GITHUB_ACTOR", "fixture-contributor"), ("GITHUB_REF", "refs/heads/main"),
                     ("GITHUB_WORKFLOW_SHA", head), ("GITHUB_TRIGGERING_ACTOR", "other")):
            with patch.dict(env, {k: v}):
                refused(k, observe, cases)
        for obj, key, val in ((pr, "draft", True), (pr["user"], "login", OWNER),
                              (pr["head"], "ref", "unrelated"), (pr["base"], "sha", head),
                              (pr["base"], "ref", "main"), (event, "action", "synchronize"),
                              (event, "number", True), (repo, "full_name", "wrong/fork")):
            with patch.dict(obj, {key: val}):
                refused(key, observe, cases)
        with patch.dict(parents, {merge: [head, base]}):
            refused("reversed merge", observe, cases)
        changes.append("M\tscripts/ci_release_reference.py")
        refused("producer changed by the request", observe, cases)
    key = "test-only" * 6
    raw = canonical(observed)
    signature = hmac.digest(key.encode(), raw, "sha256").hex()
    require(authenticate_manifest(raw, key, signature) == observed, "synthetic authentication")
    refused("tampered manifest", lambda: authenticate_manifest(raw + b" ", key, signature), cases)
    refused("duplicate request key", lambda: c.decode(b'{"a":1,"a":2}'), cases)
    refused("missing review", lambda: c.review_pins({}), cases)
    refused("reused review", lambda: c.review_pins(dict.fromkeys(c.REVIEW, "a"*64)), cases)
    pr["merge_commit_sha"] = merge
    reviews = [dict(user=dict(login=OWNER), state="APPROVED", commit_id=head)]
    def live():
        return c.check_live_review(observed, lambda path: reviews if "/reviews?" in path else pr)
    live()
    with patch.dict(pr, {"merge_commit_sha": base}):
        refused("stale live PR", live, cases)
    for field, value in (("commit_id", base), ("state", "DISMISSED"), ("state", "CHANGES_REQUESTED"),
                         ("user", {"login": pr["user"]["login"]})):
        with patch.dict(reviews[0], {field: value}):
            refused("invalid code owner review " + field, live, cases)
    reviews.clear()
    refused("no code owner review", live, cases)
    return observed


def exercise(tmp, source_root, bundle):
    cases = []
    plan, nodes, profiles = bundle
    m = events(plan, cases, tmp / "governance")
    stage = plan["stages"][4]
    limit = plan["cumulative_limit_seconds"] - stage["limits"]["seconds"]
    def prior(seconds):
        return {"stages": [{"supervisor": {"elapsed_seconds": seconds}}]}
    reserve_stage(prior(limit), stage, plan)
    refused("residual time before launch", lambda: reserve_stage(prior(limit + 0.001), stage, plan), cases)
    src = tmp / "science"
    src.mkdir()
    for name in ("pyproject.toml", ".coveragerc-p0"):
        shutil.copyfile(source_root / name, src / name)
    package = src / "src/solveur"
    modules = [package / "core/errors.py", package / "verification/traceability.py"]
    for path in modules:
        path.parent.mkdir(parents=True)
        for p in (path.parent, package):
            (p / "__init__.py").touch()
        path.write_text("a = 1\nb = 2\nc = 3\nd = 4\ne = 5\nf = 6\n", encoding="utf-8")
    visits, inject = [], {}
    def launch(source, stage, folder, plan_hash):
        require(plan_hash == m["plan_sha256"], "wrong child plan")
        name = stage["stage"]
        visits.append(name)
        folder.mkdir()
        status = int(name in inject)
        receipt = supervision(stage) | {"exit_code": status}
        if stage["platform"] == "windows-latest":
            receipt["supervisor_exit"] = status
        save(folder / "supervisor.json", receipt)
        if name == "audit-supplemental":
            save(folder / "audit.json", dict.fromkeys(nodes[name], "PASS"))
            return 0
        args = linux_args(stage, folder, ["synthetic"])
        for key, n in stage["limits"].items():
            if key != "attempts":
                require(args[args.index("--" + key.replace("_", "-")) + 1] == str(n), "unwired limit")
        optional = profiles.get(stage["selection"].get("profile"), {}).get("optional_skips", {})
        suite = ET.Element("testsuite")
        selected = nodes[name] or [" ".join(args) for args in commands(stage, folder)]
        plugin = PartitionEvidence(folder)
        for node in selected:
            case = ET.SubElement(suite, "testcase", name=str(node))
            if not nodes[name]:
                continue
            if node == inject.get(name):
                case.set("classname", node.split("::")[0][:-3].replace("/", "."))
                case.set("name", node.split("::")[1])
                ET.SubElement(case, "failure", message="ordinary assertion")
            if node in optional:
                ET.SubElement(case, "skipped", message=optional[node])
            for phase in ("setup", "call", "teardown"):
                skip = phase == "call" and node in optional
                failed = phase == "call" and node == inject.get(name)
                plugin.pytest_runtest_logreport(SimpleNamespace(nodeid=node, when=phase, duration=.01, failed=failed,
                    longreprtext="ordinary assertion", qf_call_assertion=failed,
                    skipped=skip, passed=not (skip or failed), longrepr=("p", 1, "Skipped: " + optional[node]) if skip else None))
        ET.ElementTree(suite).write(folder / "junit.xml", encoding="utf-8")
        if name in REVIEWED_LIMITS or name == "quality-p0":
            data = coverage.CoverageData(basename=str(folder / ".coverage"))
            lines = [list(REVIEWED_LIMITS).index(name) + 1] if name != "quality-p0" else list(range(1, 7))
            data.add_arcs({str(modules[0 if name in REVIEWED_LIMITS else 1]): [(-1, n) for n in lines]
                           + [(n, -1) for n in lines]})
            data.write()
        return status
    inputs = []
    env = {"PYTHONPATH": str(src / "src"), "PYTHONDONTWRITEBYTECODE": "1"}
    with patch.dict(os.environ, env):
        for group in GROUPS:
            dest = tmp / group
            ledger = execute(group, src, dest, inputs[-1] if inputs else None, m, bundle, launch=launch)
            inputs.append(dest / "ledger.json")
    validate_prefix(ledger, m, bundle, 16)
    require(ledger["coverage"]["covered"] == ledger["coverage"]["total"] == 6, "wrong combined denominator")
    require(len(visits) == len(set(visits)) == 16, "stage duplication")
    refused("incomplete chain", lambda: validate_prefix(ledger | {"stages": ledger["stages"][:-1]}, m, bundle, 16), cases)
    for label, change in (("rounding", dict(covered=79999, total=100000)), ("missing database", dict(raw_files=5)),
                          ("boolean global", dict(covered=True, total=True)), ("decimal global", dict(covered=6.0))):
        bad = ledger | {"coverage": ledger["coverage"] | change}
        refused(label, lambda: validate_prefix(bad, m, bundle, 16), cases)
    for field in (True, 6.0):
        invalid = copy.deepcopy(ledger)
        next(iter(invalid["coverage"]["p0"].values())).update(covered=field, total=field)
        refused("non-integer P0", lambda: validate_prefix(invalid, m, bundle, 16), cases)
    invalid = copy.deepcopy(ledger)
    invalid["stages"][14]["commands"][-1] += " --other-base"
    refused("unbound privacy command", lambda: validate_prefix(invalid, m, bundle, 16), cases)
    invalid = copy.deepcopy(ledger)
    invalid["stages"][-1] = invalid["stages"][0]
    refused("duplicate stage", lambda: validate_prefix(invalid, m, bundle, 16), cases)
    for i, key, bad in [(0, "remaining_processes", 1), (12, "cpu_rate", 9900), (0, "timed_out", True),
                        (1, "artifact_budget_exceeded", True), (2, "pids_limit", 64),
                        (12, "volume_bytes", 1024**3), (0, "scratch_exhausted", True), (0, "cpu_max", "max 100000")]:
        stage = plan["stages"][i]
        refused(key, lambda: validate_supervisor(stage, supervision(stage) | {key: bad}), cases)
    root = tmp / "reference"
    receipts = [read(root / n / "partition.json") for n in REVIEWED_LIMITS]
    def gate(rs):
        return validate_receipts(profiles["quality-reference"], rs, receipts[0]["identity"], root)
    refused("5/6 coverage", lambda: gate(receipts[:-1]), cases)
    for field, value in [("coverage_sha256", "1"*64), ("complete", False), ("results", [])]:
        refused(field, lambda: gate([receipts[0] | {field: value}, *receipts[1:]]), cases)
    part = next(r for r in receipts if any(x["outcome"] == "SKIPPED" for x in r["results"]))
    next(x for x in part["results"] if x["outcome"] == "SKIPPED")["reason"] += "!"
    refused("changed omission", lambda: gate(receipts), cases)
    report = {"files": {"x": {"summary": {"covered_lines": 89999, "num_statements": 100000,
                                            "covered_branches": 0, "num_branches": 0}}}}
    refused("P0 rounds to 90", lambda: p0_counts({"iso": report}, {"x": 90}), cases)
    stage = plan["stages"][0]
    file = root / stage["stage"] / "node-results.jsonl"
    file.write_bytes(file.read_bytes().replace(b'"PASS"', b'"FAIL"', 1))
    refused("failed case", lambda: terminal(stage, file.parent, nodes[stage["stage"]], {}, {}), cases)
    calls = []
    def interrupt(source, stage, folder, plan_hash):
        calls.append(stage["stage"])
        folder.mkdir()
        (folder / "pytest.log").write_text("interrupted")
        return 124
    refused("timeout stops chain", lambda: execute("reference", src, tmp / "stop", None, m, bundle,
                                                   launch=interrupt), cases)
    require(calls == ["software"] and (tmp / "stop/software/pytest.log").exists()
            and read(tmp / "stop/failure.json")["outcome"] == "INTERRUPTED", "timeout evidence lost")
    successful = visits.copy()
    visits.clear()
    inject.update({
        "software": next(n for n in nodes["software"] if "test_publication_metadata_gate" in n),
        "local-numerical": next(n for n in nodes["local-numerical"] if n.endswith("test_physical_polar_construction")),
        "tet4": nodes["tet4"][0],
        "examples": nodes["examples"][0],
        "approved-fem": next(n for n in nodes["approved-fem"] if n.endswith("test_official_examples_regression_snapshots")),
        "quality-p0": nodes["quality-p0"][0],
        "packaging-software": next(n for n in nodes["packaging-software"] if n.endswith("test_solver_cli_version_runs")),
        **{k: next(n for n in nodes[k] if "test_nodal_and_modal_serialization" in n)
           for k in nodes if k.startswith("wp13-")},
        "remaining-software": next(n for n in nodes["remaining-software"] if "test_pp04_public_documentation" in n),
        "docs-tests": next(n for n in nodes["docs-tests"] if n.endswith("test_public_release_status_copy_distinguishes_release_and_tagged_source")),
    })
    prior = None
    with patch.dict(os.environ, env), patch("qf_cicd_release.runner.revalidate") as recheck:
        for group in GROUPS:
            dest = tmp / ("diagnostic-" + group)
            failed = execute(group, src, dest, prior, m, bundle, launch=launch)
            prior = dest / "ledger.json"
    require(recheck.call_count == len(inject) + 15, "missing source revalidation")
    require(visits == successful and failed["outcome"] == "FAIL" and failed["coverage"]["diagnostic_only"]
            and {s["stage"]: s["failed"][0] for s in failed["stages"] if s["result"] == "FAIL"} == inject,
            "independent failures lost")
    refused("failed full campaign", lambda: validate_prefix(failed, m, bundle, 16), cases)
    failed_folder = tmp / "diagnostic-reference/software"
    failures = failed_folder / "node-results.jsonl"
    failures.write_bytes(failures.read_bytes().replace(b'"call_assertion": true', b'"call_assertion": false'))
    refused("non-assertion error", lambda: terminal(stage, failed_folder, nodes["software"], {}, {}, status=1), cases)
    visits.clear()
    with patch("qf_cicd_release.runner.revalidate", side_effect=ValueError("dirty checkout")):
        refused("changed shared input", lambda: execute("reference", src, tmp / "dirty", None, m, bundle, launch=launch), cases)
    require(visits == ["software"], "continued after checkout drift")
    inject.clear()
    inject["local-numerical"] = next(n for n in nodes["local-numerical"] if "external_audit_031" in n)
    visits.clear()
    refused("required numerical audit", lambda: execute("reference", src, tmp / "audit-fail", None, m, bundle, launch=launch), cases)
    require(visits == ["software", "local-numerical"], "continued after a required audit failure")
    inject.clear()
    inject["local-numerical"] = next(n for n in nodes["local-numerical"] if "test_final_audit_031" in n)
    visits.clear()
    refused("final audit assertion", lambda: execute("reference", src, tmp / "new-audit-fail", None, m, bundle, launch=launch), cases)
    require(visits == ["software", "local-numerical"], "continued after final audit failure")
    inject.clear()
    inject["software"] = next(n for n in nodes["software"] if "test_runtime_distribution_excludes" in n)
    visits.clear()
    refused("failed prerequisite", lambda: execute("reference", src, tmp / "unsafe", None, m, bundle,
                                                   launch=launch), cases)
    require(visits == ["software"], "prerequisite failure must stop")
    return dict(source=plan["source"], plan_sha256=m["plan_sha256"], status="PASS_DOUBLES_ONLY", stages=successful, rejected=cases, contract_coverage=ledger["coverage"],
                diagnostic={"stages": len(failed["stages"]), "outcome": failed["outcome"],
                            "failures": [s["failed"] for s in failed["stages"] if s["result"] == "FAIL"]},
                cases=[{k: v for k, v in s.items() if k not in {"supervisor", "evidence"}} for s in ledger["stages"]],
                real_campaign="NOT_RUN", mechanical_calls=0)



if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--collection", type=Path)
    parser.add_argument("--dispositions", type=Path)
    args = parser.parse_args()
    source = args.source.resolve(strict=True)
    if args.collection and args.dispositions:
        inputs = c.assemble(source, c.decode(args.collection.read_bytes()), c.decode(args.dispositions.read_bytes()))
    else:
        inputs, _ = c.load_request(source)
    with tempfile.TemporaryDirectory(prefix="qf-reference-synthetic-") as folder:
        result = exercise(Path(folder).resolve(), source, inputs)
        save(args.output, result)
        print(result["status"], len(result["stages"]), len(result["rejected"]))
