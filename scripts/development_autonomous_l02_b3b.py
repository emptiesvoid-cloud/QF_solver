"""Two exact B3b development nodes only. No reuse or reset of an invocation."""

import argparse
import msvcrt
import shutil
import sys
import xml.etree.ElementTree as ET
from contextlib import contextmanager
from pathlib import Path

from l02_b1_job import LIMITS, git, load, require, sha, utc, write
from l02_b3b_job import (
    ARCHIVE,
    B1,
    B3,
    BRANCH,
    DATA,
    HOME,
    PY,
    ROOT,
    START,
    WHEEL,
    WHEELPATH,
    elapsed,
    guard,
    job,
    locked,
)

FROZEN = DATA / "frozen"
CODE = FROZEN / "research/l02_b3b"
PAST = HOME / "history/campaign"
PYARGS = [PY, "-I", "-B"]
NODES = [f"research/l02_b3b/native.py::test_state[{k}]" for k in ["AC", "COL"]]
OBSERVER = "research/l02_b1/test_observer.py::test_observer_round_trip"
SUPPORT = [
    "development_autonomous.py",
    "development_autonomous_l02_b3b.py",
    "l02_b3b_job.py",
    "l02_b1_job.py",
    "development_autonomous_l01_windows.py",
    "ci_windows_job_synthetic.py",
    "l01_ci_manifest.py",
    "l01_ci_preflight.py",
]
B1_FILES = [
    "contract.json",
    "pytest.ini",
    "test_native.py",
    "test_observer.py",
    "evidence.py",
    "preflight.py",
    "oracle.py",
    "micro.py",
    "post.py",
    "reconstruction.py",
    "crosscheck.py",
    "verify_archive.py",
    "replay.py",
]
B3A_FILES = [
    "mechanics.py",
    "precise.py",
    "controls.py",
    "provenance.json",
    "REPORT.md",
    "METHODS.md",
    "plan.json",
    "results/states.csv",
]
B3B_FILES = [
    "contract.json",
    "PROTOCOL.md",
    "analyse.py",
    "crossed.py",
    "diagnostic.py",
    "intake.py",
    "publish_b3a.py",
    "maps.py",
    "matrix_points.py",
    "native.py",
    "prepare.py",
]


@contextmanager
def shared():
    # The other study retains exclusive ownership of all its files.
    # Take only a transient OS byte lock through a read-only handle.
    peer = HOME.parent / "qf_l02_b2b_20261215/campaign.lock"
    if peer.is_file():
        with peer.open("rb") as f:
            msvcrt.locking(f.fileno(), msvcrt.LK_NBRLCK, 1)
            try:
                yield True
            finally:
                f.seek(0)
                msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)
    else:
        yield False


def verify_env():
    guard()
    require(
        HOME.name == "qf_l02_b3b_20261215" and ROOT.name == "repo" and Path(sys.executable).resolve() == PY.resolve(),
        "wrong campaign or venv",
    )
    require(not git("status", "--porcelain"), "unclean worktree")
    require(sha(WHEELPATH) == WHEEL and sha(B1 / "evidence.tar.xz") == ARCHIVE, "B1 identities")
    require(0 <= elapsed() < 3588, "elapsed budget")


def freeze():
    verify_env()
    require(not (HOME / "model-seal.json").exists() and not any(DATA.glob("*/reservation.json")), "already registered")
    plan = load(B3 / "contract.json")
    require(
        [c["nodeid"] for c in plan["cases"]] == NODES
        and plan["branch"] == BRANCH
        and plan["remote_base_at_start"] == START,
        "plan",
    )
    require(load(HOME / "setup/b3a.json")["zip_sha256"] == plan["B3a_zip"], "B3a intake")
    require(
        load(HOME / "jobs/versions/logs/stdout.log") == load(HOME / "history/setup/versions/logs/stdout.log"),
        "versions differ",
    )
    files = [ROOT / "scripts" / n for n in SUPPORT] + [B1 / n for n in B1_FILES] + [B3 / n for n in B3B_FILES]
    files.extend(B3.parent / "l02_b3a" / n for n in B3A_FILES)
    hashes = {}
    for path in files:
        name = path.relative_to(ROOT).as_posix()
        dst = FROZEN / name
        dst.parent.mkdir(exist_ok=True, parents=True)
        require(not dst.exists(), "frozen copy exists")
        shutil.copyfile(path, dst)
        require(sha(path) == sha(dst) and git("hash-object", name) == git("rev-parse", "HEAD:" + name), name)
        hashes[name] = sha(path)
    reg = load(B3.parent / "l02_b3a/provenance.json")
    for name in B3A_FILES:
        if name != "provenance.json":
            require(
                reg["mapping"][name]["original"] == reg["mapping"][name]["public"] == sha(B3.parent / "l02_b3a" / name),
                "changed B3a science",
            )
    inventory = load(HOME / "history/SHA256.json")["files"]
    history = {}
    for name in inventory:
        if name.startswith(
            tuple(
                "campaign/" + prefix
                for prefix in [
                    "MITC3-T2-N3/",
                    "models/MITC3-T2-N3/",
                    "MITC4-T2-N3/metrics.json",
                    "jobs/MITC3-T2-N3/receipt.json",
                    "frozen/research/l02_b1/contract.json",
                ]
            )
        ):
            history[name] = inventory[name]["sha256"]
    require(len(history) > 15, "missing archived operands")
    write(
        DATA / "sources.json",
        dict(
            utc=utc(),
            commit=git("rev-parse", "HEAD"),
            files=hashes,
            history=history,
            input_sha256=sha(HOME / "history/SHA256.json"),
            intake=sha(HOME / "setup/b3a.json"),
            wheel=WHEEL,
            archive=ARCHIVE,
        ),
    )
    write(HOME / "source-seal.json", dict(sha256=sha(DATA / "sources.json"), utc=utc()))


def verify_sources():
    verify_env()
    require(sha(DATA / "sources.json") == load(HOME / "source-seal.json")["sha256"], "source seal")
    src = load(DATA / "sources.json")
    git("merge-base", "--is-ancestor", src["commit"], "HEAD")
    for name, digest in src["files"].items():
        require(sha(FROZEN / name) == sha(ROOT / name) == digest, name)
    for name, digest in src["history"].items():
        require(sha(HOME / "history" / name) == digest, name)
    require(sha(HOME / "setup/b3a.json") == src["intake"], "historical intake")


def pytest_argv(node, junit):
    return [
        *PYARGS,
        "-m",
        "pytest",
        "-q",
        "-s",
        "-c",
        FROZEN / "research/l02_b1/pytest.ini",
        "--rootdir",
        FROZEN,
        "--junitxml",
        junit,
        node,
    ]


def junit_ok(path, node):
    if not path.is_file():
        return False
    tests = list(ET.parse(path).getroot().iter("testcase"))
    return (
        len(tests) == 1
        and tests[0].get("name") == node.split("::")[-1]
        and not any(tests[0].find(k) is not None for k in ("skipped", "failure", "error"))
    )


def preflight():
    freeze()
    verify_sources()
    j = DATA / "observer.xml"
    require(
        job("observer", pytest_argv(OBSERVER, j), cwd=FROZEN, seconds=90) and junit_ok(j, OBSERVER), "passive observer"
    )
    for k, node in enumerate(NODES):
        label = f"collect-{k}"
        args = pytest_argv(node, DATA / f"{label}.xml")
        args.insert(-1, "--collect-only")
        require(job(label, args, cwd=FROZEN, seconds=90), "node collection")
        require(node in (HOME / "jobs" / label / "logs/stdout.log").read_text(encoding="utf8"), "node identity")
    require(job("preflight", [*PYARGS, CODE / "prepare.py", DATA, PAST], archive=DATA), "preflight")
    verify_sources()
    pre = load(DATA / "preflight.json")
    require(
        pre["global_calls"] == 0
        and [c["nodeid"] for c in pre["cases"]] == NODES
        and all(c["compatible"] for c in pre["cases"]),
        "preconditions",
    )
    require(not list(DATA.glob("*/started.json")), "unexpected invocation")
    fixed = [DATA / n for n in ["inventory.json", "reference.json", "preflight.json"]]
    for name in ["models", "predictions"]:
        fixed.extend(p for p in (DATA / name).rglob("*") if p.is_file())
    plan = load(CODE / "contract.json")
    write(
        DATA / "manifest.json",
        dict(
            schema="L02-B3b-development-v1",
            utc=utc(),
            source_commit=git("rev-parse", "HEAD"),
            source_sha256=sha(DATA / "sources.json"),
            contract_sha256=sha(CODE / "contract.json"),
            protocol_sha256=sha(CODE / "PROTOCOL.md"),
            baseline=plan["baseline"],
            branch=BRANCH,
            worktree_id="l02-b3b",
            root_id=HOME.name,
            wheel_sha256=WHEEL,
            invocations=2,
            elapsed=elapsed(),
            max_wall=3600,
            max_per_call=1200,
            limits=LIMITS,
            blas=1,
            policy=True,
            one_attempt=True,
            cases=pre["cases"],
            inputs={p.relative_to(DATA).as_posix(): sha(p) for p in fixed},
        ),
    )
    write(HOME / "model-seal.json", dict(utc=utc(), sha256=sha(DATA / "manifest.json")))
    print("MANIFEST", sha(DATA / "manifest.json"))


def verify():
    verify_sources()
    require(
        sha(B3 / "manifest.json") == sha(DATA / "manifest.json") == load(HOME / "model-seal.json")["sha256"],
        "model seal",
    )
    manifest = load(DATA / "manifest.json")
    require(sha(DATA / "sources.json") == manifest["source_sha256"], "source link")
    require([c["nodeid"] for c in manifest["cases"]] == NODES, "unexpected node")
    for name, value in manifest["inputs"].items():
        require(sha(DATA / name) == value, name)
    require(not (DATA / "closed.json").exists(), "closed")
    return manifest


def case(node, reason):
    m = verify()
    require(len(reason.strip()) >= 8, "diagnostic reason")
    remaining = [c for c in m["cases"] if not (DATA / c["id"] / "reservation.json").exists()]
    require(bool(remaining) and remaining[0]["nodeid"] == node, "exact next node only, no retries")
    c = remaining[0]
    key = c["id"]
    folder = DATA / key
    require(not folder.exists() and len(list(DATA.glob("*/started.json"))) < 2 and elapsed() < 3300, "reservation")
    with shared() as peer:
        folder.mkdir(exist_ok=False)
        token = folder / "reservation.json"
        write(
            token,
            dict(
                utc=utc(),
                elapsed=elapsed(),
                id=key,
                nodeid=node,
                reason=reason,
                worktree_id="l02-b3b",
                sequence=3 - len(remaining),
                maximum=1,
                peer_lock=peer,
                manifest=sha(DATA / "manifest.json"),
                wheel=WHEEL,
                model=c["model_sha256"],
                execution_head=git("rev-parse", "HEAD"),
            ),
        )
        junit = folder / "junit.xml"
        ok = job(
            key,
            pytest_argv(node, junit),
            cwd=FROZEN,
            archive=folder,
            extra={"B3B_RESERVATION": str(token)},
            seconds=min(1200, int(3600 - elapsed()) - 200),
        )
        row = dict(
            utc=utc(),
            id=key,
            invocations=int((folder / "started.json").exists()),
            job=ok,
            junit=junit_ok(junit, node),
            api=load(folder / "api.json") if (folder / "api.json").exists() else None,
            files={p.name: sha(p) for p in folder.iterdir() if p.is_file()},
        )
        write(folder / "receipt.json", row)
        print({k: v for k, v in row.items() if k != "files"})
        require(ok and row["junit"] and row["invocations"] == 1, "stop and inspect, never retry")


def close():
    m = verify()
    for c in m["cases"]:
        folder = DATA / c["id"]
        for name, value in load(folder / "receipt.json")["files"].items():
            require(sha(folder / name) == value, name)
    require(
        job("analysis", [*PYARGS, CODE / "analyse.py", DATA, PAST, DATA / "results", "--wheel-points"], archive=DATA),
        "post",
    )
    require(
        job("replay", [*PYARGS, CODE / "analyse.py", DATA, PAST, HOME / "replay"], archive=HOME / "replay"), "replay"
    )
    checks = {}
    for name in ["states.csv", "projections.csv", "rotation_terms.csv", "crossed.json"]:
        checks[name] = sha(DATA / "results" / name)
        require(sha(HOME / "replay" / name) == checks[name], name)
    verify()
    write(
        DATA / "closed.json",
        dict(
            utc=utc(),
            elapsed=elapsed(),
            replay=checks,
            summary=sha(DATA / "results/summary.json"),
            calls=len(list(DATA.glob("*/started.json"))),
        ),
    )


def main(argv):
    parser = argparse.ArgumentParser()
    parser.add_argument("stage", choices=["preflight", "case", "close"])
    parser.add_argument("--worktree-id", required=True, choices=["l02-b3b"])
    parser.add_argument("--nodeid")
    parser.add_argument("--reason")
    opts = parser.parse_args(argv)
    with locked():
        if opts.stage == "case":
            case(opts.nodeid, opts.reason or "")
        elif opts.stage == "preflight":
            preflight()
        else:
            close()
    return 0
