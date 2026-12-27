"""Run an explicitly reviewed software or release CI test selection."""

from __future__ import annotations

import hashlib
import json
import os
import re
import sys
import time
from pathlib import Path

SCOPE = Path(".github/ci/main-software-scope.json")
TARGETS = {
    "quality-reference": ("tests/unit", "tests/integration"),
    "docs-packaging": ("tests/integration/test_packaging.py",),
    "docs-tests": ("tests/documentation/test_docs_generation.py",),
    "quality-p0": ("tests/unit/test_traceability.py",),
}
SECONDS = {"quality-reference": 4230, "quality-p0": 90, "docs-tests": 180, "docs-packaging": 120}
NODEID = re.compile(
    r"(tests/(?:test_external_audit_031|(?:unit|integration|documentation)/(?:[A-Za-z0-9_]+/)*test_[A-Za-z0-9_]+)\.py)"
    r"(?:::[A-Za-z0-9_]+)+(?:\[[^\r\n\x00]*\])?"
)
KNOWN_CAMPAIGNS = {
    "tests/unit/test_hex8_campaign.py",
    "tests/unit/test_hex20_campaign.py",
    "tests/unit/test_discrete_multidof_campaign.py",
    "tests/integration/test_qualification_campaign.py",
}
KNOWN_FEM_NODES = {
    "tests/unit/test_public_api_contract.py::test_minimal_documented_workflow_is_executable",
    "tests/integration/test_packaging.py::test_solver_cli_module_check_mesh_and_solve_run",
}
# Owner's four exact campaign exceptions. No module-level exemption.
RELEASE_CAMPAIGN_EXCEPTIONS = frozenset({
    "tests/unit/test_hex8_campaign.py::test_hex8_internal_campaign_reports_open_external_gates",
    "tests/unit/test_hex20_campaign.py::test_hex20_internal_campaign_covers_analysis_j2_and_three_model_comparison",
    "tests/unit/test_discrete_multidof_campaign.py::test_multidof_discrete_static_modal_newmark_harmonic_pass",
    "tests/unit/test_discrete_multidof_campaign.py::test_multidof_discrete_campaign_writes_traceable_artifacts",
})
RELEASE_REGRESSION_CASES = frozenset({
    "tests/unit/test_hex20_campaign.py::test_hex20_aggregate_keeps_physical_failures_separate_from_modal_uncertainty",
    "tests/integration/test_qualification_campaign.py::test_qualification_campaign_fails_when_numeric_criterion_fails",
    "tests/integration/test_qualification_campaign.py::test_qualification_campaign_fails_when_reference_comparison_fails",
    "tests/integration/test_qualification_campaign.py::test_qualification_campaign_blocks_experimental_replacement_candidate",
    "tests/integration/test_qualification_campaign.py::test_qualification_campaign_blocks_candidate_without_independent_reference",
})


def approved_main_event(manifest: dict) -> bool:
    """Select the main routes after the caller has authenticated the exact run."""
    return (
        (manifest["event"] == "pull_request" and manifest.get("base_ref", "main") == "main")
        or (manifest["event"] == "push" and manifest["ref"] == "refs/heads/main")
    )


def automatic_main_profile(profile: str, manifest: dict) -> bool:
    return profile in SECONDS and approved_main_event(manifest)


def scope_entry(root: Path, profile: str, expected_digest: str) -> dict:
    raw = (root / SCOPE).read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected_digest:
        raise ValueError("main software scope differs from the approved digest")
    return validate_scope_entry(root, profile, json.loads(raw))


def validate_scope_entry(root: Path, profile: str, scope: dict) -> dict:
    """Check every rule and selected module of an authenticated catalogue."""
    entry = scope["profiles"][profile]
    schema = scope.get("schema")
    release = schema == "qf-main-release-scope-v1"
    if release:
        if entry.get("state") != "REVIEWED_RELEASE_CI" or entry.get("mechanical_accounting") != "PARTIAL":
            raise ValueError(f"{profile} requires a sealed release CI scope with explicit accounting limits")
    elif (schema != "qf-main-software-scope-v1" or entry.get("state") != "REVIEWED_SOFTWARE_ONLY"
          or type(entry.get("fem_operations")) is not int or entry["fem_operations"] != 0):
        raise ValueError(f"{profile} requires a reviewed software scope or a sealed release scope")
    if not isinstance(entry["review"], str) or not entry["review"].strip():
        raise ValueError("the scope must identify its review record")
    nodes = entry["nodeids"]
    if not isinstance(nodes, list) or not nodes or not all(isinstance(node, str) for node in nodes):
        raise ValueError("the scope needs a nonempty exact node list")
    if len(set(nodes)) != len(nodes):
        raise ValueError("duplicate node in main software scope")
    paths = set()
    for node in nodes:
        match = NODEID.fullmatch(node)
        if match is None:
            raise ValueError(f"invalid nodeid: {node}")
        path = match[1]
        if path == "tests/test_external_audit_031.py" and (not release or profile != "quality-reference"):
            raise ValueError("the external audit module belongs to the release reference only")
        base_node = node.split("[", 1)[0]
        if path in KNOWN_CAMPAIGNS and (
            not release or (base_node not in RELEASE_REGRESSION_CASES and node not in RELEASE_CAMPAIGN_EXCEPTIONS)
        ):
            raise ValueError(f"campaign is outside the named authorization: {node}")
        if not release and base_node in KNOWN_FEM_NODES:
            raise ValueError(f"known mechanical execution is excluded from software-only CI: {node}")
        allowed_paths = TARGETS[profile]
        if profile == "quality-p0" and release:
            allowed_paths = (*allowed_paths, "tests/unit/test_release_artifact_archive.py")
        if profile != "quality-reference" and (
            path not in allowed_paths or
            profile == "quality-p0" and path == "tests/unit/test_release_artifact_archive.py"
            and base_node != path + "::test_traceability_uses_only_declared_existing_alias"
        ):
            raise ValueError(f"{profile} node is outside the approved contracts")
        paths.add(path)
    if release and profile == "quality-reference" and not RELEASE_CAMPAIGN_EXCEPTIONS.issubset(nodes):
        raise ValueError("the reference selection omits an Owner-admitted campaign assertion")
    if release:
        optional = entry.get("optional_skips", {})
        if (not isinstance(optional, dict) or not set(optional) <= set(nodes)
                or not all(isinstance(reason, str) and reason for reason in optional.values())
                or set(optional) & (RELEASE_CAMPAIGN_EXCEPTIONS | KNOWN_FEM_NODES)):
            raise ValueError("optional skips must be named with frozen reasons")
        lots = entry.get("partitions")
        if lots is not None:
            if (not isinstance(lots, dict) or not lots
                    or any(not isinstance(items, list) or not items for items in lots.values())):
                raise ValueError("invalid release partitions")
            packed = [node for items in lots.values() for node in items]
            if len(packed) != len(nodes) or set(packed) != set(nodes):
                raise ValueError("partitions do not cover the sealed scope exactly once")
    if paths != set(entry["module_sha256"]):
        raise ValueError("scope must bind each selected test module")
    for path, digest in entry["module_sha256"].items():
        if hashlib.sha256((root / path).read_bytes()).hexdigest() != digest:
            raise ValueError(f"test module differs from reviewed bytes: {path}")
    return entry


def check_limits(profile: str, limits: dict) -> None:
    if (
        not 0 < limits["seconds"] <= SECONDS[profile]
        or not 0 < limits["memory_bytes"] <= 4 * 1024**3
        or not 0 < limits["pids"] <= 256
        or limits["cpu_quota_us"] > 2 * limits["cpu_period_us"]
    ):
        raise ValueError("profile exceeds proposed main software resource ceilings")


def planned_args(root: Path, profile: str, args: list[str], plan: dict) -> list[str]:
    """Keep the original pytest flags and replace broad targets after approval."""
    targets = list(TARGETS[profile])
    coverage = ["-m", "coverage", "run", "--rcfile=.coveragerc-p0"] if profile == "quality-p0" else []
    prefix = [*coverage, "-m", "pytest", *targets]
    if args[:len(prefix)] != prefix:
        raise ValueError("unexpected broad pytest invocation")
    flags = args[len(prefix):]
    if profile == "quality-reference" and not {"--cov=solveur", "--cov-branch", "--cov-fail-under=80"} <= set(flags):
        raise ValueError("reference coverage controls must remain enabled")
    digest = plan["reviewed_software_scope_sha256"]
    scope_entry(root, profile, digest)
    return ["-B", *coverage, "-m", "scripts.ci_main_reviewed_suite", profile, digest, *flags]


class PartitionEvidence:
    """Keep terminal pytest outcomes and a coverage checkpoint before the hard timeout."""

    def __init__(self, path: Path):
        self.path = path
        self.report = None
        self.checkpoint_due = 0.0
        self.duration = 0.0

    def pytest_runtest_logreport(self, report):
        if report.when == "setup":
            self.report = None
            self.duration = 0.0
        self.duration += report.duration
        if (report.failed or self.report is None
                or self.report.passed and (report.when == "call" or report.skipped)):
            self.report = report
        if report.when != "teardown":
            return

        outcome = self.report
        status = "FAIL" if outcome.failed or getattr(outcome, "wasxfail", None) and outcome.passed else (
            "SKIPPED" if outcome.skipped else "PASS"
        )
        with (self.path / "node-results.jsonl").open("a", encoding="utf-8") as log:
            row = {"nodeid": report.nodeid, "outcome": status, "seconds": self.duration}
            if outcome.skipped and isinstance(outcome.longrepr, tuple):
                row["reason"] = outcome.longrepr[2].removeprefix("Skipped: ")
            if outcome.failed:
                row["failure"] = outcome.longreprtext[:8192]
                if getattr(outcome, "qf_call_assertion", False):
                    row["call_assertion"] = True
            log.write(json.dumps(row) + "\n")

        now = time.monotonic()
        if now >= self.checkpoint_due:
            self.checkpoint_due = now + 30
            self.save_checkpoint()

    def save_checkpoint(self):
        from coverage import Coverage, CoverageData

        active = Coverage.current()
        if active is not None:
            staging = self.path / ".coverage.partial.tmp"
            staging.unlink(missing_ok=True)
            data = CoverageData(basename=str(staging))
            data.update(active.get_data())
            data.write()
            staging.replace(self.path / ".coverage.partial")


class ExactSuite:
    def __init__(self, nodes: list[str], optional_skips: dict[str, str] | None = None):
        self.expected = set(nodes)
        self.optional_skips = optional_skips or {}
        self.passed: set[str] = set()
        self.skipped: set[str] = set()
        self.unexpected_skip = False

    def pytest_collection_finish(self, session):
        import pytest

        collected = [item.nodeid for item in session.items]
        if len(collected) != len(self.expected) or set(collected) != self.expected:
            raise pytest.UsageError("collected nodeids differ from the approved list")

    def pytest_runtest_logreport(self, report):
        if report.skipped:
            self.skipped.add(report.nodeid)
            detail = report.longrepr
            expected_reason = self.optional_skips.get(report.nodeid)
            if (expected_reason is None or hasattr(report, "wasxfail")
                    or not isinstance(detail, tuple) or len(detail) != 3
                    or detail[2] != f"Skipped: {expected_reason}"):
                self.unexpected_skip = True
        if report.when == "call" and report.passed and not hasattr(report, "wasxfail"):
            self.passed.add(report.nodeid)

    def pytest_sessionfinish(self, session, exitstatus):
        if exitstatus == 0 and (
            self.unexpected_skip or self.passed & self.skipped or self.passed | self.skipped != self.expected
        ):
            session.exitstatus = 1
            print("Required software scope has skipped or incomplete cases.", file=sys.stderr)


def main() -> int:
    import pytest

    try:
        profile, digest, *flags = sys.argv[1:]
        entry = scope_entry(Path.cwd(), profile, digest)
    except (KeyError, OSError, TypeError, ValueError) as error:
        print(f"Reviewed main suite refused: {error}", file=sys.stderr)
        return 2
    nodes = entry["nodeids"]
    partitioned = flags[:1] == ["--release-partition"]
    if partitioned:
        if len(flags) < 2 or flags[1] not in entry.get("partitions", {}):
            print("Unknown release partition.", file=sys.stderr)
            return 2
        nodes = entry["partitions"][flags[1]]
        flags = flags[2:]
    plugins = [ExactSuite(nodes, entry.get("optional_skips"))]
    if profile == "quality-reference" and partitioned:
        plugins.append(PartitionEvidence(Path(os.environ["QF_RELEASE_EVIDENCE"])))
    return pytest.main([*nodes, *flags], plugins=plugins)


if __name__ == "__main__":
    raise SystemExit(main())
