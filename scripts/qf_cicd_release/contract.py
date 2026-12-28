"""Build the frozen reference from a data-only request. No authorization by construction."""
from __future__ import annotations

import json
import os
from pathlib import Path
import re
import subprocess

try:
    import tomllib
except ImportError:  # Python 3.10 compatibility cells
    import tomli as tomllib

from ci_031_r6_contract import (
    OWNER, PIN, REPOSITORY, ROOT, WP13, canonical, clean, contract as template,
    digest, equal, git, node_digest, require, rev, sha,
)
from ci_main_release_reference import REVIEWED_LIMITS
from ci_main_reviewed_suite import KNOWN_CAMPAIGNS, NODEID, RELEASE_CAMPAIGN_EXCEPTIONS, SCOPE
from ci_release_catalogue import build_catalogue, canonical as catalogue_bytes, identity
from ci_verify_pr_identity import authenticate_manifest

WORKFLOW = ".github/workflows/qf-release-reference.yml"
ACTION = ".github/actions/qf-release-setup/action.yml"
SCHEMA = "qf-release-reference/1"
REVIEW = ("mandate", "zero_m2j_review", "software_preflight", "catalogue_review",
          "composition_inventory", "wheel", "sdist")
P0_MODULE = "tests/unit/test_errors_serialization.py"
INTENT = ".github/release-data/release-intent.json"
OMISSIONS_PIN = "9cbd59766282f24c1556dbd2bd458c0e269b66cd5f494443d631e19efef44692"


def unique(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, "duplicate JSON key")
        result[key] = value
    return result


def decode(raw):
    obj = json.loads(raw, object_pairs_hook=unique)
    canonical(obj)  # Reject non-finite numbers. Compare booleans and integers by encoded type.
    return obj


def data_file(version):
    require(re.fullmatch(r"(?:0|[1-9][0-9]*)(?:\.(?:0|[1-9][0-9]*)){2}", version), "release version")
    return f".github/release-data/{version}/reference.json"


def project(source):
    return tomllib.loads((source / "pyproject.toml").read_text(encoding="utf-8"))


def published_base(source, candidate):
    """Resolve the separately reviewed published revision, including its project identity."""
    data = decode((ROOT / INTENT).read_bytes())
    base = data["published_commit"]
    published = data["published"]
    data_file(published)
    require(data["schema"] == "qf-release-intent/1" and data["phase"] == "PRE_PUBLICATION"
            and data["candidate"] == candidate and re.fullmatch("[a-f0-9]{40}", base)
            and tuple(map(int, published.split("."))) < tuple(map(int, candidate.split("."))),
            "release intent or comparison base")
    git(source, "merge-base", "--is-ancestor", base, "HEAD")
    previous = tomllib.loads(git(source, "show", base + ":pyproject.toml").decode())["project"]
    require(previous["name"] == "qf-solver" and previous["version"] == published, "published source")
    return base


def review_pins(pins):
    require(set(pins) == set(REVIEW) and all(isinstance(h, str) and re.fullmatch("[0-9a-f]{64}", h)
            and h != "0"*64 for h in pins.values()) and len(set(pins.values())) == len(REVIEW),
            "missing or ambiguous independent review, package or mandate binding")


def review_files(index, plan):
    """Hash private originals on the reviewing machine. Publish no private paths or contents."""
    data = decode(index.read_bytes())
    equal(data["source"], plan["source"], "review covers another source")
    equal(data["plan_sha256"], digest(canonical(plan)), "review covers another plan")
    equal(data["catalogue_sha256"], plan["binding"]["catalogue_sha256"], "review covers another catalogue")
    require(set(data["files"]) == set(REVIEW), "missing or unexpected original")
    pins = {}
    for role, name in data["files"].items():
        path = index.parent / name
        require(path.is_file() and not path.is_symlink() and path.stat().st_size > 0, "missing original: " + role)
        if role in {"wheel", "sdist"}:
            suffix = "-py3-none-any.whl" if role == "wheel" else ".tar.gz"
            require(path.name == "qf_solver-" + plan["version"] + suffix, "wrong package: " + role)
        pins[role] = sha(path)
    review_pins(pins)
    return pins


def validate_catalogue(source, scope, catalogue, supplement):
    """Check proposed deltas directly. Never relabel a proposal as a reviewed historical scope."""
    profiles = catalogue["profiles"]
    equal(sorted(profiles), sorted(scope["profiles"]), "changed profile set")
    ref = profiles["quality-reference"]
    for key, current in profiles.items():
        old = scope["profiles"][key]
        require(current["state"] == "PROPOSAL_REQUIRES_REVIEW" and old["state"] == "REVIEWED_RELEASE_CI"
                and current["mechanical_accounting"] == "PARTIAL" and current["review"] == old["review"],
                "unexpected baseline or proposal status")
        equal(current.get("optional_skips", {}), old.get("optional_skips", {}), "omission drift")
        original = old["nodeids"]
        nodes = current["nodeids"]
        equal(nodes[:len(original)], original, "historical node order")
        require(len(nodes) == len(set(nodes)) and {n.split("::")[0] for n in nodes} == set(current["module_sha256"]),
                "missing or duplicated module binding")
        if key == "quality-p0":
            expected = [n for n in scope["profiles"]["quality-reference"]["nodeids"]
                        if n.split("::")[0] == P0_MODULE]
            require(expected and len(supplement) == len(set(supplement))
                    and set(supplement) == set(expected), "unreviewed P0 extension")
            equal(nodes, original + supplement, "P0 selection")
            require(current["module_sha256"][P0_MODULE] == ref["module_sha256"][P0_MODULE]
                    and not set(supplement).intersection(current["optional_skips"]), "P0 binding")
        elif key == "quality-reference":
            require(RELEASE_CAMPAIGN_EXCEPTIONS.issubset(nodes), "missing campaign checks")
            for node in nodes[len(original):]:
                path = node.split("::")[0]
                require(NODEID.fullmatch(node) and path.startswith(("tests/unit/", "tests/integration/"))
                        and path not in KNOWN_CAMPAIGNS, "new node outside the reviewed reference")
        else:
            equal(nodes, original, "ancillary scope changed")
        for part, previous in old.get("partitions", {}).items():
            equal(current["partitions"][part][:len(previous)], previous, "historical partition moved")
        if "partitions" in current:
            flat = [node for part in current["partitions"].values() for node in part]
            require(len(flat) == len(nodes) and set(flat) == set(nodes), "invalid reference partitions")
    require(set(ref["partitions"]) == set(REVIEWED_LIMITS), "incomplete partition catalogue")
    for node in catalogue["dispositions"]:
        if re.search(r"(?:^|[^a-z0-9])m2[-_]?j(?:[^a-z0-9]|$)", node.lower()):
            require("exclude" in catalogue["dispositions"][node], "M2-J execution is excluded")


def assemble(source, collection, dispositions):
    """Use only the byte-pinned historical limits and algorithms, never their approvals."""
    current = identity(source)
    raw = (source / SCOPE).read_bytes()
    old = template()
    require(digest(raw) == old["binding"]["catalogue_sha256"], "unreviewed baseline scope")
    scope = decode(raw)
    catalogue = build_catalogue(source, scope, old, collection, dispositions)
    equal(catalogue["identity"], current, "source identity")
    validate_catalogue(source, scope, catalogue, collection["p0_supplement"])
    observed = collection["collection"]
    require(observed["failures"] == [] and observed["plugin_autoload"] is False
            and observed["method"] == "pytest --collect-only per explicit function"
            and observed["docs_lock_sha256"] == sha(source / "requirements/baseline-docs.txt")
            and observed["test_execution"] is False and observed["conftest_sha256"] == sha(source / "tests/conftest.py")
            and observed["pytest_config_sha256"] == sha(source / "pyproject.toml")
            and observed["dependency_lock_sha256"] == sha(source / "requirements/baseline-standard.txt"),
            "collection evidence drift")
    data = project(source)
    version = data["project"]["version"]
    require(data["project"]["name"] == "qf-solver", "wrong project")
    path = data_file(version)
    comparison = published_base(source, version)
    origin = old["tests"]["commit"]
    git(source, "merge-base", "--is-ancestor", origin, current["commit"])
    old_config = git(source, "show", origin + ":pyproject.toml")
    require(digest(old_config) == old["coverage"]["config_sha256"], "historical coverage config")
    control = tomllib.loads(old_config.decode())["tool"]
    for key in ("coverage", "pytest"):
        equal(data["tool"][key], control[key], f"{key} controls changed")
    require(sha(source / ".coveragerc-p0") == old["coverage"]["distinct_p0_config"]
            and sha(source / "requirements/baseline-standard.txt") == old["binding"]["dependency_lock_sha256"],
            "P0 or dependency lock drift")
    binding = dict(release_intent_sha256=sha(ROOT / INTENT), published_commit=comparison,
                   risk_inventory_sha256=digest(catalogue_bytes(catalogue["m2j"])),
                   catalogue_sha256=digest(catalogue_bytes(catalogue)),
                   source_inventory_sha256=digest(git(source, "ls-tree", "-r", "-z", "HEAD", "--", "src")),
                   dependency_lock_sha256=old["binding"]["dependency_lock_sha256"],
                   docs_lock_sha256=sha(source / "requirements/baseline-docs.txt"),
                   baseline_plan_sha256=PIN, baseline_catalogue_sha256=digest(raw))
    coverage = old["coverage"] | {"config_sha256": sha(source / "pyproject.toml")}
    stages, selections = [], {}
    profiles = catalogue["profiles"]
    for stage in old["stages"]:
        name = stage["stage"]
        spec = stage["selection"].copy()
        if "profile" in spec:
            p = profiles[spec["profile"]]
            nodes = p["partitions"][name] if spec["partition"] else p["nodeids"]
            spec.update(catalogue=path, count=len(nodes), sorted_lf_sha256=node_digest(nodes),
                        ordered_json_sha256=digest(catalogue_bytes(nodes)))
        elif name.startswith("wp13-"):
            require(sha(source / WP13) == spec["sha256"], "WP13 pin")
            nodes = decode((source / WP13).read_bytes())["nodeids"]
        else:
            nodes = spec.get("nodeids", [])
        if name == "static-quality":
            spec["base"] = comparison
        require(len(nodes) == len(set(nodes)) == spec["count"], name + ": count")
        if nodes:
            require(node_digest(nodes) == spec["sorted_lf_sha256"]
                    and digest(catalogue_bytes(nodes)) == spec["ordered_json_sha256"], name + ": selection")
        if name == "mkdocs-strict":
            require(sha(source / ".github/pages/mkdocs.yml") == spec["config_sha256"], "site config drift")
        stages.append(stage | {"selection": spec})
        selections[name] = nodes
    require(set(selections["audit-supplemental"]) <= set(profiles["quality-reference"]["nodeids"]),
            "required independent audit missing")
    plan = dict(schema=SCHEMA, version=version, source=current, tests=current, stages=stages,
                coverage=coverage, binding=binding, cumulative_limit_seconds=old["cumulative_limit_seconds"],
                m2j_credits=0, attempts=1, max_concurrent_stages=1)
    return plan, selections, profiles


def request_for(plan, collection, dispositions, pins):
    review_pins(pins)
    return dict(schema=SCHEMA, source=plan["source"], version=plan["version"],
                plan_sha256=digest(canonical(plan)), catalogue_sha256=plan["binding"]["catalogue_sha256"],
                collection=collection, dispositions=dispositions, reviewed_sha256=pins)


def load_request(source, governance=ROOT):
    version = project(source)["project"]["version"]
    require((source / INTENT).read_bytes() == (governance / INTENT).read_bytes(), "release intent drift")
    relative = data_file(version)
    path = governance / relative
    require(path.is_file() and not path.is_symlink() and path.stat().st_size <= 4 * 1024**2,
            "request absent or oversized")
    raw = path.read_bytes()
    require(raw == git(governance, "show", "HEAD:" + relative), "request checkout changed")
    request = decode(raw)
    bundle = assemble(source, request["collection"], request["dispositions"])
    expected = request_for(bundle[0], request["collection"], request["dispositions"], request["reviewed_sha256"])
    equal(request, expected, "request differs from reconstructed scope")
    require(subprocess.run(["git", "symbolic-ref", "-q", "HEAD"], cwd=source).returncode == 1,
            "detached science checkout required")
    return bundle, digest(raw)


def event_identity(plan, request_digest, event, env, governance=ROOT):
    """Only an Owner-triggered transition of a distinct contributor's data-only PR."""
    pr = event["pull_request"]
    base, head = pr["base"], pr["head"]
    version = plan["version"]
    number, run = event["number"], env["GITHUB_RUN_ID"]
    require(type(number) is int and number > 0 and pr["number"] == number and re.fullmatch("[1-9][0-9]*", run)
            and event["action"] == "ready_for_review" and pr["draft"] is False
            and pr["state"] == "open" and pr["user"]["login"] and pr["user"]["login"] != OWNER
            and event["sender"]["login"] == OWNER and base["ref"] == "working_" + version
            and head["ref"] == "release/reference-" + version and base["sha"] == plan["source"]["commit"]
            and head["repo"]["full_name"] == base["repo"]["full_name"] == event["repository"]["full_name"]
            == REPOSITORY, "wrong actor, origin, source or event")
    ref = f"refs/pull/{number}/merge"
    commit = rev(governance, "HEAD")
    require(env["GITHUB_ACTIONS"] == "true" and env["GITHUB_EVENT_NAME"] == "pull_request"
            and env["GITHUB_RUN_ATTEMPT"] == "1" and env["GITHUB_REPOSITORY"] == REPOSITORY
            and env["GITHUB_ACTOR"] == env["GITHUB_TRIGGERING_ACTOR"] == OWNER
            and env["GITHUB_SHA"] == env["GITHUB_WORKFLOW_SHA"] == commit and env["GITHUB_REF"] == ref
            and env["GITHUB_WORKFLOW_REF"] == f"{REPOSITORY}/{WORKFLOW}@{ref}", "GitHub runtime mismatch")
    parents = [base["sha"], head["sha"]]
    require(all(re.fullmatch("[0-9a-f]{40}", h) for h in parents), "invalid PR revisions")
    equal(git(governance, "show", "-s", "--format=%P", commit).decode().split(), parents, "merge parents")
    equal(git(governance, "show", "-s", "--format=%P", head["sha"]).decode().split(), [base["sha"]],
          "request must be a single commit on the frozen base")
    tree = rev(governance, "HEAD^{tree}")
    require(tree == rev(governance, head["sha"] + "^{tree}")
            and rev(governance, base["sha"] + "^{tree}") == plan["source"]["tree"], "PR tree mismatch")
    equal(git(governance, "diff", "--no-renames", "--name-status", base["sha"], commit).decode().splitlines(),
          ["A\t" + data_file(version)], "request may add only its new data file")
    clean(governance)
    for path in (WORKFLOW, ACTION):
        require((governance / path).read_bytes() == git(governance, "show", base["sha"] + ":" + path),
                "producer differs from the protected base")
    return dict(schema=SCHEMA, repository=REPOSITORY, event="pull_request", action=event["action"], pr=number,
                actor=OWNER, contributor=pr["user"]["login"], ref=ref, sha=commit, tree=tree, parents=parents,
                base_ref=base["ref"], head_ref=head["ref"], head=head["sha"], version=version,
                workflow=WORKFLOW, workflow_sha256=sha(governance / WORKFLOW), setup_sha256=sha(governance / ACTION),
                source=plan["source"], run_id=int(run), run_attempt=1, request_sha256=request_digest,
                plan_sha256=digest(canonical(plan)), catalogue_sha256=plan["binding"]["catalogue_sha256"],
                seconds=plan["cumulative_limit_seconds"], m2j_credits=0, channels=["GitHub", "PyPI"],
                scope="REFERENCE_ONLY_NO_PUBLICATION")


def check_live_review(manifest, get):
    """Recheck the reviewed head immediately before each protected segment."""
    number, head = manifest["pr"], manifest["head"]
    pr = get(f"pulls/{number}")
    require(pr["number"] == number and pr["state"] == "open" and pr["draft"] is False
            and pr["user"]["login"] == manifest["contributor"] != OWNER
            and pr["base"]["sha"] == manifest["source"]["commit"] and pr["head"]["sha"] == head
            and pr["base"]["ref"] == manifest["base_ref"] and pr["head"]["ref"] == manifest["head_ref"]
            and pr["head"]["repo"]["full_name"] == pr["base"]["repo"]["full_name"] == REPOSITORY
            and pr["merge_commit_sha"] == manifest["sha"], "stale or superseded admission event")
    reviews = get(f"pulls/{number}/reviews?per_page=100")
    decisions = [r for r in reviews if r["user"]["login"] == OWNER
                 and r["state"] in {"APPROVED", "CHANGES_REQUESTED", "DISMISSED"}]
    require(len(reviews) < 100 and decisions and decisions[-1]["state"] == "APPROVED"
            and decisions[-1]["commit_id"] == head, "missing current code owner approval")


def authenticated(source):
    raw = os.environ.pop("QF_APPROVED_IDENTITY_MANIFEST_JSON").encode()
    secret = os.environ.pop("QF_MANIFEST_AUTH_SECRET")
    signature = os.environ.pop("QF_MANIFEST_SIGNATURE")
    signed = authenticate_manifest(raw, secret, signature)
    equal(signed, decode(raw), "manifest encoding")
    bundle, request_digest = load_request(source)
    event = decode(Path(os.environ["GITHUB_EVENT_PATH"]).read_bytes())
    expected = event_identity(bundle[0], request_digest, event, os.environ)
    equal(signed, expected, "authenticated mandate does not match the live event")
    from ci_031_checks import get

    try:
        require(os.environ.get("GH_TOKEN"), "live review check unavailable")
        check_live_review(expected, get)
    finally:
        os.environ.pop("GH_TOKEN", None)
    return bundle, signed
