"""0.3.1 production gate. No credential handling for the upload and no build step."""
from __future__ import annotations

import email.parser
import itertools
import json
import os
from pathlib import Path
import re
import shutil
import sys
import tarfile
import urllib.error
import urllib.request
import zipfile

from ci_031_checks import (DOCUMENTATION, ENGINEERING, WP14, artifact, check_reference, get, verify_extended)
from ci_031_contract import (OWNER, PIN, REPOSITORY, ROOT, SCIENCE, TESTS, contract, equal, git,
                             require, rev, sha)
from ci_031_convergence import PUBLISH, profile, transfer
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
    sealed = contract()["sealed"]
    assets = sealed["assets"]
    cells(profile(), assets)
    require(not folder.is_symlink() and {x.name for x in folder.iterdir()} == set(assets)
            and sealed["source_sha"] == SCIENCE, "wrong release set")
    for name, info in assets.items():
        f = folder/name
        require(f.is_file() and not f.is_symlink() and f.stat().st_size == info["bytes"] and sha(f) == info["sha256"],
                "package drift")
        if name.endswith(".whl"):
            with zipfile.ZipFile(f) as z:
                raw = z.read("qf_solver-0.3.1.dist-info/METADATA")
        else:
            with tarfile.open(f) as t:
                raw = t.extractfile("qf_solver-0.3.1/PKG-INFO").read()
        metadata = email.parser.BytesParser().parsebytes(raw)
        require(metadata["Name"] == "qf-solver" and metadata["Version"] == "0.3.1"
                and metadata["Requires-Python"] == ">=3.10"
                and raw.replace(b"\r\n", b"\n").split(b"\n\n", 1)[1].rstrip()
                == git(ROOT, "show", SCIENCE+":README.md").rstrip(), "package metadata")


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


def readers(rid, event, head, path, names, number, base):
    run = get(f"actions/runs/{rid}")
    require(run["id"] == rid and run["head_sha"] == head and run["path"] == path and run["event"] == event
            and run["run_attempt"] == 1 and run["conclusion"] == "success"
            and run["repository"]["full_name"] == run["head_repository"]["full_name"] == REPOSITORY, "wrong readers")
    if event == "pull_request":
        require(any(r["number"] == number and r["head"]["sha"] == head and r["base"]["sha"] == base
                    for r in run["pull_requests"]), "wrong CI pull request")
    else:
        require(run["head_branch"] == "main", "wrong push")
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
    p = profile()
    plan = contract()
    equal(m["governance_delta"], transfer(head), "release tree")
    equal(m["reference"], p["reference"], "reference")
    require(m["run_attempt"] == 1 and m["sha"] == head and m["event"] == "workflow_dispatch"
            and m["tag_object"] == os.environ["EXPECTED_TAG"] and m["workflow"] == PUBLISH
            and m["publish_sha256"] == sha(ROOT/PUBLISH) and m["source"] == m["science"] == SCIENCE
            and m["tests"] == TESTS and m["plan_sha256"] == PIN and m["install_index"] == p["install_index"]
            and m["inputs"] == p["inputs"] and m["staging"] == plan["staging"]["commit"]
            and m["decision"] == "OWNER_GO_PYPI_031" and m["archives_target"] == head
            and m["G03"] == "FAIL" and m["distribution_visa"] is True, "missing publication visa")
    base, branch = m["parents"]
    pr = get("pulls/"+str(m["pr"]))
    require(pr["number"] != 200 and pr["merged"] and pr["merge_commit_sha"] == head
            and pr["head"]["sha"] == branch and pr["base"]["ref"] == "main"
            and rev(ROOT, branch+"^{tree}") == rev(ROOT, head+"^{tree}"), "merge differs")
    for event, commit in (("pull_request", branch), ("push", head)):
        for path, names in (("quality", QUALITY), ("docs-tests", {"docs-tests"})):
            readers(m["readers"][event][path], event, commit, ".github/workflows/"+path+".yml", names, m["pr"], base)
    check_reference(m["reference"], m)
    verify_extended(m, ENGINEERING)
    dry = m["transport"]
    require(dry["head"] == head and dry["event"] == "workflow_dispatch" and dry["workflow"] == WORKFLOW
            and dry["name"] == f"qf031-transport-{dry['run_id']}-1", "dry run identity")
    files = artifact(dry, ["transport-031"], {"transport-031": ["Check out the exact private staging commit",
                     "Compare exact Git blobs, byte counts and SHA-256"]})
    equal(json.loads(files["transport-031.json"], object_pairs_hook=unique_keys),
          dict(status="PASS_TRANSPORT_ONLY", publish=False, run=dry["run_id"], attempt=1, workflow_sha=head,
               workflow_sha256=sha(ROOT/WORKFLOW), plan_sha256=PIN, event="workflow_dispatch",
               ref="refs/heads/main", source=plan["source"], staging=plan["staging"]), "dry receipt")


def main(action):
    head = target(os.environ)
    folder = Path(os.environ["RUNNER_TEMP"])/"qf031-upload"
    if action == "approve":
        approval(load_approved_manifest(ROOT), head)
    elif action == "stage":
        source = ROOT/"private-staging"
        verify(source, contract())
        folder.mkdir()
        for name in contract()["sealed"]["assets"]:
            shutil.copyfile(source/"qf031-sealed"/name, folder/name)
        packages(folder)
    elif action == "publish-check":
        packages(folder)
    else:
        raise ValueError("unknown mode")
    available()


if __name__ == "__main__":
    main(*sys.argv[1:])
