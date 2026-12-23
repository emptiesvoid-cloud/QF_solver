"""Read-only, operation-specific QF 0.3.1 release-engineering preflight."""
from __future__ import annotations

import argparse
import ast
import hashlib
import json
import math
import re
import subprocess
import sys
import tomllib
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from scripts.qf_cicd_031 import coverage_gate, identity, release_checks, snapshot, workflow_scan

INTENT = ".github/release-data/0.3.1/release-intent.json"
CATALOG = ".github/release-data/0.3.1/fast-catalog.json"
FAST = ".github/workflows/qf-031-fast.yml"
SCHEMA = ".github/release-data/0.3.1/release-snapshot.schema.json"
ALLOWED_PREFIXES = (".github/release-data/0.3.1/", "scripts/qf_cicd_031/",
                    "tests/qf_cicd_031/", "docs/ci/")
MAIN_CHECKS = {
    "docs-tests", "Documentation evidence / ubuntu-latest", "Full engineering campaign",
    "ubuntu-latest / Python 3.10", "ubuntu-latest / Python 3.13",
    "windows-latest / Python 3.10", "windows-latest / Python 3.13",
}


class PreflightError(ValueError):
    """A planned action violates an applicable contract."""


class UnknownError(ValueError):
    """A required observation could not be established."""


def remediation(reason: str) -> str:
    text = reason.lower()
    if "workflow" in text or "trigger" in text or "branch" in text:
        return "Stop; re-read the live refs, triggers and rules, then review any additional workflow with the Owner."
    if "coverage" in text or "partition" in text or "receipt" in text:
        return "Preserve the partial evidence and supply complete, identity-bound receipts; do not rerun automatically."
    if "artifact" in text or "readme" in text or "metadata" in text or "version" in text:
        return "Reconcile source, version and sealed bytes; rebuild and revalidate only under the applicable release procedure."
    if "budget" in text or "fem" in text or "attempt" in text:
        return "Stop; establish the exact scope, remaining budget and authorization before any execution."
    return "Stop and verify the missing identity, authorization or evidence before proceeding."


def git(root: Path, *args: str) -> str:
    try:
        return identity.git(root, *args)
    except identity.IdentityError as exc:
        raise UnknownError(str(exc)) from exc


def git_bytes(root: Path, *args: str) -> bytes:
    try:
        return workflow_scan._git(root, *args)
    except workflow_scan.ScanError as exc:
        raise UnknownError(str(exc)) from exc


def read_git_json(root: Path, revision: str, path: str) -> dict:
    try:
        data = json.loads(git_bytes(root, "show", f"{revision}:{path}"))
    except (ValueError, UnicodeError) as exc:
        raise PreflightError(f"invalid JSON at {path}") from exc
    if not isinstance(data, dict):
        raise PreflightError(f"JSON object required at {path}")
    return data


def check_intent(intent: dict) -> None:
    if intent.get("schema_version") != "qf-release-intent/1" or intent.get("repository") != identity.REPOSITORY:
        raise PreflightError("intent schema or repository differs")
    if intent.get("version") != "0.3.1" or intent.get("branches") != {"stable": "main", "development": identity.DEVELOPMENT}:
        raise PreflightError("obsolete version or incorrect release branches")
    fast = intent.get("fast", {})
    if fast.get("catalogue") != CATALOG or fast.get("workflow") != FAST:
        raise PreflightError("fast catalogue or workflow reference differs")
    if fast.get("job_timeout_minutes") != 10 or fast.get("attempts_max") != 1:
        raise PreflightError("fast time or attempt budget differs")
    if any(fast.get(key) != 0 for key in ("global_solver_calls", "global_assemblies", "global_factorizations")):
        raise PreflightError("fast lane must declare zero global FEM operations")
    reference = intent.get("reference", {})
    if reference.get("catalogue") != ".github/ci/main-software-scope.json":
        raise PreflightError("reference catalogue path differs from the reviewed scope")
    if reference.get("global_branch_coverage_min_percent", 0) < 80 or reference.get("p0_min_percent", 0) < 90:
        raise PreflightError("historical coverage thresholds cannot be reduced")
    if set(reference.get("p0_modules", [])) != {"solveur/core/errors.py", "solveur/verification/traceability.py"}:
        raise PreflightError("P0 module catalogue differs")
    if set(intent.get("main_required_checks", [])) != MAIN_CHECKS or intent.get("main_checks_app_id") != 15368:
        raise PreflightError("main protected check catalogue differs")
    if intent.get("scientific", {}).get("m2_j_operations") != 0:
        raise PreflightError("M2-J use is not authorized by this intent")


def _catalogue_files(root: Path, revision: str) -> set[str]:
    paths = git(root, "ls-tree", "-r", "--name-only", revision, "--",
                "scripts/qf_cicd_031", "tests/qf_cicd_031").splitlines()
    return set(paths) | {FAST, INTENT, SCHEMA, ".github/release-data/0.3.1/release-snapshot.example.json"}


def check_fast_catalogue(root: Path, revision: str) -> dict:
    catalog = read_git_json(root, revision, CATALOG)
    if catalog.get("schema_version") != "qf-fast-catalog/1":
        raise PreflightError("fast catalogue schema differs")
    files, tests = catalog.get("files"), catalog.get("tests")
    if not isinstance(files, dict) or set(files) != _catalogue_files(root, revision):
        raise PreflightError("fast catalogue does not bind the exact code inventory")
    if not isinstance(tests, list) or not tests or len(tests) != len(set(tests)):
        raise PreflightError("fast test catalogue is missing or duplicated")
    if not all(isinstance(t, str) and re.fullmatch(r"FastTests\.test_[a-z0-9_]+", t) for t in tests):
        raise PreflightError("fast test catalogue contains an unreviewed selector")
    for path, expected in files.items():
        if not isinstance(expected, str) or not re.fullmatch(r"[0-9a-f]{64}", expected):
            raise PreflightError("invalid digest in fast catalogue")
        actual = hashlib.sha256(git_bytes(root, "show", f"{revision}:{path}")).hexdigest()
        if actual != expected:
            raise PreflightError("fast code differs from catalogue: " + path)
        working = root / path
        if not working.is_file() or hashlib.sha256(working.read_bytes()).hexdigest() != expected:
            raise PreflightError("checked-out fast file differs from the committed catalogue: " + path)
        if path.endswith(".py"):
            from scripts.qf_cicd_031.fast_runner import source_guard
            source_guard(working)
    tree = ast.parse((root / "tests/qf_cicd_031/test_fast.py").read_text(encoding="utf-8-sig"))
    classes = [node for node in tree.body if isinstance(node, ast.ClassDef) and node.name == "FastTests"]
    if len(classes) != 1:
        raise PreflightError("fast test class is missing or ambiguous")
    actual_tests = {"FastTests." + node.name for node in classes[0].body
                    if isinstance(node, ast.FunctionDef) and node.name.startswith("test_")}
    if actual_tests != set(tests):
        raise PreflightError("fast test catalogue is incomplete")
    return catalog


def check_main_rules(rules: list, intent: dict) -> None:
    try:
        status = next(rule for rule in rules if rule["type"] == "required_status_checks")["parameters"]
        actual = {(entry["context"], entry.get("integration_id")) for entry in status["required_status_checks"]}
    except (StopIteration, KeyError, TypeError) as exc:
        raise UnknownError("main required checks are not readable") from exc
    expected = {(name, intent["main_checks_app_id"]) for name in intent["main_required_checks"]}
    if actual != expected or status.get("strict_required_status_checks_policy") is not True:
        raise PreflightError("main protected contexts or strictness differ from the reviewed policy")
    if not {"deletion", "non_fast_forward", "pull_request"}.issubset({rule.get("type") for rule in rules}):
        raise PreflightError("main protection rules are incomplete")
    pr = next(rule for rule in rules if rule["type"] == "pull_request").get("parameters", {})
    if pr.get("required_review_thread_resolution") is not True or pr.get("require_extra_approval_for_unattributed_changes") is not True:
        raise PreflightError("main pull-request protection differs from the reviewed policy")


def check_required_results(required: list[str], observations: list[dict], *, commit: str,
                           event: str, attempt: int, app_id: int = 15368) -> None:
    if not required or len(required) != len(set(required)):
        raise PreflightError("required check list is missing or duplicated")
    if not isinstance(observations, list) or not all(isinstance(item, dict) for item in observations):
        raise PreflightError("check observations must be objects")
    for name in required:
        matches = [row for row in observations if row.get("name") == name]
        if len(matches) != 1:
            raise UnknownError("required check is missing or ambiguous: " + name)
        item = matches[0]
        if item.get("app_id") != app_id or item.get("commit") != commit or item.get("event") != event or item.get("attempt") != attempt:
            raise PreflightError("required check identity differs: " + name)
        if item.get("conclusion") != "success" or item.get("actually_executed") is not True:
            raise PreflightError("required check did not actually execute successfully: " + name)


def check_reference_catalogue(supplied: dict, canonical: dict) -> None:
    """Require the complete versioned reference scope, including authorized omissions."""
    if not isinstance(supplied, dict) or not isinstance(canonical, dict):
        raise PreflightError("reference catalogue must be an object")
    parts = canonical.get("partitions")
    nodes = canonical.get("nodeids")
    omissions = canonical.get("optional_skips", {})
    if (not isinstance(parts, dict) or not parts or not isinstance(nodes, list) or not nodes
            or not all(isinstance(item, str) for item in nodes)):
        raise PreflightError("versioned reference catalogue is incomplete")
    if not all(isinstance(name, str) and isinstance(items, list) and items
               and all(isinstance(item, str) for item in items) for name, items in parts.items()):
        raise PreflightError("versioned reference partitions are invalid")
    flattened = [item for items in parts.values() for item in items]
    if len(flattened) != len(set(flattened)) or len(nodes) != len(set(nodes)) or set(flattened) != set(nodes):
        raise PreflightError("versioned reference catalogue does not cover its cases exactly once")
    other = supplied.get("partitions")
    if not isinstance(other, dict) or set(other) != set(parts):
        raise PreflightError("reference catalogue partition names differ from the versioned scope")
    for name, expected_nodes in parts.items():
        actual_nodes = other[name]
        if (not isinstance(actual_nodes, list) or not all(isinstance(item, str) for item in actual_nodes)
                or len(actual_nodes) != len(expected_nodes)
                or set(actual_nodes) != set(expected_nodes)):
            raise PreflightError("reference catalogue differs from the versioned scope: " + name)
    if not isinstance(omissions, dict) or supplied.get("optional_skips", {}) != omissions:
        raise PreflightError("reference catalogue omissions differ from the versioned scope")


def check_budget(budget: dict) -> dict:
    """Check additive, explicitly supplied limits, without claiming their authorization."""
    limits, used, planned = (budget.get(name) for name in ("limits", "used", "planned"))
    if not all(isinstance(item, dict) for item in (limits, used, planned)):
        raise PreflightError("budget limits, used and planned must be objects")
    if not limits or "attempts" not in limits or set(limits) != set(used) or set(limits) != set(planned):
        raise PreflightError("budget dimensions are incomplete or inconsistent")
    remaining = {}
    for name in sorted(limits):
        if not isinstance(name, str) or not re.fullmatch(r"[a-z][a-z0-9_]*", name):
            raise PreflightError("budget dimension name is invalid")
        values = (limits[name], used[name], planned[name])
        if not all(isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) and v >= 0
                   for v in values):
            raise PreflightError("budget values must be finite non-negative quantities")
        if used[name] + planned[name] > limits[name]:
            raise PreflightError("planned budget exceeds remaining limit: " + name)
        remaining[name] = limits[name] - used[name] - planned[name]
    return remaining


def gh_json(endpoint: str) -> object:
    result = subprocess.run(["gh", "api", endpoint], stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                            check=False, timeout=30)
    if result.returncode:
        raise UnknownError("GitHub policy could not be read: " + endpoint)
    try:
        return json.loads(result.stdout)
    except ValueError as exc:
        raise UnknownError("GitHub returned invalid JSON") from exc


def live_state(intent: dict, expected_base: str) -> dict:
    repo = identity.REPOSITORY
    branch = gh_json(f"repos/{repo}/branches/{identity.DEVELOPMENT}")
    if not isinstance(branch, dict) or branch.get("commit", {}).get("sha") != expected_base:
        raise PreflightError("remote development branch changed; refresh the plan")
    main = gh_json(f"repos/{repo}/branches/main")
    main_sha = main.get("commit", {}).get("sha") if isinstance(main, dict) else None
    if not isinstance(main_sha, str) or not identity.OID.fullmatch(main_sha):
        raise UnknownError("default branch commit is not readable")
    main_rules = gh_json(f"repos/{repo}/rules/branches/main")
    development_rules = gh_json(f"repos/{repo}/rules/branches/{identity.DEVELOPMENT}")
    if not isinstance(main_rules, list) or not isinstance(development_rules, list):
        raise UnknownError("effective branch rules are not readable")
    check_main_rules(main_rules, intent)
    if development_rules:
        raise PreflightError("development branch rules changed; review their effects")
    return {"development_sha": expected_base, "main_sha": main_sha, "main_protections": "verified",
            "development_effective_rules": 0}


def check_changed_paths(root: Path, base: str, candidate: str, profile: str = "infrastructure") -> list[str]:
    try:
        git(root, "merge-base", "--is-ancestor", base, candidate)
    except UnknownError as exc:
        raise PreflightError("candidate is not descended from the expected development base") from exc
    paths = git(root, "diff", "--name-only", base, candidate, "--").splitlines()
    if not paths:
        raise PreflightError("candidate has no changes")
    if ".github/ci/main-software-scope.json" in paths:
        raise PreflightError("reference catalogue changed and requires separate Owner review")
    bad = [path for path in paths if path != FAST and not path.startswith(ALLOWED_PREFIXES)]
    if profile == "infrastructure" and bad:
        raise PreflightError("candidate changes outside the infrastructure scope: " + ", ".join(bad))
    if profile not in {"infrastructure", "development"}:
        raise PreflightError("unknown development preflight profile")
    return paths


def plan(root: Path, *, base: str, candidate: str, event: str, target: str,
         pr_action: str = "opened", new_branch: bool = False, verify_live: bool = True,
         profile: str = "infrastructure") -> dict:
    if not identity.OID.fullmatch(base) or not identity.OID.fullmatch(candidate):
        raise PreflightError("exact base and candidate commit IDs are required")
    if event == "pull_request" and target != identity.DEVELOPMENT:
        raise PreflightError("development PR target is incorrect")
    if event == "push" and target in {"main", "0.3.0"}:
        raise PreflightError("protected or historical branch is outside this development plan")
    if not re.fullmatch(r"[A-Za-z0-9._/-]+", target) or ".." in target:
        raise PreflightError("target branch name is invalid")
    if git(root, "rev-parse", "HEAD") != candidate:
        raise PreflightError("candidate is not the checked-out commit")
    if git(root, "status", "--porcelain=v1", "--untracked-files=normal"):
        raise PreflightError("candidate checkout has uncommitted changes")
    changes = check_changed_paths(root, base, candidate, profile)
    intent = read_git_json(root, candidate, INTENT)
    check_intent(intent)
    catalog = check_fast_catalogue(root, candidate)
    try:
        triggering = workflow_scan.plan(workflow_scan.workflows_at(root, base),
                                         workflow_scan.workflows_at(root, candidate),
                                         event=event, target=target, pr_action=pr_action, new_branch=new_branch)
    except workflow_scan.ScanError as exc:
        raise PreflightError(str(exc)) from exc
    if not verify_live:
        raise UnknownError("live branch and protection checks were not requested")
    remote = git(root, "config", "--get", "remote.origin.url")
    if remote not in {"https://github.com/emptiesvoid-cloud/QF_solver.git", "https://github.com/emptiesvoid-cloud/QF_solver"}:
        raise PreflightError("origin is not the reviewed official repository")
    if event == "push" and new_branch and git(root, "ls-remote", "--heads", "origin", "refs/heads/" + target):
        raise PreflightError("proposed new remote branch already exists")
    live = live_state(intent, base)
    try:
        workflow_scan.inspect_default(workflow_scan.workflows_at(root, live["main_sha"]), event)
    except workflow_scan.ScanError as exc:
        raise PreflightError(str(exc)) from exc
    return {"status": "PASS", "operation": event, "profile": profile, "base": base, "candidate": candidate,
            "tree": git(root, "rev-parse", candidate + "^{tree}"), "target": target,
            "changes": changes, "workflow_plan": triggering, "live": live,
            "fast_tests": len(catalog["tests"]), "fast_budget_minutes": 10,
            "scope": "planned development event only; no scientific or publication authorization"}


def cli() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("plan", help="inspect a prospective push or PR without mutation")
    p.add_argument("--root", type=Path, default=Path.cwd())
    p.add_argument("--base", required=True)
    p.add_argument("--candidate", required=True)
    p.add_argument("--event", required=True, choices=["push", "pull_request"])
    p.add_argument("--target", required=True)
    p.add_argument("--pr-action", default="opened", choices=["opened", "synchronize", "reopened"])
    p.add_argument("--new-branch", action="store_true")
    p.add_argument("--profile", choices=["infrastructure", "development"], default="infrastructure")
    p.add_argument("--offline", action="store_true")
    s = sub.add_parser("snapshot", help="print a DRAFT snapshot from two exact commits")
    s.add_argument("--root", type=Path, default=Path.cwd())
    s.add_argument("--candidate", required=True)
    s.add_argument("--governance", required=True)
    r = sub.add_parser("release", help="inspect supplied snapshot and artifact bytes without publishing")
    r.add_argument("--root", type=Path, default=Path.cwd())
    r.add_argument("--snapshot", type=Path, required=True)
    r.add_argument("--artifact-dir", type=Path, required=True)
    r.add_argument("--readme", type=Path, required=True)
    c = sub.add_parser("coverage", help="combine supplied complete coverage receipts without running tests")
    c.add_argument("--root", type=Path, default=Path.cwd())
    c.add_argument("--bundle", type=Path, required=True)
    k = sub.add_parser("checks", help="inspect observed required check identities and outcomes")
    k.add_argument("--observations", type=Path, required=True)
    k.add_argument("--commit", required=True)
    k.add_argument("--event", required=True, choices=["push", "pull_request", "workflow_dispatch"])
    k.add_argument("--attempt", required=True, type=int)
    b = sub.add_parser("budget", help="check supplied additive budget quantities without execution")
    b.add_argument("--budget", type=Path, required=True)
    args = parser.parse_args()
    try:
        if args.command == "plan":
            output = plan(args.root.resolve(), base=args.base, candidate=args.candidate, event=args.event,
                          target=args.target, pr_action=args.pr_action, new_branch=args.new_branch,
                          verify_live=not args.offline, profile=args.profile)
        elif args.command == "snapshot":
            output = snapshot.build(args.root.resolve(), args.candidate, args.governance)
        elif args.command == "coverage":
            bundle = json.loads(args.bundle.read_text(encoding="utf-8-sig"))
            commit, tree = git(args.root, "rev-parse", "HEAD"), git(args.root, "rev-parse", "HEAD^{tree}")
            expected = bundle["expected_identity"]
            if expected.get("source_commit") != commit or expected.get("source_tree") != tree:
                raise PreflightError("coverage receipts belong to a different source commit or tree")
            if (expected.get("repository") != identity.REPOSITORY
                    or expected.get("event") not in {"pull_request", "push", "workflow_dispatch"}
                    or type(expected.get("run_id")) is not int or expected["run_id"] < 1
                    or type(expected.get("run_attempt")) is not int or expected["run_attempt"] < 1):
                raise PreflightError("coverage event, repository, run or attempt identity is invalid")
            intent = read_git_json(args.root, "HEAD", INTENT)
            check_intent(intent)
            catalogue_path = intent["reference"]["catalogue"]
            if (not isinstance(catalogue_path, str) or not catalogue_path.startswith(".github/ci/")
                    or ".." in Path(catalogue_path).parts or "\\" in catalogue_path):
                raise PreflightError("versioned reference catalogue path is invalid")
            canonical = read_git_json(args.root, "HEAD", catalogue_path)
            check_reference_catalogue(bundle["catalogue"], canonical["profiles"]["quality-reference"])
            if set(bundle["p0_modules"]) != set(intent["reference"]["p0_modules"]):
                raise PreflightError("coverage bundle omits a required P0 module")
            if Path(bundle["source_root"]).resolve() != (args.root / "src").resolve():
                raise PreflightError("coverage source root differs from the candidate source")
            if not (args.root / "src").is_dir():
                raise UnknownError("candidate source is absent from the current checkout")
            if Path(bundle["coverage_config"]).resolve() != (args.root / "pyproject.toml").resolve():
                raise PreflightError("coverage config differs from candidate configuration")
            if git(args.root, "status", "--porcelain=v1", "--", "src", "pyproject.toml"):
                raise PreflightError("coverage source or configuration is not clean")
            details = coverage_gate.combine_and_check(
                bundle["catalogue"], bundle["receipts"], expected, Path(bundle["evidence_root"]),
                Path(bundle["source_root"]), bundle["source_inventory"], bundle["p0_modules"],
                Path(bundle["coverage_config"]), global_min=bundle.get("global_min", 80),
                p0_min=bundle.get("p0_min", 90))
            output = {"status": "UNKNOWN", "coverage": details,
                      "reason": "receipt producer authenticity and scientific authorization remain separate"}
        elif args.command == "checks":
            observed = json.loads(args.observations.read_text(encoding="utf-8-sig"))
            if not isinstance(observed, list) or not identity.OID.fullmatch(args.commit) or args.attempt < 1:
                raise PreflightError("invalid check observation or event identity")
            check_required_results(sorted(MAIN_CHECKS), observed, commit=args.commit,
                                   event=args.event, attempt=args.attempt)
            output = {"status": "UNKNOWN", "reason": "supplied check observations require independent GitHub verification"}
        elif args.command == "budget":
            budget = json.loads(args.budget.read_text(encoding="utf-8-sig"))
            remaining = check_budget(budget)
            output = {"status": "UNKNOWN", "remaining": remaining,
                      "reason": "budget source, units, measurement and Owner authorization require independent verification"}
        else:
            proposed = json.loads(args.snapshot.read_text(encoding="utf-8-sig"))
            schema = json.loads((args.root / SCHEMA).read_text(encoding="utf-8-sig"))
            commit, tree = git(args.root, "rev-parse", "HEAD"), git(args.root, "rev-parse", "HEAD^{tree}")
            if args.readme.resolve() != (args.root / "README.md").resolve():
                raise PreflightError("README does not belong to the candidate checkout")
            if args.readme.read_bytes() != git_bytes(args.root, "show", "HEAD:README.md"):
                raise PreflightError("README differs from the candidate commit")
            release_checks.validate_snapshot(proposed, schema, expected_version="0.3.1",
                                             expected_commit=commit, expected_tree=tree)
            project = tomllib.loads(git_bytes(args.root, "show", "HEAD:pyproject.toml").decode("utf-8"))
            if project.get("project", {}).get("version") != proposed["version"]:
                raise PreflightError("candidate project metadata version differs from release intent")
            if proposed["phase"] != "PREPUBLICATION":
                raise UnknownError("snapshot is not at prepublication phase")
            details = release_checks.check_artifacts(proposed, args.artifact_dir, args.readme)
            output = {"status": "UNKNOWN", "artifacts": details,
                      "reason": "public state, receipt authenticity and Owner authorization must be verified separately"}
        print(json.dumps(output, ensure_ascii=False, indent=2))
        return 0 if output.get("status", "PASS") == "PASS" else 3
    except UnknownError as exc:
        print(json.dumps({"status": "UNKNOWN", "reason": str(exc), "action": remediation(str(exc))}, ensure_ascii=False))
        return 3
    except (PreflightError, workflow_scan.ScanError, release_checks.ReleaseError, snapshot.SnapshotError,
            coverage_gate.EvidenceError, KeyError, ValueError, OSError, subprocess.SubprocessError) as exc:
        print(json.dumps({"status": "FAIL", "reason": str(exc), "action": remediation(str(exc))}, ensure_ascii=False))
        return 2


if __name__ == "__main__":
    raise SystemExit(cli())
