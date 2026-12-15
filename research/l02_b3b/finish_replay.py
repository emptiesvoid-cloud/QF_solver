"""Close an already analyzed campaign. Only the arithmetic reader runs, on immutable states."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
from development_autonomous_l02_b3b import CODE, DATA, HOME, PAST, PYARGS, verify
from l02_b1_job import git, load, require, sha, utc, write
from l02_b3b_job import elapsed, job, locked


def finish():
    with locked():
        manifest = verify()
        first = HOME / "jobs/replay"
        failure = load(first / "exception.json")
        require("FileNotFoundError" in failure["error"] and not (HOME / "replay").exists(), "unexpected failure")
        require(load(HOME / "jobs/analysis/receipt.json")["exit_code"] == 0, "missing completed analysis")
        for c in manifest["cases"]:
            folder = DATA / c["id"]
            receipt = load(folder / "receipt.json")
            require(receipt["invocations"] == 1 and receipt["junit"] and receipt["job"], "incomplete")
            for name, value in receipt["files"].items():
                require(sha(folder / name) == value, name)
        dest = HOME / "comparison"
        dest.mkdir(exist_ok=False)
        out = dest / "results"
        # The Windows supervisor needs an existing archive root,
        # whereas analyse.py requires the output leaf to be new.
        args = [*PYARGS, CODE / "analyse.py", DATA, PAST, out]
        require(load(first / "command.json")["argv"][:-1] == list(map(str, args[:-1])), "reader changed")
        require(job("comparison", args, archive=dest), "arithmetic comparison")
        checks = {}
        for name in ["states.csv", "projections.csv", "rotation_terms.csv", "crossed.json"]:
            checks[name] = sha(DATA / "results" / name)
            require(sha(out / name) == checks[name], name)
        verify()
        write(
            DATA / "closed.json",
            dict(
                utc=utc(),
                elapsed=elapsed(),
                replay=checks,
                summary=sha(DATA / "results/summary.json"),
                calls=len(list(DATA.glob("*/started.json"))),
                comparison_commit=git("rev-parse", "HEAD"),
                comparison_entry=sha(Path(__file__)),
                previous_exception=sha(first / "exception.json"),
                note="Missing sampled archive root in offline replay. Preserved exception. Same reader with an existing parent. No FEM invocation.",
            ),
        )


if __name__ == "__main__":
    finish()
