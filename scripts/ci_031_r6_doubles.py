"""Exercise the R6 reducer, coverage CLI and serial runner using synthetic inputs."""
from __future__ import annotations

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

from ci_031_r6_contract import (PR_BASE, GROUPS, OWNER, GOVERNANCE, PREVIOUS_HEAD, PREVIOUS_PREFLIGHT,
                             ROOT, REPOSITORY, SCIENCE, SCOPE, TESTS, TET4_REPAIR, WORKFLOW,
                             authenticate_manifest, campaign_identity, canonical, contract, digest, read,
                             require, save, selections, verify_event, verify_original)
from ci_031_r6_results import check_prefix, p0_counts, terminal, validate_supervisor
from ci_031_r6_serial import execute, linux_args, reserve_stage
from ci_main_release_reference import REVIEWED_LIMITS
from ci_main_reviewed_suite import PartitionEvidence
from qf_cicd_031.coverage_gate import validate_receipts


def refused(label, fn, cases):
    try:
        fn()
    except (ValueError, KeyError, OSError):
        cases.append(label)
        return
    raise AssertionError("incorrectly admitted " + label)


@patch("ci_031_r6_contract.REGISTERED_PR", 12345)
def events(cases):
    m = campaign_identity("a"*40, "b"*40, "c"*40, 12345, 123, digest(b"synthetic"), "d"*64, "e"*64)
    repo = {"full_name": REPOSITORY}
    event = {"action": "synchronize", "before": PREVIOUS_HEAD, "after": m["head"], "number": m["pr"], "repository": repo,
             "pull_request": {"base": {"sha": PR_BASE, "ref": "working_0.3.1", "repo": repo},
                              "head": {"sha": m["head"], "ref": GOVERNANCE, "repo": repo}}}
    env = dict(GITHUB_ACTIONS="true", GITHUB_RUN_ID="123", GITHUB_RUN_ATTEMPT="1", GITHUB_ACTOR=OWNER,
               GITHUB_TRIGGERING_ACTOR=OWNER, GITHUB_REPOSITORY=REPOSITORY, GITHUB_EVENT_NAME="pull_request",
               GITHUB_SHA=m["sha"], GITHUB_WORKFLOW_SHA=m["sha"], GITHUB_REF=m["ref"],
               GITHUB_WORKFLOW_REF=f"{REPOSITORY}/{WORKFLOW}@{m['ref']}")
    parents = {m["head"]: [TESTS], TESTS: [SCIENCE], SCIENCE: [TET4_REPAIR], TET4_REPAIR: [PREVIOUS_HEAD]}
    ancestry_ok = [True]

    def fake_git(root, *args):
        if args[0] == "merge-base":
            if not ancestry_ok[0]:
                raise ValueError("unverified scientific ancestry")
            return b""
        if args[0] == "status":
            return b""
        if args[0] == "show":
            if "-s" in args and args[-1] in parents:
                return " ".join(parents[args[-1]]).encode()
            return " ".join(m["parents"]).encode() if "-s" in args else b"synthetic"
        if args[-1].endswith(":src"):
            return contract()["source"]["src"].encode()
        return (m["sha"] if args[-1] == "HEAD" else m["tree"]).encode()
    key = "test-only" * 6
    raw = canonical(m)
    signature = hmac.digest(key.encode(), raw, "sha256").hex()
    admitted = authenticate_manifest(raw, key, signature)
    refused("tampered signed bytes", lambda: authenticate_manifest(raw + b" ", key, signature), cases)
    with patch("ci_031_r6_contract.git", fake_git), patch("ci_031_r6_contract.sha", return_value=m["workflow_sha256"]):
        verify_event(admitted, event, env)
        ancestry_ok[0] = False
        refused("unverified scientific ancestry", lambda: verify_event(admitted, event, env), cases)
        ancestry_ok[0] = True
        for commit, invalid in ((m["head"], [PREVIOUS_HEAD]), (TESTS, [TESTS, TESTS]),
                                (SCIENCE, [PREVIOUS_HEAD]), (TET4_REPAIR, [TESTS])):
            with patch.dict(parents, {commit: invalid}):
                refused("unreviewed parents " + commit, lambda: verify_event(admitted, event, env), cases)
        replay = admitted | {"run_id": PREVIOUS_PREFLIGHT}
        refused("cancelled preflight", lambda: verify_event(
            replay, event, env | {"GITHUB_RUN_ID": str(PREVIOUS_PREFLIGHT)}), cases)
        for k, v in [("number", 229), ("action", "opened"), ("after", "a"*40), ("before", "b"*40)]:
            refused(k, lambda: verify_event(admitted, event | {k: v}, env), cases)
        for k, v in [("GITHUB_RUN_ID", "124"), ("GITHUB_RUN_ATTEMPT", "2"), ("GITHUB_REF", "refs/heads/main"),
                     ("GITHUB_EVENT_NAME", "push"), ("GITHUB_EVENT_NAME", "workflow_dispatch"),
                     ("GITHUB_WORKFLOW_SHA", "d"*40), ("GITHUB_TRIGGERING_ACTOR", "unknown")]:
            refused(k + "=" + v, lambda: verify_event(admitted, event, env | {k: v}), cases)
        for k, v in [("historical_budget_sha256", m["historical_budget_sha256"][:60]), ("seconds", 8401),
                     ("m2j_credits", 1), ("science", "1"*40), ("parents", m["parents"][::-1]),
                     ("plan_sha256", "9"*64), ("run_attempt", True), ("tests", "3"*40),
                     ("module_binding", []), ("tests_tree", "4"*40), ("previous_run", 0), ("previous_preflight", 0)]:
            refused(k, lambda: verify_event(admitted | {k: v}, event, env), cases)
    return admitted


def supervision(stage):
    lim = stage["limits"]
    if stage["platform"] == "windows-latest":
        return dict(stop_reason=None, active_processes_after=0, supervisor_exit=0, elapsed_seconds=0.1, exit_code=0,
                    verified_case_completion=True, job_commit_limit_bytes=lim["memory_bytes"], active_process_limit=64,
                    cpu_affinity=3, cpu_rate=5000, logical_processors=4, volume_bytes=lim["scratch_bytes"]-1024,
                    final_scratch_bytes=4096)
    return dict(exit_code=0, timed_out=False, elapsed_seconds=0.1, violation=None, remaining_processes=0,
                pids_current=0, memory_limit_bytes=lim["memory_bytes"], memory_swap_limit_bytes=0,
                pids_limit=lim["pids"], cgroup_cleanup="removed", cpu_max="200000 100000",
                scratch_limit_bytes=lim["scratch_bytes"], scratch_exhausted=False, artifact_budget_exceeded=False,
                omitted_artifacts=[])


def exercise(tmp):
    cases = []
    m = events(cases)
    plan = contract()
    nodes = selections(ROOT, plan)
    stage = plan["stages"][4]
    limit = plan["cumulative_limit_seconds"] - stage["limits"]["seconds"]
    def prior(seconds):
        return {"stages": [{"supervisor": {"elapsed_seconds": seconds}}]}
    reserve_stage(prior(limit), stage, plan)
    refused("residual time before launch", lambda: reserve_stage(prior(limit + 0.001), stage, plan), cases)
    refused("non-original budget", lambda: verify_original(b"{}", plan), cases)
    profiles = read(ROOT / SCOPE)["profiles"]
    src = tmp / "science"
    (src / SCOPE.parent).mkdir(parents=True)
    shutil.copyfile(ROOT / SCOPE, src / SCOPE)
    for name in ("pyproject.toml", ".coveragerc-p0"):
        shutil.copyfile(ROOT / name, src / name)
    package = src / "src/solveur"
    modules = [package / "core/errors.py", package / "verification/traceability.py"]
    for path in modules:
        path.parent.mkdir(parents=True)
        for p in (path.parent, package):
            (p / "__init__.py").touch()
        path.write_text("a = 1\nb = 2\nc = 3\nd = 4\ne = 5\nf = 6\n", encoding="utf-8")
    visits, inject = [], {}
    def launch(source, stage, folder):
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
        selected = nodes[name] or list(range(4 if name == "static-quality" else 1))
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
    env = {"PYTHONPATH": str(src / "src")}
    with patch.dict(os.environ, env):
        for group in GROUPS:
            dest = tmp / group
            ledger = execute(group, src, dest, inputs[-1] if inputs else None, m, plan, nodes, launch=launch)
            inputs.append(dest / "ledger.json")
    check_prefix(ledger, m, plan, 16)
    require(ledger["coverage"]["covered"] == ledger["coverage"]["total"] == 6, "wrong combined denominator")
    require(len(visits) == len(set(visits)) == 16, "stage duplication")
    refused("incomplete chain", lambda: check_prefix(ledger | {"stages": ledger["stages"][:-1]}, m, plan, 16), cases)
    invalid = copy.deepcopy(ledger)
    invalid["stages"][-1] = invalid["stages"][0]
    refused("duplicate stage", lambda: check_prefix(invalid, m, plan, 16), cases)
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
    def interrupt(source, stage, folder):
        calls.append(stage["stage"])
        folder.mkdir()
        (folder / "pytest.log").write_text("interrupted")
        return 124
    refused("timeout stops chain", lambda: execute("reference", src, tmp / "stop", None, m, plan, nodes,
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
    with patch.dict(os.environ, env), patch("ci_031_r6_serial.revalidate") as recheck:
        for group in GROUPS:
            dest = tmp / ("diagnostic-" + group)
            failed = execute(group, src, dest, prior, m, plan, nodes, launch=launch)
            prior = dest / "ledger.json"
    require(recheck.call_count == len(inject) + 15, "missing source revalidation")
    require(visits == successful and failed["outcome"] == "FAIL" and failed["coverage"]["diagnostic_only"]
            and {s["stage"]: s["failed"][0] for s in failed["stages"] if s["result"] == "FAIL"} == inject,
            "independent failures lost")
    refused("failed full campaign", lambda: check_prefix(failed, m, plan, 16), cases)
    failed_folder = tmp / "diagnostic-reference/software"
    failures = failed_folder / "node-results.jsonl"
    failures.write_bytes(failures.read_bytes().replace(b'"call_assertion": true', b'"call_assertion": false'))
    refused("non-assertion error", lambda: terminal(stage, failed_folder, nodes["software"], {}, {}, status=1), cases)
    visits.clear()
    with patch("ci_031_r6_serial.revalidate", side_effect=ValueError("dirty checkout")):
        refused("changed shared input", lambda: execute("reference", src, tmp / "dirty", None, m, plan,
                                                       nodes, launch=launch), cases)
    require(visits == ["software"], "continued after checkout drift")
    inject.clear()
    inject["local-numerical"] = next(n for n in nodes["local-numerical"] if "external_audit_031" in n)
    visits.clear()
    refused("required numerical audit", lambda: execute("reference", src, tmp / "audit-fail", None, m, plan,
                                                        nodes, launch=launch), cases)
    require(visits == ["software", "local-numerical"], "continued after a required audit failure")
    inject.clear()
    inject["local-numerical"] = next(n for n in nodes["local-numerical"] if "test_final_audit_031" in n)
    visits.clear()
    refused("final audit assertion", lambda: execute("reference", src, tmp / "new-audit-fail", None, m, plan,
                                                     nodes, launch=launch), cases)
    require(visits == ["software", "local-numerical"], "continued after final audit failure")
    inject.clear()
    inject["software"] = next(n for n in nodes["software"] if "test_runtime_distribution_excludes" in n)
    visits.clear()
    refused("failed prerequisite", lambda: execute("reference", src, tmp / "unsafe", None, m, plan, nodes,
                                                   launch=launch), cases)
    require(visits == ["software"], "prerequisite failure must stop")
    return dict(status="PASS_DOUBLES_ONLY", stages=successful, rejected=cases, contract_coverage=ledger["coverage"],
                diagnostic={"stages": len(failed["stages"]), "outcome": failed["outcome"],
                            "failures": [s["failed"] for s in failed["stages"] if s["result"] == "FAIL"]},
                cases=[{k: v for k, v in s.items() if k not in {"supervisor", "evidence"}} for s in ledger["stages"]],
                real_campaign="NOT_RUN", mechanical_calls=0)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(prefix="qf031-synthetic-") as folder:
        result = exercise(Path(folder).resolve())
        if len(sys.argv) == 2:
            save(Path(sys.argv[1]), result)
        print(result["status"], len(result["stages"]), len(result["rejected"]))
