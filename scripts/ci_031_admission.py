
"""Check the signed 0.3.1 development admission without executing test cases."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess

from ci_main_release_reference import REVIEWED_LIMITS
from ci_main_reviewed_suite import SCOPE, scope_entry
from ci_verify_pr_identity import load_approved_manifest


AUDITED_BASE = "72b87c2d4cecebfa8386ac5167546b5ebdef0877"
REPOSITORY = "emptiesvoid-cloud/QF_solver"
REF = "refs/heads/working_0.3.1"
WORKFLOWS = {
    "reference": ".github/workflows/quality.yml",
    "documentation": ".github/workflows/docs-tests.yml",
}
HISTORICAL_BUDGET_SHA256 = "0f82cbc5f53bb7b37647064dc1f6f2d4eba2f4311a87782fdf374f552bfae59b"
STAGE_SECONDS = {
    **{name: limits[0] for name, limits in REVIEWED_LIMITS.items()},
    "quality-p0": 90, "docs-tests": 180, "packaging-software": 60, "packaging-tet4": 60,
    "mkdocs-strict": 180, "wp13-linux-3.10": 900, "wp13-windows-3.10": 900,
    "wp13-windows-3.13": 900, "static-quality": 300, "audit-supplemental": 600,
}
BUDGET = {
    "stage_seconds": STAGE_SECONDS, "seconds": 8400, "max_concurrent_stages": 1,
    "attempts_per_stage": 1, "cpu_cores": 2, "pids": 64,
    "memory_bytes": 4 * 1024**3, "scratch_bytes": 2 * 1024**3,
    "retained_bytes": 432 * 1024**2, "m2j_credits": 0,
}
SHA256 = re.compile(r"[0-9a-f]{64}")


def digest(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def git(root: Path, *args: str) -> bytes:
    return subprocess.check_output(["git", "--no-replace-objects", *args], cwd=root)


def describe(root: Path, *, scope_reader=scope_entry) -> dict:
    commit = git(root, "rev-parse", "HEAD").decode("ascii").strip()
    tree = git(root, "rev-parse", "HEAD^{tree}").decode("ascii").strip()
    git(root, "merge-base", "--is-ancestor", AUDITED_BASE, commit)
    baseline = json.loads(git(root, "show", f"{AUDITED_BASE}:{SCOPE.as_posix()}"))["profiles"]
    catalogue_bytes = git(root, "show", f"{commit}:{SCOPE.as_posix()}")
    catalogue_sha256 = digest(catalogue_bytes)
    profiles = json.loads(catalogue_bytes)["profiles"]
    if set(profiles) != set(baseline) or sum(STAGE_SECONDS.values()) != BUDGET["seconds"]:
        raise ValueError("unexpected reference profiles or stage budget")

    def selection(nodes: list[str]) -> dict:
        return {"count": len(nodes), "nodeids_sha256": digest(("\n".join(sorted(nodes)) + "\n").encode())}

    inventory = {}
    for name, historical in baseline.items():
        current = scope_reader(root, name, catalogue_sha256)
        if not set(historical["nodeids"]) <= set(current["nodeids"]):
            raise ValueError(f"{name}: historical nodeid removed")
        if historical.get("optional_skips", {}) != current.get("optional_skips", {}):
            raise ValueError(f"{name}: historical omission contract changed")
        old_partitions = historical.get("partitions", {})
        new_partitions = current.get("partitions", {})
        if set(new_partitions) != set(old_partitions):
            raise ValueError(f"{name}: partition names changed")
        for part, old_nodes in old_partitions.items():
            present = set(old_nodes)
            if [node for node in new_partitions[part] if node in present] != old_nodes:
                raise ValueError(f"{name}/{part}: historical partition order or membership changed")
        inventory[name] = {
            **selection(current["nodeids"]),
            "partitions": {part: selection(nodes) for part, nodes in new_partitions.items()},
        }
    return {
        "schema": "qf-031-development-binding/1",
        "repository": REPOSITORY, "commit": commit, "tree": tree, "audited_base": AUDITED_BASE,
        "catalogue_sha256": catalogue_sha256, "selections": inventory,
        "historical_budget_sha256": HISTORICAL_BUDGET_SHA256, "proposed_budget": BUDGET,
        "coverage": {"branch_min": 80, "p0_min": 90, "p0_config_sha256":
                     digest(git(root, "show", f"{commit}:.coveragerc-p0"))},
        "source_inventory_sha256": digest(git(root, "ls-tree", "-r", "-z", commit, "--", "src")),
        "dependency_lock_sha256": digest(git(root, "show", f"{commit}:requirements/baseline-standard.txt")),
        "workflow_sha256": {path: digest(git(root, "show", f"{commit}:{path}")) for path in WORKFLOWS.values()},
    }


def verify(manifest: dict, binding: dict, component: str, workflow_ref: str) -> None:
    if (not SHA256.fullmatch(str(binding.get("historical_budget_sha256", "")))
            or binding["historical_budget_sha256"] != HISTORICAL_BUDGET_SHA256
            or binding.get("proposed_budget") != BUDGET):
        raise ValueError("unverified historical budget or stage envelope")
    if (manifest.get("repository") != REPOSITORY or manifest.get("event") != "workflow_dispatch"
            or manifest.get("ref") != REF or manifest.get("run_attempt") != 1
            or workflow_ref != f"{REPOSITORY}/{WORKFLOWS[component]}@{REF}"
            or manifest.get("component") != component or manifest.get("qf_031") != binding
            or manifest.get("sha") != binding["commit"] or manifest.get("tree") != binding["tree"]
            or manifest.get("workflow_sha256") != binding["workflow_sha256"]):
        raise ValueError("signed 0.3.1 event, component or source binding differs")
    review = manifest.get("owner_review", {})
    if (review.get("state") != "APPROVED_EXACT_DEVELOPMENT_SCOPE"
            or not SHA256.fullmatch(str(review.get("effective_mandate_sha256", "")))
            or not SHA256.fullmatch(str(review.get("zero_m2j_scope_review_sha256", "")))
            or type(review.get("m2j_credits")) is not int or review["m2j_credits"] != 0
            or type(review.get("seconds")) is not int or review["seconds"] != BUDGET["seconds"]):
        raise ValueError("signed effective mandate, time ceiling or zero-M2-J review missing")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--component", choices=WORKFLOWS)
    parser.add_argument("--receipt", type=Path)
    args = parser.parse_args()
    root = Path.cwd()
    try:
        if args.component is None:
            print(json.dumps(describe(root), indent=2))
            return 0
        if os.environ.get("GITHUB_ACTIONS") != "true" or args.receipt is None:
            raise ValueError("protected verification requires a GitHub runner and a receipt path")
        runner_temp = Path(os.environ["RUNNER_TEMP"]).resolve(strict=True)
        receipt_path = args.receipt.resolve()
        if receipt_path != runner_temp / f"qf-031-{args.component}-admission.json":
            raise ValueError("receipt path is outside the component write contract")
        manifest = load_approved_manifest(root, allow_031_dispatch=True)
        binding = describe(root)
        verify(manifest, binding, args.component, os.environ["GITHUB_WORKFLOW_REF"])
        receipt = {"state": "AUTHENTICATED_ADMISSION_PRECHECK", "component": args.component,
                   "event": manifest["event"], "run_id": manifest["run_id"],
                   "run_attempt": manifest["run_attempt"], "binding": binding,
                   "execution": "NOT_RUN", "m2j_credits_used": 0}
        with receipt_path.open("x", encoding="utf-8") as file:
            json.dump(receipt, file, indent=2)
            file.write("\n")
    except (AttributeError, KeyError, OSError, TypeError, ValueError, subprocess.CalledProcessError) as exc:
        print(f"QF 0.3.1 admission precheck refused: {exc}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
