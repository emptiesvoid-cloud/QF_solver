"""Registered development transport for exactly four public B3e nodes. No retry."""

import argparse
import json
import os
import subprocess
import sys
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from job import REPO, ROOT, HERE, elapsed, job, save, sha

DATA = ROOT / "preflight01"
RUN = ROOT / "campaign"
MAN = HERE / "EXECUTION_MANIFEST.json"
CELLS = ["AC40", "DAM40", "AC80", "DAM80"]
NODES = [f"research/l02_b3e/native.py::test_state[{tag}]" for tag in CELLS]
READER = "research/l02_b1/test_observer.py::test_observer_round_trip"


def load(p):
    return json.loads(p.read_bytes())


def git(*a):
    return subprocess.check_output(["git", "-C", str(REPO), *a]).decode().strip()


def utc():
    return datetime.now(timezone.utc).isoformat()


def junit(path, node):
    if not path.exists():
        return False
    tests = list(ET.parse(path).getroot().iter("testcase"))
    return len(tests) == 1 and tests[0].get("name") == node.split("::")[-1] and not list(tests[0])


def guard():
    assert not sys.flags.optimize and __debug__
    assert ROOT.name == "qf_l02_b3e_20261215" and REPO.name == "repo"
    assert sys.executable and (ROOT / "venv/Scripts/python.exe").samefile(sys.executable)
    assert git("rev-parse", "--show-toplevel") == REPO.as_posix()
    c = load(HERE / "contract.json")
    assert c["branch"] == git("branch", "--show-current") and c["cells"] == CELLS
    git("merge-base", "--is-ancestor", c["base"], "HEAD")
    assert not git("status", "--porcelain")
    assert all(
        f.startswith("research/l02_b3e/") or f == "scripts/development_autonomous.py"
        for f in git("diff", "--name-only", c["base"]).splitlines()
    )
    for k in (
        "QF_SOLVER_NO_NATIVE_EXECUTION",
        "WPC01_NO_NATIVE_EXECUTION",
        "WPC01_SPATIAL_NO_FEM_TEST",
        "WPC01_SPATIAL_TERMINAL_REHEARSAL",
    ):
        assert os.getenv(k, "") in ("", "0", "false", "False"), k
    assert 0 < elapsed() < 7190
    assert c["wheel"] == sha(ROOT / "setup/dist/qf_solver-0.3.0-py3-none-any.whl")
    assert c["limits"] == dict(
        public_calls=4,
        attempts_per_node=1,
        external_factorizations=0,
        blas_threads=1,
        wall_seconds=7200,
        per_job_s=1800,
        processes=256,
        job_commit=2**32,
    )
    return c


def inputs():
    files = [
        ROOT / n
        for n in (
            "clock.json",
            "readiness.json",
            "intake.json",
            "reproduced.json",
            "setup/wheel.json",
            "setup/source.json",
            "repo/scripts/development_autonomous.py",
            "repo/scripts/development_autonomous_l01_windows.py",
            "repo/scripts/ci_windows_job_synthetic.py",
            "repo/scripts/l01_ci_manifest.py",
            "repo/scripts/l01_ci_preflight.py",
        )
    ]
    files.extend(p for p in HERE.iterdir() if p.suffix in (".py", ".md", ".json") and p != MAN)
    files.extend(p for p in DATA.rglob("*") if p.is_file())
    files.extend(p for p in (ROOT / "input/campaign/frozen").rglob("*") if p.suffix in (".py", ".json", ".ini"))
    for tag in CELLS:
        files.extend(ROOT / f"imposed01/{tag}/{n}.json" for n in ("phaseC", "assembly", "probe", "I_MIXTE"))
    return {p.relative_to(ROOT).as_posix(): sha(p) for p in sorted(files)}


def seal():
    c = guard()
    assert not MAN.exists() and not RUN.exists()
    cases = load(DATA / "preflight.json")["models"]
    assert [r["nodeid"] for r in cases] == NODES
    assert len(load(ROOT / "reproduced.json")["corrected"]) == 2
    for case in cases:
        tag = case["id"]
        a = load(ROOT / f"imposed01/{tag}/phaseC.json")
        assert a["model"] == case["model"] == sha(DATA / f"models/{tag}/model.json") and case["compatible"]
        assert (
            a["max_closure"] < 1.0e-10
            and a["assembly"]["independent_scatter"] < 1.0e-10
            and max(case["balances"].values()) < 1.0e-12
        )
    before = inputs()
    RUN.mkdir()
    assert job("observer", HERE / "node.py", "observer", READER, "campaign/observer.xml")
    assert junit(RUN / "observer.xml", READER)
    for i, node in enumerate(NODES):
        label = f"collect-{i}"
        assert job(label, HERE / "node.py", "collect", node, f"campaign/{label}.xml")
        assert node in (ROOT / "jobs" / label / "logs/stdout.log").read_text("utf8")
    assert before == inputs() and not list(RUN.glob("*/started.json"))
    manifest = dict(
        schema="L02-B3e-v1",
        source=git("rev-parse", "HEAD"),
        utc=utc(),
        elapsed=elapsed(),
        branch=c["branch"],
        base=c["base"],
        wheel=c["wheel"],
        cases=cases,
        files=before,
        limits=c["limits"],
        methods="engineering, enforce_policy=True, linear_static direct, auto SciPy",
        prior=load(ROOT / "intake.json"),
        tests={n: sha(ROOT / "jobs" / n / "receipt.json") for n in ("observer", *[f"collect-{i}" for i in range(4)])},
    )
    save(MAN, manifest)
    save(ROOT / "seal.json", dict(manifest=sha(MAN), utc=utc(), calls=0))
    print("GATE A PASS", sha(MAN))


def invoke(node, reason):
    c = guard()
    assert len(reason.strip()) >= 8 and sha(MAN) == load(ROOT / "seal.json")["manifest"]
    m = load(MAN)
    assert m["files"] == inputs() and m["limits"] == c["limits"] and m["wheel"] == c["wheel"]
    assert git("diff", "--name-only", m["source"], "HEAD") == "research/l02_b3e/EXECUTION_MANIFEST.json"
    assert [r["nodeid"] for r in m["cases"]] == NODES and node in NODES
    i = NODES.index(node)
    assert all((RUN / k / "receipt.json").exists() for k in CELLS[:i])
    assert not any((RUN / k).exists() for k in CELLS[i:])
    case = m["cases"][i]
    folder = RUN / case["id"]
    folder.mkdir(exist_ok=False)
    save(
        folder / "reservation.json",
        dict(
            utc=utc(),
            id=case["id"],
            worktree_id="l02-b3e",
            nodeid=node,
            reason=reason,
            model=case["model"],
            manifest=sha(MAN),
            commit=git("rev-parse", "HEAD"),
            sequence=i + 1,
            maximum=1,
        ),
    )
    ok = job("T-" + case["id"], HERE / "node.py", "reserved", node, folder / "junit.xml")
    receipt = dict(
        utc=utc(),
        job=ok,
        junit=junit(folder / "junit.xml", node),
        invocations=int((folder / "started.json").exists()),
        api=load(folder / "api.json") if (folder / "api.json").exists() else None,
        files={p.name: sha(p) for p in folder.iterdir() if p.is_file()},
        elapsed=elapsed(),
    )
    save(folder / "receipt.json", receipt)
    print(case["id"], {k: v for k, v in receipt.items() if k != "files"})
    assert ok and receipt["junit"] and receipt["invocations"] == 1 and inputs() == m["files"], "stop, retain failure"


def main(args):
    parser = argparse.ArgumentParser()
    parser.add_argument("worktree_id", choices=["l02-b3e"])
    parser.add_argument("node", choices=["seal", *NODES])
    parser.add_argument("reason")
    a = parser.parse_args(args)
    if a.node == "seal":
        seal()
    else:
        invoke(a.node, a.reason)
    return 0
