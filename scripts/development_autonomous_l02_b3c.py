"""Two exact B3c development nodes only. No reuse or reset of an invocation."""

import argparse
import msvcrt
import shutil
import sys
import xml.etree.ElementTree as ET
from contextlib import ExitStack, contextmanager
from pathlib import Path

import psutil
from l02_b1_job import LIMITS, git, load, require, sha, utc, write
from l02_b3c_job import (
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
from l02_b3c_phase_a import BASE_FILES, PRIOR, check_a

FROZEN = DATA / "frozen"
CODE = FROZEN / "research/l02_b3c"
PAST = HOME / "history/campaign"
PYARGS = [PY, "-I", "-B"]
NODES = [f"research/l02_b3c/native.py::test_state[{k}]" for k in ["AC80", "DAM80"]]
OBSERVER = "research/l02_b1/test_observer.py::test_observer_round_trip"
SUPPORT = [
    "development_autonomous.py",
    "development_autonomous_l02_b3c.py",
    "l02_b3c_job.py",
    "l02_b1_job.py",
    "development_autonomous_l01_windows.py",
    "ci_windows_job_synthetic.py",
    "l01_ci_manifest.py",
    "l01_ci_preflight.py",
]


@contextmanager
def shared():
    # Read-only handles to existing OS locks. Never create or change a peer file.
    with ExitStack() as stack:
        held = []
        for study in ("b4", "b4a", "q1"):
            for peer in sorted(HOME.parent.glob(f"qf_l02_{study}_*/campaign.lock")):
                f = stack.enter_context(peer.open("rb"))
                msvcrt.locking(f.fileno(), msvcrt.LK_NBRLCK, 1)
                held.append(study)
        yield held


def resources():
    domain = load(B3 / "contract.json")["budgets"]
    require(
        domain
        == dict(wall=7200, per_invocation=1800, job_commit=2**32, processes=256, blas=1, calls=2, attempts_per_node=1),
        "limits",
    )
    require(LIMITS["memory"] == 2**32 and LIMITS["processes"] == 256, "job")
    old = [load(DATA / "phaseA" / key / "review.json")["metrics"] for key in ["DAM40", "AC40", "COL40"]]
    nj = 10240 * 18**2
    prediction = 4 * max(m["peak_commit"] for m in old)
    post = 4 * max(
        load(HOME / "jobs" / jobname / "receipt.json")["peak_job_commit_bytes"]
        for jobname in load(DATA / "phaseA.json")["jobs"]
    )
    report = dict(
        utc=utc(),
        elapsed=elapsed(),
        available_bytes=psutil.virtual_memory().available,
        free_disk_bytes=shutil.disk_usage(HOME).free,
        est_job_bytes=prediction,
        est_post_bytes=post,
        triplets=nj,
        triplet_upper_bytes=24 * nj,
        est_direct_bytes_10x=10 * (nj * 12 + 4 * 31008),
        sparse=True,
        route_hashes={},
        assembly_s=4 * max(m["assembly_s"] for m in old),
        linear_s=8 * max(m["solve_s"] for m in old),
        serialized_job_s=5 * max(m["job_s"] for m in old),
        reserves_s=dict(
            construction=300, assembly=100, sparse_direct=120, public_recovery=300, archive=300, independent=500
        ),
    )
    site = HOME / "venv/Lib/site-packages/solveur"
    for name, literal in [
        ("mesh/validation_rank.py", "dofs.ndof > 180"),
        ("core/assembly/assembler.py", "chunk_size: int = 256"),
        ("core/constraints.py", "(transform.T @ stiffness @ transform).tocsr()"),
        ("core/solvers/policy.py", '"spd_dense_check_max_dofs", 256'),
        ("core/audit.py", "row_count <= 200"),
        ("core/solvers/linear.py", "spsolve(matrix, rhs)"),
    ]:
        assert literal in (site / name).read_text("utf8")
        digest = sha(site / name)
        require(digest == load(DATA / "inventory.json")["members"]["solveur/" + name]["wheel"], name)
        report["route_hashes"][name] = digest
    require(
        max(prediction, post) < 2**32 and report["available_bytes"] >= 2**32 and report["free_disk_bytes"] >= 2**32,
        "resource preflight",
    )
    return report


def verify_env():
    guard()
    require(
        HOME.name == "qf_l02_b3c_20261215" and ROOT.name == "repo" and Path(sys.executable).resolve() == PY.resolve(),
        "wrong campaign or venv",
    )
    require(not git("status", "--porcelain"), "unclean worktree")
    require(sha(WHEELPATH) == WHEEL and sha(B1 / "evidence.tar.xz") == ARCHIVE, "B1 identities")
    require(0 <= elapsed() < 7188, "elapsed budget")


def freeze():
    verify_env()
    require(not (HOME / "model-seal.json").exists() and not any(DATA.glob("*/reservation.json")), "already registered")
    plan = load(B3 / "contract.json")
    require(
        [c["nodeid"] for c in plan["cases"]] == NODES and plan["branch"] == BRANCH and plan["base"] == START,
        "plan",
    )

    done = check_a()
    require(sha(B3 / "phaseA.json") == sha(DATA / "phaseA.json") and done["calls"] == 0, "A seal")
    files = sorted(
        set(
            BASE_FILES
            + [ROOT / "scripts" / n for n in SUPPORT]
            + [B3 / n for n in ["native.py", "prepare.py", "PHASE_A.md", "phaseA.json", "PREFLIGHT.md"]]
        )
    )
    hashes = {}
    for path in files:
        name = path.relative_to(ROOT).as_posix()
        dst = FROZEN / name
        dst.parent.mkdir(exist_ok=True, parents=True)
        require(not dst.exists(), "frozen copy exists")
        shutil.copyfile(path, dst)
        require(sha(path) == sha(dst) and git("hash-object", name) == git("rev-parse", "HEAD:" + name), name)
        hashes[name] = sha(path)

    operands = load(DATA / "phaseA/inputs.json")["inputs"]["operands"]
    history = {k: v for k, v in operands.items() if k.startswith(("history/", "prior/"))}
    for path in [
        PAST / "MITC3-T2-N3/export.json",
        PRIOR / "AC/export.json",
        PRIOR / "COL/export.json",
        PAST / "frozen/research/l02_b1/contract.json",
    ]:
        src = HOME / path.relative_to(HOME).parts[0]
        require(
            sha(path) == load(src / "SHA256.json")["files"][path.relative_to(src).as_posix()]["sha256"],
            "ancillary operands",
        )
        history[path.relative_to(HOME).as_posix()] = sha(path)
    write(
        DATA / "sources.json",
        dict(
            utc=utc(),
            commit=git("rev-parse", "HEAD"),
            files=hashes,
            history=history,
            input_sha256=sha(HOME / "history/SHA256.json"),
            intake=sha(HOME / "setup/intake.json"),
            wheel=WHEEL,
            archive=ARCHIVE,
        ),
    )
    write(HOME / "source-seal.json", dict(sha256=sha(DATA / "sources.json"), utc=utc()))


def verify_sources():
    verify_env()
    check_a()
    require(sha(DATA / "sources.json") == load(HOME / "source-seal.json")["sha256"], "source seal")
    src = load(DATA / "sources.json")
    git("merge-base", "--is-ancestor", src["commit"], "HEAD")
    for name, digest in src["files"].items():
        require(sha(FROZEN / name) == sha(ROOT / name) == digest, name)
    for name, digest in src["history"].items():
        require(sha(HOME / name) == digest, name)
    require(sha(HOME / "setup/intake.json") == src["intake"], "historical intake")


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
    write(DATA / "resources.json", resources())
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
    require(job("preflight", [*PYARGS, CODE / "prepare.py", DATA, PAST, PRIOR], archive=DATA), "preflight")
    verify_sources()
    pre = load(DATA / "preflight.json")
    require(
        pre["global_calls"] == 0
        and [c["nodeid"] for c in pre["cases"]] == NODES
        and all(c["compatible"] for c in pre["cases"]),
        "preconditions",
    )
    require(not list(DATA.glob("*/started.json")), "unexpected invocation")
    fixed = [DATA / n for n in ["inventory.json", "phaseA.json", "resources.json", "reference.json", "preflight.json"]]
    for name in ["models"]:
        fixed.extend(p for p in (DATA / name).rglob("*") if p.is_file())
    plan = load(CODE / "contract.json")
    write(
        DATA / "manifest.json",
        dict(
            schema="L02-B3c-development-v1",
            utc=utc(),
            source_commit=git("rev-parse", "HEAD"),
            source_sha256=sha(DATA / "sources.json"),
            contract_sha256=sha(CODE / "contract.json"),
            protocol_sha256=sha(CODE / "PROTOCOL.md"),
            baseline=plan["baseline"],
            branch=BRANCH,
            worktree_id="l02-b3c",
            root_id=HOME.name,
            wheel_sha256=WHEEL,
            invocations=2,
            elapsed=elapsed(),
            max_wall=7200,
            max_per_call=1800,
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
    require(sha(B3 / "sources.json") == sha(DATA / "sources.json") == manifest["source_sha256"], "source link")
    for item in manifest["cases"]:
        require(sha(B3 / "models" / item["id"] / "model.json") == item["model_sha256"], "published model")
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
    require(not folder.exists() and len(list(DATA.glob("*/started.json"))) < 2 and elapsed() < 6600, "reservation")
    with shared() as peer:
        live = resources()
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
                worktree_id="l02-b3c",
                sequence=3 - len(remaining),
                maximum=1,
                peer_lock=peer,
                resources=live,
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
            extra={"B3C_RESERVATION": str(token)},
            seconds=min(1800, int(7200 - elapsed()) - 500),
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
    checks = {}
    (DATA / "phaseB").mkdir(exist_ok=False)
    for c in m["cases"]:
        k = c["id"]
        folder = DATA / k
        receipt = load(folder / "receipt.json")
        for name, value in receipt["files"].items():
            require(sha(folder / name) == value, name)
        if not receipt["junit"]:
            checks[k] = {"status": "native failure preserved"}
            continue
        invocation = [*PYARGS, CODE / "analyse.py", k, DATA, PAST, PRIOR, DATA / "phaseB", "--wheel"]
        ok = job("post-" + k, invocation, archive=DATA / "phaseB", seconds=600)
        target = DATA / "phaseB" / k
        checks[k] = dict(
            completed=ok, files={p.name: sha(p) for p in target.iterdir() if p.is_file()} if target.exists() else {}
        )
    verify()
    write(
        DATA / "closed.json",
        dict(utc=utc(), elapsed=elapsed(), checks=checks, calls=len(list(DATA.glob("*/started.json")))),
    )


def main(argv):
    parser = argparse.ArgumentParser()
    parser.add_argument("stage", choices=["preflight", "case", "close"])
    parser.add_argument("--worktree-id", required=True, choices=["l02-b3c"])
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
