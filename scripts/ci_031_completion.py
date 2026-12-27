"""Event-bound mesh diagnostic. Does not issue a qualification receipt."""
import os
from pathlib import Path
import subprocess
import sys

import ci_031_composition as c
from ci_031_targeted import PARENT, TREE, candidate

BASE = "7331cc3d2933c6a964388ecc1c0ad61c5af6d786"
FILES = [c.PRODUCER, "scripts/ci_031_completion.py", "scripts/ci_031_composition.py", "scripts/ci_031_refinement.py"]
BUDGET = 180


def limits():
    stage = c.limits("benchmark")
    stage["stage"] = "cantilever-refinement"
    stage["limits"]["seconds"] = BUDGET
    return stage


def delta(head):
    c.equal(c.git(c.ROOT, "show", "-s", "--format=%P", head).decode().split(), [BASE], "parent")
    c.equal(c.git(c.ROOT, "diff", "--no-renames", "--name-only", BASE, head).decode().splitlines(),
            FILES, "diagnostic paths")
    c.require(c.rev(c.ROOT, PARENT+"^{tree}") == TREE and
              all(c.rev(c.ROOT, head+":"+key) == c.rev(c.ROOT, PARENT+":"+key)
                  for key in ("src", "tests", "requirements", "qualification")), "candidate drift")
    return dict(tree=c.rev(c.ROOT, head+"^{tree}"), source_tree=TREE,
                blobs={f: c.digest(c.git(c.ROOT, "show", head+":"+f)) for f in FILES})


def manifest(head, run_id, fast):
    c.require(type(run_id) is int and run_id > 52055520113, "run")
    return dict(repository=c.REPOSITORY, event="workflow_dispatch", ref=c.REF, sha=head, parents=[BASE],
                run_id=run_id, run_attempt=1, workflow=c.PRODUCER, workflow_sha256=c.digest(c.git(c.ROOT, "show", head+":"+c.PRODUCER)),
                environment=c.ENVIRONMENT, science=PARENT, tests=PARENT, plan_sha256=c.PIN, composition=c.LOCK,
                reference=c.plan()["reference"], governance_delta=delta(head), m2j=0, caps=limits(),
                transfer="R5_HISTORICAL_ONLY", fast=fast, prior_failure=c.FAILED_RUN,
                phase="TET4_DIAGNOSTIC_ONLY", ceiling=BUDGET, previous_run=52055520113,
                model=dict(mesh=[.48, .24, .14], box=[4., .5, .5], young=210e9, nu=.3, density=7800.,
                           fixed="x_min", free_max=5000, eigenpairs=6, sigma=0., which="LM",
                           tolerance=1e-10, maxiter=1000, residual=1e-8, gram=1e-8, units="SI"))


def execute():
    tmp = Path(os.environ["RUNNER_TEMP"])/"qf031-ext"
    m = c.verify_signed(c.read(tmp/"admission.json"), c.plan())
    c.equal(m, manifest(c.rev(c.ROOT, "HEAD"), int(os.environ["GITHUB_RUN_ID"]), m["fast"]), "wrong admission")
    c.check_source(c.SOURCE, c.contract())
    c.git(c.SOURCE, "checkout", "--detach", PARENT)
    candidate()
    c.save(tmp/"runtime.json", c.runtime())
    folder = tmp/"refine"
    cmd = [sys.executable, "-B", str(Path(__file__).resolve()), "worker"]
    subprocess.run(c.linux_args(limits(), folder, cmd), cwd=c.SOURCE, check=True)
    c.validate_supervisor(limits(), c.read(folder/"supervisor.json"), expected_exit=0)
    candidate()
    data = c.read(folder/"audit.json")
    c.require(data["scope"] == m["phase"] and [r["h"] for r in data["levels"]] == m["model"]["mesh"],
              "missing levels")
    c.save(tmp/"summary.json", dict(phase=m["phase"], promotion=False, audit=c.sha(folder/"audit.json")))


if __name__ == "__main__":
    if sys.argv[1:] == ["run"]:
        execute()
    elif sys.argv[1:] == ["worker"]:
        out = Path(os.environ["QF_RELEASE_EVIDENCE"]).resolve(strict=True)
        c.require(Path.cwd() == c.SOURCE and c.rev(c.SOURCE, "HEAD") == PARENT
                  and out == Path(os.environ["TEMP"]), "worker origin")
        sys.path[:0] = [str(c.SOURCE/"src"), str(c.SOURCE)]
        import solveur
        from ci_031_refinement import run
        c.require(Path(solveur.__file__).resolve() == c.SOURCE/"src/solveur/__init__.py", "solver")
        run(out)
    else:
        raise ValueError("unapproved step")
