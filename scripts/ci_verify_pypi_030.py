"""Verify the frozen PyPI artifacts and the required tagged-source CI evidence."""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import re
import subprocess
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

REPOSITORY = "emptiesvoid-cloud/QF_solver"
SOURCE = "593e6f339d1cc9b389c53a0d55e723ba4cd156b7"
SOURCE_TREE = "5c20d0556afb12e6458367ebaca2a6067fab78aa"
ENGINEERING_WORKFLOW = ".github/workflows/release-engineering-030.yml"
ENGINEERING_SCOPE = Path(__file__).resolve().parents[1] / ".github/release-data/0.3.0/engineering_scope.json"
RECEIPT_NAME = "engineering-030-receipt.json"
MAX_RECEIPT_BYTES = 65536
PACKAGES = {
    "qf_solver-0.3.0-py3-none-any.whl": (2219195, "5c388de1b5b6bd64c88d81d039f3ded4fe942b204b373e472ad240b4b659d5e4"),
    "qf_solver-0.3.0.tar.gz": (1775767, "94296d929b38c3de974e9ba6e3b58d34a7db142e8ce4fc6b6fdf2382c76c7f4c"),
}
REQUIRED_STEPS = {
    "Full engineering campaign": {"Full MITC4 benchmarks", "Engineering profile"},
    "Documentation evidence / ubuntu-latest": {
        "Controlled meshed benchmarks", "Regenerate controlled documentation evidence", "Documentation Markdown and PDF checks"
    },
    "WP14 recovered evidence / targeted checks": {"Run the nine previously failing evidence checks"},
}


def verify_engineering(
    run_id: int, run: dict, job_listing: dict, *, workflow_sha: str, scope_sha256: str, receipt: dict,
) -> None:
    if (
        not re.fullmatch(r"[a-f0-9]{40}", workflow_sha) or workflow_sha == SOURCE
        or not re.fullmatch(r"[a-f0-9]{64}", scope_sha256)
        or run_id <= 0 or run.get("id") != run_id or run.get("head_sha") != workflow_sha
        or run.get("head_branch") != "main" or run.get("path") != ENGINEERING_WORKFLOW
        or run.get("repository", {}).get("full_name") != REPOSITORY
        or run.get("head_repository", {}).get("full_name") != REPOSITORY
        or run.get("event") != "workflow_dispatch" or run.get("run_attempt") != 1
        or run.get("status") != "completed" or run.get("conclusion") != "success"
    ):
        raise ValueError("engineering must succeed on the exact reviewed workflow commit")
    identity = {
        "kind": "bounded_engineering_execution", "schema_version": 1, "repository": REPOSITORY,
        "workflow_path": ENGINEERING_WORKFLOW, "workflow_sha": workflow_sha, "run_id": run_id,
        "run_attempt": 1, "event": "workflow_dispatch", "ref": "refs/heads/main",
        "source_sha": SOURCE, "source_tree": SOURCE_TREE, "scope_sha256": scope_sha256,
    }
    if set(receipt) != {*identity, "jobs"} or any(receipt[key] != value for key, value in identity.items()):
        raise ValueError("engineering receipt identity or exact release checkout differs")
    job_receipts = receipt["jobs"]
    if not isinstance(job_receipts, dict) or set(job_receipts) != set(REQUIRED_STEPS):
        raise ValueError("engineering receipt must bind exactly the required jobs")
    jobs = job_listing["jobs"]
    if job_listing["total_count"] != len(jobs):
        raise ValueError("engineering job listing is incomplete")
    for name, required in REQUIRED_STEPS.items():
        matches = [job for job in jobs if job["name"] == name]
        if len(matches) != 1:
            raise ValueError(f"expected exactly one engineering job: {name}")
        job = matches[0]
        if (
            job.get("run_id") != run_id or job.get("run_attempt") != 1 or job.get("head_sha") != workflow_sha
            or job.get("status") != "completed" or job.get("conclusion") != "success"
        ):
            raise ValueError(f"engineering job did not succeed on the tagged source: {name}")
        executed = {step["name"] for step in job["steps"] if step.get("conclusion") == "success"}
        expected_steps = required | {"Verify exact release source", "Verify bounded engineering receipt"}
        if not expected_steps <= executed:
            raise ValueError(f"engineering job has missing or unexecuted required steps: {name}")
        proof = job_receipts[name]
        if (type(job.get("id")) is not int or job["id"] <= 0 or not isinstance(proof, dict)
                or set(proof) != {"job_id", "source_sha", "source_tree", "scope_sha256", "supervisors"}
                or proof["job_id"] != job["id"] or proof["source_sha"] != SOURCE
                or proof["source_tree"] != SOURCE_TREE or proof["scope_sha256"] != scope_sha256):
            raise ValueError(f"engineering receipt does not describe the exact job checkout: {name}")
        supervisors = proof["supervisors"]
        if (not isinstance(supervisors, dict) or set(supervisors) != required
                or any(result != {"exit_code": 0, "timed_out": False, "violation": None,
                                  "scratch_exhausted": False, "artifact_budget_exceeded": False,
                                  "remaining_processes": 0} for result in supervisors.values())):
            raise ValueError(f"engineering job lacks successful bounded supervisor records: {name}")


def unique_keys(pairs: list[tuple]) -> dict:
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("duplicate receipt or scope field")
    return result


def read_receipt(run_id: int) -> dict:
    name = f"qf030-engineering-receipt-{run_id}-attempt-1"
    records = api(f"actions/runs/{run_id}/artifacts?per_page=100")
    if records["total_count"] != len(records["artifacts"]):
        raise ValueError("engineering artifact listing is incomplete")
    matches = [record for record in records["artifacts"] if record["name"] == name]
    if len(matches) != 1:
        raise ValueError("expected exactly one engineering receipt artifact")
    record = matches[0]
    size = record["size_in_bytes"]
    if record.get("expired") is not False or type(size) is not int or not 0 < size <= MAX_RECEIPT_BYTES:
        raise ValueError("engineering receipt artifact is expired or oversized")
    artifact_id = record["id"]
    if type(artifact_id) is not int or artifact_id <= 0:
        raise ValueError("invalid engineering artifact identity")
    raw = subprocess.check_output(["gh", "api", f"repos/{REPOSITORY}/actions/artifacts/{artifact_id}/zip"])
    if len(raw) != size or record.get("digest") != "sha256:" + hashlib.sha256(raw).hexdigest():
        raise ValueError("engineering receipt artifact bytes differ from GitHub")
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        entries = archive.infolist()
        if (len(entries) != 1 or entries[0].filename != RECEIPT_NAME
                or entries[0].file_size > MAX_RECEIPT_BYTES
                or (entries[0].external_attr >> 16 & 0o170000) == 0o120000):
            raise ValueError("engineering artifact must contain only the metadata receipt")
        receipt = json.loads(archive.read(entries[0]), object_pairs_hook=unique_keys)
    if not isinstance(receipt, dict):
        raise ValueError("engineering receipt must be a JSON object")
    return receipt


def reviewed_scope_digest() -> str:
    raw = ENGINEERING_SCOPE.read_bytes()
    scope = json.loads(raw, object_pairs_hook=unique_keys)
    if (scope.get("state") != "OWNER_APPROVED" or scope.get("source_sha") != SOURCE
            or scope.get("source_tree") != SOURCE_TREE or type(scope.get("m2_j_operations")) is not int
            or scope["m2_j_operations"] != 0):
        raise ValueError("engineering limits and scope are awaiting an exact Owner-approved contract")
    if (type(scope.get("runs")) is not int or scope["runs"] != 1
            or type(scope.get("run_attempt")) is not int or scope["run_attempt"] != 1
            or set(scope["jobs"]) != set(REQUIRED_STEPS)):
        raise ValueError("engineering scope must bind the three required jobs and exactly one first attempt")
    limits = scope["limits"]
    if (type(limits["memory_bytes"]) is not int or not 0 < limits["memory_bytes"] <= 4 * 1024**3
            or type(limits["pids"]) is not int or not 0 < limits["pids"] <= 64
            or type(limits["cpu_quota_us"]) is not int or type(limits["cpu_period_us"]) is not int
            or not 0 < limits["cpu_quota_us"] <= 2 * limits["cpu_period_us"]
            or limits["cpu_period_us"] <= 0
            or type(limits["artifact_bytes"]) is not int or not 0 < limits["artifact_bytes"] <= 16 * 1024**2):
        raise ValueError("engineering scope exceeds the Owner resource envelope")
    total = 0
    for job, expected_steps in REQUIRED_STEPS.items():
        steps = scope["jobs"][job]
        if set(steps) != expected_steps:
            raise ValueError(f"{job} is missing the exact step scope")
        for step in steps.values():
            if (not isinstance(step.get("command"), list) or not step["command"]
                    or not all(isinstance(arg, str) and arg for arg in step["command"])
                    or not isinstance(step.get("operations"), list) or not step["operations"]
                    or not all(isinstance(node, str) and node for node in step["operations"])
                    or len(step["operations"]) != len(set(step["operations"]))
                    or type(step.get("seconds")) is not int or step["seconds"] <= 0
                    or type(step.get("scratch_bytes")) is not int or step["scratch_bytes"] <= 0):
                raise ValueError(f"{job} requires exact commands, operation identifiers, and bounded scratch and time")
            total += step["seconds"]
    if total != scope["total_workload_seconds"] or not 0 < total <= 6000:
        raise ValueError("engineering total time must equal the exact per-step ceilings")
    return hashlib.sha256(raw).hexdigest()


def verify_packages(dist: Path) -> None:
    paths = {path.name: path for path in dist.iterdir()}
    if set(paths) != set(PACKAGES):
        raise ValueError("PyPI upload directory must contain exactly the accepted wheel and sdist")
    for name, (size, digest) in PACKAGES.items():
        path = paths[name]
        if path.is_symlink() or not path.is_file() or path.stat().st_size != size:
            raise ValueError(f"unexpected file type or size: {name}")
        if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError(f"unexpected package bytes: {name}")


def require_version_absent() -> None:
    url = "https://pypi.org/pypi/qf-solver/0.3.0/json"
    try:
        with urllib.request.urlopen(url, timeout=15):
            raise ValueError("qf-solver 0.3.0 is already present on PyPI")
    except urllib.error.HTTPError as error:
        if error.code != 404 or error.geturl() != url:
            raise ValueError("could not establish absence of 0.3.0 on PyPI") from error


def api(path: str) -> dict:
    raw = subprocess.check_output(["gh", "api", f"repos/{REPOSITORY}/{path}"], encoding="utf-8")
    return json.loads(raw)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--engineering-run", type=int)
    mode.add_argument("--publish-directory", type=Path)
    parser.add_argument("--engineering-workflow-sha")
    args = parser.parse_args()
    try:
        if args.engineering_run is not None:
            run = args.engineering_run
            if run <= 0:
                raise ValueError("a positive engineering run ID is required")
            if args.engineering_workflow_sha is None:
                raise ValueError("engineering requires the exact reviewed workflow SHA")
            scope_sha256 = reviewed_scope_digest()
            verify_engineering(
                run, api(f"actions/runs/{run}"), api(f"actions/runs/{run}/attempts/1/jobs?per_page=100"),
                workflow_sha=args.engineering_workflow_sha, scope_sha256=scope_sha256, receipt=read_receipt(run),
            )
        else:
            verify_packages(args.publish_directory)
            require_version_absent()
    except (KeyError, OSError, TypeError, ValueError, subprocess.SubprocessError, zipfile.BadZipFile) as error:
        parser.exit(1, f"PyPI 0.3.0 precondition failed: {error}\n")
    print("Selected PyPI 0.3.0 precondition verified.")


if __name__ == "__main__":
    main()
