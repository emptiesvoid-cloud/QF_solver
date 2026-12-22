"""Verify exact-source engineering admission before any scientific command."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
from pathlib import Path

from scripts.ci_verify_pr_identity import load_approved_manifest
from scripts.ci_verify_pypi_030 import ENGINEERING_WORKFLOW, REPOSITORY, SOURCE, SOURCE_TREE, reviewed_scope_digest


def git(root: Path, *args: str) -> str:
    return subprocess.check_output(["git", "--no-replace-objects", *args], cwd=root, text=True).strip()


def check_admission(governance: Path, source: Path, event: dict, manifest: dict, runtime: dict) -> dict:
    scope_digest = reviewed_scope_digest()
    workflow_ref = f"{REPOSITORY}/{ENGINEERING_WORKFLOW}@refs/heads/main"
    if (runtime.get("GITHUB_ACTIONS") != "true" or runtime.get("GITHUB_REPOSITORY") != REPOSITORY
            or runtime.get("GITHUB_EVENT_NAME") != "workflow_dispatch"
            or runtime.get("GITHUB_REF") != "refs/heads/main" or runtime.get("GITHUB_WORKFLOW_REF") != workflow_ref
            or runtime.get("GITHUB_ACTOR") != "emptiesvoid-cloud"
            or runtime.get("GITHUB_TRIGGERING_ACTOR") != "emptiesvoid-cloud"
            or event.get("inputs", {}).get("execute_engineering") != "true"
            or runtime.get("GITHUB_RUN_ATTEMPT") != "1"
            or type(manifest["run_id"]) is not int or manifest["run_id"] <= 0
            or runtime.get("GITHUB_RUN_ID") != str(manifest["run_id"])
            or manifest["run_attempt"] != 1):
        raise ValueError("engineering requires the Owner's authorized first dispatch on main")

    workflow_sha = git(governance, "rev-parse", "HEAD")
    committed = subprocess.check_output(
        ["git", "--no-replace-objects", "show", f"{workflow_sha}:{ENGINEERING_WORKFLOW}"], cwd=governance,
    )
    expected = {
        "workflow_sha": workflow_sha, "workflow_sha256": hashlib.sha256(committed).hexdigest(),
        "source_sha": SOURCE, "source_tree": SOURCE_TREE, "scope_sha256": scope_digest,
        "m2_j_operations": 0,
    }
    if (runtime.get("GITHUB_WORKFLOW_SHA") != workflow_sha or runtime.get("GITHUB_SHA") != workflow_sha
            or manifest.get("engineering") != expected):
        raise ValueError("engineering workflow, scope, or exact release source is outside the signed admission")
    if source.resolve() == governance.resolve() or Path(git(source, "rev-parse", "--show-toplevel")) != source:
        raise ValueError("engineering requires an independent source checkout")
    symbolic = subprocess.run(["git", "symbolic-ref", "-q", "HEAD"], cwd=source, capture_output=True, check=False)
    if (symbolic.returncode != 1 or git(source, "rev-parse", "HEAD") != SOURCE
            or git(source, "rev-parse", "HEAD^{tree}") != SOURCE_TREE
            or git(source, "status", "--porcelain=v1", "--untracked-files=all")):
        raise ValueError("the detached release checkout is missing, dirty, or differs from the accepted source")
    git(governance, "merge-base", "--is-ancestor", SOURCE, workflow_sha)
    return {
        "kind": "engineering_admission_only", "schema_version": 1, "repository": REPOSITORY,
        "workflow_path": ENGINEERING_WORKFLOW, "event": "workflow_dispatch", "ref": "refs/heads/main",
        "run_id": manifest["run_id"], "run_attempt": manifest["run_attempt"], **expected,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-dir", type=Path, required=True)
    args = parser.parse_args()
    try:
        governance = Path.cwd()
        # Reject the planning contract before reading any production manifest.
        reviewed_scope_digest()
        manifest = load_approved_manifest(governance)
        event = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_bytes())
        receipt = check_admission(governance, args.source_dir.resolve(strict=True), event, manifest, os.environ)
    except (OSError, KeyError, TypeError, ValueError, subprocess.SubprocessError) as error:
        parser.exit(1, f"Engineering admission refused: {error}\n")
    print(json.dumps(receipt, sort_keys=True))


if __name__ == "__main__":
    main()
