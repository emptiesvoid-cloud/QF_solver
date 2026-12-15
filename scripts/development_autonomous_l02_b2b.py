"""Exclusive B2B development registration. The legacy L01 and qualification gates are separate."""

from __future__ import annotations

import argparse
import msvcrt
import os
from pathlib import Path
import shutil
import time
import xml.etree.ElementTree as ET

from l02_b2b_job import (
    ROOT,
    BASE,
    BRANCH,
    HOME,
    DATA,
    FROZEN,
    PY,
    ANALYSIS,
    TIME_CAP,
    LIMITS,
    GRACE,
    sha,
    load,
    write,
    require,
    utc,
    git,
    verify_checkout,
    wall,
    child,
    provision,
)

LOT = Path("qualification/studies/mitc4_static_030_scordelis_lo_40x40")
CODE = FROZEN / ANALYSIS
EXPECTED_WHEEL = "ee0564ed12181b5af989197f8a1e78e65be6eca7f3857d6647b9c4e810cabe39"
CORRECTED = "b87e9acfdc96fe808cc0ed80214e64dc73db318afa1d3a064bfe688f4a3ec1f1"
SUPPORT = [
    "development_autonomous.py",
    "development_autonomous_l02_b2b.py",
    "l02_b2b_job.py",
    "development_autonomous_l01_windows.py",
    "ci_windows_job_synthetic.py",
    "l01_ci_manifest.py",
    "l01_ci_preflight.py",
]
SOURCES = [
    "contract.json",
    "pytest.ini",
    "evidence.py",
    "preflight.py",
    "test_native.py",
    "test_observer.py",
    "probe.py",
    "post.py",
    "crosscheck.py",
    "summarize.py",
    "run_matrix.ps1",
    "replay.py",
]
TEST = "tests/unit/test_l01_sampled_size.py"
TESTS = ["test_normal_sizes", "test_missing_campaign_root_propagates", "test_campaign_root_disappears_during_scan"]
TESTS += [
    f"test_{name}[{error}]"
    for name in (
        "file_disappears_or_other_errors_propagate",
        "subdirectory_disappears_or_other_errors_propagate",
        "error_during_directory_enumeration",
    )
    for error in ("FileNotFoundError", "PermissionError")
]
PYARGS = [PY, "-I", "-B"]


def guard():
    verify_checkout()
    for name in (
        "QF_SOLVER_NO_NATIVE_EXECUTION",
        "WPC01_NO_NATIVE_EXECUTION",
        "WPC01_SPATIAL_NO_FEM_TEST",
        "WPC01_SPATIAL_TERMINAL_REHEARSAL",
    ):
        require(os.environ.get(name, "") in ("", "0", "false", "False"), f"execution guard active {name}")
    require(sha(ROOT / "scripts/development_autonomous_l01_windows.py") == CORRECTED, "Windows supervision identity")
    require(sha(HOME / "setup/dist/qf_solver-0.3.0-py3-none-any.whl") == EXPECTED_WHEEL, "wheel changed")
    require(PY.is_file() and (HOME / "venv/pyvenv.cfg").is_file(), "isolated interpreter missing")


def freeze():
    guard()
    require(not git("status", "--porcelain"), "freeze a clean, committed checkout")
    DATA.mkdir(exist_ok=False)
    files = [Path("scripts") / s for s in SUPPORT] + [ANALYSIS / s for s in SOURCES] + [Path(TEST)]
    files.extend(
        [
            LOT / "model.json",
            LOT / "contract40.json",
            LOT / "evaluation40.json",
            Path("src/solveur/compatibility/mitc4_static_scordelis_lo_030_owner_promotion.json"),
        ]
    )
    hashes = {}
    for rel in files:
        dest = FROZEN / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / rel, dest)
        hashes[rel.as_posix()] = sha(dest)
        require(sha(dest) == sha(ROOT / rel), "copy mismatch")
    contract = load(CODE / "contract.json")
    require(
        contract["baseline"] == BASE and contract["branch"] == BRANCH and contract["wheel_sha256"] == EXPECTED_WHEEL,
        "contract identity",
    )
    require(len(contract["cases"]) == len({x["nodeid"] for x in contract["cases"]}) == 4, "4 exact nodeids")
    for cell in contract["cases"]:
        require(cell["nodeid"] == f"research/l02_b2b/test_native.py::test_state[{cell['id']}]", "nodeid")
    write(
        DATA / "sources.json",
        dict(
            files=hashes,
            utc=utc(),
            branch=BRANCH,
            root=str(ROOT),
            base=BASE,
            git_head=git("rev-parse", "HEAD"),
            product_inventory=sha(HOME / "setup/source.json"),
            wheel=EXPECTED_WHEEL,
            setup_script=load(HOME / "setup/wheel.json")["script_sha256"],
        ),
    )
    write(HOME / "source-seal.json", dict(sha256=sha(DATA / "sources.json"), utc=utc()))
    print("SOURCES", sha(DATA / "sources.json"))


def verify_sources():
    guard()
    require(sha(DATA / "sources.json") == load(HOME / "source-seal.json")["sha256"], "freeze modified")
    for name, digest in load(DATA / "sources.json")["files"].items():
        require(sha(FROZEN / name) == digest == sha(ROOT / name), "source mismatch: " + name)
    require(0 <= wall() < TIME_CAP - GRACE, "clock/campaign limit")


def junit_ok(path, node):
    if not path.is_file():
        return False
    root = ET.parse(path).getroot()
    tests = list(root.iter("testcase"))
    return (
        len(tests) == 1
        and tests[0].get("name") == node.split("::")[-1]
        and not any(tests[0].find(k) is not None for k in ("skipped", "failure", "error"))
    )


def pytest_args(node, junit):
    return [
        *PYARGS,
        "-m",
        "pytest",
        "-q",
        "-s",
        "-c",
        CODE / "pytest.ini",
        "--rootdir",
        FROZEN,
        "--junitxml",
        junit,
        node,
    ]


def synthetic():
    setup_s = sum(
        load(HOME / "setup" / k / "receipt.json")["elapsed_seconds"]
        for k in ("venv", "install", "dependencies", "versions")
    )
    write(
        DATA / "clock.json",
        dict(
            utc=utc(),
            epoch=time.time() - setup_s,
            setup_s=setup_s,
            monotonic=time.monotonic() - setup_s,
            seconds=TIME_CAP,
            includes="setup jobs, synthetic, preflight, native, idle, post, review, aggregate",
        ),
    )
    verify_sources()
    for i, node in enumerate(
        [f"{TEST}::{s}" for s in TESTS] + ["research/l02_b2b/test_observer.py::test_observer_round_trip"]
    ):
        tag = f"synthetic-{i + 1:02d}"
        junit = DATA / "jobs" / tag / "junit.xml"
        ok = child(tag, pytest_args(node, junit), cwd=FROZEN, seconds=60)
        require(ok and junit_ok(junit, node), "failed synthetic test " + node)
    require(not child("timeout-probe", [*PYARGS, CODE / "probe.py"], seconds=2), "timeout probe did not time out")
    test = load(DATA / "jobs/timeout-probe/receipt.json")
    require(
        test["stop_reason"] == "WALL_TIMEOUT_EXCEEDED"
        and test["peak_sampled_process_count"] >= 2
        and test["active_processes_after"] == 0,
        "descendants not verified",
    )
    write(DATA / "synthetic.json", dict(utc=utc(), cases=10, timeout_probe=test, public_calls=0))


def preflight():
    verify_sources()
    require(load(DATA / "synthetic.json")["cases"] == 10, "synthetic tests first")
    require(child("preflight", [*PYARGS, CODE / "preflight.py", DATA], archive=DATA), "preflight failed")
    checks = load(DATA / "preflight.json")
    require(checks["global_calls"] == 0, "preflight calls")
    frozen_paths = [DATA / s for s in ("inventory.json", "preflight.json", "synthetic.json")]
    frozen_paths.extend(p for p in (DATA / "models").rglob("*") if p.is_file())
    manifest = dict(
        schema="development-l02-b2b-v1",
        baseline=BASE,
        branch=BRANCH,
        wheel_sha256=EXPECTED_WHEEL,
        source_sha256=sha(DATA / "sources.json"),
        limits=LIMITS,
        science_seconds=TIME_CAP,
        invocations=4,
        utc=utc(),
        elapsed=wall(),
        cases=checks["cases"],
        preflight_files={p.relative_to(DATA).as_posix(): sha(p) for p in frozen_paths},
    )
    write(DATA / "manifest.json", manifest)
    write(HOME / "model-seal.json", dict(sha256=sha(DATA / "manifest.json"), utc=utc()))
    print("MODELS", sha(DATA / "manifest.json"), "SECONDS", wall(), flush=True)


def verify():
    verify_sources()
    require(sha(DATA / "manifest.json") == load(HOME / "model-seal.json")["sha256"], "registration modified")
    manifest = load(DATA / "manifest.json")
    require(manifest["source_sha256"] == sha(DATA / "sources.json"), "source registration")
    for name, expected in manifest["preflight_files"].items():
        require(sha(DATA / name) == expected, "sealed file changed: " + name)
    require(not (DATA / "finished.json").exists(), "campaign already closed")
    return manifest


def run_case(nodeid, reason):
    manifest = verify()
    cases = manifest["cases"]
    require(len(reason.strip()) >= 8, "give a diagnostic reason")
    unreserved = [c for c in cases if not (DATA / c["id"] / "reservation.json").exists()]
    require(bool(unreserved) and unreserved[0]["nodeid"] == nodeid, "exact next node required; no retries")
    c = unreserved[0]
    key = c["id"]
    folder = DATA / key
    require(not folder.exists() and len(list(DATA.glob("*/started.json"))) < 4, "already reserved or exhausted")
    require(TIME_CAP - wall() > 190, "reserve time for arithmetic review")
    folder.mkdir()
    reservation = folder / "reservation.json"
    write(
        reservation,
        dict(
            utc=utc(),
            elapsed=wall(),
            id=key,
            nodeid=nodeid,
            reason=reason,
            worktree_id="l02-b2b",
            sequence=5 - len(unreserved),
            manifest=sha(DATA / "manifest.json"),
            model=c["model_sha256"],
            wheel=EXPECTED_WHEEL,
            maximum=1,
        ),
    )
    ok = False
    post = False
    if c["compatible"]:
        start = time.monotonic()
        junit = folder / "junit.xml"
        cap = min(1200, int(TIME_CAP - wall()) - 185)
        run_ok = child(
            key,
            pytest_args(nodeid, junit),
            cwd=FROZEN,
            seconds=cap,
            extra={"B2B_RESERVATION": str(reservation)},
            archive=folder,
        )
        ok = run_ok and junit_ok(junit, nodeid)
        elapsed = time.monotonic() - start
        if (
            (folder / "api.json").is_file()
            and load(folder / "api.json")["state"] == "RETURNED"
            and (folder / "primary.npz").is_file()
            and int(cap - elapsed) > GRACE
        ):
            post = child(
                "post-" + key,
                [*PYARGS, CODE / "post.py", DATA, key],
                archive=folder,
                seconds=int(cap - elapsed) - GRACE,
            )
    invoked = (folder / "started.json").is_file()
    status = (
        load(folder / "api.json")["state"]
        if (folder / "api.json").is_file()
        else "INTERRUPTED"
        if invoked
        else "NOT_EXECUTED"
    )
    row = dict(
        id=key,
        utc=utc(),
        elapsed=wall(),
        remaining=TIME_CAP - wall(),
        attempts=int(invoked),
        status=status,
        compatible=c["compatible"],
        native_junit_ok=ok,
        post_ok=post,
        reason_if_incompatible=None if c["compatible"] else c["route_descriptions"],
        files={p.name: sha(p) for p in folder.iterdir() if p.is_file()},
    )
    write(folder / "receipt.json", row)
    print("LEDGER", key, status, ok, post, row["remaining"], flush=True)
    require(not c["compatible"] or invoked, "before-call failure; inspect identity and controls")
    require(status != "RETURNED" or (ok and post), "instrumentation alert; inspect without repeating call")


def close():
    verify()
    require(not (HOME / "crosscheck.json").exists(), "review already recorded")
    for c in load(DATA / "manifest.json")["cases"]:
        path = DATA / c["id"]
        if (path / "receipt.json").is_file():
            for name, digest in load(path / "receipt.json")["files"].items():
                require(sha(path / name) == digest, "state modified")
    require(
        child(
            "review",
            [*PYARGS, CODE / "crosscheck.py", DATA, HOME / "crosscheck.json"],
            seconds=min(1200, int(TIME_CAP - wall()) - 70),
            archive=DATA,
        ),
        "review failed",
    )
    shutil.copyfile(HOME / "crosscheck.json", DATA / "crosscheck.json")
    publish = DATA / "summary"
    publish.mkdir()
    require(child("summary", [*PYARGS, CODE / "summarize.py", DATA, publish], archive=publish), "summary failed")
    write(
        DATA / "finished.json",
        dict(
            utc=utc(),
            seconds=wall(),
            remaining=TIME_CAP - wall(),
            invocations=len(list(DATA.glob("*/started.json"))),
            review_sha256=sha(DATA / "crosscheck.json"),
            summary_sha256=sha(publish / "results.json"),
        ),
    )
    print(load(DATA / "finished.json"))


def main(args):
    p = argparse.ArgumentParser()
    p.add_argument("phase", choices=["provision", "freeze", "synthetic", "preflight", "case", "close"])
    p.add_argument("--worktree-id", required=True, choices=["l02-b2b"])
    p.add_argument("--nodeid")
    p.add_argument("--reason")
    opts = p.parse_args(args)
    with (HOME / "campaign.lock").open("a+b") as lock:
        if not lock.tell():
            lock.write(b"0")
            lock.flush()
        lock.seek(0)
        msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        try:
            if opts.phase == "case":
                run_case(opts.nodeid, opts.reason or "")
            else:
                {
                    "provision": provision,
                    "freeze": freeze,
                    "synthetic": synthetic,
                    "preflight": preflight,
                    "close": close,
                }[opts.phase]()
        finally:
            lock.seek(0)
            msvcrt.locking(lock.fileno(), msvcrt.LK_UNLCK, 1)
    return 0
