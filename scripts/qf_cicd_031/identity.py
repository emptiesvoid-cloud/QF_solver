"""Verify the GitHub identity of the bounded 0.3.1 development CI event.

This is a non-secret development guard; it does not replace authenticated
release/scientific manifests or authorize a merge, an FEM run, or publication.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
from pathlib import Path

REPOSITORY = "emptiesvoid-cloud/QF_solver"
DEVELOPMENT = "working_0.3.1"
OID = re.compile(r"^(?:[0-9a-f]{40}|[0-9a-f]{64})$")


class IdentityError(ValueError):
    """The event cannot be admitted."""


def git(root: Path, *args: str) -> str:
    result = subprocess.run(
        ["git", "-C", str(root), *args],
        text=True,
        encoding="utf-8",
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=False,
        timeout=30,
    )
    if result.returncode:
        raise IdentityError("Git object not available: " + " ".join(args))
    return result.stdout.strip()


def validate_event(
    payload: dict,
    runtime: dict,
    *,
    head: str,
    tree: str,
    parents: list[str],
    repository: str = REPOSITORY,
    development: str = DEVELOPMENT,
) -> dict:
    if not all(isinstance(value, str) and OID.fullmatch(value) for value in (head, tree)):
        raise IdentityError("executed commit or tree is invalid")
    if runtime.get("repository") != repository or payload.get("repository", {}).get("full_name") != repository:
        raise IdentityError("repository mismatch")
    if runtime.get("sha") != head:
        raise IdentityError("runtime SHA differs from checkout")
    if str(runtime.get("attempt")) != "1":
        raise IdentityError("only attempt 1 is admitted; a retry needs a new decision")
    if not str(runtime.get("run_id", "")).isdigit() or int(runtime["run_id"]) <= 0:
        raise IdentityError("run_id missing")
    event = runtime.get("event")
    if event == "pull_request":
        pr = payload.get("pull_request", {})
        base, branch_head = pr.get("base", {}), pr.get("head", {})
        number = payload.get("number")
        if type(number) is not int or number <= 0 or pr.get("number") != number:
            raise IdentityError("PR number mismatch")
        if payload.get("action") not in {"opened", "synchronize", "reopened"}:
            raise IdentityError("PR action not admitted")
        if base.get("ref") != development:
            raise IdentityError("PR base branch not admitted")
        if base.get("repo", {}).get("full_name") != repository or branch_head.get("repo", {}).get("full_name") != repository:
            raise IdentityError("only same-repository PRs are admitted")
        if runtime.get("ref") != f"refs/pull/{number}/merge":
            raise IdentityError("PR merge ref mismatch")
        expected = [base.get("sha"), branch_head.get("sha")]
        if not all(isinstance(item, str) and OID.fullmatch(item) for item in expected) or parents != expected:
            raise IdentityError("PR synthetic commit parents differ from event base/head")
        return {"event": event, "pr": number, "base": expected[0], "head": expected[1],
                "executed": head, "tree": tree, "parents": parents, "attempt": 1,
                "run_id": int(runtime["run_id"]), "ref": runtime["ref"]}
    if event == "push":
        before, after = payload.get("before"), payload.get("after")
        if payload.get("ref") != f"refs/heads/{development}" or runtime.get("ref") != payload.get("ref"):
            raise IdentityError("push branch not admitted")
        if not isinstance(before, str) or not OID.fullmatch(before) or set(before) == {"0"}:
            raise IdentityError("push before identity missing")
        if after != head or not parents or parents[0] != before:
            raise IdentityError("push after or first parent differs from event")
        return {"event": event, "before": before, "after": after, "executed": head,
                "tree": tree, "parents": parents, "attempt": 1,
                "run_id": int(runtime["run_id"]), "ref": runtime["ref"]}
    raise IdentityError("event not admitted")


def current_identity(root: Path, environ: dict[str, str] | None = None) -> dict:
    environ = os.environ if environ is None else environ
    event_path = environ.get("GITHUB_EVENT_PATH")
    if not event_path:
        raise IdentityError("GITHUB_EVENT_PATH missing")
    payload = json.loads(Path(event_path).read_text(encoding="utf-8"))
    runtime = {"repository": environ.get("GITHUB_REPOSITORY"), "sha": environ.get("GITHUB_SHA"),
               "attempt": environ.get("GITHUB_RUN_ATTEMPT"), "run_id": environ.get("GITHUB_RUN_ID"),
               "event": environ.get("GITHUB_EVENT_NAME"), "ref": environ.get("GITHUB_REF")}
    head = git(root, "rev-parse", "HEAD")
    tree = git(root, "rev-parse", "HEAD^{tree}")
    parents = git(root, "show", "-s", "--format=%P", "HEAD").split()
    return validate_event(payload, runtime, head=head, tree=tree, parents=parents)
