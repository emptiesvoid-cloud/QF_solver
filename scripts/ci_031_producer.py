"""Serial engineering evidence. No qualification or retry by implication."""
from __future__ import annotations

import base64
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import zipfile

from ci_031_checks import COMMANDS, DOCUMENTATION, ENGINEERING, WP14, check_reference, extended, get
from ci_031_contract import (OWNER, PIN, REPOSITORY, ROOT, SCIENCE, TESTS, canonical, check_source, contract,
                             digest, equal, git, read, require, rev, save, sha)
from ci_031_convergence import PRODUCER, profile, scope, transfer
from ci_031_results import validate_supervisor
from ci_031_serial import linux_args
from ci_verify_pr_identity import load_approved_manifest
from ci_verify_pypi_030 import unique_keys

ORDER = [WP14, ENGINEERING, DOCUMENTATION]
NAMES = [name for group in ORDER for name in COMMANDS[group]]
KEYS = ["wp14", "mitc4", "engineering", "benchmark", "build", "documentation", "bundle"]
SOURCE = ROOT.parent / "science"
LIMIT = 96 * 1024**2


def stage(i):
    return dict(stage=KEYS[i], platform="ubuntu-latest", limits=dict(seconds=profile()["minutes"][i]*60,
                memory_bytes=4*1024**3, pids=64, cpu_quota_us=200000, cpu_period_us=100000,
                scratch_bytes=2*1024**3, artifact_bytes=LIMIT))


def identity(m, env, event):
    require(m["repository"] == REPOSITORY and m["event"] == "workflow_dispatch"
            and m["run_attempt"] == 1 and m["ref"] in ("refs/heads/main", "refs/heads/working_0.3.1")
            and env["GITHUB_ACTOR"] == env["GITHUB_TRIGGERING_ACTOR"] == OWNER
            and env["GITHUB_WORKFLOW_REF"] == f"{REPOSITORY}/{PRODUCER}@{m['ref']}"
            and env["GITHUB_WORKFLOW_SHA"] == event["inputs"]["release_031_sha"] == m["sha"]
            and event["inputs"]["execute_engineering"] == "false" and m["science"] == SCIENCE
            and m["tests"] == TESTS and m["plan_sha256"] == PIN and m["m2j"] == 0
            and m["producer_sha256"] == sha(ROOT / PRODUCER) and m["minutes"] == profile()["minutes"]
            and m["catalogues"] == profile()["catalogues"] and m["budget_sha256"] == profile()["budget_sha256"]
            and m["privacy_base_sha"] == event["inputs"]["privacy_base_sha"] == profile()["reference"]["head"],
            "unapproved producer identity")


def fixtures(tmp, rows):
    require(len(rows) == 12 and digest(canonical(rows)) ==
            "c2848b70501c14c5861ac097ca1c3f334fc06031f0c2a22c6224cf40a942de87", "fixture scope")
    for item in rows:
        record = get("git/blobs/"+item["blob"])
        raw = base64.b64decode(record["content"])
        require(record["sha"] == item["blob"] and record["encoding"] == "base64"
                and digest(raw) == item["git_sha256"], "fixture provenance")
        if item["conversion"] != "NONE":
            require(b"\r" not in raw and item["conversion"].startswith("Explicit CRLF"), "conversion")
            raw = raw.replace(b"\n", b"\r\n")
        require(len(raw) == item["bytes"] and digest(raw) == item["sha256"], "fixture checksum")
        dest = tmp/"inputs"/item["path"]
        dest.parent.mkdir(parents=True, exist_ok=True)
        with dest.open("xb") as f:
            f.write(raw)


def admit(tmp):
    m = load_approved_manifest(ROOT, allow_031_dispatch=True)
    identity(m, os.environ, read(Path(os.environ["GITHUB_EVENT_PATH"])))
    equal(transfer("HEAD"), m["governance_delta"], "producer delta")
    check_source(SOURCE, contract())
    check_reference(m["reference"], m)
    subprocess.run([sys.executable, "-B", "scripts/check_privacy_diff.py", "--base", m["privacy_base_sha"]],
                   cwd=ROOT, check=True)
    scope(profile())
    require(sys.platform == "linux" and sys.version_info[:2] == (3, 13), "runner")
    if os.environ["GITHUB_JOB"] == "engineering-031":
        fixtures(tmp, m["research_files"])
    save(tmp/"admission.json", m)


def verify_inputs(tmp):
    p = profile()
    require(sha(tmp/"wp.zip") == p["wp_sha256"] and
            sha(SOURCE/"qualification/0_2_9/wp14/wp14_r23_recovered_evidence_manifest.json") == p["wp_manifest"],
            "recovered archive")
    for ref in p["wp_refs"]:
        require(rev(SOURCE, ref+"^{commit}") == ref, "wrong historical source")
    subprocess.run([sys.executable, "scripts/prepare_wp14_recovered_evidence.py", "--archive", str(tmp/"wp.zip"),
                    "--archive-root", str(tmp/"wp")], cwd=SOURCE, check=True)


def check_cases(key, outcomes, p):
    require(outcomes and all(v == "PASS" for v in outcomes.values()), "failed or skipped "+key)
    if key == "wp14":
        equal(outcomes, dict.fromkeys(p["wp14"], "PASS"), "WP14 selection")
    else:
        require(digest(canonical(sorted(outcomes))) == p["catalogues"][key]
                and len(outcomes) == p["counts"][key], "selection drift "+key)


# Loaded in the actual pytest process, including the nested verify-all process.
_reports = {}


def pytest_collection_finish(session):
    key = os.environ.get("QF_EXT_KEY")
    if key:
        nodes = [item.nodeid for item in session.items]
        require(len(set(nodes)) == len(nodes), "duplicate test")
        check_cases(key, dict.fromkeys(nodes, "PASS"), profile())


def pytest_runtest_logreport(report):
    if os.environ.get("QF_EXT_KEY"):
        _reports.setdefault(report.nodeid, []).append((report.when, report.outcome, hasattr(report, "wasxfail")))


def pytest_sessionfinish(session, exitstatus):
    if os.environ.get("QF_EXT_KEY"):
        expected = [(phase, "passed", False) for phase in ("setup", "call", "teardown")]
        save(Path(os.environ["QF_RELEASE_EVIDENCE"])/"node-results.jsonl",
             {node: "PASS" if phases == expected else "REJECTED" for node, phases in _reports.items()})


def worker(i, tmp):
    scope(profile())
    key = KEYS[i]
    out = Path(os.environ["QF_RELEASE_EVIDENCE"])
    wd = SOURCE
    if i in (4, 5):
        # The checked-out source is read-only. Only the bounded scratch receives generated files.
        wd = out/"docs-source"
        subprocess.run(["git", "clone", "--no-checkout", "--shared", str(SOURCE), str(wd)], check=True)
        git(wd, "checkout", "--detach", TESTS)
        check_source(wd, contract())
    os.environ.update(PYTHONPATH=os.pathsep.join(str(p) for p in (ROOT/"scripts", wd/"src", wd,
                      wd/"tests/unit", wd/"tests/verification")), PYTHONPYCACHEPREFIX=str(out/"bytecode"),
                      PYTEST_ADDOPTS="-p no:cacheprovider --import-mode=importlib",
                      QF_SOLVER_RUN_RECOVERED_EVIDENCE="1", QF_SOLVER_EVIDENCE_ARCHIVE_ROOT=str(tmp/"wp"))
    if i in (0, 2, 3, 5):
        os.environ.update(QF_EXT_KEY=key, PYTEST_PLUGINS="ci_031_producer")
    if i == 2:
        os.environ["QF_RESEARCH_ARCHIVE_ROOT"] = str(tmp/"inputs")
    if i == 5:
        with zipfile.ZipFile(tmp/"build/node-results.jsonl") as archive:
            for name in archive.namelist():
                require(name.startswith(("docs/generated/", "docs/assets/generated/"))
                        and (wd/name).resolve().is_relative_to(wd), "unsafe documentation member")
                archive.extract(name, wd)
        os.environ["QF_SOLVER_RUN_EVIDENCE"] = "1"
    args = [["-m", "pytest", "-q", *profile()["wp14"]], ["qf_solver.py", "verify"],
            ["qf_solver.py", "verify-all", "--profile", "engineering", "--json-report", str(out/"coverage.json")],
            ["-m", "pytest", "-m", "benchmark"], ["scripts/build_docs.py", "--profile", "engineering"],
            ["-m", "pytest", "tests/documentation"]]
    if i == 6:
        require((tmp/"proof/docs_manifest.json").is_file() and (tmp/"proof/review_readiness.json").is_file(),
                "documentation missing")
        print("Documentation evidence prepared", sha(tmp/"proof/docs_manifest.json"))
        return
    subprocess.run([sys.executable, *args[i]], cwd=wd, check=True)
    if i == 4:
        with zipfile.ZipFile(out/"node-results.jsonl", "x", zipfile.ZIP_DEFLATED) as z:
            for root in ("docs/generated", "docs/assets/generated"):
                for file in sorted((wd/root).rglob("*")):
                    if file.is_file():
                        require(not file.is_symlink(), "linked document")
                        z.write(file, file.relative_to(wd).as_posix())


def mitc4(log):
    text = log.decode()
    rows = [line[:38].strip() for line in text.splitlines()
            if re.fullmatch(r".{38}\s+\S+\s+\S+\s+PASS\s+.*", line)]
    require(text.strip().endswith("GLOBAL STATUS: PASS") and len(rows) == len(set(rows)), "MITC4 table")
    return dict.fromkeys(rows, "PASS")


def record(i, folder, proof):
    key = KEYS[i]
    receipt = read(folder/"supervisor.json")
    validate_supervisor(stage(i), receipt)
    require(receipt["elapsed_seconds"] > 0, "missing supervision")
    log = (folder/"pytest.log").read_bytes()
    require(log, "empty log")
    for name in ("pytest.log", "supervisor.json"):
        with (proof/(key+"-"+name)).open("xb") as f:
            f.write((folder/name).read_bytes())
    nodefile = folder/"node-results.jsonl"
    if i == 4:
        with zipfile.ZipFile(nodefile) as z:
            for name in ("docs_manifest.json", "review_readiness.json"):
                with (proof/name).open("xb") as f:
                    f.write(z.read("docs/generated/"+name))
    elif i != 6:
        outcomes = mitc4(log) if i == 1 else json.loads(nodefile.read_bytes(), object_pairs_hook=unique_keys)
        check_cases(key, outcomes, profile())
        save(proof/(key+".json"), outcomes)
    if i == 2:
        save(proof/"verify-all.json", read(folder/"coverage.json"))


def assemble(files, spec):
    p = profile()
    outcomes, groups = {}, {}
    for i, key in enumerate(KEYS):
        log = key+"-pytest.log"
        r = json.loads(files[key+"-supervisor.json"], object_pairs_hook=unique_keys)
        validate_supervisor(stage(i), r)
        require(files[log] and r["elapsed_seconds"] > 0, "incomplete command")
        group = ORDER[0 if i == 0 else 1 if i <= 2 else 2]
        groups.setdefault(group, []).append(dict(name=NAMES[i], status="PASS", exit_code=r["exit_code"], attempt=1,
            elapsed_seconds=r["elapsed_seconds"], supervisor="COMPLETED_WITHIN_LIMITS", log=log,
            log_sha256=digest(files[log]), receipt_sha256=digest(files[key+"-supervisor.json"])))
        if key in p["catalogues"] or key == "wp14":
            outcomes[key] = json.loads(files[key+".json"], object_pairs_hook=unique_keys)
            check_cases(key, outcomes[key], p)
    equal(mitc4(files["mitc4-pytest.log"]), outcomes["mitc4"], "MITC4 mismatch")
    generated = {k: digest(files[k]) for k in ("docs_manifest.json", "review_readiness.json")}
    doc = json.loads(files["docs_manifest.json"], object_pairs_hook=unique_keys)
    require(doc["profile"] == "engineering" and doc["source_sha"] == TESTS and doc["qualification_campaign"]["status"] == "PASS",
            "documentation qualification")
    return dict(science=SCIENCE, tests=TESTS, tree=contract()["source"]["tree"], producer=spec["head"],
                run_id=spec["run_id"], attempt=1, m2j_credits=0, budget_sha256=p["budget_sha256"],
                archive_sha256=p["wp_sha256"], manifest_sha256=p["wp_manifest"], recovered_evidence=True,
                groups=groups, wp14_cases=outcomes.pop("wp14"), outcomes=outcomes, generated=generated,
                engineering_docs=True, evidence_enabled=True, report_sha256=digest(files["verify-all.json"]))


def validate_bundle(files, spec):
    expected = {key + suffix for key in KEYS for suffix in ("-pytest.log", "-supervisor.json")}
    expected.update(key+".json" for key in ("wp14", *profile()["catalogues"]))
    require(set(files) == expected | {"controls.json", "docs_manifest.json", "review_readiness.json", "verify-all.json"},
            "unexpected bundle contents")
    require(sum(map(len, files.values())) <= 128*1024**2, "proof too large")
    equal(json.loads(files["controls.json"], object_pairs_hook=unique_keys), assemble(files, spec),
          "changed controls or receipts")
    extended(files, spec, ORDER)


def run(i, tmp):
    m = read(tmp/"admission.json")
    require(m["sha"] == rev(ROOT, "HEAD") and str(m["run_id"]) == os.environ["GITHUB_RUN_ID"], "stale admission")
    scope(profile())
    check_source(SOURCE, contract())
    folder = tmp/KEYS[i]
    proof = tmp/"proof"
    proof.mkdir(exist_ok=True)
    args = linux_args(stage(i), folder, [sys.executable, "-B", str(Path(__file__).resolve()), "worker", str(i), str(tmp)])
    subprocess.run(args, cwd=SOURCE, check=True)
    record(i, folder, proof)
    if i == 6:
        spec = dict(head=m["sha"], run_id=m["run_id"], separate_budget_sha256=m["budget_sha256"],
                    catalogues=m["catalogues"])
        files = {f.name: f.read_bytes() for f in proof.iterdir()}
        files["controls.json"] = canonical(assemble(files, spec))
        validate_bundle(files, spec)
        require(sum(map(len, files.values())) < LIMIT-65536, "proof upload cap")
        save(proof/"controls.json", assemble(files, spec))


if __name__ == "__main__":
    action, *argv = sys.argv[1:]
    if action == "worker":
        worker(int(argv[0]), Path(argv[1]))
    else:
        temp = Path(os.environ["RUNNER_TEMP"])/"qf031-ext"
        temp.mkdir(exist_ok=True)
        if action == "admit":
            admit(temp)
        elif action == "recover":
            verify_inputs(temp)
        elif action == "run":
            run(int(argv[0]), temp)
        else:
            raise ValueError("unknown step")
