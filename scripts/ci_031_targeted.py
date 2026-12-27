"""Bounded candidate checks. Original R5 is authenticated only as historical evidence."""
from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import sys
import threading
import time
import traceback
from xml.etree import ElementTree

import ci_031_composition as c
from ci_031_contract import clean
from ci_031_convergence import REVISED

PARENT = "8aa038b647d4a6c30b3cac47337ba871c7f75f64"
TREE = "ffdc34eadda652e9a2d3a09b465ff38f1078265d"
BASE = "414ddf2e626e82b3509fcb77b62a374a9bec0c93"
PREVIOUS = "7179b9c4f68c29e58ac9c75cd467972abf289498"
FAILED_SOURCE = "6e516a366e7115923f9f9acd1616b6df0d6f432d"
PRODUCT = ("src/solveur/benchmarks/dynamic.py", "src/solveur/verification/tet10_mass_modal_loads.py")
GOV = ("scripts/ci_031_benchmark_checks.py", "scripts/ci_031_checks.py",
       "scripts/ci_031_composition.py", "scripts/ci_031_targeted.py")
PRIOR = (52002665546, 52003979789, 52004938752, 52048707377, 52049955662, 52050688092, 52053940645)
PHASE = "two-benchmarks-v2"
BUDGET = 6867
WITNESSES = [
    "tests/integration/test_api_and_cli.py::test_rbe2_example_runs_through_api_cli_audit_and_vtu_export",
    "tests/unit/test_modal_two_dof_independent_oracle.py::test_two_dof_eigenvalues_match_independent_characteristic_polynomial",
    "tests/verification/test_mitc4_harmonic_vnv.py::test_mitc4_harmonic_matches_modal_closed_form_and_static_limit",
    "tests/verification/test_mitc4_modal_plate_vnv.py::test_mitc4_plate_first_four_modes_converge_to_navier_reference",
]


def cases():
    p = c.plan()
    c.validate_plan(p)
    b = p["select"]["benchmark"]
    missing = sorted(set(p["select"]["engineering"]) - set(WITNESSES))
    c.require(len(missing) == 56 and "BM-DYN-CANTILEVER-001" in b[1] and "tet10_mass_modal_loads" in b[11],
              "corrective cases")
    nodes = json.loads(c.git(c.ROOT, "show", c.TESTS+":.github/ci/main-software-scope.json"))
    software = [n for n in nodes["profiles"]["quality-reference"]["nodeids"]
                if n.startswith(("tests/unit/test_benchmark_catalog.py::", "tests/unit/test_pp06_packaging_surface.py::",
                                 "tests/unit/test_f1_architecture_audit.py::",
                                 "tests/integration/test_packaging.py::"))
                and "check_mesh_and_solve_run" not in n
                or n == "tests/integration/test_benchmark_cli.py::test_benchmarks_api_and_cli_catalog_agree"]
    c.require(len(software) == 25 and not set(software).intersection(p["extra"]), "impact scope")
    # The 56 named results and 20 unrelated software checks are preserved
    # at their original identity. Only these five rescan the revised surface.
    affected = [n for n in software if n.split("::")[-1] in {
        "test_maintained_sources_use_only_qf_solver_brand", "test_benchmark_runner_registry_matches_catalog",
        "test_source_has_no_module_global_statement", "test_f1_audit_has_no_release_blocker",
        "test_benchmarks_api_and_cli_catalog_agree"}]
    c.require(len(affected) == 5, "software delta")
    return {"mesh02": [b[1]], "mesh12": [b[11]], "software": affected}


def constraints(key):
    stage = c.limits("benchmark" if key.startswith("mesh") else "engineering")
    stage["stage"] = PHASE+"-"+key
    stage["limits"]["seconds"] = dict(mesh02=300, mesh12=480, software=150)[key]
    return stage


def delta(head):
    c.require(c.rev(c.ROOT, PARENT+"^{tree}") == TREE and c.rev(c.ROOT, PARENT+"^") == PREVIOUS
              and c.rev(c.ROOT, PREVIOUS+"^") == FAILED_SOURCE and c.rev(c.ROOT, FAILED_SOURCE+"^") == BASE
              and c.git(c.ROOT, "show", "-s", "--format=%P", head).decode().split() == [PARENT], "parents")
    history = c.transfer(BASE)
    for before, after, paths in ((BASE, FAILED_SOURCE, PRODUCT), (FAILED_SOURCE, PREVIOUS, GOV),
                                 (PREVIOUS, PARENT, PRODUCT), (PARENT, head, (GOV[0], GOV[3]))):
        c.equal(c.git(c.ROOT, "diff", "--no-renames", "--name-only", before, after).decode().splitlines(),
                list(paths), "unauthorized delta")
        for name in paths:
            c.require(c.git(c.ROOT, "ls-tree", after, "--", name).startswith(b"100644 blob "), "mode")
    c.require(c.rev(c.ROOT, head+":src") == c.rev(c.ROOT, PARENT+":src")
              and c.rev(c.ROOT, head+":tests") == c.rev(c.ROOT, BASE+":tests"), "source/test mismatch")
    return dict(previous=history, tree=c.rev(c.ROOT, head+"^{tree}"), source_tree=TREE,
                src=c.rev(c.ROOT, PARENT+":src"), tests=c.rev(c.ROOT, PARENT+":tests"),
                blobs={path: c.digest(c.git(c.ROOT, "show", head+":"+path)) for path in PRODUCT + GOV})


def manifest(head, run_id, fast):
    p = c.plan()
    c.require(type(run_id) is int and run_id > 0 and run_id not in PRIOR, "run")
    selection = cases()
    limits = {k: constraints(k) for k in selection}
    total = sum(v["limits"]["seconds"] for v in limits.values())
    c.require(total == 930 and total <= BUDGET, "budget")
    return dict(repository=c.REPOSITORY, event="workflow_dispatch", ref=c.REF, sha=head, parents=[PARENT],
                run_id=run_id, run_attempt=1, workflow=c.PRODUCER, workflow_sha256=c.digest(c.git(c.ROOT, "show", head+":"+c.PRODUCER)),
                environment=c.ENVIRONMENT, science=PARENT, tests=PARENT, plan_sha256=c.PIN, composition=c.LOCK,
                reference=p["reference"], governance_delta=delta(head), m2j=0, caps=limits,
                transfer="R5_HISTORICAL_ONLY", fast=fast, prior_failure=c.FAILED_RUN,
                tail_failure=c.TAIL_RUN, selection=selection, revisions=REVISED, phase=PHASE, ceiling=total,
                checks={"mesh02": "API, CLI, TET4 assembly, modal expansion, exact guard, 6+2 points, refusals",
                        "mesh12": "API, isolated CLI, six exact checks, dense spectrum, Gram, refusals"},
                previous_run=52053940645, previous_head=PREVIOUS,
                hypothesis="Bind reductions to live principal blocks, check both FE assemblies by analytic moments",
                disposition="CANDIDATE_EVIDENCE_ONLY")


def candidate():
    clean(c.SOURCE)
    c.require(c.rev(c.SOURCE, "HEAD") == PARENT and c.rev(c.SOURCE, "HEAD^{tree}") == TREE
              and subprocess.run(["git", "symbolic-ref", "-q", "HEAD"], cwd=c.SOURCE).returncode == 1, "origin")
    for path in (*PRODUCT, *REVISED):
        c.require(c.sha(c.SOURCE/path) == c.digest(c.git(c.ROOT, "show", PARENT+":"+path)), "source bytes")


def worker(key):
    out = Path(os.environ["QF_RELEASE_EVIDENCE"]).resolve(strict=True)
    c.require(Path.cwd() == c.SOURCE and c.rev(c.SOURCE, "HEAD") == PARENT and out == Path(os.environ["TEMP"])
              and os.environ["PYTEST_DISABLE_PLUGIN_AUTOLOAD"] == "1", "worker origin")
    os.environ.update(HYPOTHESIS_STORAGE_DIRECTORY=str(out/"hypothesis"), MKL_NUM_THREADS="1")
    sys.path[:0] = [str(c.SOURCE/"src"), str(c.SOURCE)]
    coverage = None
    if key.startswith("mesh"):
        from coverage import Coverage
        coverage = Coverage(config_file=False, branch=True, data_file=None,
                            include=[str(c.SOURCE/path) for path in PRODUCT])
        coverage.start()
    import solveur
    from ci_031_worker import run_tests
    c.require(Path(solveur.__file__).resolve() == c.SOURCE/"src/solveur/__init__.py", "solver")
    nodes = cases()[key]
    audit = dict(source=PARENT, tree=TREE, nodes=nodes, peak_sampled=0, observations={})
    stop = threading.Event()

    def sample():
        fs = os.statvfs(out)
        audit["peak_sampled"] = max(audit["peak_sampled"], (fs.f_blocks-fs.f_bavail)*fs.f_frsize)

    def poll():
        while not stop.wait(.1):
            sample()

    watcher = threading.Thread(target=poll, daemon=True)
    watcher.start()
    try:
        if key.startswith("mesh"):
            from ci_031_benchmark_checks import check_cli, observe
            with observe(key, audit["observations"]):
                code = run_tests(nodes, {}, PHASE, out)
            if code == 0:
                try:
                    check_cli(key, out, audit["observations"], PARENT)
                except Exception:
                    audit["additional_failure"] = traceback.format_exc()[-3000:]
                    print(audit["additional_failure"])
                    return 1
            return code
        return run_tests(nodes, {}, PHASE, out)
    finally:
        stop.set()
        watcher.join()
        sample()
        c.save(out/"audit.json", audit)
        if coverage is not None:
            coverage.stop()
            coverage.json_report(outfile=str(out/"coverage.json"))


def validate(key, files, code):
    c.validate_supervisor(constraints(key), c.decode(files["supervisor.json"]), expected_exit=code)
    rows = [c.decode(line) for line in files["node-results.jsonl"].splitlines()]
    record = c.decode(files["audit.json"])
    tests = list(ElementTree.fromstring(files["junit.xml"]).iter("testcase"))
    nodes = cases()[key]
    c.equal(sorted(r["nodeid"] for r in rows), sorted(nodes), "incomplete selection")
    c.require(record["source"] == PARENT and record["tree"] == TREE and record["nodes"] == nodes
              and len(tests) == len(nodes) and files["pytest.log"], "incomplete evidence")
    if not code:
        c.require(all(r["outcome"] == "PASS" and 0 <= r["seconds"] < 1000 for r in rows)
                  and all(not any(t.find(tag) is not None for tag in ("error", "failure", "skipped")) for t in tests)
                  and "additional_failure" not in record, "missing success")
        if key.startswith("mesh"):
            obs = record["observations"]
            c.require(obs["code"] == 0 and obs["negatives"] and obs["outputs_zip_sha256"]
                      and len(obs["points" if key == "mesh02" else "pairs"]) == (8 if key == "mesh02" else 6),
                      "incomplete countercheck")


def run(tmp):
    m = c.verify_signed(c.read(tmp/"admission.json"), c.plan())
    c.equal(m, manifest(c.rev(c.ROOT, "HEAD"), int(os.environ["GITHUB_RUN_ID"]), m["fast"]), "wrong admission")
    c.check_source(c.SOURCE, c.contract())
    c.git(c.SOURCE, "checkout", "--detach", PARENT)
    candidate()
    c.save(tmp/"runtime.json", c.runtime())
    failed = []
    start = time.monotonic()
    for key in cases():
        folder = tmp/key
        stage = constraints(key)
        c.require(time.monotonic()-start+stage["limits"]["seconds"] < BUDGET, "wall budget")
        cmd = [sys.executable, "-B", str(Path(__file__).resolve()), "worker", key]
        code = subprocess.run(c.linux_args(stage, folder, cmd), cwd=c.SOURCE).returncode
        c.require(code in (0, 1), "mandatory infrastructure stop")
        validate(key, c.load_files(folder), code)
        print(key, code, flush=True)
        if code:
            failed.append(key)
        candidate()
    c.save(tmp/"summary.json", dict(phase=PHASE, failed=failed, count=len(cases()), promotion=False))
    return int(bool(failed))


if __name__ == "__main__":
    if sys.argv[1] == "worker":
        raise SystemExit(worker(sys.argv[2]))
    raise SystemExit(run(Path(os.environ["RUNNER_TEMP"])/"qf031-ext"))
