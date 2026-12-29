"""Reconstruct an engineering selection from a frozen reference and reviewed inputs."""
from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
import re
import subprocess

from ci_031_r6_contract import ROOT, canonical, clean, digest, equal, git, require, rev, sha
from ci_release_composition import CLI_ROUTES, GROUPS, legacy_inventory, reconcile
from qf_cicd_release.complement_worker import CLI, TEST_GROUPS
from qf_cicd_release.contract import assemble, data_file, decode, project, request_for

WORKFLOW = ".github/workflows/release-complement.yml"
ENTRY = "scripts/ci_release_engineering.py"
SCHEMA = "qf-release-complement/1"
SCOPE = "ENGINEERING_COMPLEMENT_ONLY_NO_PUBLICATION"
PRODUCER = frozenset({
    ENTRY, WORKFLOW, "docs/ci/release-complement.md", "tests/release_admission/test_complement.py",
    *(f"scripts/qf_cicd_release/complement{suffix}.py"
      for suffix in ("", "_worker", "_results", "_run", "_event")),
})
EVIDENCE = {"mandate", "dependencies", "resources", "zero_m2j", "transfer", "preflight", "budget"}
SHA = re.compile("[0-9a-f]{64}")
COMMIT = re.compile("[0-9a-f]{40}")
LIMITS = dict(memory_bytes=4*1024**3, scratch_bytes=2*1024**3, artifact_bytes=96*1024**2,
              pids=64, cpu_quota_us=200000, cpu_period_us=100000)
# Full job bounds include setup, supervision, verification and artifact upload.
PROBE_SECONDS = 600
JOB_SECONDS = 10800
WORK_SECONDS = JOB_SECONDS - 600
MAX_GROUP = dict(wp14=900, mitc4=1200, engineering=3600, cli=1200, benchmark=3300, documentation=1800)


def request_path(version):
    return str(Path(data_file(version)).with_name("complement.json").as_posix())


def check_budget(budget):
    keys = {"limit_s", "ci_limit_s", "remaining_s", "ci_remaining_s", "max_work_s"}
    require(set(budget) == keys and all(type(x) is int and x > 0 for x in budget.values()), "invalid budget")
    require(budget["max_work_s"] <= WORK_SECONDS and budget["ci_limit_s"] <= budget["limit_s"]
            and budget["remaining_s"] <= budget["limit_s"] and budget["ci_remaining_s"] <= budget["ci_limit_s"]
            and min(budget["remaining_s"], budget["ci_remaining_s"]) >= JOB_SECONDS + PROBE_SECONDS,
            "insufficient cumulative or CI budget")


def check_window(window, now):
    require(set(window) == {"after", "until"}, "invalid window")
    start, end = [datetime.strptime(window[k], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
                  for k in ("after", "until")]
    require(start <= now < end, "outside authorized window")
    return end


def batches(groups, caps):
    require(set(groups) == set(caps) == set(GROUPS) and groups["cli"] == list(CLI_ROUTES)
            and all(type(caps[k]) is int and 0 < caps[k] <= MAX_GROUP[k] for k in GROUPS), "batch policy")
    require(["compileall", *(" ".join(a) for a in CLI[1:])] == list(CLI_ROUTES), "command contract changed")
    result = []
    for group in GROUPS:
        require(groups[group] and len(set(groups[group])) == len(groups[group]), "empty or duplicate selection")
        if group == "benchmark":
            parts = [[node] for node in groups[group]]
        elif group in TEST_GROUPS:
            parts = [groups[group]]
        else:
            parts = [[list(a) for a in CLI]] if group == "cli" else [[["qf_solver.py", "verify"]]]
        for number, selected in enumerate(parts, 1):
            result.append(dict(group=group, ordinal=number, unit="pytest" if group in TEST_GROUPS else "argv",
                               selected=selected, group_shared_s=caps[group], obligatory=True, omissions=[],
                               separate_scratch=True,
                               expected_observables=groups[group] if group == "mitc4" else []))
    return result


def pack_dependencies(candidate):
    """Deduplicate reviewed path digests for a compact, data-only request."""
    nodes, files = {}, {}
    for group in sorted(TEST_GROUPS):
        for node in candidate["groups"][group]:
            rec = candidate["nodes"][node]
            for path, h in {rec["path"]: rec["sha256"], **rec["dependencies"]}.items():
                require(files.setdefault(path, h) == h, "inconsistent dependency")
            nodes[node] = [rec["capabilities"], sorted(rec["dependencies"])]
    paths = sorted(files)
    indices = {name: n for n, name in enumerate(paths)}
    return dict(files=files, nodes={n: [caps, [indices[p] for p in deps]] for n, (caps, deps) in nodes.items()})


def unpack_dependencies(data, selected):
    paths, files = sorted(data["files"]), data["files"]
    require(set(data) == {"files", "nodes"} and set(data["nodes"]) == selected
            and all(SHA.fullmatch(x) for x in files.values()), "incomplete dependencies")
    result, used = {}, set()
    for node, (caps, indices) in data["nodes"].items():
        name = node.split("::", 1)[0]
        require(all(type(i) is int and 0 <= i < len(paths) for i in indices)
                and indices == sorted(set(indices)), "invalid dependency index")
        deps = {paths[i]: files[paths[i]] for i in indices}
        result[node] = dict(path=name, sha256=files[name], capabilities=caps, dependencies=deps)
        used.update([name, *deps])
    equal(sorted(used), paths, "unused dependency")
    return result


def reference(source, original, proof):
    require(set(proof) == {"run_id", "attempt", "request_sha256", "event_sha256", "receipt_sha256",
                           "ledger_sha256", "verdict"} and proof["verdict"] == "VERIFIED_REFERENCE_ONLY"
            and type(proof["run_id"]) is int and proof["run_id"] > 0
            and type(proof["attempt"]) is int and proof["attempt"] == 1
            and all(SHA.fullmatch(v) for k, v in proof.items() if k.endswith("_sha256"))
            and digest(canonical(original) + b"\n") == proof["request_sha256"], "reference proof binding")
    plan, selections, profiles = assemble(source, original["collection"], original["dispositions"])
    expected = request_for(plan, original["collection"], original["dispositions"], original["reviewed_sha256"])
    equal(original, expected, "frozen reference changed")
    require(plan["source"] == plan["tests"] and plan["m2j_credits"] == 0, "source or tests")
    return plan, selections, profiles["quality-reference"]["nodeids"]


def rebuild(source, request, archive):
    """No historical engineering result is accepted. Reconstruct the complete catalogue."""
    require(set(request) == {"schema", "reference", "proof", "history", "dependencies", "resources",
                             "reviewed_sha256", "budget", "window", "attempt", "m2j_credits"}
            and request["schema"] == SCHEMA, "request schema")
    equal([request["attempt"], request["m2j_credits"]], [1, 0], "attempt or M2-J")
    pins = request["reviewed_sha256"]
    require(set(pins) == EVIDENCE and all(SHA.fullmatch(h) for h in pins.values())
            and len(set(pins.values())) == len(EVIDENCE), "independent review inputs")
    check_budget(request["budget"])
    require(subprocess.run(["git", "symbolic-ref", "-q", "HEAD"], cwd=source).returncode == 1
            and rev(source, "--is-shallow-repository") == "false", "full detached checkout required")
    frozen, selections, ref_ids = reference(source, request["reference"], request["proof"])
    history = request["history"]
    require(set(history) == {"version", "sha256"}, "history binding")
    path = Path(data_file(history["version"])).with_name("composition.json").as_posix()
    raw = git(source, "show", "HEAD:" + path)
    require(digest(raw) == history["sha256"] == sha(source / path), "composition origin")
    baseline = decode(raw)
    scope = legacy_inventory(baseline)
    groups = scope["groups"]
    groups["cli"] = list(CLI_ROUTES)
    selected = {n for k in TEST_GROUPS for n in groups[k]}
    require(not selected.intersection(ref_ids) and all(not selected.intersection(nodes)
            for nodes in selections.values()), "reference overlap")
    from ci_release_composition import SCHEMA as INVENTORY_SCHEMA

    candidate = dict(**scope, schema=INVENTORY_SCHEMA, m2j=0, source_tree=frozen["source"]["tree"],
                     reference_nodes=ref_ids, dispositions={}, resources=request["resources"],
                     nodes=unpack_dependencies(request["dependencies"], selected))
    report = reconcile(baseline, candidate, root=source, wp14=archive)
    # This remaining obligation is discharged by actual exact-ID collection in the probe.
    expected = sorted("parameter collection must be authenticated: " + n for n in selected if "[" in n)
    equal(report["issues"], expected, "unresolved scope or resource review")
    require(all(row["dependencies_match"] for row in report["renew_or_authenticate"]), "unbound inputs")
    resources = request["resources"]
    for name, file in (("runtime_lock", "requirements/baseline-standard.txt"),
                       ("documentation_inputs", "requirements/baseline-docs.txt"),
                       ("wp14_manifest", "qualification/0_2_9/wp14/wp14_r23_recovered_evidence_manifest.json"),
                       ("cli_routes", "scripts/ci_031_composition.py")):
        require(resources[name]["path"] == file and resources[name]["sha256"] == digest(git(source, "show", "HEAD:"+file)),
                "resource substitution")
    return dict(schema=SCHEMA, version=frozen["version"], source=frozen["source"], tests=frozen["tests"],
                reference=request["proof"], catalogue_sha256=request["reference"]["catalogue_sha256"],
                reference_plan_sha256=request["reference"]["plan_sha256"], history=history,
                dependencies_sha256=digest(canonical(request["dependencies"])), resources=resources,
                reviewed_sha256=pins, scope=SCOPE, limits=LIMITS, budget=request["budget"], window=request["window"],
                batches=batches(groups, baseline["caps"]), exclusions=scope["exclusions"],
                attempts=1, m2j_credits=0, max_concurrent_stages=1)


def load(source, archive, governance=ROOT):
    version = project(source)["project"]["version"]
    path = request_path(version)
    raw = git(governance, "show", "HEAD:" + path)
    require(len(raw) <= 1024**2 and raw == (governance / path).read_bytes(), "request checkout")
    clean(governance)
    request = decode(raw)
    require(raw == canonical(request) + b"\n", "noncanonical request")
    return rebuild(source, request, archive), digest(raw)
