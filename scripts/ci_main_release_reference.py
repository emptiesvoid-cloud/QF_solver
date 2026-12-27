"""Run signed main-reference partitions under independent Linux resource limits."""
from __future__ import annotations

import json
from pathlib import Path
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET

from ci_main_reviewed_suite import SECONDS, check_limits, planned_args, scope_entry


RELEASE_READY = "REVIEWED_RELEASE_CI"
MAX_RECEIPTS = 256 * 1024**2
REVIEWED_LIMITS = {
    # seconds, bytes of memory, MiB of scratch, processes
    "software": (180, 2 * 1024**3, 512, 32),
    "local-numerical": (90, 2 * 1024**3, 512, 32),
    "tet4": (120, 4 * 1024**3, 256, 32),
    "examples": (240, 4 * 1024**3, 512, 64),
    "approved-fem": (1800, 4 * 1024**3, 1024, 64),
    "remaining-software": (1800, 2 * 1024**3, 512, 32),
}
FLAGS = {
    "seconds": "--seconds", "memory_bytes": "--memory-bytes", "pids": "--pids",
    "cpu_quota_us": "--cpu-quota-us", "cpu_period_us": "--cpu-period-us",
}
PARTITION_REPORTS = {"--durations=20", "--cov-fail-under=80",
                     "--cov-report=term-missing:skip-covered",
                     "--cov-report=json:coverage.json", "--cov-report=xml:coverage.xml"}


def profile_limits(name: str, plan: dict) -> list[str]:
    timings, memory, scratch_mib, pids = REVIEWED_LIMITS[name]
    limits = plan["limits"]
    if set(limits) != set(FLAGS) or any(type(v) is not int or v <= 0 for v in limits.values()):
        raise ValueError(f"{name}: malformed partition limits")
    check_limits("quality-reference", limits)
    if limits["seconds"] > timings or limits["memory_bytes"] > memory or limits["pids"] > pids:
        raise ValueError(f"{name}: partition exceeds the Owner envelope")
    scratch, artifacts = plan["scratch_bytes"], plan["artifact_bytes"]
    if (type(scratch) is not int or type(artifacts) is not int
            or not 0 < scratch <= scratch_mib * 1024**2 or not 0 < artifacts <= MAX_RECEIPTS):
        raise ValueError(f"{name}: partition exceeds the approved storage envelope")
    result = []
    for key, arg in FLAGS.items():
        result.extend((arg, str(limits[key])))
    return [*result, "--scratch-bytes", str(scratch), "--artifact-bytes", str(artifacts)]


def combine_reports(root: Path, evidence: Path, partitions: dict, env: dict[str, str], test_status: int, *, output: Path | None = None) -> int:
    from coverage import CoverageData

    if set(partitions) != set(REVIEWED_LIMITS) or not all(partitions.values()):
        raise ValueError("coverage requires all six nonempty reference partitions")
    destination_root = output or root
    data = destination_root / ".coverage"
    if data.exists():
        raise ValueError("refusing existing reference coverage data")
    suites = ET.Element("testsuites")
    inputs = []
    for name, nodes in partitions.items():
        folder = evidence / name
        receipt = json.loads((folder / "supervisor.json").read_text(encoding="utf-8"))
        if (receipt["timed_out"] or receipt["violation"] is not None or receipt["scratch_exhausted"]
                or receipt["artifact_budget_exceeded"] or receipt["exit_code"] not in (0, 1)):
            raise ValueError(f"{name}: partition did not complete under supervision")
        rows = [json.loads(line) for line in (folder / "node-results.jsonl").read_text(encoding="utf-8").splitlines()]
        if len(rows) != len(nodes) or {row["nodeid"] for row in rows} != set(nodes):
            raise ValueError(f"{name}: incomplete or duplicate pytest outcomes")
        if any(row["outcome"] not in {"PASS", "FAIL", "SKIPPED"} for row in rows):
            raise ValueError(f"{name}: invalid terminal pytest outcome")
        if receipt["exit_code"] or any(row["outcome"] == "FAIL" for row in rows):
            test_status = test_status or 1
        junit = ET.parse(folder / "junit.xml")
        if len(junit.findall(".//testcase")) != len(nodes):
            raise ValueError(f"{name}: incomplete JUnit receipt")
        for suite in junit.getroot().findall("testsuite"):
            suites.append(suite)
        source = folder / ".coverage"
        raw = CoverageData(basename=str(source))
        raw.read()
        if not raw.has_arcs() or not raw.measured_files():
            raise ValueError(f"{name}: missing or empty branch coverage data")
        destination = source if output else folder / f".coverage.{name}"
        if not output:
            shutil.copyfile(source, destination)
        inputs.append(str(destination))

    def report(*arguments):
        return subprocess.run([sys.executable, "-B", "-m", "coverage", *arguments],
                              cwd=root, env=env | {"COVERAGE_FILE": str(data)}, check=True)

    report("combine", "--keep", *inputs)
    ET.ElementTree(suites).write(destination_root / "junit.xml", encoding="utf-8", xml_declaration=True)
    report("json", "--fail-under=0", "-o", str(destination_root / "coverage.json"))
    report("xml", "--fail-under=0", "-o", str(destination_root / "coverage.xml"))
    totals = json.loads((destination_root / "coverage.json").read_text(encoding="utf-8"))["totals"]
    count = totals["num_statements"] + totals["num_branches"]
    covered = totals["covered_lines"] + totals["covered_branches"]
    if count <= 0 or covered * 100 < count * 80:
        print(f"Reference coverage FAIL: {covered}/{count} covered; requires 80%.", file=sys.stderr)
        return 2
    if test_status:
        print(f"Reference coverage diagnostic: {covered}/{count} covered; required tests did not pass.")
        return test_status
    print(f"Reference coverage PASS: {covered}/{count} covered.")
    return 0


def run_reference(root: Path, args: list[str], plan: dict, env: dict[str, str]) -> int:
    profile = "quality-reference"
    launch = planned_args(root, profile, args, plan)
    entry = scope_entry(root, profile, plan["reviewed_software_scope_sha256"])
    if entry["state"] != RELEASE_READY:
        raise ValueError("release reference requires the independently sealed release scope")
    partitions, resources = entry["partitions"], plan["release_partitions"]
    if set(partitions) != set(resources) or set(partitions) != set(REVIEWED_LIMITS):
        raise ValueError("signed resources must cover exactly the reviewed partitions")
    argv_by_name = {name: profile_limits(name, resources[name]) for name in partitions}
    if sum(value["limits"]["seconds"] for value in resources.values()) > SECONDS[profile]:
        raise ValueError("release reference exceeds the approved total test time")
    if sum(value["artifact_bytes"] for value in resources.values()) > MAX_RECEIPTS:
        raise ValueError("release reference exceeds the approved retained artifact budget")

    evidence = Path(env["RUNNER_TEMP"]).resolve(strict=True) / "qf-release-partitions"
    evidence.mkdir(exist_ok=False)
    launcher = root / "scripts" / "ci_linux_bounded_step.py"
    fixed_args = launch[:5]
    flags = [arg for arg in launch[5:] if arg not in PARTITION_REPORTS]
    # pytest-cov otherwise inherits the threshold from pyproject.toml.
    flags.extend(("--cov-report=", "--cov-fail-under=0", "--durations=20", "--tb=short"))
    results = root / "results"
    results.mkdir(exist_ok=False)
    worst = 0
    try:
        for name in partitions:
            folder = evidence / name
            command = [
                sys.executable, "-B", str(launcher), *argv_by_name[name],
                "--artifact-directory", str(folder), "--mount-results", "--", sys.executable,
                *fixed_args, "--release-partition", name, "-p", "pytest_cov", "-p", "no:cacheprovider", *flags,
            ]
            status = subprocess.run(command, cwd=root, env=env, check=False).returncode
            if status != 0:
                worst = max(worst, abs(status))
                print(f"Release partition {name} stopped with exit {status}.", file=sys.stderr)
    finally:
        results.rmdir()
    if worst > 1:
        print("Reference coverage unavailable: at least one partition was interrupted or refused.", file=sys.stderr)
        return min(worst, 125)
    return combine_reports(root, evidence, partitions, env, worst)



# Ancillary Linux jobs use the same resource enforcement.
ANCILLARY_LIMITS = {
    "quality-p0": (90, 2 * 1024**3, 256, 32),
    "docs-tests": (180, 2 * 1024**3, 2048, 32),
    "packaging-software": (60, 2 * 1024**3, 512, 32),
    "packaging-tet4": (60, 4 * 1024**3, 128, 32),
}


def run_ancillary(root: Path, profile: str, args: list[str], plan: dict, env: dict[str, str]) -> int:
    launch = planned_args(root, profile, args, plan)
    entry = scope_entry(root, profile, plan["reviewed_software_scope_sha256"])
    if entry["state"] != RELEASE_READY:
        raise ValueError(f"{profile}: requires a sealed release CI scope")
    if profile == "docs-packaging":
        lots = entry["partitions"]
        budgets = plan["release_partitions"]
        if set(lots) != {"packaging-software", "packaging-tet4"} or set(lots) != set(budgets):
            raise ValueError("packaging requires both independently bounded lots")
        commands = [ancillary_command(root, profile, name, [*launch[:5], "--release-partition", name,
                     *launch[5:]], budgets[name], env) for name in lots]
        results = [subprocess.run(command, cwd=root, env=env, check=False).returncode
                   for command, _ in commands]
        return next((result for result in results if result), 0)
    command, folder = ancillary_command(root, profile, profile, launch, plan, env)
    status = subprocess.run(command, cwd=root, env=env, check=False).returncode
    if profile == "quality-p0" and status == 0:
        if not (folder / ".coverage").is_file():
            raise ValueError("P0 did not produce bounded branch data")
    return status


def ancillary_command(root: Path, profile: str, name: str, launch: list[str], plan: dict,
                      env: dict[str, str]) -> tuple[list[str], Path]:
    times, memory, scratch_mib, pids = ANCILLARY_LIMITS[name]
    limits = plan["limits"]
    if (limits["seconds"] > times or limits["memory_bytes"] > memory or limits["pids"] > pids
            or set(limits) != set(FLAGS) or any(type(value) is not int or value <= 0 for value in limits.values())):
        raise ValueError(f"{profile}: exceeds the authorized resource envelope")
    check_limits(profile, limits)
    scratch, artifacts = plan["release_scratch_bytes"], plan["release_artifact_bytes"]
    if (type(scratch) is not int or type(artifacts) is not int
            or not 0 < scratch <= scratch_mib * 1024**2 or not 0 < artifacts <= MAX_RECEIPTS):
        raise ValueError(f"{profile}: invalid storage envelope")
    command = [sys.executable, "-B", str(root / "scripts" / "ci_linux_bounded_step.py")]
    for key, arg in FLAGS.items():
        command.extend((arg, str(limits[key])))
    folder = Path(env["RUNNER_TEMP"]).resolve(strict=True) / f"qf-release-{name}"
    command.extend(("--scratch-bytes", str(scratch), "--artifact-bytes", str(artifacts),
                    "--artifact-directory", str(folder), "--", sys.executable, *launch,
                    "-p", "no:cacheprovider", "--junitxml=junit.xml"))
    return command, folder
