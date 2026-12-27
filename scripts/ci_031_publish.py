"""0.3.1 production gate. No credential handling for the upload and no build step."""
from __future__ import annotations

import itertools
import json
import os
from pathlib import Path
import re
import shutil
import sys
import urllib.error
import urllib.request

from ci_031_checks import (DOCUMENTATION, ENGINEERING, WP14, artifact, get)
from ci_031_r6_contract import PIN
from ci_031_contract import (OWNER, REPOSITORY, ROOT, canonical, digest, equal, require, rev, sha)
from ci_031_convergence import PUBLISH
from ci_031_transport import WORKFLOW, verify
from ci_verify_pr_identity import load_approved_manifest
from ci_verify_pypi_030 import unique_keys

TAG = "v0.3.1"
QUALITY = {WP14, ENGINEERING, DOCUMENTATION} | {
    f"{system}-latest / Python {py}" for system in ("ubuntu", "windows") for py in ("3.10", "3.13")}
STEP = "Verify the event and the original results without a scientific replay"


def cells(p, assets):
    rows = p["cells"]
    expected = set(itertools.product(("Windows", "Linux"), ("3.10", "3.11", "3.12", "3.13"), ("direct", "sdist")))
    require(len(rows) == len({x["log_sha256"] for x in rows}) == 16
            and len({x["receipt_sha256"] for x in rows}) == 2
            and len({(x["os"], x["receipt_sha256"]) for x in rows}) == 2
            and {(x["os"], x["python_minor"], x["route"]) for x in rows} == expected, "installation matrix")
    for x in rows:
        require(x["status"] == "PASS" and re.fullmatch("[0-9a-f]{64}", x["log_sha256"])
                and re.fullmatch("[0-9a-f]{64}", x["receipt_sha256"])
                and x["wheel_sha256"] == assets["qf_solver-0.3.1-py3-none-any.whl"]["sha256"]
                and (x["route"] == "direct" or x["sdist_sha256"] == assets["qf_solver-0.3.1.tar.gz"]["sha256"]),
                "installation binding")


def packages(folder):
    from ci_031_candidate_packages import packages as check
    check(folder)


def available():
    url = "https://pypi.org/pypi/qf-solver/0.3.1/json"
    try:
        with urllib.request.urlopen(url, timeout=30):
            raise ValueError("version already exists")
    except urllib.error.HTTPError as error:
        require(error.code == 404 and error.url == url, "PyPI status unknown")


def target(env, fetch=get):
    head = env["GITHUB_SHA"]
    require(env["GITHUB_REPOSITORY"] == REPOSITORY and env["GITHUB_EVENT_NAME"] == "workflow_dispatch"
            and env["GITHUB_REF"] == "refs/heads/main" and env["GITHUB_RUN_ATTEMPT"] == "1"
            and env["GITHUB_ACTOR"] == env["GITHUB_TRIGGERING_ACTOR"] == OWNER
            and env["GITHUB_WORKFLOW_REF"] == f"{REPOSITORY}/{PUBLISH}@refs/heads/main"
            and env["GITHUB_WORKFLOW_SHA"] == env["EXPECTED_HEAD"] == head == rev(ROOT, "HEAD")
            and fetch("git/ref/heads/main")["object"]["sha"] == head, "not the approved main")
    obj = fetch("git/ref/tags/"+TAG)["object"]
    require(obj["type"] == "tag" and obj["sha"] == env["EXPECTED_TAG"], "annotated tag required")
    tag = fetch("git/tags/"+obj["sha"])
    require(tag["tag"] == TAG and tag["sha"] == obj["sha"] and tag["object"]["type"] == "commit"
            and tag["object"]["sha"] == head, "tag moved")
    return head


def reader_manifest(m, event, path):
    """Reconstruct exactly the input authenticated by each protected job."""
    base, branch = m["parents"]
    rid = m["readers"][event][path]
    pr = event == "pull_request"
    workflow = ".github/workflows/" + path + ".yml"
    require(type(rid) is int and rid > 0 and event in {"push", "pull_request"}
            and path in {"quality", "docs-tests"}, "reader identity")
    hashes = {p: sha(ROOT/p) for p in (".github/workflows/quality.yml", ".github/workflows/docs-tests.yml")}
    doc = dict(repository=REPOSITORY, event=event, run_id=rid, run_attempt=1,
               workflow=workflow, workflow_sha256=hashes, head=branch,
               plan_sha256=PIN, final=m["final"], parents=m["parents"])
    if pr:
        merge = m["pr_merge"]
        require(re.fullmatch(r"[a-f0-9]{40}", merge) and type(m["pr"]) is int, "reviewed merge identity")
        doc.update(base=base, base_ref="main", pr=m["pr"], ref=f"refs/pull/{m['pr']}/merge",
                   sha=merge, merge_tree=m["tree"])
    else:
        doc.update(before=base, tree=m["tree"], ref="refs/heads/main", sha=m["sha"])
    return doc


def verify_approvals(approvals, doc):
    # A single approval covering parallel jobs repeats the environment for
    # each deployment. Every entry must bind the same event and reviewer.
    comment = "Owner-authorized 0.3.1 identity " + digest(canonical(doc))
    require(isinstance(approvals, list) and approvals and all(
            a["comment"] == comment and a["state"] == "approved" and a["user"]["login"] == OWNER
            and isinstance(a["environments"], list) and a["environments"]
            and all(e["id"] == 26653248607 and e["name"] == "qf-fem-ci-approval"
                    for e in a["environments"]) for a in approvals), "missing reviewed CI identity")


def readers(doc, names):
    rid, event, path = doc["run_id"], doc["event"], doc["workflow"]
    head = doc["head"] if event == "pull_request" else doc["sha"]
    run = get(f"actions/runs/{rid}")
    require(run["id"] == rid and run["head_sha"] == head and run["path"] == path and run["event"] == event
            and run["run_attempt"] == 1 and run["conclusion"] == "success"
            and run["actor"]["login"] == run["triggering_actor"]["login"] == OWNER
            and run["repository"]["full_name"] == run["head_repository"]["full_name"] == REPOSITORY,
            "wrong readers")
    # GitHub can clear run.pull_requests once the PR is merged. Match the
    # immutable approval for its authenticated pre-merge head, base and tree.
    require(run["head_branch"] == ("working_0.3.1" if event == "pull_request" else "main"),
            "wrong branch")
    approvals = get(f"actions/runs/{rid}/approvals")
    verify_approvals(approvals, doc)
    jobs = get(f"actions/runs/{rid}/attempts/1/jobs?per_page=100")
    require(jobs["total_count"] == len(jobs["jobs"]) == len(names)
            and {j["name"] for j in jobs["jobs"]} == names, "incomplete CI")
    for job in jobs["jobs"]:
        check = get("check-runs/"+str(job["id"]))
        require(check["app"]["id"] == 15368 and check["check_suite"]["id"] == run["check_suite_id"]
                and check["head_sha"] == job["head_sha"] == head and job["run_attempt"] == 1
                and job["conclusion"] == check["conclusion"] == "success"
                and [s["conclusion"] for s in job["steps"] if s["name"] == STEP] == ["success"], "unexecuted check")


def approval(m, head):
    from ci_031_candidate_packages import SOURCE, STAGING, INSTALL_INDEX, INPUTS, verify_source
    from ci_031_final import verify_release
    verify_source(head)
    require(m["run_attempt"] == 1 and m["sha"] == head and m["event"] == "workflow_dispatch"
            and m["tag_object"] == os.environ["EXPECTED_TAG"] and m["workflow"] == PUBLISH
            and m["publish_sha256"] == sha(ROOT/PUBLISH) and m["source"] == SOURCE
            and m["install_index"] == INSTALL_INDEX and m["inputs"] == INPUTS
            and m["staging"] == STAGING["commit"] and m["decision"] == "OWNER_GO_PYPI_031"
            and m["archives_target"] == head and m["G03"] == "FAIL"
            and m["distribution_visa"] is True, "missing publication visa")
    require(len(m["parents"]) == 2, "main merge required")
    verify_release(m["final"], m["parents"][1])
    base, branch = m["parents"]
    pr = get("pulls/"+str(m["pr"]))
    require(pr["number"] != 200 and pr["merged"] and pr["merge_commit_sha"] == head
            and pr["head"]["sha"] == branch and pr["base"]["ref"] == "main"
            and pr["base"]["sha"] == base and pr["head"]["ref"] == "working_0.3.1"
            and rev(ROOT, branch+"^{tree}") == rev(ROOT, head+"^{tree}"), "merge differs")
    for event in ("pull_request", "push"):
        for path, names in (("quality", QUALITY), ("docs-tests", {"docs-tests"})):
            readers(reader_manifest(m, event, path), names)
    dry = m["transport"]
    require(dry["head"] == head and dry["event"] == "workflow_dispatch" and dry["workflow"] == WORKFLOW
            and dry["name"] == f"qf031-transport-{dry['run_id']}-1", "dry run identity")
    files = artifact(dry, ["transport-031"], {"transport-031": ["Check out the exact private staging commit",
                     "Verify the exact private bytes"]})
    equal(json.loads(files["transport-031.json"], object_pairs_hook=unique_keys),
          dict(status="PASS_TRANSPORT_ONLY", publish=False, run=dry["run_id"], attempt=1, workflow_sha=head,
               workflow_sha256=sha(ROOT/WORKFLOW), plan_sha256=PIN, event="workflow_dispatch",
               ref="refs/heads/main", source=SOURCE, staging=STAGING), "dry receipt")


def main(action):
    head = target(os.environ)
    folder = Path(os.environ["RUNNER_TEMP"])/"qf031-upload"
    if action == "approve":
        approval(load_approved_manifest(ROOT), head)
    elif action == "stage":
        source = ROOT/"private-staging"
        from ci_031_candidate_packages import STAGING, SEALED
        verify(source, dict(staging=STAGING, sealed=SEALED))
        folder.mkdir()
        for name in SEALED["assets"]:
            shutil.copyfile(source/"qf031-sealed"/name, folder/name)
        packages(folder)
    elif action == "publish-check":
        packages(folder)
    else:
        raise ValueError("unknown mode")
    available()


if __name__ == "__main__":
    main(*sys.argv[1:])
