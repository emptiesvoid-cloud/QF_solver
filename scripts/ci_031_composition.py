"""Prospective 0.3.1 engineering contract. No legacy verify-all or historical promotion."""
from __future__ import annotations

import base64
import importlib.metadata
import json
import math
import os
from pathlib import Path
import subprocess
import sys
import xml.etree.ElementTree as ET

from ci_031_checks import (DOCUMENTATION, ENGINEERING, WP14, artifact, check_reference, get)
from ci_031_contract import (OWNER, PIN, REPOSITORY, ROOT, SCIENCE, TESTS, canonical, check_source, contract,
                             digest, equal, git, read, require, rev, save, sha)
from ci_031_convergence import PRODUCER, profile, transfer
from ci_031_producer import mitc4, verify_inputs
from ci_031_results import validate_supervisor
from ci_031_serial import linux_args
from ci_verify_pypi_030 import unique_keys

PLAN = ".github/release-data/0.3.1/composition.json"
LOCK = "45b4f745019f2014be50fffba8c091e232bc78ff212b079999d248153adbadc0"
REF = "refs/heads/ci/qf-031-final-governance"
ENVIRONMENT = "qf-031-engineering"
SOURCE = ROOT.parent/"science"
STEPS = {WP14: ["Verify recovered WP14 archive", "Run nine recovered assertions"],
         ENGINEERING: ["Full MITC4 benchmarks", "Run additional checks on frozen tests", "Verify public CLI routes"],
         DOCUMENTATION: ["Run controlled mesh cases", "Run public documentation assertions", "Seal composed evidence"]}
CLI = [["-m", "compileall", "-q", "src", "scripts", "tests", "qf_solver.py", "mitc4_solver.py"],
       ["qf_solver.py", "verify", "--quick"], ["mitc4_solver.py", "verify", "--quick"],
       ["qf_solver.py", "verify-tet10"]]
KEYS = ["wp14", "mitc4", "engineering", "cli", "benchmark", "documentation"]


def plan():
    require(sha(ROOT/PLAN) == LOCK, "unknown composition")
    return read(ROOT/PLAN)


def hashed(obj):
    return digest(canonical(obj))


def validate_plan(p):
    require(p["source"] == SCIENCE and p["tests"] == TESTS and p["reference"] == profile()["reference"]
            and p["m2j"] == 0 and p["attempt"] == 1 and len(p["extra"]) == 616, "wrong release")
    equal(p["caps"], dict(zip(KEYS, [900, 1200, 3600, 1200, 3300, 1800])), "unexpected budget")
    require(sum(p["caps"].values()) <= 13200, "supervisor budget")
    equal(p["select"]["wp14"], profile()["wp14"], "WP14 selection")
    for section in ("engineering", "benchmark", "documentation"):
        inventory = p["extra" if section == "engineering" else section]
        equal(p["select"][section], sorted(n for n, v in inventory.items() if v.startswith("B_")), section)
    equal(p["fast"], sorted(n for n, v in p["extra"].items() if v == "E_FAST"), "fast catalogue")
    require(len(p["fast"]) == 36 and [len(p["select"][k]) for k in ("wp14", "engineering", "benchmark",
            "documentation")] == [9, 60, 12, 24], "selection missing")
    equal(p["full_catalogues"], profile()["catalogues"], "initial comparison")
    for k in ("benchmark", "documentation", "mitc4"):
        require(hashed(sorted(p[k])) == p["full_catalogues"][k], "inventory "+k)


def reuse(p, ledger):
    """Reconstruct every original terminal outcome from the authenticated partition indexes."""
    validate_plan(p)
    rules = p["transfer"]
    contents = json.loads(git(ROOT, "show", TESTS+":.github/ci/main-software-scope.json"))
    entries = contents["profiles"]["quality-reference"]["partitions"]
    result = {}
    for stage in ledger["stages"][:6]:
        key = stage["stage"]
        nodes = entries[key]
        pin = rules["stages"][key]
        require(stage["result"] == "PASS" and stage["attempt"] == 1 and not stage["failed"]
                and len(nodes) == pin["count"] == stage["passed"] + len(stage["skipped"])
                and hashed(sorted(nodes)) == pin["selection"]
                and stage["evidence"]["node-results.jsonl"] == pin["node_results"], "R5 partition")
        for node in nodes:
            require(node not in result and node not in p["extra"], "duplicate or replay")
            reason = stage["skipped"].get(node, "")
            result[node] = [key, "SKIPPED" if reason else "PASS", reason]
    equal({k: v[2] for k, v in result.items() if v[2]}, rules["omissions"], "R5 omissions")
    require(len(result) == 5320 and len(rules["omissions"]) == 9 and hashed(result) == rules["outcomes"]
            and hashed(sorted(set(result) | set(p["extra"]))) == p["full_catalogues"]["engineering"],
            "incomplete reconciliation")
    require(not set(result).intersection(n for group in p["select"].values() for n in group), "forbidden replay")
    return dict(reference=p["reference"], original_outcomes_sha256=hashed(result), transferred_pass=5311,
                omissions=rules["omissions"], runtime=rules["runner"], scope=rules["scope"], rerun=0)


def verify_signed(envelope, p):
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
    m = envelope["manifest"]
    Ed25519PublicKey.from_public_bytes(bytes.fromhex(p["public_key"])).verify(
        bytes.fromhex(envelope["signature"]), canonical(m))
    return m


def dispatch(head, run_id, fast):
    p = plan()
    require(type(run_id) is int and run_id > 0 and rev(ROOT, head+"^") == p["parent"]
            and git(ROOT, "show", "-s", "--format=%P", head).decode().split() == [p["parent"]], "producer history")
    return dict(repository=REPOSITORY, event="workflow_dispatch", ref=REF, sha=head, parents=[p["parent"]],
                run_id=run_id, run_attempt=1, workflow=PRODUCER, workflow_sha256=digest(git(ROOT, "show", head+":"+PRODUCER)),
                environment=ENVIRONMENT, science=SCIENCE, tests=TESTS, plan_sha256=PIN, composition=LOCK,
                reference=p["reference"], governance_delta=transfer(head), m2j=0, caps=p["caps"],
                transfer="ACCEPT_EXACT_SOURCE_EVIDENCE_ONLY", fast=fast)


def verify_fast(fast, head, p, *, pr=228, base=None):
    require(fast["event"] == "pull_request" and fast["head"] == head
            and fast["workflow"] == ".github/workflows/qf-031-fast.yml"
            and fast["name"] == f"qf-031-fast-receipt-{fast['run_id']}-1", "fast source")
    files = artifact(fast, ["qf-031-fast"], {"qf-031-fast": ["Run the closed no-FEM validation catalogue"]})
    data = json.loads(files["qf-031-fast-receipt.json"], object_pairs_hook=unique_keys)
    identity = data["identity"]
    require(data["status"] == "PASS" and data["tests_expected"] == data["tests_run"] == 36
            and data["errors"] == data["skipped"] == data["failures"] == 0
            and identity["pr"] == pr and identity["attempt"] == 1 and identity["head"] == head
            and identity["run_id"] == fast["run_id"] and identity["tree"] == rev(ROOT, head+"^{tree}")
            and identity["executed"] == fast["merge_sha"] and identity["parents"] == [identity["base"], head],
            "fast outcomes")
    if pr != 228:
        require(pr == 231 and base and identity["base"] == base and identity["event"] == "pull_request"
                and identity["ref"] == f"refs/pull/{pr}/merge", "wrong corrective PR")
    equal(sorted(row["test"].split(".")[-1] for row in data["tests"]),
          sorted(n.split("::")[-1] for n in p["fast"]), "fast identifiers")
    return hashed(data)


FAILED_HEAD = "05d92ccb512a9795d87c9e685f733d7b9d854759"
FAILED_RUN = 52002665546
TAIL_HEAD = "15f24ad291f884b9a95050d899162cef3a30f1dc"
TAIL_RUN = 52003979789
REMAINING = ("documentation",)


def prior_failure():
    run = get(f"actions/runs/{FAILED_RUN}")
    require(run["head_sha"] == FAILED_HEAD and run["id"] == FAILED_RUN and run["run_attempt"] == 1
            and run["event"] == "workflow_dispatch" and run["path"] == PRODUCER
            and run["repository"]["full_name"] == REPOSITORY and run["actor"]["login"] == OWNER
            and run["status"] == "completed" and run["conclusion"] == "failure", "failed run required")
    jobs = get(f"actions/runs/{FAILED_RUN}/attempts/1/jobs?per_page=100")
    require(jobs["total_count"] == len(jobs["jobs"]) == 4, "unexpected failed producer")
    by_name = {j["name"]: j for j in jobs["jobs"]}
    equal({k: v["conclusion"] for k, v in by_name.items()},
          {WP14: "success", ENGINEERING: "failure", DOCUMENTATION: "skipped",
           "Verify engineering admission only": "skipped"}, "not eligible")
    j = by_name[ENGINEERING]
    require(j["id"] == 160787221695 and j["head_sha"] == FAILED_HEAD, "original job")
    for step, expected in zip(STEPS[ENGINEERING], ["success", "failure", "skipped"]):
        equal([s["conclusion"] for s in j["steps"] if s["name"] == step], [expected], "already executed")
    a = get("actions/artifacts/17933258936")
    require(not a["expired"] and a["workflow_run"]["id"] == FAILED_RUN and a["digest"] ==
            "sha256:3baddc4f21b9577a410ad726508f9cd472d51692f00047d1d39819d34e059100", "prior logs")
    tail = get(f"actions/runs/{TAIL_RUN}")
    require(tail["id"] == TAIL_RUN and tail["run_attempt"] == 1 and tail["head_sha"] == TAIL_HEAD
            and tail["repository"]["full_name"] == REPOSITORY and tail["event"] == "workflow_dispatch"
            and tail["actor"]["login"] == OWNER and tail["path"] == PRODUCER
            and tail["status"] == "completed" and tail["conclusion"] == "failure", "failed remaining run")
    prior = get(f"actions/runs/{TAIL_RUN}/attempts/1/jobs?per_page=100")
    require(prior["total_count"] == len(prior["jobs"]) == 5, "unexpected remaining jobs")
    job, = [j for j in prior["jobs"] if j["conclusion"] != "skipped"]
    require(job["id"] == 160790563439 and job["head_sha"] == TAIL_HEAD and job["conclusion"] == "failure",
            "wrong remaining job")
    for key, result in zip(("cli", "benchmark", "documentation"), ("success", "failure", "skipped")):
        equal([s["conclusion"] for s in job["steps"] if s["name"] == f"Record remaining {key} evidence"],
              [result], "documentation was not skipped")
    record = get("actions/artifacts/17933982740")
    require(not record["expired"] and record["workflow_run"]["id"] == TAIL_RUN and record["digest"] ==
            "sha256:6f812829b2e29792271e55422ebd0d4c1eb4d844be6554662e2bc679308856c3", "remaining logs")


def remaining_manifest(head, run_id, fast):
    p = plan()
    require(type(run_id) is int and run_id > 0 and run_id not in (FAILED_RUN, TAIL_RUN)
            and git(ROOT, "show", "-s", "--format=%P", head).decode().split() == [TAIL_HEAD], "remaining history")
    return dict(repository=REPOSITORY, event="workflow_dispatch", ref=REF, sha=head, parents=[TAIL_HEAD],
                run_id=run_id, run_attempt=1, workflow=PRODUCER, workflow_sha256=digest(git(ROOT, "show", head+":"+PRODUCER)),
                environment=ENVIRONMENT, science=SCIENCE, tests=TESTS, plan_sha256=PIN, composition=LOCK,
                reference=p["reference"], governance_delta=transfer(head), m2j=0, caps={k: p["caps"][k] for k in REMAINING},
                transfer="ACCEPT_EXACT_SOURCE_EVIDENCE_ONLY", fast=fast, prior_failure=FAILED_RUN, tail_failure=TAIL_RUN,
                disposition="ENGINEERING_FAILED_NO_PROMOTION")


def check_remaining(m, key):
    require(m["prior_failure"] == FAILED_RUN and m["tail_failure"] == TAIL_RUN
            and m["disposition"] == "ENGINEERING_FAILED_NO_PROMOTION"
            and key in REMAINING and m["caps"] == {k: plan()["caps"][k] for k in REMAINING}, "forbidden replay")


def admit(tmp, remaining=False):
    env = os.environ
    ev = read(Path(env["GITHUB_EVENT_PATH"]))
    p = plan()
    envelope = json.loads(base64.b64decode(env["QF_COMPOSE_ENVELOPE"], validate=True), object_pairs_hook=unique_keys)
    m = verify_signed(envelope, p)
    head = rev(ROOT, "HEAD")
    from ci_031_completion import PARENT, manifest
    factory = manifest if remaining else dispatch
    base = PARENT if remaining else p["parent"]
    equal(m, factory(head, int(env["GITHUB_RUN_ID"]), m["fast"]), "dispatch differs from PC admission")
    require(env["GITHUB_ACTOR"] == env["GITHUB_TRIGGERING_ACTOR"] == OWNER
            and env["GITHUB_WORKFLOW_REF"] == f"{REPOSITORY}/{PRODUCER}@{REF}"
            and env["GITHUB_EVENT_NAME"] == "workflow_dispatch" and env["GITHUB_RUN_ATTEMPT"] == "1"
            and env["GITHUB_REPOSITORY"] == ev["repository"]["full_name"] == REPOSITORY
            and env["GITHUB_REF"] == REF and ev["ref"] in (REF, REF.removeprefix("refs/heads/"))
            and head == env["GITHUB_SHA"] == env["GITHUB_WORKFLOW_SHA"] == ev["inputs"]["release_031_sha"]
            and ev["inputs"].get("remaining_031", "false") == str(remaining).lower()
            and ev["inputs"]["compose_031"] == str(not remaining).lower() and ev["inputs"]["execute_engineering"] == "false"
            and ev["inputs"]["privacy_base_sha"] == base, "unexpected event")
    if remaining:
        prior_failure()
    require(not git(ROOT, "status", "--porcelain") and sha(ROOT/PRODUCER) == m["workflow_sha256"], "checkout")
    subprocess.run([sys.executable, "-B", "scripts/check_privacy_diff.py", "--base", base], cwd=ROOT, check=True)
    if remaining:
        from ci_031_checks import original_ledger
        require(m["transfer"] == "R5_HISTORICAL_ONLY", "no implicit R5 transfer")
        original_ledger(p["reference"])
    else:
        reuse(p, check_reference(p["reference"], m))
    verify_fast(m["fast"], head, p)
    save(tmp/"admission.json", envelope)


def limits(key):
    return dict(stage="composed-"+key, platform="ubuntu-latest", limits=dict(seconds=plan()["caps"][key],
                memory_bytes=4294967296, pids=64, cpu_quota_us=200000, cpu_period_us=100000,
                scratch_bytes=2147483648, artifact_bytes=96*1024**2))


def worker(tmp, key):
    from ci_031_worker import run_tests
    out = Path(os.environ["QF_RELEASE_EVIDENCE"]).resolve(strict=True)
    require(Path.cwd() == SOURCE and rev(SOURCE, "HEAD") == TESTS
            and Path(os.environ["TEMP"]).resolve() == out and os.environ["PYTEST_DISABLE_PLUGIN_AUTOLOAD"] == "1",
            "unbounded worker")
    os.environ.update(HYPOTHESIS_STORAGE_DIRECTORY=str(out/"hypothesis"), MKL_NUM_THREADS="1",
                      PYTHONPYCACHEPREFIX=str(out/"bytecode"))
    sys.path[:0] = [str(SOURCE/"src"), str(SOURCE)]
    from importlib.util import find_spec
    require(Path(find_spec("solveur").origin).resolve() == SOURCE/"src/solveur/__init__.py", "solver origin")
    if key == "wp14":
        os.environ.update(QF_SOLVER_RUN_RECOVERED_EVIDENCE="1", QF_SOLVER_EVIDENCE_ARCHIVE_ROOT=str(tmp/"wp"))
    if key in plan()["select"]:
        return run_tests(plan()["select"][key], {}, "composed-"+key, out)
    require(key in ("mitc4", "cli"), "unexpected command")
    commands = CLI if key == "cli" else [["qf_solver.py", "verify"]]
    records = []
    for args in commands:
        code = subprocess.run([sys.executable, *args], cwd=SOURCE).returncode
        records.append(dict(argv=args, code=code))
        if code:
            return code
    save(out/"coverage.json", records)
    return 0


def runtime():
    require(sys.platform == "linux" and sys.version_info[:2] == (3, 13), "runner")
    versions = {k: importlib.metadata.version(k) for k in ("numpy", "scipy", "pytest", "coverage", "gmsh")}
    equal(versions, dict(numpy="2.2.6", scipy="1.15.2", pytest="8.4.1", coverage="7.9.2", gmsh="4.15.2"),
          "runtime drift")
    return dict(python=sys.version.split()[0], libraries=versions, platform=sys.platform)


def decode(raw):
    return json.loads(raw, object_pairs_hook=unique_keys)


def validate_group(files, key, p):
    def get(name):
        return files[key+"-"+name]
    r = decode(get("supervisor.json"))
    validate_supervisor(limits(key), r)
    log = get("pytest.log")
    require(log and 0 < r["elapsed_seconds"] <= p["caps"][key], "no evidence or time")
    if key in p["select"]:
        rows = [decode(s) for s in get("node-results.jsonl").splitlines()]
        nodes = p["select"][key]
        equal(sorted(row["nodeid"] for row in rows), sorted(nodes), "incomplete selection")
        require(all(row["outcome"] == "PASS" and math.isfinite(row["seconds"]) and row["seconds"] >= 0
                    for row in rows), "non-pass")
        cases = list(ET.fromstring(get("junit.xml")).iter("testcase"))
        require(len(cases) == len(nodes) and all(not any(c.find(k) is not None
                for k in ("skipped", "failure", "error")) for c in cases), "JUnit disagree")
        results = {row["nodeid"]: row["outcome"] for row in rows}
    else:
        expected = CLI if key == "cli" else [["qf_solver.py", "verify"]]
        equal(decode(get("coverage.json")), [dict(argv=a, code=0) for a in expected], "CLI trace")
        results = expected
        if key == "mitc4":
            results = mitc4(log)
            equal(results, dict.fromkeys(p["mitc4"], "PASS"), "MITC4 table")
    return dict(seconds=r["elapsed_seconds"], results=results, log_sha256=digest(log))


def assemble(files, m, ledger, fast_hash):
    p = plan()
    expected = {"admission.json", "runtime.json"}
    for k in KEYS:
        expected.update(k+"-"+v for v in ["supervisor.json", "pytest.log"] +
                        (["node-results.jsonl", "junit.xml"] if k in p["select"] else ["coverage.json"]))
    require(set(files) == expected and sum(map(len, files.values())) <= 95*1024**2, "wrong proof inventory")
    groups = {k: validate_group(files, k, p) for k in KEYS}
    total = sum(v["seconds"] for v in groups.values())
    require(total <= 13200, "budget exceeded")
    return dict(verdict="PASS_CORRECTIVE_COMPLEMENT_ONLY", composition=LOCK, science=SCIENCE, tests=TESTS,
                producer=m["sha"], run_id=m["run_id"], attempt=1, tree=m["governance_delta"]["tree"],
                reference=reuse(p, ledger), fast_receipt=fast_hash, groups=groups, elapsed_seconds=total,
                excluded={n: v for n, v in p["extra"].items() if not v.startswith(("B_", "E_"))},
                separate_documentation=p["documentation"], separate_benchmarks=p["benchmark"],
                exclusions=p["exclusions"], evidence={n: digest(b) for n, b in files.items()}, m2j=0)


def load_files(folder):
    return {f.name: f.read_bytes() for f in folder.iterdir()}


def validate_bundle(files, m, ledger, fast_hash):
    raw = files["controls.json"]
    equal(decode(raw), assemble({k: v for k, v in files.items() if k != "controls.json"}, m, ledger, fast_hash),
          "tampered composition")


def execute(tmp, key):
    require(key in KEYS, "unlisted phase")
    check_source(SOURCE, contract())
    proof = tmp/"proof"
    proof.mkdir(exist_ok=True)
    if not (proof/"admission.json").exists():
        save(proof/"admission.json", read(tmp/"admission.json"))
        save(proof/"runtime.json", runtime())
    equal(read(proof/"admission.json"), read(tmp/"admission.json"), "cross-run evidence")
    equal(read(proof/"runtime.json"), runtime(), "changed runner")
    folder = tmp/key
    cmd = [sys.executable, "-B", str(Path(__file__).resolve()), "worker", key, str(tmp)]
    subprocess.run(linux_args(limits(key), folder, cmd), cwd=SOURCE, check=True)
    for name in ("supervisor.json", "pytest.log", "node-results.jsonl", "junit.xml", "coverage.json"):
        if (folder/name).is_file():
            with (proof/(key+"-"+name)).open("xb") as f:
                f.write((folder/name).read_bytes())
    validate_group(load_files(proof), key, plan())
    check_source(SOURCE, contract())


def seal(tmp):
    proof = tmp/"proof"
    m = verify_signed(read(tmp/"admission.json"), plan())
    equal(read(proof/"admission.json"), read(tmp/"admission.json"), "mixed producer")
    ledger = check_reference(m["reference"], m)
    fast = verify_fast(m["fast"], m["sha"], plan())
    save(proof/"controls.json", assemble(load_files(proof), m, ledger, fast))
    validate_bundle(load_files(proof), m, ledger, fast)


def verify(manifest, context):
    spec = manifest["extended"][context]
    equal(manifest["extended"], dict.fromkeys(STEPS, spec), "inconsistent complementary evidence")
    require(spec["event"] == "workflow_dispatch" and spec["workflow"] == PRODUCER
            and spec["name"] == f"qf031-controls-{spec['run_id']}-1" and spec["composition"] == LOCK
            and spec["run_id"] != manifest["reference"]["run_id"], "wrong producer")
    equal(transfer(spec["head"]), manifest["governance_delta"], "wrong producer tree")
    git(ROOT, "merge-base", "--is-ancestor", spec["head"], "HEAD")
    steps = {k: ["Authenticate protected dispatch", *v] for k, v in STEPS.items()}
    files = artifact(spec, list(STEPS), steps)
    m = verify_signed(decode(files["admission.json"]), plan())
    equal(m, dispatch(spec["head"], spec["run_id"], m["fast"]), "wrong signed event")
    validate_bundle(files, m, check_reference(m["reference"], manifest), verify_fast(m["fast"], m["sha"], plan()))


if __name__ == "__main__":
    action, *argv = sys.argv[1:]
    if action == "worker":
        raise SystemExit(worker(Path(argv[1]), argv[0]))
    tmp = Path(os.environ["RUNNER_TEMP"])/"qf031-ext"
    tmp.mkdir(exist_ok=True)
    if action == "admit":
        admit(tmp)
    elif action == "admit-remaining":
        admit(tmp, remaining=True)
    elif action == "remaining":
        key, = argv
        signed = verify_signed(read(tmp/"admission.json"), plan())
        check_remaining(signed, key)
        execute(tmp, key)
        validate_group(load_files(tmp/"proof"), key, plan())
    elif action == "recover":
        verify_inputs(tmp)
    elif action == "run":
        execute(tmp, argv[0])
    elif action == "seal":
        seal(tmp)
    else:
        raise ValueError("unapproved step")
