"""GitHub origin checks for one separately authorized complement."""
from __future__ import annotations

from datetime import datetime, timezone
import os
from pathlib import Path
import re
import subprocess

from ci_031_r6_contract import OWNER, REPOSITORY, ROOT, canonical, clean, digest, equal, git, require, rev
from ci_verify_pr_identity import authenticate_manifest
from qf_cicd_release.complement import (
    COMMIT, PRODUCER, SCHEMA, SCOPE, WORKFLOW, check_window, request_path,
)
from qf_cicd_release.contract import decode

CONTRIBUTOR = "qf-solver-pr-emptiesvoid[bot]"
REPOSITORY_ID = 1329797607
OWNER_ID = 284553195


def owner(user):
    return user["login"] == OWNER and user["id"] == OWNER_ID and user["type"] == "User"


def validate_delta(governance, science, base):
    require(COMMIT.fullmatch(science) and COMMIT.fullmatch(base), "invalid revision")
    git(governance, "merge-base", "--is-ancestor", science, base)
    delta = git(governance, "diff", "--no-renames", "--name-only", "-z", science, base).decode()
    names = set(delta.rstrip("\0").split("\0")) if delta else set()
    require(names <= PRODUCER, "changes outside the complement producer")
    for path in PRODUCER:
        require(git(governance, "ls-tree", base, "--", path).startswith(b"100644 blob ")
                and (governance / path).read_bytes() == git(governance, "show", base+":"+path),
                "producer input changed")
    return sorted(names)


def checkout(governance, version, base, head, merge):
    require(all(COMMIT.fullmatch(x) for x in (base, head, merge))
            and rev(governance, "HEAD") == merge, "checkout identity")
    equal(git(governance, "show", "-s", "--format=%P", merge).decode().split(), [base, head], "merge parents")
    equal(git(governance, "show", "-s", "--format=%P", head).decode().split(), [base], "data parent")
    path = request_path(version)
    equal(git(governance, "diff", "--name-status", "--no-renames", base, merge).decode().splitlines(),
          ["A\t" + path], "expected one data-only addition")
    require(git(governance, "ls-tree", head, "--", path).startswith(b"100644 blob ")
            and rev(governance, merge+"^{tree}") == rev(governance, head+"^{tree}"), "request tree")
    clean(governance)


# Historical audits can predate the published ancestry. Never fetch a ref
# supplied by a PR, a receipt or a test. Keep these pins in the reviewed producer.
WP04F_COMMIT = "70e1bf953c8e6f37b8070e78ca97e58b21499291"
WP04F_TREE = "bada96e690bfede36bec9fa6dfae61038be92d29"
WP04F_AUDIT = "qualification/0_2_9/wp04f/wp04_final_closure_audit.json"
WP04F_SHA256 = "3bb1bbf9e0e0d9252bec3bc28d64174546484a913c19b7d926aafa61620c7533"


def ensure_history(root, commit, tree):
    """Restore a reviewed detached object without changing refs or checking it out."""
    require((commit, tree) == (WP04F_COMMIT, WP04F_TREE), "unreviewed historical pin")
    args = ["git", "--no-replace-objects"]
    exists = subprocess.run([*args, "cat-file", "-e", commit+"^{commit}"], cwd=root,
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
    if exists.returncode:
        # Use the public canonical repository only. No persisted checkout credentials.
        subprocess.run([*args, "-c", "credential.helper=", "-c", "http.extraHeader=", "fetch",
                        "--no-tags", "--no-write-fetch-head", "--no-recurse-submodules",
                        "--no-auto-maintenance", "https://github.com/"+REPOSITORY+".git", commit],
                       cwd=root, env={**os.environ, "GIT_TERMINAL_PROMPT": "0"}, timeout=120,
                       stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
    require(rev(root, commit+"^{commit}") == commit and rev(root, commit+"^{tree}") == tree,
            "historical identity mismatch")


def check_wp04f(root):
    raw = (root / WP04F_AUDIT).read_bytes()
    require(digest(raw) == WP04F_SHA256, "historical audit changed")
    audit = decode(raw)
    require(audit["audit_sha"] == WP04F_COMMIT, "unexpected historical revision")
    ensure_history(root, WP04F_COMMIT, WP04F_TREE)
    prefix = WP04F_COMMIT+":"
    origin = audit["provenance"]["original_failure_preservation"]
    expected = {item["path"]: item["git_blob_sha"] for item in audit["source_audit"]["source_files"]}
    expected["qualification/0_2_9/wp04_c_tet4_structural_summary.json"] = origin["summary_git_blob_at_audit_sha"]
    for path, blob in expected.items():
        require(rev(root, prefix+path) == blob, "historical blob mismatch")
        git(root, "cat-file", "-e", blob+"^{blob}")
    paths = set(audit["source_audit"]["evidence_record_digests"])
    entries = git(root, "ls-tree", "-r", "--name-only", "-z", WP04F_COMMIT, "--", *sorted(paths))
    # Verify the exact historical inventory, including the one originally absent payload.
    equal(sorted(paths - set(entries.decode().split("\0"))), ["qualification/0_2_9/wp04d/h3_raw.npz"],
          "historical evidence inventory")


def prepare_checkout(destination):
    event = decode(Path(os.environ["GITHUB_EVENT_PATH"]).read_bytes())
    pr = event["pull_request"]
    base, head = pr["base"]["sha"], pr["head"]["sha"]
    version = pr["base"]["ref"].removeprefix("working_")
    checkout(ROOT, version, base, head, os.environ["GITHUB_SHA"])
    path = request_path(version)
    raw = git(ROOT, "show", "HEAD:"+path)
    require(len(raw) <= 1024**2 and raw == (ROOT / path).read_bytes(), "request size or origin")
    science = decode(raw)["reference"]["source"]["commit"]
    validate_delta(ROOT, science, base)
    require(not destination.exists(), "science checkout already present")
    git(ROOT, "-c", "core.autocrlf=false", "worktree", "add", "--detach", str(destination), science)
    require(rev(destination, "HEAD") == science, "science identity")
    check_wp04f(destination)
    require(rev(destination, "HEAD") == science, "historical lookup moved science checkout")
    clean(destination)


def service_token():
    token = os.environ.pop("GH_TOKEN")
    require(bool(token), "live review unavailable")

    def get(path):
        result = subprocess.run(["gh", "api", f"repos/{REPOSITORY}/{path}"], capture_output=True,
                                env={**os.environ, "GH_TOKEN": token}, timeout=45, check=False)
        require(result.returncode == 0, "service read failed")
        return decode(result.stdout)
    return get


def check_pr(pr, number, version, base, head, merge):
    require(pr["number"] == number and pr["state"] == "open" and pr["draft"] is False
            and pr["user"]["login"] == CONTRIBUTOR and pr["user"]["type"] == "Bot"
            and pr["merge_commit_sha"] == merge, "stale or unreviewable PR")
    for side, branch, revision in (("base", "working_"+version, base), ("head", "release/complement-"+version, head)):
        row = pr[side]
        require(row["repo"]["full_name"] == REPOSITORY and row["repo"]["id"] == REPOSITORY_ID
                and row["ref"] == branch and row["sha"] == revision, "pull request origin")


def live(get, identity, now):
    number = identity["pr"]
    check_pr(get(f"pulls/{number}"), number, identity["version"], identity["base"],
             identity["head"], identity["sha"])
    reviews = get(f"pulls/{number}/reviews?per_page=100")
    events = get(f"issues/{number}/events?per_page=100")
    require(len(reviews) < 100 and len(events) < 100, "truncated review history")
    decisions = [r for r in reviews if owner(r["user"]) and
                 r["state"] in {"APPROVED", "DISMISSED", "CHANGES_REQUESTED"}]
    ready = [i for i in events if i["event"] in {"ready_for_review", "convert_to_draft"}]
    require(decisions and decisions[-1]["state"] == "APPROVED"
            and decisions[-1]["commit_id"] == identity["head"]
            and len(ready) == 1 and ready[0]["event"] == "ready_for_review" and owner(ready[0]["actor"]),
            "missing approval or ambiguous ready event")
    run = get(f"actions/runs/{identity['run_id']}")
    require(run["id"] == identity["run_id"] and run["run_attempt"] == 1
            and run["head_sha"] == identity["head"] and run["path"] == WORKFLOW
            and run["event"] == "pull_request" and run["status"] == "in_progress"
            and run["repository"]["full_name"] == run["head_repository"]["full_name"] == REPOSITORY
            and run["repository"]["id"] == run["head_repository"]["id"] == REPOSITORY_ID
            and run["head_branch"] == "release/complement-"+identity["version"]
            and [item["number"] for item in run["pull_requests"]] == [number]
            and owner(run["actor"]) and owner(run["triggering_actor"]), "wrong run")
    submitted, stamp, created = (datetime.fromisoformat(x.replace("Z", "+00:00"))
                                 for x in (decisions[-1]["submitted_at"], ready[0]["created_at"], run["created_at"]))
    check_window(identity["window"], submitted)
    check_window(identity["window"], now)
    require(submitted <= stamp <= created <= now and (created - stamp).total_seconds() <= 300, "event chronology")
    return {"review": decisions[-1]["id"], "ready": ready[0]["id"]}


def identify(plan, request_digest, event, env, get, now, governance=ROOT):
    pr, number = event["pull_request"], event["number"]
    base, head, merge = pr["base"]["sha"], pr["head"]["sha"], env["GITHUB_SHA"]
    require(type(number) is int and number > 0 and event["action"] == "ready_for_review"
            and owner(event["sender"]) and event["repository"]["id"] == REPOSITORY_ID
            and event["repository"]["full_name"] == REPOSITORY, "wrong event")
    check_pr(pr, number, plan["version"], base, head, merge)
    ref = f"refs/pull/{number}/merge"
    require(env["GITHUB_ACTIONS"] == "true" and env["GITHUB_EVENT_NAME"] == "pull_request"
            and env["GITHUB_RUN_ATTEMPT"] == "1" and env["GITHUB_REPOSITORY"] == REPOSITORY
            and env["GITHUB_ACTOR"] == env["GITHUB_TRIGGERING_ACTOR"] == OWNER
            and env["GITHUB_WORKFLOW_SHA"] == merge and env["GITHUB_REF"] == ref
            and env["GITHUB_WORKFLOW_REF"] == f"{REPOSITORY}/{WORKFLOW}@{ref}"
            and re.fullmatch("[1-9][0-9]*", env["GITHUB_RUN_ID"]), "runtime mismatch")
    checkout(governance, plan["version"], base, head, merge)
    changed = validate_delta(governance, plan["source"]["commit"], base)
    identity = dict(schema=SCHEMA, scope=SCOPE, repository=REPOSITORY, workflow=WORKFLOW, pr=number,
                    base=base, head=head, sha=merge, tree=rev(governance, merge+"^{tree}"),
                    version=plan["version"], source=plan["source"], request_sha256=request_digest,
                    plan_sha256=digest(canonical(plan)), mandate_sha256=plan["reviewed_sha256"]["mandate"],
                    reference_receipt=plan["reference"]["receipt_sha256"], delta=changed,
                    run_id=int(env["GITHUB_RUN_ID"]), run_attempt=1, window=plan["window"], m2j_credits=0)
    return {**identity, **live(get, identity, now)}


def authenticated(values, identity):
    raw, secret, signature = values
    signed = authenticate_manifest(raw, secret, signature)
    require(raw == canonical(signed), "manifest encoding")
    equal(signed, identity, "signature for a different event")
    return digest(raw)


def utc():
    return datetime.now(timezone.utc)
