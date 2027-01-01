"""Serial reference adapter for a reconstructed and authenticated scope."""
from __future__ import annotations

import os
from pathlib import Path
import subprocess
import sys
import time
import xml.etree.ElementTree as ET

from ci_031_r6_contract import GROUPS, ROOT, canonical, clean, digest, equal, read, require, rev, save, sha
from ci_031_r6_results import combined, partition, rows, terminal, validate_supervisor
from ci_031_r6_serial import inventory, linux_args, reserve_stage, windows
from ci_main_release_reference import REVIEWED_LIMITS
from qf_cicd_release.contract import authenticated, decode, load_request

ENTRY = ROOT / "scripts/ci_release_reference.py"


def commands(stage, scratch):
    if stage["stage"] == "mkdocs-strict":
        return [["-m", "mkdocs", "build", "--strict", "-f", ".github/pages/mkdocs.yml",
                 "--site-dir", str(scratch / "site")]]
    spec = stage["selection"]
    require(stage["stage"] == "static-quality" and len(spec["checks"]) == 4, "unexpected static checks")
    return [["-m", *x.split()] for x in spec["checks"][:-1]] + [
        ["scripts/check_privacy_diff.py", "--base", spec["base"]]]


def run_commands(stage, scratch):
    os.environ.update(RUFF_CACHE_DIR=str(scratch / "ruff"), MYPY_CACHE_DIR=str(scratch / "mypy"),
                      PYTHONPYCACHEPREFIX=str(scratch / "bytecode"), RAYON_NUM_THREADS="2")
    suite = ET.Element("testsuite", name=stage["stage"])
    for args in commands(stage, scratch):
        status = subprocess.run([sys.executable, "-B", *args], check=False).returncode
        case = ET.SubElement(suite, "testcase", name=" ".join(args))
        if status:
            ET.SubElement(case, "failure", message=f"exit {status}")
        ET.ElementTree(suite).write(scratch / "junit.xml", encoding="utf-8")
        if status:
            return status
    return 0


def worker(name, plan_hash):
    """Run only inside the existing platform supervisor. Inherit no admission secret."""
    from ci_031_r6_worker import run_tests

    source = Path.cwd()
    scratch = Path(os.environ["QF_RELEASE_EVIDENCE"]).resolve(strict=True)
    require(os.environ["PYTEST_DISABLE_PLUGIN_AUTOLOAD"] == "1"
            and Path(os.environ["TEMP"]).resolve() == scratch and source != ROOT
            and "GH_TOKEN" not in os.environ
            and not any(k.startswith(("QF_MANIFEST_", "QF_APPROVED_")) for k in os.environ),
            "invalid worker context")
    (plan, selections, profiles), _ = load_request(source)
    require(plan_hash == digest(canonical(plan)), "worker scope changed")
    stage = next(s for s in plan["stages"] if s["stage"] == name)
    require(stage["python"] == f"{sys.version_info.major}.{sys.version_info.minor}", "runtime version")
    os.environ.update(HYPOTHESIS_STORAGE_DIRECTORY=str(scratch / "hypothesis"), MKL_NUM_THREADS="1")
    if name == "audit-supplemental":
        audit = read(source.parent / "previous" / "ledger.json")["audit"]
        equal(audit, dict.fromkeys(selections[name], "PASS"), "audit evidence incomplete")
        save(scratch / "audit.json", audit)
        return 0
    if name in ("static-quality", "mkdocs-strict"):
        return run_commands(stage, scratch)
    sys.path[:0] = [str(source / "src"), str(source)]
    from importlib.util import find_spec

    require(Path(find_spec("solveur").origin).resolve() == (source / "src/solveur/__init__.py").resolve(),
            "worker import origin")
    profile = stage["selection"].get("profile")
    omissions = profiles[profile].get("optional_skips", {}) if profile else {}
    if name == "approved-fem" and any(n.startswith("tests/integration/test_wedge15_pilot.py::")
                                      for n in selections[name]):
        from qf_cicd_ph.reference import run_approved
        return run_approved(source, stage, selections[name], omissions, scratch)
    return run_tests(selections[name], omissions, name, scratch)


def supervise(source, stage, folder, plan_hash):
    require(not folder.exists(), "stage already attempted")
    name = stage["stage"]
    require(stage["python"] == f"{sys.version_info.major}.{sys.version_info.minor}"
            and stage["platform"] == {"linux": "ubuntu-latest", "win32": "windows-latest"}[sys.platform],
            "runner mismatch")
    command = [sys.executable, "-B", str(ENTRY), "worker", name, plan_hash]
    if sys.platform == "win32":
        return windows(stage, folder, command, source)
    mount = source / "results"
    if name in REVIEWED_LIMITS:
        mount.mkdir()
    try:
        return subprocess.run(linux_args(stage, folder, command), cwd=source, check=False).returncode
    finally:
        if name in REVIEWED_LIMITS:
            mount.rmdir()


def validate_prefix(ledger, manifest, bundle, stop, *, diagnostic=False):
    """Preserve R11 controls, deriving counts only from the reconstructed selection."""
    plan, selections, profiles = bundle
    equal(ledger["identity"], manifest, "receipt belongs to another event")
    steps = ledger["stages"]
    require(len(steps) == stop <= len(plan["stages"]) == 16, "incomplete serial chain")
    for item, stage in zip(steps, plan["stages"][:stop], strict=True):
        name = stage["stage"]
        equal(item["stage"], name, "out-of-order stage")
        failures = item.get("failed", [])
        require(isinstance(failures, list) and len(set(failures)) == len(failures)
                and (not failures or diagnostic and name not in ("static-quality", "mkdocs-strict", "audit-supplemental")),
                "failed required case")
        require(item["result"] == ("FAIL" if failures else "PASS") and type(item["bytes"]) is int
                and 0 < item["bytes"] <= stage["limits"]["artifact_bytes"]
                and type(item["attempt"]) is int and item["attempt"] == 1 and item["evidence"], "invalid stage")
        require(type(item["supervisor"]["elapsed_seconds"]) in (int, float)
                and type(item["supervisor"]["exit_code"]) is int, "invalid supervisor counters")
        validate_supervisor(stage, item["supervisor"], expected_exit=int(bool(failures)))
        if name == "static-quality":
            equal(item["commands"], [" ".join(args) for args in commands(stage, Path("."))],
                  "static command or privacy baseline differs")
        elif name == "mkdocs-strict":
            require(len(item["commands"]) == 1 and item["commands"][0].startswith(
                "-m mkdocs build --strict -f .github/pages/mkdocs.yml --site-dir "), "missing site command")
        elif name == "audit-supplemental":
            require(item["reconciled"] == len(selections[name]) and item["reruns"] == 0, "audit mismatch")
        else:
            from ci_031_r6_results import independent

            optional = profiles.get(stage["selection"].get("profile"), {}).get("optional_skips", {})
            skipped = item["skipped"]
            require(all(n in selections[name] and optional.get(n) == reason and reason for n, reason in skipped.items())
                    and all(n in selections[name] and independent(name, n) for n in failures)
                    and not set(failures).intersection(skipped)
                    and type(item["passed"]) is int and item["passed"] >= 0
                    and item["passed"] + len(failures) + len(skipped) == len(selections[name]), "missing outcomes")
    require(sum(s["supervisor"]["elapsed_seconds"] for s in steps) <= plan["cumulative_limit_seconds"],
            "workload time exceeded")
    if stop >= 7:
        coverage = ledger["coverage"]
        require(all(type(coverage[field]) is int for field in ("raw_files", "covered", "total")),
                "coverage counts must be integers")
        require(coverage["raw_files"] == len(REVIEWED_LIMITS) == 6 and 0 < coverage["covered"] <= coverage["total"]
                and coverage["covered"] * 100 >= 80 * coverage["total"], "global coverage below floor")
        require(coverage["diagnostic_only"] is any(s["failed"] for s in steps[:6]), "coverage disposition")
        equal(sorted(coverage["p0"]), sorted(plan["coverage"]["modules"]), "missing P0")
        for label, item in coverage["p0"].items():
            require(type(item["total"]) is int and type(item["covered"]) is int,
                    label + ": P0 counts must be integers")
            require(0 < item["total"] and item["total"] >= item["covered"]
                    and item["covered"] * 100 >= 90 * item["total"], label + ": P0 below floor")
        equal(ledger["audit"], dict.fromkeys(selections["audit-supplemental"], "PASS"), "audit set")


def revalidate(source, manifest):
    clean(ROOT)
    require(rev(ROOT, "HEAD") == manifest["sha"] and rev(ROOT, "HEAD^{tree}") == manifest["tree"],
            "governance changed")
    fresh, request_hash = load_request(source)
    require(request_hash == manifest["request_sha256"] and digest(canonical(fresh[0])) == manifest["plan_sha256"],
            "source or request changed")


def execute(group, source, evidence, previous, manifest, bundle, *, launch=supervise):
    start, stop = GROUPS[group]
    plan, selections, profiles = bundle
    evidence.mkdir()
    ledger = decode(previous.read_bytes()) if start else {"identity": manifest, "stages": [], "audit": {}}
    validate_prefix(ledger, manifest, bundle, start, diagnostic=True)
    audit = set(selections["audit-supplemental"])
    try:
        for index in range(start, stop):
            if any(item["result"] == "FAIL" for item in ledger["stages"]):
                revalidate(source, manifest)
            stage = plan["stages"][index]
            reserve_stage(ledger, stage, plan)
            name = stage["stage"]
            folder = evidence / name
            nodes = selections[name]
            print(f"Starting {index + 1}/16 {name}", flush=True)
            save(evidence / (name + ".start.json"), dict(stage=name, index=index, started=time.time(), attempt=1))
            status = launch(source, stage, folder, manifest["plan_sha256"])
            require(status in (0, 1), f"{name}: supervisor exit {status}")
            optional = profiles.get(stage["selection"].get("profile"), {}).get("optional_skips", {})
            stats = terminal(stage, folder, nodes, optional, ledger["audit"], status=status)
            if stats.get("failed"):
                require(audit.isdisjoint(stats["failed"]), "failed input to mandatory audit")
                revalidate(source, manifest)
            if name in REVIEWED_LIMITS:
                partition(folder, stage, plan, manifest)
                ledger["audit"].update({r["nodeid"]: r["outcome"] for r in rows(folder) if r["nodeid"] in audit})
            if name == "quality-p0":
                ledger["coverage"] = combined(source, evidence, plan, profiles["quality-reference"], manifest)
            size, hashes = inventory(folder)
            result = "FAIL" if stats.get("failed") else "PASS"
            if result == "FAIL":
                print(f"::error::{name} failed. Collecting independent diagnostics only.", flush=True)
            ledger["stages"].append(dict(stage=name, result=result, attempt=1, bytes=size, evidence=hashes,
                                         supervisor=read(folder / "supervisor.json"), **stats))
            validate_prefix(ledger, manifest, bundle, index + 1, diagnostic=True)
        if stop == 16:
            ledger["outcome"] = "FAIL" if any(s["result"] == "FAIL" for s in ledger["stages"]) else "COMPLETE"
        save(evidence / "ledger.json", ledger)
        budget = sum(s["limits"]["artifact_bytes"] for s in plan["stages"][start:stop])
        require(inventory(evidence)[0] <= budget, "evidence byte ceiling exceeded")
        return ledger
    except BaseException as exc:
        ledger["outcome"] = "INTERRUPTED"
        ledger["error"] = str(exc)
        ledger["not_completed"] = [s["stage"] for s in plan["stages"][len(ledger["stages"]):]]
        save(evidence / "failure.json", ledger)
        raise


def segment(group):
    require(group == os.environ["GITHUB_JOB"] and group in GROUPS, "invalid route")
    source = Path(os.environ["GITHUB_WORKSPACE"]).resolve(strict=True) / "science"
    evidence = Path(os.environ["RUNNER_TEMP"]).resolve(strict=True) / "qf-reference"
    bundle, manifest = authenticated(source)
    previous = None
    if group != "reference":
        previous = source.parent / "previous" / "ledger.json"
        require(sha(previous) == os.environ["PREVIOUS_LEDGER_SHA256"], "cross-job ledger digest")
    ledger = execute(group, source, evidence, previous, manifest, bundle)
    revalidate(source, manifest)
    if group == "finish":
        require(ledger["outcome"] == "COMPLETE", "mandatory assertions failed")
        validate_prefix(ledger, manifest, bundle, 16)
    with Path(os.environ["GITHUB_OUTPUT"]).open("a", encoding="utf-8") as f:
        print("ledger=" + sha(evidence / "ledger.json"), file=f)
    return 0
