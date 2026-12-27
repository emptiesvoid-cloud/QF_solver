"""Conservative read-only trigger inventory for a planned development operation."""
from __future__ import annotations

import hashlib
import subprocess
from pathlib import Path

import yaml


class ScanError(ValueError):
    """A trigger or workflow cannot be established safely."""


FAST_PATH = ".github/workflows/qf-031-fast.yml"
FAST_NAME = "QF 0.3.1 bounded fast CI"
LEGACY_SYNTHETIC = ".github/workflows/pr132-ci-supervisor-synthetic.yml"
LEGACY_GUARD = (
    "github.event_name == 'pull_request' && github.event.number == 132 && "
    "github.repository == 'emptiesvoid-cloud/QF_solver' && "
    "github.event.pull_request.base.ref == 'main' && "
    "github.event.pull_request.head.ref == 'docs/post-release-0212-consistency' && "
    "github.event.pull_request.head.repo.full_name == github.repository"
)
DEFAULT_PR_TYPES = {"opened", "synchronize", "reopened"}
EXPECTED_USES = {
    "actions/checkout@11d5960a326750d5838078e36cf38b85af677262",
    "actions/setup-python@a26af69be951a213d495a4c3e4e4022e16d87065",
    "actions/upload-artifact@ea165f8d65b6e75b540449e92b4886f43607fa02",
}
EXPECTED_RUNS = {
    "python -B scripts/qf_cicd_031/fast_runner.py --identity-only",
    "python -m pip install --disable-pip-version-check --only-binary=:all: -r scripts/qf_cicd_031/requirements.txt",
    'python -B scripts/qf_cicd_031/fast_runner.py --receipt "$RUNNER_TEMP/qf-031-fast-receipt.json"',
}


class UniqueLoader(yaml.BaseLoader):
    def construct_mapping(self, node, deep=False):
        mapping = {}
        for key_node, value_node in node.value:
            key = self.construct_object(key_node, deep=deep)
            if not isinstance(key, str) or key in mapping:
                raise ScanError("duplicate or non-string YAML mapping key")
            mapping[key] = self.construct_object(value_node, deep=deep)
        return mapping


def parse_workflow(raw: bytes) -> dict:
    try:
        if len(raw) > 1024 * 1024:
            raise ScanError("workflow exceeds the inspection size limit")
        if any(isinstance(token, (yaml.tokens.AnchorToken, yaml.tokens.AliasToken, yaml.tokens.TagToken))
               for token in yaml.scan(raw)):
            raise ScanError("workflow anchors, aliases and tags need independent review")
        doc = yaml.load(raw, Loader=UniqueLoader)
    except yaml.YAMLError as exc:
        raise ScanError("workflow YAML is invalid") from exc
    if not isinstance(doc, dict) or "on" not in doc:
        raise ScanError("workflow trigger declaration missing")
    on = doc["on"]
    if isinstance(on, str):
        on = {on: None}
    elif isinstance(on, list) and all(isinstance(item, str) for item in on):
        on = {item: None for item in on}
    if not isinstance(on, dict) or not all(isinstance(k, str) for k in on):
        raise ScanError("unsupported event declaration")
    doc["on"] = on
    return doc


def _branches(config: object, branch: str) -> bool:
    if config is None or config == "":
        return True
    if not isinstance(config, dict):
        raise ScanError("unsupported trigger configuration")
    if "branches" in config and "branches-ignore" in config:
        raise ScanError("conflicting branch filters")
    for field in ("branches", "branches-ignore"):
        value = config.get(field)
        if value is None:
            continue
        patterns = [value] if isinstance(value, str) else value
        if not isinstance(patterns, list) or not all(isinstance(p, str) for p in patterns):
            raise ScanError("unsupported branch filter")
        # No partial interpretation of GitHub glob negation or slash semantics.
        if any(any(c in p for c in "*?[]!+\\") for p in patterns):
            raise ScanError("wildcard branch filter requires independent review")
        found = branch in patterns
        return found if field == "branches" else not found
    return True


def event_matches(doc: dict, event: str, branch: str, action: str | None = None) -> bool:
    on = doc["on"]
    if event not in on:
        return False
    config = on[event]
    if event in {"push", "pull_request", "pull_request_target"} and not _branches(config, branch):
        return False
    if event in {"pull_request", "pull_request_target"}:
        types = DEFAULT_PR_TYPES if not isinstance(config, dict) or "types" not in config else config["types"]
        if isinstance(types, str):
            types = [types]
        if not isinstance(types, (set, list)) or not all(isinstance(t, str) for t in types):
            raise ScanError("unsupported PR action filter")
        return action in types
    return True


def validate_fast(raw: bytes) -> None:
    doc = parse_workflow(raw)
    if doc.get("name") != FAST_NAME or doc.get("permissions") != {"contents": "read"}:
        raise ScanError("fast workflow name or permission is not the reviewed contract")
    if set(doc["on"]) != {"pull_request", "push"}:
        raise ScanError("fast workflow declares unexpected events")
    if doc["on"]["push"] != {"branches": ["working_0.3.1"]}:
        raise ScanError("fast push trigger differs from the reviewed contract")
    pr = doc["on"]["pull_request"]
    if pr != {"branches": ["working_0.3.1"], "types": ["opened", "synchronize", "reopened"]}:
        raise ScanError("fast PR trigger differs from the reviewed contract")
    jobs = doc.get("jobs")
    if not isinstance(jobs, dict) or set(jobs) != {"fast"}:
        raise ScanError("fast workflow must contain exactly one job")
    job = jobs["fast"]
    if job.get("runs-on") != "ubuntu-latest" or job.get("timeout-minutes") != "10" or "environment" in job:
        raise ScanError("fast job runner, timeout or environment differs")
    if job.get("name") != "qf-031-fast" or job.get("if") != "github.repository == 'emptiesvoid-cloud/QF_solver'":
        raise ScanError("fast job name or repository condition differs")
    if set(doc) != {"name", "on", "permissions", "concurrency", "jobs"}:
        raise ScanError("fast workflow contains unreviewed top-level settings")
    if doc.get("concurrency") != {"group": "qf-031-fast-${{ github.ref }}", "cancel-in-progress": "false"}:
        raise ScanError("fast concurrency differs")
    if set(job) - {"name", "if", "runs-on", "timeout-minutes", "steps"}:
        raise ScanError("fast job has an unreviewed execution field")
    steps = job.get("steps")
    if not isinstance(steps, list) or len(steps) != 6:
        raise ScanError("fast workflow step count differs")
    uses = [s.get("uses") for s in steps if isinstance(s, dict) and "uses" in s]
    runs = [s.get("run") for s in steps if isinstance(s, dict) and "run" in s]
    if len(uses) != 3 or set(uses) != EXPECTED_USES or len(runs) != 3 or set(runs) != EXPECTED_RUNS:
        raise ScanError("fast workflow has unreviewed actions or commands")
    if any(not isinstance(s, dict) or "env" in s or "shell" in s or ("run" in s and "uses" in s) for s in steps):
        raise ScanError("fast workflow has unreviewed execution settings")
    checkout = next(s for s in steps if s.get("uses", "").startswith("actions/checkout@"))
    settings = checkout.get("with", {})
    if settings.get("fetch-depth") != "2" or settings.get("persist-credentials") != "false":
        raise ScanError("checkout is not the reviewed sparse, credential-free configuration")
    expected_scope = {".github", "scripts/qf_cicd_031", "tests/qf_cicd_031", "docs/ci", "src"}
    if set(settings.get("sparse-checkout", "").split()) != expected_scope:
        raise ScanError("checkout sparse scope differs")
    if set(settings) != {"fetch-depth", "persist-credentials", "sparse-checkout"}:
        raise ScanError("checkout has unreviewed inputs")
    setup = next(s for s in steps if s.get("uses", "").startswith("actions/setup-python@"))
    upload = next(s for s in steps if s.get("uses", "").startswith("actions/upload-artifact@"))
    if steps[0] is not checkout or steps[1] is not setup or steps[5] is not upload:
        raise ScanError("fast actions are in an unsafe order")
    if setup.get("with") != {"python-version": "3.12"}:
        raise ScanError("Python setup differs")
    if upload.get("if") != "always()" or upload.get("with") != {
        "name": "qf-031-fast-receipt-${{ github.run_id }}-${{ github.run_attempt }}",
        "path": "${{ runner.temp }}/qf-031-fast-receipt.json", "if-no-files-found": "warn",
    }:
        raise ScanError("receipt upload differs")
    if any(set(s) - {"name", "uses", "with", "run", "if"} for s in steps):
        raise ScanError("step has unreviewed settings")
    if any("if" in s for s in steps if s is not upload):
        raise ScanError("required fast step has a conditional")
    if [s.get("run") for s in steps if "run" in s] != [
        "python -B scripts/qf_cicd_031/fast_runner.py --identity-only",
        "python -m pip install --disable-pip-version-check --only-binary=:all: -r scripts/qf_cicd_031/requirements.txt",
        'python -B scripts/qf_cicd_031/fast_runner.py --receipt "$RUNNER_TEMP/qf-031-fast-receipt.json"',
    ]:
        raise ScanError("fast steps are in an unsafe order")


def _git(root: Path, *args: str) -> bytes:
    result = subprocess.run(["git", "-C", str(root), *args], stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE, check=False, timeout=30)
    if result.returncode:
        raise ScanError("Git lookup failed: " + " ".join(args))
    return result.stdout


def workflows_at(root: Path, revision: str) -> dict[str, bytes]:
    raw = _git(root, "ls-tree", "-r", "--name-only", revision, "--", ".github/workflows")
    names = raw.decode("utf-8").splitlines()
    result = {}
    for path in names:
        if path.endswith((".yml", ".yaml")):
            result[path] = _git(root, "show", f"{revision}:{path}")
    if not result:
        raise ScanError("no workflows visible at revision")
    return result


def inspect_default(workflows: dict[str, bytes], event: str) -> None:
    """Inspect default-branch listeners, which can run from a different revision."""
    for path, raw in sorted(workflows.items()):
        doc = parse_workflow(raw)
        if event_matches(doc, "workflow_run", ""):
            raise ScanError("default-branch workflow_run chain requires review: " + path)
        if event == "push" and event_matches(doc, "create", ""):
            raise ScanError("default-branch branch-creation listener requires review: " + path)


def known_synthetic_skip(path: str, doc: dict, event: str, target: str, action: str) -> bool:
    """Only the exact historical job guard can prove a skip on the development PR."""
    jobs = doc.get("jobs")
    return (path == LEGACY_SYNTHETIC and event == "pull_request" and action == "synchronize"
            and target == "working_0.3.1" and doc.get("name") == "PR 132 synthetic CI supervisor probe"
            and isinstance(jobs, dict) and set(jobs) == {"synthetic-probe"}
            and isinstance(jobs["synthetic-probe"], dict)
            and jobs["synthetic-probe"].get("if") == LEGACY_GUARD)


def plan(base: dict[str, bytes], candidate: dict[str, bytes], *, event: str, target: str,
         pr_action: str = "opened", new_branch: bool = False) -> dict:
    if event not in {"push", "pull_request"}:
        raise ScanError("unsupported planned event")
    if FAST_PATH not in candidate:
        raise ScanError("bounded fast workflow is absent")
    validate_fast(candidate[FAST_PATH])
    for path in sorted(set(base) - {FAST_PATH}):
        if candidate.get(path) != base[path]:
            raise ScanError(f"historical workflow changed or missing: {path}")
    additions = set(candidate) - set(base)
    if additions - {FAST_PATH}:
        raise ScanError("unreviewed workflow addition: " + ", ".join(sorted(additions - {FAST_PATH})))
    triggered = []
    for path, raw in sorted(candidate.items()):
        doc = parse_workflow(raw)
        if event_matches(doc, event, target, pr_action):
            entry = {"path": path, "event": event, "name": doc.get("name", "")}
            if known_synthetic_skip(path, doc, event, target, pr_action):
                entry["expected_job"] = "SKIPPED_BY_EXACT_BASE_GUARD"
            triggered.append(entry)
        # A branch-creation event is considered even when the caller cannot prove
        # whether this push creates the branch.
        if event == "push" and event_matches(doc, "create", target):
            triggered.append({"path": path, "event": "create", "name": doc.get("name", "")})
        if event_matches(doc, "workflow_run", target):
            raise ScanError("workflow_run chain requires independent review")
    if event == "pull_request":
        for path, raw in sorted(base.items()):
            doc = parse_workflow(raw)
            if event_matches(doc, "pull_request_target", target, pr_action):
                triggered.append({"path": path, "event": "pull_request_target", "name": doc.get("name", "")})
    others = [item for item in triggered if (item["path"] != FAST_PATH or item["event"] != event)
              and item.get("expected_job") != "SKIPPED_BY_EXACT_BASE_GUARD"]
    if others:
        raise ScanError("additional workflow may trigger: " + ", ".join(x["path"] for x in others))
    expected = event == "pull_request" and target == "working_0.3.1" or event == "push" and target == "working_0.3.1"
    if expected and len([item for item in triggered if item["path"] == FAST_PATH and item["event"] == event]) != 1:
        raise ScanError("required fast workflow will not be triggered")
    return {"event": event, "target": target, "triggered": triggered,
            "fast_workflow_sha256": hashlib.sha256(candidate[FAST_PATH]).hexdigest(),
            "scope": "static event inventory only; receipt and exact event must be verified separately"}
