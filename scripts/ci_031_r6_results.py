"""Verify complete, per-event supervised outputs before issuing any verdict."""
from __future__ import annotations

import json
import math
import os
from pathlib import Path
import subprocess
import sys
import xml.etree.ElementTree as ET

from ci_031_r6_contract import REPOSITORY, canonical, digest, equal, read, require, save, sha
from ci_main_release_reference import REVIEWED_LIMITS, combine_reports
from qf_cicd_031.coverage_gate import validate_receipts


# Only complete pytest batches have independent successors. Site, static and
# audit steps are commands or reconciliation, never candidates for deferral.
BATCHES = frozenset(REVIEWED_LIMITS) | {
    "quality-p0", "docs-tests", "packaging-software", "packaging-tet4",
    "wp13-linux-3.10", "wp13-windows-3.10", "wp13-windows-3.13",
}


def independent(name, node):
    """Classify a test already matched to the exact signed selection by terminal()."""
    path, _, test = node.partition("::")
    if name not in BATCHES or not test.startswith("test_") or not path.endswith(".py"):
        return False
    if path == "tests/integration/test_packaging.py":
        # No continuation on runtime resources, dependencies or a failed CLI solve.
        return name in {"software", "packaging-software"} and test in {
            "test_mitc4_cli_version_runs", "test_solver_cli_version_runs",
            "test_maintained_sources_use_only_qf_solver_brand", "test_solver_cli_module_help_runs",
        }
    if name == "docs-tests":
        return path == "tests/documentation/test_docs_generation.py"
    if name.startswith("wp13-"):
        return path in {"tests/unit/test_result_serialization_contracts.py",
                        "tests/unit/test_cli_path_contract.py", "tests/unit/test_json_io.py"}
    if name == "quality-p0":
        return path == "tests/unit/test_traceability.py"
    if name == "tet4":
        return node == "tests/unit/test_public_api_contract.py::test_minimal_documented_workflow_is_executable"
    if name == "examples":
        return path == "tests/integration/test_examples.py"
    if name not in {"software", "local-numerical", "approved-fem", "remaining-software"}:
        return False
    if not path.startswith(("tests/unit/test_", "tests/integration/test_")):
        return False
    # The audit is consumed again at stage 16. Admission, numerical stops
    # and shared inputs are prerequisites even for an ordinary assertion.
    if any(key in path for key in (
        "test_ci_", "external_audit_031", "test_final_audit_031", "test_qf031_", "test_031_", "qualification",
        "test_m2_", "mitc4d", "native", "admission", "inventory", "distribution", "release_",
        "privacy", "archive", "safety", "identity", "manifest", "budget", "resource", "provenance",
    )):
        return False
    return not any(key in node.lower() for key in (
        "residual", "energy_balance", "converg", "inconclusive", "tolerance", "threshold", "nonfinite",
        "numerical_stop", "safety", "timeout", "memory_limit", "authorization", "signature",
    ))


def validate_supervisor(stage, receipt, *, expected_exit=0):
    lim = stage["limits"]
    name = stage["stage"]
    require(receipt["exit_code"] == expected_exit and expected_exit in (0, 1) and 0 <= receipt["elapsed_seconds"] <= lim["seconds"], name + ": exit or timeout")
    if stage["platform"] == "windows-latest":
        require(receipt["stop_reason"] is None and receipt["supervisor_exit"] == expected_exit
                and receipt["active_processes_after"] == 0 and receipt["verified_case_completion"] is True
                and receipt["job_commit_limit_bytes"] == lim["memory_bytes"]
                and receipt["active_process_limit"] == lim["pids"] and receipt["cpu_affinity"].bit_count() == 2
                and receipt["cpu_rate"] == 20000 // receipt["logical_processors"]
                and 0 < receipt["volume_bytes"] <= lim["scratch_bytes"]
                and receipt["final_scratch_bytes"] <= receipt["volume_bytes"], name + ": Windows supervision")
    else:
        require(receipt["timed_out"] is False and receipt["violation"] is None
                and receipt["remaining_processes"] == receipt["pids_current"] == 0
                and receipt["memory_limit_bytes"] == lim["memory_bytes"] and receipt["memory_swap_limit_bytes"] == 0
                and receipt["pids_limit"] == lim["pids"] and receipt["cgroup_cleanup"] == "removed"
                and receipt["cpu_max"].split() == [str(lim["cpu_quota_us"]), str(lim["cpu_period_us"])]
                and 0 < receipt["scratch_limit_bytes"] <= lim["scratch_bytes"]
                and receipt["scratch_exhausted"] is False and receipt["artifact_budget_exceeded"] is False
                and receipt["omitted_artifacts"] == [], name + ": Linux supervision")


def rows(folder):
    return [json.loads(line) for line in (folder / "node-results.jsonl").read_text(encoding="utf-8").splitlines()]


def terminal(stage, folder, nodes, omissions, audit, *, status=0):
    name = stage["stage"]
    r = read(folder / "supervisor.json")
    validate_supervisor(stage, r, expected_exit=status)
    require(not status or name in BATCHES,
            name + ": non-deferrable supervised failure")
    if name == "audit-supplemental":
        equal(read(folder / "audit.json"), audit, "audit evidence mismatch")
        equal(audit, dict.fromkeys(nodes, "PASS"), "missing reference audit result")
        return {"reconciled": len(nodes), "reruns": 0}
    junit = ET.parse(folder / "junit.xml")
    cases = list(junit.iter("testcase"))
    require(not any(c.find("error") is not None for c in cases), "JUnit error")
    failures = [c for c in cases if c.find("failure") is not None]
    require(bool(failures) == bool(status), "JUnit disagrees with supervisor")
    skipped = [c.find("skipped") for c in cases if c.find("skipped") is not None]
    if name in {"static-quality", "mkdocs-strict"}:
        require(len(cases) == (4 if name == "static-quality" else 1) and not skipped, "missing static or site checks")
        return {"commands": [c.attrib["name"] for c in cases]}
    results = rows(folder)
    require(len(results) == len(cases) == len(nodes) and {r["nodeid"] for r in results} == set(nodes),
            name + ": incomplete, duplicate or unlisted result")
    omitted, failed = {}, []
    for row in results:
        node = row["nodeid"]
        require(math.isfinite(row["seconds"]) and row["seconds"] >= 0, "invalid duration")
        if row["outcome"] == "SKIPPED":
            require(node in omissions and row["reason"] == omissions[node], "unapproved omission: " + node)
            omitted[node] = row["reason"]
        elif row["outcome"] == "FAIL":
            # A skip condition for absent Gmsh cannot by itself invalidate an
            # independent assertion in an executed test. Retain the FAIL.
            eligible = node not in omissions or (
                name == "approved-fem" and omissions[node] == "optional Gmsh dependency is not installed"
            )
            require(status == 1 and eligible and independent(name, node) and row.get("call_assertion") is True
                    and row.get("failure"), "non-deferrable case: " + node)
            failed.append(node)
        else:
            require(row["outcome"] == "PASS", "non-passing case: " + node)
    equal(sorted(x.get("message") for x in skipped), sorted(omitted.values()), "skip reasons disagree with JUnit")
    identifiers = [(x.split("::")[0][:-3].replace("/", "."), x.split("::", 1)[1]) for x in failed]
    equal(sorted((c.get("classname"), c.get("name")) for c in failures), sorted(identifiers),
          "JUnit disagrees with recorded failures")
    return {"passed": len(nodes) - len(omitted) - len(failed), "skipped": omitted, "failed": failed}


def p0_counts(reports, modules):
    result = {}
    for module, minimum in modules.items():
        choices = []
        for source, report in reports.items():
            items = [v["summary"] for k, v in report["files"].items() if k.replace("\\", "/").endswith("/" + module)
                     or k.replace("\\", "/") == module]
            require(len(items) <= 1, "ambiguous P0 file")
            if items:
                summary = items[0]
                num = summary["covered_lines"] + summary["covered_branches"]
                den = summary["num_statements"] + summary["num_branches"]
                require(0 <= num <= den and den > 0, "invalid P0 counters")
                choices.append((num, den, source))
        require(choices and minimum == 90, "missing P0 report or wrong threshold")
        # Same best individual report as check_p0_coverage.py. Never merge incompatible data.
        best = choices[0]
        for c in choices[1:]:
            if c[0] * best[1] > best[0] * c[1]:
                best = c
        require(100 * best[0] >= minimum * best[1], module + ": P0 below 90%")
        result[module] = dict(covered=best[0], total=best[1], report=best[2])
    return result


def coverage_identity(plan, manifest):
    import coverage

    cfg = plan["coverage"]
    return dict(repository=REPOSITORY, source_commit=plan["source"]["commit"], source_tree=plan["source"]["tree"],
                    tests_commit=plan["tests"]["commit"], tests_tree=plan["tests"]["tree"],
                    catalogue_sha256=plan["binding"]["catalogue_sha256"], event=manifest["event"], run_id=manifest["run_id"], run_attempt=manifest["run_attempt"],
                    coverage_version=coverage.__version__, coverage_config_sha256=cfg["config_sha256"],
                    dependency_lock_sha256=plan["binding"]["dependency_lock_sha256"],
                    source_inventory_sha256=plan["binding"]["source_inventory_sha256"],
                    governance=manifest["sha"], admission=digest(canonical(manifest)))


def combined(source, evidence, plan, catalogue, manifest):
    import coverage

    cfg = plan["coverage"]
    require(sha(source / "pyproject.toml") == cfg["config_sha256"]
            and sha(source / ".coveragerc-p0") == cfg["distinct_p0_config"], "coverage configuration drift")
    identity = coverage_identity(plan, manifest)
    receipts = []
    for name in REVIEWED_LIMITS:
        folder = evidence / name
        receipt = read(folder / "partition.json")
        equal(receipt["identity"], identity, "partition provenance")
        equal(receipt["results"], rows(folder), "altered node results")
        receipts.append(receipt)
    diagnostic = any(r["outcome"] == "FAIL" for receipt in receipts for r in receipt["results"])
    if diagnostic:
        # Keep failed rows intact. These files can only produce a diagnostic report.
        inputs = []
        for stage, receipt in zip(plan["stages"][:6], receipts, strict=True):
            name = stage["stage"]
            folder = evidence / name
            path = folder / ".coverage"
            require(receipt["partition"] == name and receipt["complete"] is True
                    and receipt["coverage_file"] == name + "/.coverage"
                    and path.resolve(strict=True).is_relative_to(evidence.resolve()) and not path.is_symlink()
                    and path.stat().st_size <= 128 * 1024**2 and sha(path) == receipt["coverage_sha256"],
                    "diagnostic coverage identity")
            status = int(any(r["outcome"] == "FAIL" for r in receipt["results"]))
            terminal(stage, folder, catalogue["partitions"][name], catalogue["optional_skips"], {}, status=status)
            inputs.append(path)
    else:
        inputs = validate_receipts(catalogue, receipts, identity, evidence)
    for path in [*inputs, evidence / "quality-p0" / ".coverage"]:
        data = coverage.CoverageData(basename=str(path))
        data.read()
        require(data.has_arcs() and data.measured_files() and all(
            Path(n).resolve(strict=True).is_relative_to((source / "src/solveur").resolve())
            for n in data.measured_files()), "unsealed or empty branch data")
    output = evidence / "combined"
    output.mkdir()
    env = os.environ.copy()
    # The historical combiner reads all six complete raw files, then checks the unrounded ratio once.
    status = combine_reports(source, evidence, catalogue["partitions"], env, 0, output=output)
    require(status == int(diagnostic), "global coverage below 80% or interrupted combination")
    p0 = output / "p0.json"
    subprocess.run([sys.executable, "-B", "-m", "coverage", "json", "--rcfile=.coveragerc-p0",
                    "--fail-under=0", "-o", str(p0)], cwd=source, check=True,
                   env=env | {"COVERAGE_FILE": str(evidence / "quality-p0" / ".coverage")})
    report = read(output / "coverage.json")
    totals = report["totals"]
    return dict(diagnostic_only=diagnostic, covered=totals["covered_lines"] + totals["covered_branches"],
                total=totals["num_statements"] + totals["num_branches"],
                p0=p0_counts({"combined": report, "isolated": read(p0)}, cfg["modules"]),
                raw_files=len(inputs), report_sha256=sha(output / "coverage.json"), p0_sha256=sha(p0))


def partition(folder, stage, plan, manifest):
    identity = coverage_identity(plan, manifest)
    name = stage["stage"]
    save(folder / "partition.json", dict(partition=name, identity=identity, complete=True, results=rows(folder),
                                         coverage_file=name + "/.coverage", coverage_sha256=sha(folder / ".coverage")))


def check_prefix(ledger, manifest, plan, stop, *, diagnostics=False):
    equal(ledger["identity"], manifest, "receipt belongs to another event")
    steps = ledger["stages"]
    require(len(steps) == stop and stop <= 16, "incomplete serial chain")
    for item, stage in zip(steps, plan["stages"][:stop], strict=True):
        equal(item["stage"], stage["stage"], "out of order or duplicate stage")
        failures = item.get("failed", [])
        require(isinstance(failures, list) and len(set(failures)) == len(failures)
                and (not failures or diagnostics and all(independent(item["stage"], n) for n in failures)),
                "failed required case")
        require(item["result"] == ("FAIL" if failures else "PASS") and 0 < item["bytes"] <= stage["limits"]["artifact_bytes"]
                and item["attempt"] == 1 and item["evidence"], "stage failure or receipt overflow")
        validate_supervisor(stage, item["supervisor"], expected_exit=int(bool(failures)))
    require(sum(s["supervisor"]["elapsed_seconds"] for s in steps) <= plan["cumulative_limit_seconds"], "workload time exceeded")
    if stop >= 7:
        require(sum(x["passed"] + len(x["skipped"]) + len(x["failed"]) for x in steps[:6]) == 5326
                and ledger["coverage"]["raw_files"] == 6, "incomplete reference or coverage")
        coverage = ledger["coverage"]
        require(0 < coverage["covered"] <= coverage["total"]
                and coverage["covered"] * 100 >= 80 * coverage["total"], "invalid global coverage")
        require(coverage["diagnostic_only"] is any(s["failed"] for s in steps[:6]),
                "coverage disposition")
        equal(sorted(ledger["coverage"]["p0"]), sorted(plan["coverage"]["modules"]), "missing P0")
        for label, item in ledger["coverage"]["p0"].items():
            require(0 < item["total"] and item["total"] >= item["covered"]
                    and item["covered"] * 100 >= 90 * item["total"], label + ": invalid P0 receipt")
        equal(ledger["audit"], dict.fromkeys(plan["stages"][-1]["selection"]["nodeids"], "PASS"), "audit set")
    if stop == 16:
        for index, item in enumerate(steps):
            spec = plan["stages"][index]["selection"]
            if index not in (10, 14, 15):
                require(item["passed"] + len(item["skipped"]) + len(item["failed"]) == spec["count"], "missing stage results")
        require(len(steps[10]["commands"]) == 1 and len(steps[14]["commands"]) == 4, "missing static receipts")
        require(steps[-1]["reconciled"] == 25 and steps[-1]["reruns"] == 0, "audit not reconciled")
