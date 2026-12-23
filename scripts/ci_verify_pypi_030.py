"""Verify the frozen PyPI artifacts and the required tagged-source CI evidence."""

from __future__ import annotations

import argparse
import hashlib
import io
import os
import json
import re
import subprocess
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

REPOSITORY = "emptiesvoid-cloud/QF_solver"
SOURCE = "47c6a827fd2a36cfa61e08a67bad1a954e776ca5"
SOURCE_TREE = "324b8286d2d01a15fac5da6da8f51774f988e7fb"
ENGINEERING_WORKFLOW = ".github/workflows/release-engineering-030.yml"
ENGINEERING_SCOPE = Path(__file__).resolve().parents[1] / ".github/release-data/0.3.0/engineering_scope.json"
RECEIPT_NAME = "engineering-030-receipt.json"
MAX_RECEIPT_BYTES = 65536
PACKAGES = {
    "qf_solver-0.3.0-py3-none-any.whl": (2226450, "beaf5438f9239cd80d6ac82770f54ce1867065d70da4044c967921508824e3fa"),
    "qf_solver-0.3.0.tar.gz": (1799720, "64f77db16ffe774eae621a28473fa7c1a6ebeaee2233c11245c5488908539a08"),
}
# These labels describe only the approved bounded selection. They do not
# certify the full historical engineering campaign.
SCOPE_SHA256 = "ce3fa21538e7fbb7440efeba5cc8755dc24f7f2d9281ac2f54c10a1255a3817b"
SCOPE_GROUPS = {
    "Bounded mechanical verification": {"MITC4 bounded checks": "mitc4", "TET10 bounded checks": "tet10"},
    "Bounded software verification": {
        "Compileall bounded checks": "compileall", "Documentation selected checks": "docs_selected",
        "Documentation overlay checks": "docs_overlay", "Packaging selected checks": "packaging_selected",
    },
    "WP14 recovered evidence / targeted checks": {"Run the nine previously failing evidence checks": "wp14"},
}
ENGINEERING_JOB = "Verify engineering admission only"
ADMISSION_STEPS = {
    "Check out governance commit", "Check out exact release source",
    "Verify engineering admission only", "Upload accepted local evidence receipt",
}
PUBLISH_WORKFLOW = ".github/workflows/publish-pypi-030.yml"


def canonical_json(value: object) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("ascii")


def local_evidence_approval() -> dict:
    reviewed_scope_digest()
    scope = json.loads(ENGINEERING_SCOPE.read_bytes(), object_pairs_hook=unique_keys)
    keys = ("source_sha", "source_tree", "historical_origin", "evidence", "omissions", "claims")
    index = {key: scope[key] for key in keys}
    return {
        "kind": "owner_accepts_local_evidence_index",
        "index_sha256": hashlib.sha256(canonical_json(index)).hexdigest(),
        "provenance": "LOCAL_UNATTESTED", "execution_on_github": False, "claims": "selected_checks_only",
    }


def accepted_local_receipt(workflow_sha: str, run_id: int, workflow_sha256: str) -> dict:
    """Describe acceptance of local evidence, without asserting execution or transfer."""
    return {
        "kind": "owner_accepted_local_evidence", "schema_version": 3, "repository": REPOSITORY,
        "workflow_path": ENGINEERING_WORKFLOW, "workflow_sha": workflow_sha,
        "workflow_sha256": workflow_sha256, "run_id": run_id, "run_attempt": 1,
        "event": "workflow_dispatch", "ref": "refs/heads/main", "source_sha": SOURCE,
        "source_tree": SOURCE_TREE, "scope_sha256": reviewed_scope_digest(),
        "m2_j_operations": 0, "approval_method": "AUTHENTICATED_PROJECT_MANIFEST",
        "local_evidence_approval": local_evidence_approval(),
    }


def reviewed_workflow_digest(workflow_sha: str, root: Path) -> str:
    if not isinstance(workflow_sha, str) or not re.fullmatch(r"[a-f0-9]{40}", workflow_sha):
        raise ValueError("invalid reviewed workflow SHA")
    blob = subprocess.check_output(
        ["git", "--no-replace-objects", "show", f"{workflow_sha}:{ENGINEERING_WORKFLOW}"], cwd=root,
    )
    return hashlib.sha256(blob).hexdigest()


def verify_publisher_context(runtime: dict, root: Path, workflow_sha: str) -> None:
    head = subprocess.check_output(["git", "--no-replace-objects", "rev-parse", "HEAD"], cwd=root, text=True).strip()
    if (runtime.get("GITHUB_ACTIONS") != "true" or runtime.get("GITHUB_REPOSITORY") != REPOSITORY
            or runtime.get("GITHUB_EVENT_NAME") != "workflow_dispatch"
            or runtime.get("GITHUB_REF") != "refs/heads/main" or runtime.get("GITHUB_RUN_ATTEMPT") != "1"
            or runtime.get("GITHUB_ACTOR") != "emptiesvoid-cloud"
            or runtime.get("GITHUB_TRIGGERING_ACTOR") != "emptiesvoid-cloud"
            or runtime.get("GITHUB_WORKFLOW_REF") != f"{REPOSITORY}/{PUBLISH_WORKFLOW}@refs/heads/main"
            or workflow_sha == SOURCE or not workflow_sha or workflow_sha != head
            or runtime.get("GITHUB_SHA") != head or runtime.get("GITHUB_WORKFLOW_SHA") != head):
        raise ValueError("engineering must use the same reviewed main commit as the publisher")


def verify_engineering(
    run_id: int, run: dict, job_listing: dict, *, workflow_sha: str, workflow_sha256: str,
    scope_sha256: str, receipt: dict,
) -> None:
    if (
        type(run_id) is not int or run_id <= 0
        or not isinstance(workflow_sha, str) or not re.fullmatch(r"[a-f0-9]{40}", workflow_sha)
        or workflow_sha == SOURCE or not isinstance(workflow_sha256, str)
        or not re.fullmatch(r"[a-f0-9]{64}", workflow_sha256)
        or run.get("id") != run_id or run.get("head_sha") != workflow_sha
        or run.get("head_branch") != "main" or run.get("path") != ENGINEERING_WORKFLOW
        or run.get("repository", {}).get("full_name") != REPOSITORY
        or run.get("head_repository", {}).get("full_name") != REPOSITORY
        or run.get("actor", {}).get("login") != "emptiesvoid-cloud"
        or run.get("triggering_actor", {}).get("login") != "emptiesvoid-cloud"
        or run.get("event") != "workflow_dispatch" or run.get("run_attempt") != 1
        or run.get("status") != "completed" or run.get("conclusion") != "success"
    ):
        raise ValueError("engineering must succeed on the exact reviewed workflow commit")
    if scope_sha256 != reviewed_scope_digest():
        raise ValueError("engineering scope digest differs from the reviewed bounded scope")
    expected = accepted_local_receipt(workflow_sha, run_id, workflow_sha256)
    if canonical_json(receipt) != canonical_json(expected):
        raise ValueError("engineering receipt identity or local acceptance differs")
    jobs = job_listing["jobs"]
    if job_listing["total_count"] != 1 or len(jobs) != 1:
        raise ValueError("engineering job listing is incomplete or contains unexpected jobs")
    job = jobs[0]
    if (job.get("name") != ENGINEERING_JOB or type(job.get("id")) is not int or job["id"] <= 0
            or job.get("run_id") != run_id or job.get("run_attempt") != 1 or job.get("head_sha") != workflow_sha
            or job.get("status") != "completed" or job.get("conclusion") != "success"):
        raise ValueError("engineering admission job did not succeed on the reviewed workflow")
    for name in ADMISSION_STEPS:
        matches = [step for step in job["steps"] if step.get("name") == name]
        if len(matches) != 1 or matches[0].get("conclusion") != "success":
            raise ValueError(f"engineering admission step missing or unexecuted: {name}")


def unique_keys(pairs: list[tuple]) -> dict:
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("duplicate receipt or scope field")
    return result


def read_receipt(run_id: int, workflow_sha: str) -> dict:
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
    origin = record.get("workflow_run", {})
    if origin.get("id") != run_id or origin.get("head_sha") != workflow_sha or origin.get("head_branch") != "main":
        raise ValueError("engineering receipt artifact belongs to another workflow run")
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
    if hashlib.sha256(raw).hexdigest() != SCOPE_SHA256:
        raise ValueError("engineering scope differs from the reviewed bounded contract")
    scope = json.loads(raw, object_pairs_hook=unique_keys)
    if (scope.get("schema_version") != 2 or scope.get("state") != "OWNER_APPROVED_BOUNDED"
            or scope.get("source_sha") != SOURCE or scope.get("source_tree") != SOURCE_TREE
            or type(scope.get("m2_j_operations")) is not int or scope["m2_j_operations"] != 0
            or type(scope.get("runs")) is not int or scope["runs"] != 1
            or type(scope.get("run_attempt")) is not int or scope["run_attempt"] != 1
            or scope.get("selection_groups") != SCOPE_GROUPS):
        raise ValueError("engineering scope does not match the approved bounded identity")
    limits = scope["limits"]
    if (limits != {"memory_bytes": 4 * 1024**3, "pids": 64, "cpu_quota_us": 200000,
                   "cpu_period_us": 100000, "artifact_bytes": 16 * 1024**2,
                   "max_workload_seconds": 6000, "max_cpu_seconds": 12000}):
        raise ValueError("engineering scope differs from the Owner resource envelope")
    ids = {scope_id for steps in SCOPE_GROUPS.values() for scope_id in steps.values()}
    if set(scope["evidence"]) != ids:
        raise ValueError("engineering scope lacks exact bounded evidence")
    expected_counts = {"wp14": 9, "mitc4": 13, "tet10": 8, "compileall": 1,
                       "docs_selected": 25, "docs_overlay": 4, "packaging_selected": 12}
    for scope_id, evidence in scope["evidence"].items():
        if (evidence.get("provenance") != "LOCAL_UNATTESTED"
                or evidence.get("status") not in {"PASS_LOCAL", "PASS_LOCAL_SUBSET", "PASS_LOCAL_WITH_HISTORICAL_OVERLAY"}
                or len(evidence.get("checks", [])) != expected_counts[scope_id]
                or not re.fullmatch(r"[a-f0-9]{64}", evidence.get("receipt_sha256", ""))):
            raise ValueError("engineering scope contains unreviewed local evidence")
    if (scope["proof_producer"]["state"] != "AUTHENTICATED_LOCAL_ACCEPTANCE"
            or scope["proof_producer"]["transfer_state"] != "NOT_DEMONSTRATED"
            or scope["proof_producer"]["publication_gate"] != "BOUNDED_OWNER_ACCEPTANCE_REQUIRED"
            or scope["claims"]["qualification"] != "UNCHANGED" or scope["claims"]["G03"] != "UNCLEARED"
            or scope["claims"]["HCT3"] != "EXPERIMENTAL" or scope["claims"]["MITC4D_N_D"] != "RESEARCH"):
        raise ValueError("engineering provenance or scientific limitations differ from the reviewed scope")
    return SCOPE_SHA256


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
            verify_publisher_context(os.environ, Path.cwd(), args.engineering_workflow_sha)
            scope_sha256 = reviewed_scope_digest()
            workflow_sha256 = reviewed_workflow_digest(args.engineering_workflow_sha, Path.cwd())
            verify_engineering(
                run, api(f"actions/runs/{run}"), api(f"actions/runs/{run}/attempts/1/jobs?per_page=100"),
                workflow_sha=args.engineering_workflow_sha, workflow_sha256=workflow_sha256,
                scope_sha256=scope_sha256, receipt=read_receipt(run, args.engineering_workflow_sha),
            )
        else:
            verify_packages(args.publish_directory)
            require_version_absent()
    except (KeyError, OSError, TypeError, ValueError, subprocess.SubprocessError, zipfile.BadZipFile) as error:
        parser.exit(1, f"PyPI 0.3.0 precondition failed: {error}\n")
    print("Selected PyPI 0.3.0 precondition verified.")


if __name__ == "__main__":
    main()
