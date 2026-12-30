"""Verify the sealed transport and the separately approved publication event."""

import base64
import hashlib
import json
import os
import subprocess
import sys
import urllib.request
import urllib.error
import shutil
import re
from pathlib import Path


def need(test):
    if not test:
        raise ValueError("transport identity")


def git(folder, *args):
    return (
        subprocess.check_output(
            ["git", "-C", folder, "--no-replace-objects", *args], stderr=subprocess.DEVNULL, timeout=30
        )
        .strip()
        .decode()
    )


def verify(root, config, env):
    stage = config["stage"]
    expected = env["GITHUB_SHA"]
    need(
        not root.is_symlink()
        and git(root, "rev-parse", "HEAD") == stage["commit"]
        and git(root, "rev-parse", "HEAD^{tree}") == stage["tree"]
    )
    need(not git(root, "status", "--porcelain", "--ignored"))
    names = stage["files"]
    need(len(names) == 3 and set(git(root, "ls-tree", "-r", "--name-only", "HEAD").splitlines()) == set(names))
    for name, item in names.items():
        p = root / name
        need(p.resolve().is_relative_to(root.resolve()) and not p.is_symlink() and not p.parent.is_symlink())
        need(
            p.is_file()
            and p.stat().st_size == item["bytes"]
            and hashlib.sha256(p.read_bytes()).hexdigest() == item["sha256"]
        )
        need(git(root, "ls-tree", "HEAD", "--", name) == "100644 blob " + item["blob"] + "\t" + name)
        need(git(root, "hash-object", "--no-filters", name) == item["blob"])
    manifests = [root / x for x in names if x.endswith("/manifest.json")]
    need(len(manifests) == 1)
    f = manifests[0]
    m = json.loads(f.read_bytes())
    need(m["source_sha"] == config["source"] and m["source_tree"] == config["source_tree"] and len(m["assets"]) == 2)
    for k, v in m["assets"].items():
        need(Path(k).name == k and k.endswith((".whl", ".tar.gz")))
        item = names[(f.parent / k).relative_to(root).as_posix()]
        need(v == {i: item[i] for i in ("sha256", "bytes")})
    return dict(
        status="PASS_TRANSPORT_ONLY",
        publication=False,
        workflow_sha=expected,
        attempt=1,
        run=int(env["GITHUB_RUN_ID"]),
        stage=stage["commit"],
        source=config["source"],
        assets=m["assets"],
    )


BASE = Path(__file__).resolve().parents[2]
WORKFLOW = ".github/workflows/sealed-release.yml"
PLAN = ".github/release/plan.json"
REPO = "emptiesvoid-cloud/QF_solver"
OWNER = "emptiesvoid-cloud"
REF = "refs/heads/main"


def api(path):
    req = urllib.request.Request(
        "https://api.github.com/repos/" + REPO + "/" + path,
        headers={"Authorization": "Bearer " + os.environ["GH_TOKEN"]},
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        need(resp.url == req.full_url)
        return json.load(resp)


def sha(file):
    return hashlib.sha256(file.read_bytes()).hexdigest()


def assets(cfg):
    files = cfg["stage"]["files"]
    v = cfg["version"]
    need(re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", v))
    data = {
        Path(k).name: {i: x[i] for i in ("sha256", "bytes")}
        for k, x in files.items()
        if not k.endswith("/manifest.json")
    }
    need(set(data) == {f"qf_solver-{v}-py3-none-any.whl", f"qf_solver-{v}.tar.gz"})
    return data


def packages(folder, cfg):
    data = assets(cfg)
    need(not folder.is_symlink() and {p.name for p in folder.iterdir()} == set(data))
    for name, item in data.items():
        p = folder / name
        need(p.is_file() and not p.is_symlink() and p.stat().st_size == item["bytes"] and sha(p) == item["sha256"])


def convergence(base, branch, head):
    [pr] = [
        p
        for p in api(f"commits/{head}/pulls")
        if p["merge_commit_sha"] == head and p["base"]["ref"] == "main" and p["merged_at"]
    ]
    need(pr["head"]["sha"] == branch and pr["base"]["sha"] == base and pr["head"]["repo"]["full_name"] == REPO)
    reviews = api(f"pulls/{pr['number']}/reviews?per_page=100")
    need(len(reviews) < 100)
    decisions = [
        r
        for r in reviews
        if r["user"]["id"] == 284553195 and r["state"] in ("APPROVED", "CHANGES_REQUESTED", "DISMISSED")
    ]
    need(decisions and decisions[-1]["state"] == "APPROVED" and decisions[-1]["commit_id"] == branch)
    for commit, event, label in (
        (branch, "pull_request", "QF Development Gate"),
        (head, "push", "QF Integrated Identity"),
    ):
        checks = api(f"commits/{commit}/check-runs?per_page=100")
        need(checks["total_count"] == len(checks["check_runs"]))
        [gate] = [c for c in checks["check_runs"] if c["name"] == label and c["app"]["id"] == 15368]
        need(gate["head_sha"] == commit and gate["conclusion"] == "success")
        job = api(f"actions/jobs/{gate['id']}")
        run = run_ok(job["run_id"], ".github/workflows/development.yml", commit, event)
        need(run["check_suite_id"] == gate["check_suite"]["id"])
        if event == "pull_request":
            jobs = api(f"actions/runs/{run['id']}/attempts/1/jobs")
            need(any(j["name"] == "Owner admission to stable" and j["conclusion"] == "success" for j in jobs["jobs"]))


def identity(env, action, cfg):
    head = env["GITHUB_SHA"]
    need(
        env["GITHUB_REF"] == REF
        and env["GITHUB_REPOSITORY"] == REPO
        and env["GITHUB_EVENT_NAME"] == "workflow_dispatch"
    )
    need(env["GITHUB_ACTOR"] == env["GITHUB_TRIGGERING_ACTOR"] == OWNER and env["GITHUB_ACTOR_ID"] == "284553195")
    need(env["GITHUB_ACTIONS"] == "true" and env["GITHUB_RUN_ATTEMPT"] == "1" and int(env["GITHUB_RUN_ID"]) > 0)
    need(
        env["GITHUB_WORKFLOW_REF"] == REPO + "/" + WORKFLOW + "@" + REF
        and env["GITHUB_WORKFLOW_SHA"] == env["EXPECTED_HEAD"] == head
    )
    need(
        env["GITHUB_JOB"]
        == {"transport": "transport", "approve": "stage", "stage": "stage", "publish-check": "publish"}[action]
    )
    need(env["MODE"] == ("transport" if action == "transport" else "publish"))
    need(env["PRIVATE_STAGING_SHA"] == cfg["stage"]["commit"])
    need(git(BASE, "rev-parse", "HEAD") == head and not git(BASE, "diff", "HEAD", "--name-only"))
    need(api("git/ref/heads/main")["object"]["sha"] == head)
    base, branch = git(BASE, "show", "-s", "--format=%P", head).split()
    need(base == cfg["base"] and git(BASE, "show", "-s", "--format=%P", branch) == cfg["source"])
    need(git(BASE, "rev-parse", branch + "^{tree}") == git(BASE, "rev-parse", head + "^{tree}"))
    need(git(BASE, "rev-parse", cfg["source"] + "^{tree}") == cfg["source_tree"])
    need(
        set(git(BASE, "diff", "--name-only", cfg["source"], head).splitlines())
        == {WORKFLOW, PLAN, ".github/release/verify.py"}
    )
    convergence(base, branch, head)
    if action == "transport":
        need(env["EXPECTED_TAG"] == env["DRY_RUN"] == "")
        return
    tag = "v" + cfg["version"]
    obj = api("git/ref/tags/" + tag)["object"]
    need(obj["type"] == "tag" and obj["sha"] == env["EXPECTED_TAG"])
    t = api("git/tags/" + obj["sha"])
    need(t["tag"] == tag and t["object"]["type"] == "commit" and t["object"]["sha"] == head)
    need(re.fullmatch("[1-9][0-9]*", env["DRY_RUN"]))
    available(cfg)


def available(cfg):
    url = "https://pypi.org/pypi/qf-solver/" + cfg["version"] + "/json"
    try:
        with urllib.request.urlopen(url, timeout=30):
            raise ValueError("version in use")
    except urllib.error.HTTPError as error:
        need(error.code == 404 and error.url == url)
    with urllib.request.urlopen("https://pypi.org/simple/qf-solver/", timeout=30) as response:
        listing = response.read().decode()
        need("qf_solver-" in listing and all(k not in listing for k in assets(cfg)))


def run_ok(rid, workflow, head, event):
    run = api(f"actions/runs/{rid}")
    need(run["id"] == rid and run["path"] == workflow and run["event"] == event and run["run_attempt"] == 1)
    need(
        run["repository"]["full_name"] == run["head_repository"]["full_name"] == REPO
        and run["head_sha"] == head
        and run["conclusion"] == "success"
    )
    return run


def dry_receipt(env, cfg):
    rid = int(env["DRY_RUN"])
    run = run_ok(rid, WORKFLOW, env["GITHUB_SHA"], "workflow_dispatch")
    need(run["actor"]["login"] == run["triggering_actor"]["login"] == OWNER and run["head_branch"] == "main")
    jobs = api(f"actions/runs/{rid}/attempts/1/jobs?per_page=100")
    [job] = [j for j in jobs["jobs"] if j["conclusion"] == "success"]
    need(job["name"] == "transport" and jobs["total_count"] == len(jobs["jobs"]))
    need(any(s["name"] == "Verify the exact private bytes" and s["conclusion"] == "success" for s in job["steps"]))
    [artifact] = api(f"actions/runs/{rid}/artifacts")["artifacts"]
    need(artifact["name"] == f"sealed-transport-{rid}-1" and not artifact["expired"])
    receipt = Path(env["RUNNER_TEMP"]) / "dry" / "transport-only.json"
    need(
        json.loads(receipt.read_bytes())
        == dict(
            status="PASS_TRANSPORT_ONLY",
            publication=False,
            workflow_sha=env["GITHUB_SHA"],
            attempt=1,
            run=rid,
            stage=cfg["stage"]["commit"],
            source=cfg["source"],
            assets=assets(cfg),
        )
    )
    return sha(receipt)


def evidence(originals, cfg):
    need(len(originals) == 3 and len(cfg["qualification"]) == 2)

    def read(raw, digest, source):
        data = base64.b64decode(raw, validate=True)
        need(hashlib.sha256(data).hexdigest() == digest)
        obj = json.loads(data)
        need(obj["source"] == source and obj["m2j"] == 0)
        return obj

    for (rid, wf, head, digest), raw, kind, verdict in zip(
        cfg["qualification"],
        originals[:2],
        ("reference", "complement"),
        ("VERIFIED_REFERENCE_ONLY", "VERIFIED_ENGINEERING_COMPLEMENT_ONLY"),
        strict=True,
    ):
        obj = read(raw, digest, cfg["source"])
        need(obj["attempt"] == 1 and obj["run"] == rid and obj["verdict"] == verdict and obj["state"] == "ARCHIVED")
        need(obj["lease"] == "NO_LOCAL_LEASE" and obj["environment_entries"] == 0 and obj["publication"] is False)
        path = f".github/release-data/{cfg['version']}/{kind}.json"
        diff = api(f"compare/{cfg['source']}...{head}")
        need(
            diff["status"] == "ahead"
            and diff["total_commits"] == 1
            and diff["merge_base_commit"]["sha"] == cfg["source"]
        )
        [change] = diff["files"]
        need(change["filename"] == path and change["status"] == "added")
        data = api(f"contents/{path}?ref={head}")
        need(
            data["encoding"] == "base64"
            and hashlib.sha256(base64.b64decode(data["content"])).hexdigest() == obj["request"]
        )
        run_ok(rid, ".github/workflows/" + wf, head, "pull_request")
    # Keep the original installation receipt bound to its actual build commit.
    build = cfg["build_source"]
    need(git(BASE, "rev-parse", build + "^{tree}") == cfg["build_tree"])
    need(git(BASE, "merge-base", build, cfg["source"]) == build)
    if build != cfg["source"]:
        need(
            git(BASE, "diff", "--name-status", "--no-renames", build, cfg["source"])
            == "M\ttests/documentation/test_docs_generation.py"
        )
    matrix = read(originals[2], cfg["matrix"], build)
    need(matrix["selected"] == assets(cfg) and matrix["publication_authorized"] is False)
    need(len(matrix["cells"]) == 16 and all(c["status"] == "PASS" for c in matrix["cells"]))
    need(
        {(c["os"], c["python_minor"], c["route"]) for c in matrix["cells"]}
        == {
            (os_name, f"3.{minor}", route)
            for os_name in ("Linux", "Windows")
            for minor in range(10, 14)
            for route in ("direct", "sdist")
        }
    )


def approve(env, cfg):
    sys.path.insert(0, str(BASE / "scripts"))
    from ci_verify_pr_identity import authenticate_manifest

    doc = authenticate_manifest(env["VISA"].encode(), env["AUTH_SECRET"], env["SIGNATURE"])
    evidence(doc.pop("originals"), cfg)
    need(
        doc
        == dict(
            decision="OWNER_GO_PYPI",
            repository=REPO,
            version=cfg["version"],
            head=env["GITHUB_SHA"],
            tag_object=env["EXPECTED_TAG"],
            run=int(env["GITHUB_RUN_ID"]),
            attempt=1,
            plan=sha(BASE / PLAN),
            workflow=sha(BASE / WORKFLOW),
            transport_run=int(env["DRY_RUN"]),
            transport_sha256=dry_receipt(env, cfg),
            archives_verified=True,
            distribution_visa=True,
            G03="FAIL",
            zenodo=False,
            qualification=cfg["qualification"],
            matrix=cfg["matrix"],
            assets=assets(cfg),
        )
    )


def main(action):
    env = os.environ
    cfg = json.loads((BASE / PLAN).read_bytes())
    identity(env, action, cfg)
    tmp = Path(env["RUNNER_TEMP"])
    folder = tmp / "sealed-upload"
    if action == "approve":
        approve(env, cfg)
    elif action == "publish-check":
        packages(folder, cfg)
    else:
        root = BASE / "private-staging"
        result = verify(root, cfg, env)
        need(result["assets"] == assets(cfg))
        if action == "transport":
            with (tmp / "transport-only.json").open("x") as stream:
                json.dump(result, stream, sort_keys=True)
        else:
            folder.mkdir()
            for name in assets(cfg):
                [p] = [root / k for k in cfg["stage"]["files"] if Path(k).name == name]
                shutil.copyfile(p, folder / name)
            packages(folder, cfg)


if __name__ == "__main__":
    try:
        main(*sys.argv[1:])
    except Exception:
        sys.exit("HOLD sealed release")
