"""Authenticate and reconcile the R11 reference from its six live artifacts."""
from __future__ import annotations

import base64
from collections import Counter
import io
import json
import subprocess
import sqlite3
import xml.etree.ElementTree as ET

from ci_031_checks import artifact, get
from ci_031_r6_contract import (
    PR_BASE, REGISTERED_PR, GROUPS as SEGMENTS, MODULE, ORIGINAL, OWNER, PREVIOUS_HEAD, REVIEWED,
    ROOT, SCIENCE, TESTS, WORKFLOW, campaign_identity, canonical, contract, digest,
    equal, read, require, reviewed_scope, selections,
)
from ci_031_r6_results import check_prefix, p0_counts, terminal
from ci_main_release_reference import REVIEWED_LIMITS
from ci_verify_pypi_030 import unique_keys

# Bound from the signed candidate-proof, then authenticated against GitHub.
RUN = MERGE = HEAD = None

def bind(manifest):
    global RUN, MERGE, HEAD
    run, merge, head = manifest["run_id"], manifest["sha"], manifest["head"]
    require(type(run) is int and run > 52107399259 and REGISTERED_PR > 0 and manifest["pr"] == REGISTERED_PR
            and all(isinstance(x, str) and len(x) == 40
                    and all(c in "0123456789abcdef" for c in x) for x in (merge, head)),
            "invalid new reference identity")
    RUN, MERGE, HEAD = run, merge, head

GROUPS = ("reference", "docs", "linux310", "win310", "win313", "finish")
REVIEW = ".github/release-data/0.3.1/scope-review.json"


def parse(raw):
    return json.loads(raw, object_pairs_hook=unique_keys)


def git_bytes(*args):
    return subprocess.check_output(["git", "--no-replace-objects", *args], cwd=ROOT, timeout=60)


def remote_bytes(path, commit):
    """Read immutable Git objects locally when available, otherwise via GitHub."""
    p = subprocess.run(["git", "--no-replace-objects", "show", f"{commit}:{path}"],
                       cwd=ROOT, capture_output=True, timeout=60)
    if p.returncode == 0:
        return p.stdout
    obj = get(f"contents/{path}?ref={commit}")
    require(obj["type"] == "file", "GitHub file identity")
    if obj["encoding"] != "base64":
        obj = get(f"git/blobs/{obj['sha']}")
    require(obj["encoding"] == "base64", "GitHub blob encoding")
    return base64.b64decode(obj["content"])


class MemoryFile(io.BytesIO):
    def read_bytes(self):
        return self.getvalue()

    def read_text(self, encoding="utf-8"):
        return self.getvalue().decode(encoding)


class MemoryFolder:
    def __init__(self, members, prefix):
        self.members, self.prefix = members, prefix

    def __truediv__(self, name):
        return MemoryFile(self.members[self.prefix + name])


def junit_results(raw, rows):
    """Match every JUnit case to its exact pytest node and disposition."""
    from _pytest.junitxml import bin_xml_escape, mangle_test_address

    expected = Counter()
    for row in rows:
        names = mangle_test_address(row["nodeid"])
        expected[(".".join(names[:-1]), bin_xml_escape(names[-1]), row["outcome"])] += 1
    actual = Counter()
    for case in ET.fromstring(raw).iter("testcase"):
        require(case.find("error") is None and case.find("failure") is None, "JUnit failure")
        outcome = "SKIPPED" if case.find("skipped") is not None else "PASS"
        actual[(case.get("classname"), case.get("name"), outcome)] += 1
    equal(sorted(actual.items()), sorted(expected.items()), "JUnit node identities or outcomes")


def coverage_data(raw):
    """Inspect the actual coverage.py SQLite file without extracting it."""
    require(raw.startswith(b"SQLite format 3\x00"), "coverage database format")
    db = sqlite3.connect(":memory:")
    try:
        db.deserialize(raw)
        db.execute("PRAGMA query_only=ON")
        require(db.execute("SELECT version FROM coverage_schema").fetchall() == [(7,)],
                "coverage schema")
        meta = dict(db.execute("SELECT key, value FROM meta"))
        require(meta.get("has_arcs") == "1" and meta.get("version") == "7.9.2",
                "coverage branch data or version")
        paths = [row[0].replace(chr(92), "/") for row in db.execute("SELECT path FROM file")]
        require(paths and all(p.startswith("src/solveur/") or "/src/solveur/" in p for p in paths)
                and db.execute("SELECT COUNT(*) FROM arc").fetchone()[0] > 0,
                "coverage source or arcs")
    finally:
        db.close()


def commit(sha):
    obj = get(f"git/commits/{sha}")
    require(obj["sha"] == sha, "GitHub commit identity")
    return obj


def check_history(repository):
    # The historical branch was merged. GitHub may omit the PR from a
    # run's pull_requests field. Check the actual PR and its commits too.
    pr = get("pulls/228")
    listing = get("pulls/228/commits?per_page=100")
    ids = {x["sha"] for x in listing}
    require(pr["number"] == 228 and pr["merged"] is True and pr["state"] == "closed"
            and pr["base"]["ref"] == "working_0.3.1" and pr["head"]["ref"] == "ci/qf-031-final-governance"
            and pr["head"]["repo"]["full_name"] == pr["base"]["repo"]["full_name"] == repository
            and pr["merge_commit_sha"] == "4fc482bb3900c07c519fa7a28d05cc8b421f3cf2"
            and len(listing) == len(ids) == pr["commits"] == 43, "historical PR")
    heads = {
        52059707061: "903bc5140bdcc9345773813f0eb8af695c509c28",
        52066780498: "f062ee47f62fee041704062412f9116f1a5dc8bd",
        52069562599: "15f581cfeacae53aab8d4b30d2743ec83d898ba4",
        52073273376: "30adc712cc96760b04375dec2056de490c5346d5",
    }
    for rid, head in heads.items():
        run = get(f"actions/runs/{rid}")
        require(run["id"] == rid and run["head_sha"] == head and head in ids
                and run["event"] == "pull_request" and run["path"] == WORKFLOW and run["run_attempt"] == 1
                and run["status"] == "completed" and run["head_branch"] == pr["head"]["ref"]
                and run["conclusion"] == ("success" if rid == 52073273376 else "failure")
                and run["repository"]["full_name"] == run["head_repository"]["full_name"] == repository
                and [p["number"] for p in run["pull_requests"]] in ([], [228]), "historical run provenance")
    for a, b in ((52066780498, 52059707061), (52069562599, 52066780498)):
        require([p["sha"] for p in commit(heads[a])["parents"]] == [heads[b]], "historical parent")


def verify_identity(m):
    require(m["run_id"] == RUN and m["sha"] == MERGE and m["head"] == HEAD
            and m["science"] == SCIENCE and m["tests"] == TESTS and m["workflow"] == WORKFLOW,
            "not the authorized R11 event")
    review = (ROOT / REVIEW).read_bytes()
    require(digest(review) == m["zero_m2j_scope_review_sha256"], "scope review digest")
    scope_review = parse(review)
    require(scope_review["source"] == SCIENCE and scope_review["tree"] == contract()["source"]["tree"],
            "scope review source")
    for path, sha in scope_review["files_sha256"].items():
        require(digest(remote_bytes(path, HEAD)) == sha, "reviewed file changed: " + path)
    expected = campaign_identity(MERGE, m["tree"], HEAD, REGISTERED_PR, RUN, digest(remote_bytes(WORKFLOW, HEAD)),
                                 digest(review), m["effective_mandate_sha256"])
    equal(m, expected, "manifest identity")
    require(len(m["effective_mandate_sha256"]) == 64
            and all(c in "0123456789abcdef" for c in m["effective_mandate_sha256"])
            and m["effective_mandate_sha256"] not in ("0" * 64, digest(review)), "mandate digest")
    merge, head, science = commit(MERGE), commit(HEAD), commit(SCIENCE)
    require(merge["tree"]["sha"] == m["tree"] == head["tree"]["sha"]
            and [p["sha"] for p in merge["parents"]] == [PR_BASE, HEAD]
            and [p["sha"] for p in head["parents"]] == [TESTS]
            and PREVIOUS_HEAD == "212ccf74282d7a514b1afb5725a89e007abebfbe"
            and [p["sha"] for p in commit(contract()["source"]["parents"][0])["parents"]] == [PREVIOUS_HEAD]
            and [p["sha"] for p in science["parents"]] == contract()["source"]["parents"]
            and [p["sha"] for p in commit(TESTS)["parents"]] == [SCIENCE]
            and commit(TESTS)["tree"]["sha"] == contract()["tests"]["tree"]
            and science["tree"]["sha"] == contract()["source"]["tree"], "Git commit trees or parents")
    changed = git_bytes("diff", "--no-renames", "--name-only", SCIENCE, TESTS).decode().splitlines()
    equal(changed, contract()["tests"]["allowed_delta"], "unexpected scientific-test delta")
    for path in changed:
        require(digest(git_bytes("show", TESTS + ":" + path)) == scope_review["files_sha256"][path],
                "unreviewed checkout change")
    require(scope_review["governance_head"] == HEAD and scope_review["tests"] == TESTS
            and scope_review["tests_tree"] == contract()["tests"]["tree"]
            and scope_review["reference_count"] == 5326 and scope_review["declared_m2j_credits"] == 0,
            "wrong approved scope review")
    comparison = get(f"compare/{SCIENCE}...{HEAD}")
    require(comparison["merge_base_commit"]["sha"] == SCIENCE
            and comparison["status"] in ("ahead", "identical"), "source ancestry")
    current = git_bytes("rev-parse", "HEAD").decode().strip()
    if current != HEAD:
        comparison = get(f"compare/{HEAD}...{current}")
        require(comparison["merge_base_commit"]["sha"] == HEAD
                and comparison["status"] == "ahead", "producer is not a descendant")
    require(digest(remote_bytes(MODULE, SCIENCE)) == REVIEWED
            and m["module_binding"] == [MODULE, ORIGINAL, REVIEWED], "test module binding")
    require(m["previous_run"] == 52107399259, "prior reference")
    failure = get("actions/runs/52107399259")
    require(failure["head_sha"] == PREVIOUS_HEAD and failure["path"] == WORKFLOW
            and failure["run_attempt"] == 1 and failure["conclusion"] == "failure"
            and failure["event"] == "pull_request", "failed TET4 and VV-063 reference")
    check_history(m["repository"])
    probe = get("actions/runs/52106912667")
    require(probe["conclusion"] == "failure" and probe["head_sha"] == "dbd8f97fa65d13b73fd44467a68ab7ae33a81ad1"
            and probe["run_attempt"] == 1 and probe["path"] == WORKFLOW
            and m["previous_preflight"] == probe["id"] and probe["event"] == "pull_request",
            "previous probe identity")
    run = get(f"actions/runs/{RUN}")
    require(run["status"] == "completed" and run["conclusion"] == "success"
            and run["head_sha"] == HEAD and run["event"] == "pull_request"
            and run["path"] == WORKFLOW and run["run_attempt"] == 1
            and [pr["number"] for pr in run["pull_requests"]] == [REGISTERED_PR],
            "run or PR identity")
    reviews = get(f"actions/runs/{RUN}/approvals")
    require(len(reviews) >= len(GROUPS) and all(
        r["state"] == "approved" and r["user"]["login"] == OWNER
        and [e["id"] for e in r["environments"]] == [26653248607] for r in reviews),
        "protected environment approvals")
    return scope_review


def verify(bundle):
    """Return a deterministic summary only after all R11 evidence passes."""
    require(__debug__, "optimized Python")
    m, specs = bundle["manifest"], bundle["artifacts"]
    bind(m)
    require(set(specs) == set(GROUPS), "missing or extra artifact segments")
    require(len({specs[g]["artifact_id"] for g in GROUPS}) == len(GROUPS), "duplicate artifacts")
    review = verify_identity(m)
    plan = contract()
    reviewed_scope(ROOT, "quality-reference", plan["binding"]["catalogue_sha256"])
    nodes = selections(ROOT, plan)
    catalogue = read(ROOT / ".github/ci/main-software-scope.json")["profiles"]
    omissions = review["historical_research_omissions"]
    require(len(omissions) == 9 and all(catalogue["quality-reference"]["optional_skips"].get(n) == reason
            for n, reason in omissions.items()), "nine reviewed omissions")
    require(review["partition_counts"] == {s["stage"]: s["selection"]["count"] for s in plan["stages"]},
            "reviewed partition counts")
    previous, summaries, artifacts, reference_rows, skipped = None, [], {}, [], {}
    for group in GROUPS:
        spec = specs[group]
        require(spec["run_id"] == RUN and spec["head"] == HEAD and spec["workflow"] == WORKFLOW
                and spec["event"] == "pull_request" and spec["attempt"] == 1
                and spec["name"] == f"qf031-{group}-{RUN}-1", "artifact event binding")
        members = artifact(spec, [group], {group: ["Authenticate and execute the next serial segment"]})
        require(all(n and not n.startswith(("/", "\\")) and "\\" not in n
                    and ".." not in n.split("/") for n in members), "unsafe member path")
        start, stop = SEGMENTS[group]
        ledger = parse(members["ledger.json"])
        check_prefix(ledger, m, plan, stop)
        if previous is not None:
            equal(ledger["stages"][:start], previous["stages"], "broken ledger continuity")
            equal(ledger["coverage"], previous["coverage"], "coverage changed between segments")
            equal(ledger["audit"], previous["audit"], "audit changed between segments")
        if group == "finish":
            require(ledger["outcome"] == "COMPLETE", "campaign not complete")
        allowed = {"ledger.json"}
        for i in range(start, stop):
            s = plan["stages"][i]
            name = s["stage"]
            row = ledger["stages"][i]
            marker = name + ".start.json"
            allowed.add(marker)
            marker_obj = parse(members[marker])
            require(marker_obj["stage"] == name and marker_obj["index"] == i and marker_obj["attempt"] == 1,
                    "invalid start marker")
            prefix = name + "/"
            files = {n[len(prefix):]: digest(data) for n, data in members.items() if n.startswith(prefix)}
            equal(files, row["evidence"], "stage file hashes")
            require(sum(len(members[prefix+n]) for n in files) == row["bytes"], "stage byte count")
            allowed.update(prefix+n for n in files)
            optional = catalogue.get(s["selection"].get("profile"), {}).get("optional_skips", {})
            stats = terminal(s, MemoryFolder(members, prefix), nodes[name], optional, ledger["audit"], status=0)
            for key, value in stats.items():
                equal(row[key], value, "stage result: " + name)
            equal(parse(members[prefix+"supervisor.json"]), row["supervisor"], "supervisor identity")
            if prefix+"node-results.jsonl" in members:
                results = [parse(line) for line in members[prefix+"node-results.jsonl"].splitlines()]
                junit_results(members[prefix+"junit.xml"], results)
                if i < 6:
                    reference_rows.extend(r["nodeid"] for r in results)
                    skipped.update(stats["skipped"])
            if name in REVIEWED_LIMITS or name == "quality-p0":
                coverage_data(members[prefix+".coverage"])
            if name in REVIEWED_LIMITS:
                part = parse(members[prefix+"partition.json"])
                results = [parse(line) for line in members[prefix+"node-results.jsonl"].splitlines()]
                require(part["partition"] == name and part["complete"] is True
                        and part["coverage_file"] == name + "/.coverage"
                        and part["coverage_sha256"] == files[".coverage"], "partition coverage")
                equal(part["results"], results, "partition results")
                ident = part["identity"]
                expected = dict(repository=m["repository"], source_commit=SCIENCE,
                    source_tree=plan["source"]["tree"], tests_commit=TESTS,
                    tests_tree=plan["tests"]["tree"], catalogue_sha256=plan["binding"]["catalogue_sha256"],
                    event=m["event"], run_id=RUN, run_attempt=1, coverage_version="7.9.2",
                    coverage_config_sha256=plan["coverage"]["config_sha256"],
                    dependency_lock_sha256=plan["binding"]["dependency_lock_sha256"],
                    source_inventory_sha256=plan["binding"]["source_inventory_sha256"],
                    governance=MERGE, admission=digest(canonical(m)))
                equal(ident, expected, "partition provenance")
            summaries.append(dict(stage=name, result=row["result"], attempt=1, bytes=row["bytes"],
                                  passed=stats.get("passed", 0), skipped=stats.get("skipped", {}),
                                  commands=stats.get("commands", []), evidence_sha256=digest(canonical(files))))
        if group == "reference":
            combined = {"combined/" + n for n in ("coverage.json", "coverage.xml", "p0.json", "junit.xml", ".coverage")}
            allowed.update(combined)
            cov = ledger["coverage"]
            report, p0 = parse(members["combined/coverage.json"]), parse(members["combined/p0.json"])
            totals = report["totals"]
            require(cov["report_sha256"] == digest(members["combined/coverage.json"])
                    and cov["p0_sha256"] == digest(members["combined/p0.json"])
                    and cov["covered"] == totals["covered_lines"] + totals["covered_branches"]
                    and cov["total"] == totals["num_statements"] + totals["num_branches"]
                    and cov["diagnostic_only"] is False, "global coverage evidence")
            equal(cov["p0"], p0_counts({"combined": report, "isolated": p0}, plan["coverage"]["modules"]),
                  "P0 coverage evidence")
        require(set(members) <= allowed, "unexpected artifact members")
        artifacts[group] = {k: spec[k] for k in ("artifact_id", "sha256", "name", "run_id", "attempt")}
        previous = ledger
    require(len(reference_rows) == len(set(reference_rows)) == 5326 and set(reference_rows) == set(catalogue["quality-reference"]["nodeids"]), "reference identifier count")
    equal(skipped, omissions, "reference omission disposition")
    return dict(status="PASS", scope="R11_COMPLETE", run_id=RUN, attempt=1, head=HEAD, merge=MERGE,
                science=SCIENCE, tests=TESTS, tests_tree=plan["tests"]["tree"], source_tree=plan["source"]["tree"], manifest_sha256=digest(canonical(m)),
                plan_sha256=m["plan_sha256"], reference_identifiers=len(reference_rows), reference_pass=len(reference_rows) - len(skipped),
                reference_skipped=skipped, coverage=previous["coverage"], thresholds={"global": 80, "p0": 90},
                artifacts=artifacts, stages=summaries, ledger_sha256=digest(canonical(previous)))
