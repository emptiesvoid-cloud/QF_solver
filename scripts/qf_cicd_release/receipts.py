"""Independently verify all six protected jobs against the run and its actual artifacts."""
from __future__ import annotations

import os
import re

from ci_031_checks import artifact, get
from ci_031_r6_contract import (
    GROUPS, OWNER, PLAN, REPOSITORY, ROOT, canonical, clean, digest, equal, git, require, rev, sha,
)
from ci_031_r6_evidence import MemoryFolder, commit, coverage_data, junit_results
from ci_031_r6_results import coverage_identity, p0_counts, terminal
from ci_main_release_reference import REVIEWED_LIMITS
from ci_verify_pr_identity import authenticate_manifest
from qf_cicd_release.contract import ACTION, OMISSIONS_PIN, SCHEMA, WORKFLOW, data_file, decode as parse, load_request
from qf_cicd_release.runner import validate_prefix


def verify_probes(probes, manifest, bundle, source):
    """Require the probe artifacts from this run, including every preflight leaf."""
    plan, selections, _ = bundle
    expected = {"ubuntu-latest-3.13", "ubuntu-latest-3.12", "ubuntu-latest-3.10",
                "windows-latest-3.10", "windows-latest-3.13"}
    require(set(probes) == expected, "incomplete probe matrix")
    request = parse((ROOT / data_file(plan["version"])).read_bytes())
    for cell, spec in probes.items():
        job = "probes-" + cell
        os_name, minor = cell.rsplit("-", 1)
        steps = ["Exercise platform termination and partial records"]
        if cell == "ubuntu-latest-3.13":
            steps.append("Exercise all stages and failure paths without FEM")
        if cell == "ubuntu-latest-3.12":
            steps.append("Recollect every changed test function and compare parameter IDs")
        require(spec["run_id"] == manifest["run_id"] and spec["head"] == manifest["head"]
                and spec["workflow"] == WORKFLOW and spec["event"] == "pull_request"
                and spec["attempt"] == 1 and spec["name"] == f"qf-reference-probe-{cell}-{manifest['run_id']}-1",
                "probe artifact identity")
        members = artifact(spec, [job], {job: steps})
        observed = parse(members["verified.json"])
        equal(observed["observation"], manifest, "probe event")
        require(observed["status"] == "SUPERVISION_ONLY" and observed["solver_calls"] == 0
                and observed["platform"] == ("linux" if os_name == "ubuntu-latest" else "win32")
                and observed["python"].startswith(minor + "."), "probe runtime")
        equal(observed["counts"], {k: len(v) for k, v in selections.items()}, "probe count")
        if cell == "ubuntu-latest-3.12":
            info = parse(members["collection.json"])
            equal(info["identity"], plan["source"], "collection source")
            require(info["status"] == "COLLECTION_ONLY" and info["modules_sha256"] ==
                    digest(canonical(request["collection"]["modules"])), "collection drift")
        if cell == "ubuntu-latest-3.13":
            doubles = parse(members["doubles.json"])
            require(doubles["status"] == "PASS_DOUBLES_ONLY" and doubles["real_campaign"] == "NOT_RUN"
                    and doubles["plan_sha256"] == manifest["plan_sha256"]
                    and doubles["diagnostic"]["outcome"] == "FAIL", "unsuccessful refusal diagnostics")
            pre = parse(members["packaging/preflight.json"])
            equal(pre["source"], plan["source"], "preflight source")
            from ci_release_reference import software_nodes

            expected_nodes = software_nodes(source, selections, request["collection"])
            equal(sorted(pre["checks"]), sorted(expected_nodes), "preflight profiles")
            for name, nodes in expected_nodes.items():
                records = pre["checks"][name]
                equal([r["node"] for r in records], nodes, "preflight selection")
                for i, record in enumerate(records):
                    base = f"packaging/{name}/{i}"
                    xml = members[base + ".xml"]
                    require(digest(xml) == record["junit_sha256"] and digest(members[base + ".log"]) ==
                            record["log_sha256"], "preflight receipt changed")
                    junit_results(xml, [dict(nodeid=record["node"], outcome="PASS")])


def verify_identity(source, manifest):
    """No synthetic GitHub environment off-runner. Check the signed event against the live service."""
    bundle, request_hash = load_request(source)
    plan = bundle[0]
    base = plan["source"]["commit"]
    version = plan["version"]
    clean(ROOT)
    run_id, number = manifest["run_id"], manifest["pr"]
    require(type(run_id) is int and run_id > 0 and type(number) is int and number > 0, "positive run and PR")
    head = manifest["head"]
    require(isinstance(head, str) and re.fullmatch("[0-9a-f]{40}", head), "head identity")
    merge = rev(ROOT, "HEAD")
    tree = rev(ROOT, "HEAD^{tree}")
    pr = get(f"pulls/{number}")
    author = pr["user"]["login"]
    require(pr["number"] == number and author and author != OWNER and pr["head"]["sha"] == head
            and pr["head"]["ref"] == "release/reference-" + version and pr["base"]["ref"] == "working_" + version
            and pr["base"]["sha"] == base and pr["head"]["repo"]["full_name"] == pr["base"]["repo"]["full_name"]
            == REPOSITORY, "wrong origin or stale PR")
    expected = dict(schema=SCHEMA, repository=REPOSITORY, event="pull_request", action="ready_for_review", pr=number,
                    actor=OWNER, contributor=author, ref=f"refs/pull/{number}/merge", sha=merge, tree=tree,
                    parents=[base, head], base_ref=pr["base"]["ref"], head_ref=pr["head"]["ref"], head=head,
                    version=version, workflow=WORKFLOW, workflow_sha256=sha(ROOT / WORKFLOW),
                    setup_sha256=sha(ROOT / ACTION), source=plan["source"], run_id=run_id, run_attempt=1,
                    request_sha256=request_hash, plan_sha256=digest(canonical(plan)),
                    catalogue_sha256=plan["binding"]["catalogue_sha256"], seconds=plan["cumulative_limit_seconds"],
                    m2j_credits=0, channels=["GitHub", "PyPI"], scope="REFERENCE_ONLY_NO_PUBLICATION")
    equal(manifest, expected, "mismatched signed receipt")
    for revision, expected_tree, parents in ((merge, tree, [base, head]), (head, tree, [base]),
                                              (base, plan["source"]["tree"], None)):
        remote = commit(revision)
        equal(remote["tree"]["sha"], expected_tree, "GitHub tree")
        if parents is not None:
            equal([p["sha"] for p in remote["parents"]], parents, "GitHub parents")
    equal(git(ROOT, "diff", "--no-renames", "--name-status", base, merge).decode().splitlines(),
          ["A\t" + data_file(version)], "request changed more than data")
    run = get(f"actions/runs/{run_id}")
    require(run["id"] == run_id and run["path"] == WORKFLOW and run["event"] == "pull_request"
            and run["run_attempt"] == 1 and run["head_sha"] == head and run["status"] == "completed"
            and run["conclusion"] == "success" and [p["number"] for p in run["pull_requests"]] == [number],
            "run association")
    approvals = get(f"actions/runs/{run_id}/approvals")
    require(len(approvals) >= len(GROUPS) and all(
        a["state"] == "approved" and a["user"]["login"] == OWNER
        and [env["id"] for env in a["environments"]] == [26653248607] for a in approvals),
        "protected environment reviews")
    reviews = get(f"pulls/{number}/reviews?per_page=100")
    decisions = [r for r in reviews if r["user"]["login"] == OWNER and r["commit_id"] == head
                 and r["state"] in {"APPROVED", "CHANGES_REQUESTED", "DISMISSED"}]
    require(len(reviews) < 100 and decisions and decisions[-1]["state"] == "APPROVED", "code owner review")
    return bundle


def verify(source, specs):
    """Authenticate event and archives. No approval of composition, scientific claims or release."""
    require(__debug__, "optimized Python")
    raw = os.environ.pop("QF_APPROVED_IDENTITY_MANIFEST_JSON").encode()
    m = authenticate_manifest(raw, os.environ.pop("QF_MANIFEST_AUTH_SECRET"), os.environ.pop("QF_MANIFEST_SIGNATURE"))
    equal(m, parse(raw), "signed encoding")
    bundle = verify_identity(source, m)
    plan, nodes, catalogue = bundle
    run, head, merge = m["run_id"], m["head"], m["sha"]
    require(set(specs) == set(GROUPS) | {"probes"}, "missing or extra artifact segments")
    ids = [specs[g]["artifact_id"] for g in GROUPS] + [v["artifact_id"] for v in specs["probes"].values()]
    require(len(ids) == len(set(ids)), "duplicate artifacts")
    verify_probes(specs["probes"], m, bundle, source)
    raw_omissions = (ROOT / PLAN.parent / "scope-review.json").read_bytes()
    require(digest(raw_omissions) == OMISSIONS_PIN, "omission dispositions changed")
    omissions = parse(raw_omissions)["historical_research_omissions"]
    require(omissions and all(catalogue["quality-reference"]["optional_skips"].get(n) == reason
                              for n, reason in omissions.items()), "research omission reasons")
    previous, summaries, artifacts, reference_rows, skipped = None, [], {}, [], {}
    for group in GROUPS:
        spec = specs[group]
        require(spec["run_id"] == run and spec["head"] == head and spec["workflow"] == WORKFLOW
                and spec["event"] == "pull_request" and spec["attempt"] == 1
                and spec["name"] == f"qf-reference-{group}-{run}-1", "artifact event binding")
        members = artifact(spec, [group], {group: ["Authenticate and execute the next serial segment"]})
        require(all(n and not n.startswith(("/", "\\")) and "\\" not in n
                    and ".." not in n.split("/") for n in members), "unsafe member path")
        start, stop = GROUPS[group]
        ledger = parse(members["ledger.json"])
        validate_prefix(ledger, m, bundle, stop)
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
                equal(ident, coverage_identity(plan, m), "partition provenance")
            summaries.append(dict(stage=name, result=row["result"], attempt=1, bytes=row["bytes"],
                                  passed=stats.get("passed", 0), skipped=stats.get("skipped", {}),
                                  commands=stats.get("commands", []), evidence_sha256=digest(canonical(files))))
        if group == "reference":
            combined = {"combined/" + n for n in ("coverage.json", "coverage.xml", "p0.json", "junit.xml", ".coverage")}
            allowed.update(combined)
            coverage_data(members["combined/.coverage"])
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
        require(set(members) == allowed, "missing or unexpected artifact members")
        artifacts[group] = {k: spec[k] for k in ("artifact_id", "sha256", "name", "run_id", "attempt")}
        previous = ledger
    require(len(reference_rows) == len(set(reference_rows)) == len(catalogue["quality-reference"]["nodeids"]) and set(reference_rows) == set(catalogue["quality-reference"]["nodeids"]), "reference identifier count")
    equal(skipped, omissions, "reference omission disposition")
    return dict(status="PASS", scope="REFERENCE_ONLY", publication_authorized=False, run_id=run, attempt=1, head=head, merge=merge,
                science=plan["source"]["commit"], tests=plan["tests"]["commit"], tests_tree=plan["tests"]["tree"], source_tree=plan["source"]["tree"], manifest_sha256=digest(canonical(m)),
                plan_sha256=m["plan_sha256"], reference_identifiers=len(reference_rows), reference_pass=len(reference_rows) - len(skipped),
                reference_skipped=skipped, coverage=previous["coverage"], thresholds={"global": 80, "p0": 90},
                artifacts=artifacts, probes_sha256=digest(canonical(specs["probes"])), stages=summaries,
                ledger_sha256=digest(canonical(previous)))
