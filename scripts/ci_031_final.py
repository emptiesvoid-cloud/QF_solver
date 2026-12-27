"""Authenticate the protected 0.3.1 composition. No qualification is run by a reader."""
from __future__ import annotations

from collections import Counter
import base64
import os
import subprocess
import sys
import math
from pathlib import Path

# A spawned scientific child imports its target from the frozen source.
# Do not replay parent CI imports with pytest's inherited module search path.
if __name__ != "__mp_main__":
    import ci_031_r6_evidence as ref_reader
    import ci_031_evidence as history
    import ci_031_checks as checks
    import ci_031_composition as c
    import ci_031_r6_contract as r
    from ci_031_candidate_packages import (INPUTS, INSTALL_INDEX, SEALED, SOURCE, SOURCE_TREE,
                                           SRC_TREE, STAGING, verify_source)
    from ci_031_contract import ROOT, digest, equal, git, require, rev, sha
    from ci_031_r6_results import check_prefix
    WORKING = r.PR_BASE

TRANSFERS = "a7cb07bb7f5b808aa929fc682d40a22f3883aaa4a2bde8c61c9a727244089726"
MAIN = "73b8b8d6b0cacb4f980487cf84a5564515d09d28"
DATA = Path(".github/release-data/0.3.1")
INPUT_PIN = "8b31c8909dc7d9802336b670dc8539579d45b887fbf20f88eeae435e72ae2794"
HISTORICAL = "4ba029c0c482ed59992efcb0a39156b6acac031748d3494cacc45dd8115202f7"
VERDICT = "QF_031_COMPLEMENTARY_ENGINEERING_PASS"
JOB = "Verify the 0.3.1 engineering complement"
STEPS = ["Authenticate and execute engineering complement", "Preserve authenticated engineering receipt"]
CAPS = dict(engineering=1200, documentation=900, mitc4=900, cli=600)
if __name__ != "__mp_main__":
    MESHES = {f"mesh{i:02d}": n for i, n in enumerate(c.plan()["select"]["benchmark"], 1)}
    CAPS.update(dict.fromkeys(MESHES, 180))
OBSERVED = {"mesh02", "mesh12"}
RESTRICTIONS = dict(G03="FAIL", WP14="HOLD_NOT_PROMOTED", HCT3="EXPERIMENTAL",
                    MITC4D_N_D="RESEARCH", zenodo=False, m2j=0, publication=False)


def sealed():
    from ci_031_publish import cells
    path = ROOT / DATA / "sealed-inputs.json"
    require(sha(path) == INPUT_PIN, "unreviewed inputs")
    d = c.verify_signed(c.decode(path.read_bytes()), c.plan())
    require(d["source"] == SOURCE == r.SCIENCE and d["source_tree"] == SOURCE_TREE
            and d["src_tree"] == SRC_TREE and d["test_tree"] == rev(ROOT, SOURCE+":tests")
            and d["installation_index"] == INSTALL_INDEX and d["inputs"] == INPUTS
            and d["transport"]["status"] == "PASS_PRIVATE_TRANSPORT_ONLY"
            and not d["transport"]["publish"] and not d["publish"] and d["m2j"] == 0,
            "source or installation binding")
    equal(d["sealed"], SEALED, "different assets")
    equal(d["staging"], STAGING, "different staging")
    equal(r.contract()["sealed"], SEALED, "reference assets")
    equal(r.contract()["staging"], STAGING, "reference staging")
    cells(d, SEALED["assets"])
    for row in d["cells"]:
        windows = row["os"] == "Windows"
        keys = ("commit", "tree") if windows else ("source_commit", "source_tree")
        other = ("source_commit", "source_tree") if windows else ("commit", "tree")
        require(row.get(keys[0]) == SOURCE and row.get(keys[1]) == SOURCE_TREE
                and not set(other).intersection(row) and row["m2j_credits_used"] == 0,
                "unbound or ambiguous installation")
    require(math.isclose(d["supervised_used"] + d["remaining"], 6776, rel_tol=0, abs_tol=1e-8)
            and d["ceiling"] == 6776 and sum(CAPS.values()) == 5760 <= d["remaining"]
            and d["scope_review_sha256"] == sha(ROOT / DATA / "scope-review.json"), "engineering budget")
    return d


def compact_history(historical):
    """Keep the original event, changed-dependency and replay decisions."""
    equal(c.hashed(historical), HISTORICAL, "historical disposition drift")
    equal(historical["extra"], c.plan()["extra"], "unreconciled identifier")
    t = historical["transfer"]
    return dict(events=historical["events"], mesh=historical["mesh"], wp14=historical["wp14"],
                transfer=dict(mesh=t["mesh"], groups=dict(engineering=t["groups"]["engineering"])))


def inputs():
    sealed()
    b = c.verify_signed(c.decode((ROOT / DATA / "candidate-proof.json").read_bytes()), c.plan())
    require(b["source"] == SOURCE == r.SCIENCE and b["tests"] == r.TESTS
            and b["scope"] == "R11_AND_COMPLEMENT_INPUTS" and b["inputs"] == INPUT_PIN
            and b["history_sha256"] == HISTORICAL and b["remaining"] == 6086.100933658 and b["m2j"] == 0,
            "candidate proof identity or budget")
    equal(b["restrictions"], RESTRICTIONS, "restrictions")
    equal(c.hashed(b["transfers"]), TRANSFERS, "changed transfer decisions")
    return b


def verified_inputs(b, summary):
    require(c.hashed(summary) == b["reference_sha256"] and summary["status"] == "PASS"
            and summary["run_id"] == b["reference"]["manifest"]["run_id"]
            and summary["head"] == b["reference"]["manifest"]["head"]
            and summary["science"] == SOURCE and summary["tests"] == r.TESTS
            and summary["tests_tree"] == r.contract()["tests"]["tree"] and summary["plan_sha256"] == r.PIN
            and summary["reference_pass"] == 5317 and len(summary["reference_skipped"]) == 9,
            "incomplete R11 reference or unverified digest")
    return b, summary, b["transfers"]


def verified_history():
    """Revalidate the original evidence with its own immutable code and test tree."""
    import tempfile

    with tempfile.TemporaryDirectory() as work:
        prior = Path(work) / "prior"
        subprocess.run(["git", "clone", "--quiet", "--shared", "--config", "core.autocrlf=false",
                        "--no-checkout", str(ROOT), str(prior)],
                       check=True)
        git(prior, "checkout", "--quiet", "--detach", MAIN)
        require(rev(prior, "HEAD") == MAIN and not git(prior, "status", "--porcelain")
                and not git(prior, "diff", "--name-only", history.PARENT, MAIN, "--", "src", "tests"),
                "unverified historical checkout")
        code = ("import sys; sys.path.insert(0, 'scripts'); import ci_031_evidence as h; "
                "from ci_031_contract import canonical; sys.stdout.buffer.write(canonical(h.verify()))")
        return compact_history(c.decode(subprocess.check_output([sys.executable, "-B", "-c", code], cwd=prior)))


def verify_transfers(historical):
    """Only unchanged archive guards with fully resolved dependencies may transfer again."""
    changed = history.changed(history.PARENT, SOURCE, "src")
    require(len(changed) == 20 and all(path.endswith(".py") for path in changed)
            and not history.changed(history.PARENT, SOURCE, "tests/conftest.py")
            and not history.changed(history.PARENT, SOURCE, "qualification"), "transfer boundary")
    modules = {path[4:-3].replace("/", ".") for path in changed}
    graph, dynamic = history.module_graph()
    guards = {n: item for n, item in historical["transfer"]["groups"]["engineering"].items()
              if item["disposition"] == "TRANSFERRED"}
    require(len(guards) == 36, "archive guard count")
    origins = {(node.split("::")[0], item["origin"]["tests"]) for node, item in guards.items()}
    for path, origin in origins:
        require(not history.changed(origin, SOURCE, path)
                and not history.changed(history.PARENT, SOURCE, path)
                and (ROOT/path).read_bytes() == git(ROOT, "show", SOURCE+":"+path), "modified guard")
        roots, opaque = history.test_roots(ROOT/path)
        seen = set()
        todo = list(roots)
        while todo:
            name = todo.pop()
            if name not in seen:
                seen.add(name)
                todo.extend(graph.get(name, ()))
        require(not opaque and not seen.intersection(dynamic | modules), "unresolved guard dependency")


def authenticate_upstream():
    """Only the producer needs the full dependency graph and all raw test data."""
    b = inputs()
    summary = ref_reader.verify(b["reference"])
    equal(verified_history(), b["transfers"], "different engineering history")
    verify_transfers(b["transfers"])
    return verified_inputs(b, summary)


def verify_ledger(b, summary, context):
    """Recheck the run, all six jobs, final ledger and the requested platform."""
    bundle = b["reference"]
    m = bundle["manifest"]
    require(m["run_id"] > 52107399259 and m["run_attempt"] == 1 and m["science"] == SOURCE
            and m["tests"] == r.TESTS and m["previous_run"] == 52107399259
            and m["plan_sha256"] == r.PIN and m["m2j_credits"] == 0, "wrong R11 reference")
    equal(c.hashed(m), summary["manifest_sha256"], "reference manifest changed")
    step = "Authenticate and execute the next serial segment"
    specs = bundle["artifacts"]
    require(set(specs) == set(r.GROUPS), "missing reference segments")
    for group, spec in specs.items():
        require(spec["run_id"] == m["run_id"] and spec["attempt"] == 1 and spec["head"] == m["head"]
                and spec["workflow"] == r.WORKFLOW and spec["event"] == "pull_request"
                and spec["name"] == f"qf031-{group}-{m['run_id']}-1", "reference origin")
        equal({k: spec[k] for k in ("artifact_id", "sha256", "name", "run_id", "attempt")},
              summary["artifacts"][group], "segment binding")
    files = checks.artifact(specs["finish"], r.GROUPS, {name: [step] for name in r.GROUPS})
    ledger = c.decode(files["ledger.json"])
    check_prefix(ledger, m, r.contract(), 16)
    require(ledger["outcome"] == "COMPLETE" and c.hashed(ledger) == summary["ledger_sha256"],
            "incomplete or changed reference ledger")
    equal(ledger["coverage"], summary["coverage"], "coverage drift")
    equal({k: v for row in ledger["stages"][:6] for k, v in row["skipped"].items()},
          summary["reference_skipped"], "omissions changed")
    if context in {"reference", "docs-tests", "linux310", "win310", "win313"}:
        group = "docs" if context == "docs-tests" else context
        files = checks.artifact(specs[group], [group], {group: [step]})
        start, stop = r.GROUPS[group]
        segment = c.decode(files["ledger.json"])
        check_prefix(segment, m, r.contract(), stop)
        equal(segment["stages"], ledger["stages"][:stop], "platform ledger mismatch")
        for stage in ledger["stages"][start:stop]:
            prefix = stage["stage"] + "/"
            equal({name[len(prefix):]: digest(data) for name, data in files.items() if name.startswith(prefix)},
                  stage["evidence"], "platform evidence drift")


def parents(sha1):
    return git(ROOT, "show", "-s", "--format=%P", sha1).decode().split()


def delta(head, summary):
    base = summary["head"]
    verify_source(head)
    equal(parents(head), [base], "producer must follow R11 head")
    require(not git(ROOT, "diff", "--name-only", SOURCE, head, "--", "src", "tests",
                    "qualification", "requirements", ".coveragerc-p0", "pyproject.toml", "README.md"),
            "scientific inputs changed")
    paths = git(ROOT, "diff", "--no-renames", "--name-only", base, head).decode().splitlines()
    from ci_031_closure import verify_delta, regular_files
    verify_delta(paths)
    regular_files(head, paths)
    return dict(tree=rev(ROOT, head+"^{tree}"), source_tree=SOURCE_TREE,
                files={f:digest(git(ROOT, "show", head+":"+f)) for f in paths})


def limits(key):
    stage = c.limits("benchmark" if key in MESHES else key)
    stage["limits"]["seconds"] = CAPS[key]
    return stage


def manifest(head, run_id, fast, verified):
    b, summary, historical = verified
    require(type(run_id) is int and run_id > summary["run_id"], "producer run")
    return dict(repository=c.REPOSITORY, event="workflow_dispatch", ref=c.REF,
                sha=head, parents=[summary["head"]], run_id=run_id, run_attempt=1,
                workflow=c.PRODUCER, workflow_sha256=digest(git(ROOT, "show", head+":"+c.PRODUCER)),
                environment=c.ENVIRONMENT, science=SOURCE, tests=r.TESTS, plan_sha256=r.PIN,
                composition=c.LOCK, reference=b["reference"], governance_delta=delta(head, summary),
                m2j=0, caps={key:limits(key) for key in CAPS}, fast=fast,
                phase="AUTHENTICATED_R11_COMPLEMENT", ceiling=sum(CAPS.values()),
                remaining=b["remaining"], inputs=INPUT_PIN, contract=c.hashed(b), selection=selection(historical))


def group(files, key, selection):
    p = c.plan()
    if key in MESHES:
        mapped = {"benchmark-" + n[len(key)+1:]: v for n, v in files.items() if n.startswith(key+"-")}
        p["select"]["benchmark"] = selection[key]
        p["caps"]["benchmark"] = CAPS[key]
        result = c.validate_group(mapped, "benchmark", p)
        c.validate_supervisor(limits(key), c.decode(mapped["benchmark-supervisor.json"]))
        if key in OBSERVED:
            record = c.decode(mapped["benchmark-audit.json"])
            obs = record["observations"]
            raw = base64.b64decode(obs["outputs_zip_base64"], validate=True)
            dynamic = key == "mesh02"
            if dynamic:
                equal(obs["negatives"], ["load", "operator", "damping", "grid", "singular", "timeout",
                                         "wrong", "nonfinite"], "dynamic counterchecks")
            else:
                failures = {"duplicate", "orthogonality", "normalization", "residual", "failure_then_expiry"}
                inconclusive = {"budget", "identity", "mass", "nonfinite", "storage", "expiry_after_first_success"}
                equal({n: v[0] for n, v in obs["negatives"].items()},
                      dict.fromkeys(failures, "FAIL") | dict.fromkeys(inconclusive, "INCONCLUSIVE"),
                      "modal counterchecks")
            require(record["source"] == SOURCE and record["tests"] == r.TESTS
                    and record["nodes"] == selection[key] and obs["code"] == 0 and obs["negatives"]
                    and len(obs["points" if dynamic else "pairs"]) == (8 if dynamic else 6)
                    and len(obs["summary"]["checks"]) == (3 if dynamic else 12)
                    and all(x["status"] == "PASS" for x in obs["summary"]["checks"])
                    and 0 < len(raw) < 24*1024**2 and digest(raw) == obs["outputs_zip_sha256"],
                    "incomplete command comparison")
            result["command_archive_sha256"] = digest(raw)
        return result
    if key in selection:
        p["select"][key] = selection[key]
    result = c.validate_group(files, key, p)
    c.validate_supervisor(limits(key), c.decode(files[key+"-supervisor.json"]))
    return result


def reconcile(historical, results, current, fast):
    p = c.plan()
    equal(c.hashed(historical), TRANSFERS, "historical disposition drift")
    t = historical["transfer"]
    named = t["groups"]["engineering"]
    equal(sorted(named), p["select"]["engineering"], "engineering inventory")
    replay = sorted(n for n, x in named.items() if x["disposition"] == "HISTORICAL_ONLY")
    equal(sorted(results["engineering"]["results"]), replay, "targeted replay")
    equal(sorted(results["documentation"]["results"]), p["select"]["documentation"], "documentary replay")
    require(len(replay) == 24 and len(t["mesh"]) == 10, "transfer count")
    equal(sorted(historical["mesh"]), p["select"]["benchmark"], "mesh selection")
    require(all(x["disposition"] == "TRANSFERRED" and not x["changed_dependencies"]
                for x in t["mesh"].values()), "unproven mesh transfer")
    meshes = {}
    for key, node in MESHES.items():
        require(key in results and results[key]["results"] == {node: "PASS"}, "missing current mesh")
        meshes[node] = dict(disposition="EXECUTED", run=current, source=SOURCE)
    extra = {}
    for n, category in sorted(p["extra"].items()):
        if category.startswith("B_"):
            record = named[n]
            if n in replay:
                require(results["engineering"]["results"][n] == "PASS", "failed new witness")
                item = dict(disposition="EXECUTED", run=current, source=SOURCE)
            else:
                require(record["disposition"] == "TRANSFERRED" and not record["reasons"]
                        and not record["changed_dependencies"], "unproven historical witness")
                origin = record["origin"]
                item = dict(disposition="TRANSFERRED", run=historical["events"][origin["event"]]["run_id"],
                            source=origin["source"], tests=origin["tests"])
        elif category == "E_FAST":
            require(n in p["fast"], "unexpected fast result")
            item = dict(disposition="FAST", run=fast["run_id"], source=fast["merge_sha"])
        elif category.startswith("C_"):
            item = dict(disposition="SEPARATE_QUALIFICATION")
        else:
            require(category.startswith("D_"), "unknown category")
            item = dict(disposition="RESERVED")
        extra[n] = dict(category=category, **item)
    totals = dict(Counter(x["disposition"] for x in extra.values()))
    equal(totals, dict(EXECUTED=24, TRANSFERRED=36, FAST=36, SEPARATE_QUALIFICATION=345, RESERVED=175),
          "supplementary dispositions")
    return dict(identifiers=extra, counts=totals, meshes=meshes, wp14=historical["wp14"])


def validate(files, m, verified):
    _, ref_summary, historical = verified
    require(len(files) == len(set(files)) and sum(map(len, files.values())) <= 95*1024**2, "evidence size")
    expected = {"admission.json", "runtime.json"}
    for k in CAPS:
        expected.update(k+"-"+v for v in ["supervisor.json", "pytest.log"] +
                        (["node-results.jsonl", "junit.xml"] if k in selection(historical) else ["coverage.json"]))
    expected.update(k+"-audit.json" for k in OBSERVED)
    equal(sorted(files), sorted(expected), "unexpected proof files")
    equal(c.verify_signed(c.decode(files["admission.json"]), c.plan()), m, "admission mismatch")
    fast_hash = c.verify_fast(m["fast"], m["sha"], c.plan(), pr=r.REGISTERED_PR, base=WORKING)
    groups = {k:group(files, k, selection(historical)) for k in CAPS}
    mapped = reconcile(historical, groups, m["run_id"], m["fast"])
    duration = sum(v["seconds"] for v in groups.values())
    require(0 < duration <= m["ceiling"] <= m["remaining"], "supervision budget")
    runtime = c.decode(files["runtime.json"])
    equal(runtime["libraries"], dict(numpy="2.2.6", scipy="1.15.2", pytest="8.4.1", coverage="7.9.2",
                                    gmsh="4.15.2"), "runtime versions")
    require(runtime["python"].startswith("3.13.") and runtime["platform"] == "linux", "runtime")
    return dict(verdict=VERDICT, science=SOURCE, tests=r.TESTS, source_tree=SOURCE_TREE, producer=m["sha"],
                tree=m["governance_delta"]["tree"], run=m["run_id"], attempt=1, restrictions=RESTRICTIONS,
                reference=ref_summary, fast_sha256=fast_hash, reference_history=c.plan()["reference"], groups=groups,
                reconciliation=mapped, wp14=historical["wp14"], diagnostic=historical["mesh"], runtime=runtime,
                installations=INSTALL_INDEX, assets=SEALED["assets"], seconds=duration,
                remaining=m["remaining"]-duration, hashes={n:digest(raw) for n,raw in files.items()})


def selection(historical):
    named = historical["transfer"]["groups"]["engineering"]
    return dict(engineering=sorted(n for n, x in named.items()
                                  if x["disposition"] == "HISTORICAL_ONLY"),
                documentation=c.plan()["select"]["documentation"],
                **{k: [n] for k, n in MESHES.items()})


def verify_release(spec, head, context=None):
    require(spec["event"] == "workflow_dispatch" and spec["workflow"] == c.PRODUCER
            and spec["attempt"] == 1 and spec["name"] == f"qf031-controls-{spec['run_id']}-1",
            "wrong producer")
    from ci_031_closure import verify_consumer
    verify_consumer(head, MAIN, WORKING, spec["head"])
    files = checks.artifact(spec, [JOB], {JOB:STEPS})
    receipt = c.decode(files.pop("controls.json"))
    actual = c.verify_signed(c.decode(files["admission.json"]), c.plan())
    verified = verified_inputs(inputs(), receipt["reference"])
    verify_ledger(verified[0], verified[1], context)
    m = manifest(spec["head"], spec["run_id"], actual["fast"], verified)
    equal(actual, m, "different engineering producer")
    equal(receipt, validate(files, m, verified), "unverified engineering receipt")
    return receipt


def admit(tmp):
    r.check_source(c.SOURCE, r.contract())
    env = os.environ
    ev = r.read(Path(env["GITHUB_EVENT_PATH"]))
    envelope = c.decode(base64.b64decode(env["QF_COMPOSE_ENVELOPE"], validate=True))
    m = c.verify_signed(envelope, c.plan())
    head = rev(ROOT, "HEAD")
    verified = authenticate_upstream()
    equal(m, manifest(head, int(env["GITHUB_RUN_ID"]), m["fast"], verified), "signed manifest")
    require(env["GITHUB_ACTOR"] == env["GITHUB_TRIGGERING_ACTOR"] == r.OWNER
            and env["GITHUB_REPOSITORY"] == ev["repository"]["full_name"] == c.REPOSITORY
            and env["GITHUB_EVENT_NAME"] == "workflow_dispatch" and env["GITHUB_RUN_ATTEMPT"] == "1"
            and env["GITHUB_REF"] == c.REF and env["GITHUB_WORKFLOW_REF"] == f"{c.REPOSITORY}/{c.PRODUCER}@{c.REF}"
            and env["GITHUB_WORKFLOW_SHA"] == env["GITHUB_SHA"] == ev["inputs"]["release_031_sha"] == head
            and ev["inputs"].get("final_031") == "true"
            and ev["inputs"].get("compose_031", "false") == "false"
            and ev["inputs"].get("remaining_031", "false") == "false"
            and ev["inputs"]["execute_engineering"] == "false"
            and ev["inputs"]["privacy_base_sha"] == m["parents"][0], "dispatch identity")
    require(not git(ROOT, "status", "--porcelain") and sha(ROOT/c.PRODUCER) == m["workflow_sha256"],
            "dirty governance")
    c.verify_fast(m["fast"], head, c.plan(), pr=r.REGISTERED_PR, base=WORKING)
    subprocess.run([sys.executable, "-B", "scripts/check_privacy_diff.py", "--base", m["parents"][0]],
                   cwd=ROOT, check=True)
    r.save(tmp/"admission.json", envelope)
    return verified


def worker(admission_path, key):
    from ci_031_worker import run_tests
    out = Path(os.environ["QF_RELEASE_EVIDENCE"]).resolve(strict=True)
    source = c.SOURCE.resolve(strict=True)
    require(key in CAPS and Path.cwd() == source and rev(source, "HEAD") == r.TESTS
            and Path(os.environ["TEMP"]).resolve() == out
            and os.environ["PYTEST_DISABLE_PLUGIN_AUTOLOAD"] == "1", "worker identity")
    os.environ.update(HYPOTHESIS_STORAGE_DIRECTORY=str(out/"hypothesis"), MKL_NUM_THREADS="1",
                      PYTHONPYCACHEPREFIX=str(out/"bytecode"))
    sys.path[:0] = [str(source/"src"), str(source)]
    from importlib.util import find_spec
    require(Path(find_spec("solveur").origin).resolve() == source/"src/solveur/__init__.py",
            "solver origin")
    if key in ("engineering", "documentation") or key in MESHES:
        signed = c.verify_signed(r.read(admission_path), c.plan())
        require(signed["science"] == SOURCE and signed["tests"] == r.TESTS
                and signed["phase"] == "AUTHENTICATED_R11_COMPLEMENT",
                "worker admission")
        nodes = signed["selection"][key]
        if key in MESHES:
            equal(nodes, [MESHES[key]], "mesh selection")
        if key in OBSERVED:
            from ci_031_benchmark_checks import check_cli, observe
            obs = {}
            with observe(key, obs):
                code = run_tests(nodes, {}, "composed-"+key, out)
            if code == 0:
                check_cli(key, out, obs, r.TESTS)
                r.save(out/"audit.json", dict(source=SOURCE, tests=r.TESTS, nodes=nodes, observations=obs))
            return code
        return run_tests(nodes, {}, "composed-"+key, out)
    records = []
    for args in (c.CLI if key == "cli" else [["qf_solver.py", "verify"]]):
        code = subprocess.run([sys.executable, "-B", *args], cwd=source).returncode
        records.append(dict(argv=args, code=code))
        if code:
            return code
    r.save(out/"coverage.json", records)
    return 0


def execute(tmp, key, verified):
    require(key in CAPS, "unlisted phase")
    envelope = r.read(tmp/"admission.json")
    m = c.verify_signed(envelope, c.plan())
    equal(m, manifest(rev(ROOT, "HEAD"), int(os.environ["GITHUB_RUN_ID"]), m["fast"], verified), "event")
    proofdir = tmp/"proof"
    proofdir.mkdir(exist_ok=True)
    if not (proofdir/"admission.json").exists():
        r.save(proofdir/"admission.json", envelope)
        r.save(proofdir/"runtime.json", c.runtime())
    equal(r.read(proofdir/"admission.json"), envelope, "mixed admission")
    equal(r.read(proofdir/"runtime.json"), c.runtime(), "runtime drift")
    folder = tmp/key
    cmd = [sys.executable, "-B", str(Path(__file__).resolve()), "worker", key, str(tmp/"admission.json")]
    subprocess.run(c.linux_args(limits(key), folder, cmd), cwd=c.SOURCE, check=True)
    for name in ("supervisor.json", "pytest.log", "node-results.jsonl", "junit.xml", "coverage.json", "audit.json"):
        if (folder/name).is_file():
            with (proofdir/(key+"-"+name)).open("xb") as f:
                f.write((folder/name).read_bytes())
    _, _, historical = verified
    group(c.load_files(proofdir), key, selection(historical))
    r.check_source(c.SOURCE, r.contract())


def seal(tmp, verified):
    envelope = r.read(tmp/"admission.json")
    m = c.verify_signed(envelope, c.plan())
    files = c.load_files(tmp/"proof")
    equal(c.decode(files["admission.json"]), envelope, "mixed admission")
    r.save(tmp/"proof"/"controls.json", validate(files, m, verified))


if __name__ == "__main__":
    action, *argv = sys.argv[1:]
    if action == "worker":
        raise SystemExit(worker(Path(argv[1]), argv[0]))
    tmp = Path(os.environ["RUNNER_TEMP"])/"qf031-final"
    tmp.mkdir(exist_ok=True)
    require(action == "all" and not argv, "unapproved action")
    verified = admit(tmp)
    for key in ("engineering", "mitc4", "cli", *MESHES, "documentation"):
        execute(tmp, key, verified)
    seal(tmp, verified)
