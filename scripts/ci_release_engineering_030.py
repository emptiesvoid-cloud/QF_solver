"""Verify exact-source engineering admission before any scientific command."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
from pathlib import Path

from scripts.ci_verify_pr_identity import load_approved_manifest
from scripts.ci_verify_pypi_030 import (
    ENGINEERING_WORKFLOW,
    RECEIPT_NAME,
    REPOSITORY,
    SOURCE,
    SOURCE_TREE,
    accepted_local_receipt,
    canonical_json,
    local_evidence_approval,
    reviewed_scope_digest,
)


def git(root: Path, *args: str) -> str:
    return subprocess.check_output(["git", "--no-replace-objects", *args], cwd=root, text=True).strip()


def check_admission(governance: Path, source: Path, event: dict, manifest: dict, runtime: dict) -> dict:
    scope_digest = reviewed_scope_digest()
    workflow_ref = f"{REPOSITORY}/{ENGINEERING_WORKFLOW}@refs/heads/main"
    if (runtime.get("GITHUB_ACTIONS") != "true" or runtime.get("GITHUB_REPOSITORY") != REPOSITORY
            or runtime.get("GITHUB_EVENT_NAME") != "workflow_dispatch"
            or runtime.get("GITHUB_REF") != "refs/heads/main" or runtime.get("GITHUB_WORKFLOW_REF") != workflow_ref
            or runtime.get("GITHUB_JOB") != "identity-preflight"
            or runtime.get("GITHUB_ACTOR") != "emptiesvoid-cloud"
            or runtime.get("GITHUB_TRIGGERING_ACTOR") != "emptiesvoid-cloud"
            or event.get("inputs", {}).get("execute_engineering") != "true"
            or runtime.get("GITHUB_RUN_ATTEMPT") != "1"
            or type(manifest["run_id"]) is not int or manifest["run_id"] <= 0
            or runtime.get("GITHUB_RUN_ID") != str(manifest["run_id"])
            or manifest["run_attempt"] != 1):
        raise ValueError("engineering requires the Owner's authorized first dispatch on main")

    workflow_sha = git(governance, "rev-parse", "HEAD")
    if not re.fullmatch(r"[a-f0-9]{40}", workflow_sha) or workflow_sha == SOURCE:
        raise ValueError("engineering requires a distinct reviewed workflow commit")
    committed = subprocess.check_output(
        ["git", "--no-replace-objects", "show", f"{workflow_sha}:{ENGINEERING_WORKFLOW}"], cwd=governance,
    )
    expected = {
        "workflow_sha": workflow_sha, "workflow_sha256": hashlib.sha256(committed).hexdigest(),
        "source_sha": SOURCE, "source_tree": SOURCE_TREE, "scope_sha256": scope_digest,
        "m2_j_operations": 0, "local_evidence_approval": local_evidence_approval(),
    }
    if (runtime.get("GITHUB_WORKFLOW_SHA") != workflow_sha or runtime.get("GITHUB_SHA") != workflow_sha
            or canonical_json(manifest.get("engineering")) != canonical_json(expected)):
        raise ValueError("engineering workflow, scope, or exact release source is outside the signed admission")
    if source.resolve() == governance.resolve() or Path(git(source, "rev-parse", "--show-toplevel")) != source:
        raise ValueError("engineering requires an independent source checkout")
    symbolic = subprocess.run(["git", "symbolic-ref", "-q", "HEAD"], cwd=source, capture_output=True, check=False)
    if (symbolic.returncode != 1 or git(source, "rev-parse", "HEAD") != SOURCE
            or git(source, "rev-parse", "HEAD^{tree}") != SOURCE_TREE
            or git(source, "status", "--porcelain=v1", "--untracked-files=all")):
        raise ValueError("the detached release checkout is missing, dirty, or differs from the accepted source")
    git(governance, "merge-base", "--is-ancestor", SOURCE, workflow_sha)
    return accepted_local_receipt(workflow_sha, manifest["run_id"], expected["workflow_sha256"])


def write_receipt(path: Path, receipt: dict, runner_temp: Path) -> None:
    expected = runner_temp.resolve(strict=True) / RECEIPT_NAME
    if not runner_temp.is_dir() or path.absolute() != expected:
        raise ValueError("engineering receipt must use the fixed runner temporary path")
    with expected.open("xb") as output:
        output.write(canonical_json(receipt) + b"\n")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-dir", type=Path, required=True)
    parser.add_argument("--receipt-path", type=Path, required=True)
    args = parser.parse_args()
    try:
        governance = Path.cwd()
        # Reject the planning contract before reading any production manifest.
        reviewed_scope_digest()
        manifest = load_approved_manifest(governance)
        event = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_bytes())
        receipt = check_admission(governance, args.source_dir.resolve(strict=True), event, manifest, os.environ)
        write_receipt(args.receipt_path, receipt, Path(os.environ["RUNNER_TEMP"]))
    except (OSError, KeyError, TypeError, ValueError, subprocess.SubprocessError) as error:
        parser.exit(1, f"Engineering admission refused: {error}\n")
    print("Authenticated acceptance of the bounded local evidence index; no engineering execution was attested.")


if __name__ == "__main__":
    main()
