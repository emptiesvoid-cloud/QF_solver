"""Supervised, immutable readback of B1 and B3b. No public solve or factorization."""

import argparse
import sys
from pathlib import Path

from l02_b1_job import git, load, require, sha, utc, write
from l02_b3c_job import ARCHIVE, B1, B3, DATA, HOME, PY, ROOT, WHEEL, WHEELPATH, elapsed, guard, job, locked

B1_FILES = "oracle.py preflight.py crosscheck.py reconstruction.py post.py evidence.py micro.py test_observer.py test_native.py contract.json pytest.ini".split()
INPUT_FILES = "primary.npz K.npz reduced.npz transform.npz api.json product.json native-fields.npz".split()
A_FILES = [
    "contract.json",
    "PROTOCOL.md",
    "intake.py",
    "inventory.py",
    "analyse.py",
    "diagnostic.py",
    "regions.py",
    "rotations.py",
    "residuals.py",
    "matrix_points.py",
    "b3a/mechanics.py",
    "b3a/controls.py",
    "b3a/precise.py",
]
BASE_FILES = (
    [B1 / n for n in B1_FILES]
    + [B3 / n for n in A_FILES]
    + [
        ROOT / "scripts" / n
        for n in ("l02_b3c_phase_a.py", "l02_b3c_job.py", "l02_b1_job.py", "development_autonomous_l01_windows.py")
    ]
)
PRIOR = HOME / "prior/campaign"
PAST = HOME / "history/campaign"


def inputs():
    guard()
    require(Path(sys.executable).resolve() == PY.resolve(), "dedicated venv")
    require(git("status", "--porcelain") == "", "unclean sources")
    require(sha(WHEELPATH) == WHEEL and sha(B1 / "evidence.tar.xz") == ARCHIVE, "wheel and history")
    plan = load(B3 / "contract.json")
    require(sha(HOME / "intake/owner/research/l02_b3b/evidence.tar.xz") == plan["B3_archive"], "prior")
    require(
        load(HOME / "jobs/versions/logs/stdout.log") == load(HOME / "history/setup/versions/logs/stdout.log"),
        "versions",
    )
    require(load(HOME / "setup/intake.json")["owner"] == plan["owner"], "Owner")
    require(
        all(
            (HOME / "jobs" / k / "receipt.json").is_file()
            for k in ("intake", "archive", "archive-b3", "wheel", "check")
        ),
        "provisioning",
    )
    for p in (B3 / "b3a").glob("*.py"):
        require(sha(p) == sha(PRIOR / "frozen/research/l02_b3a" / p.name), "B3a mechanics")
    rows = {"campaign/inventory.json": sha(DATA / "inventory.json")}
    for root in (PRIOR, PAST):
        index = root.parent / "SHA256.json"
        reg = load(index)["files"]
        rows[index.relative_to(HOME).as_posix()] = sha(index)
        folders = ["DAM", "AC", "COL"] if root == PRIOR else [plan["reference"]]
        for k in folders:
            sources = []
            if k != "DAM":
                sources = [root / k / n for n in INPUT_FILES] + [
                    root / "models" / k / n for n in ["model.json", "checks.json", "preflight.npz"]
                ]
                if root == PAST:
                    sources.extend([root / k / "metrics.json", root / "jobs" / k / "receipt.json"])
                else:
                    sources.append(root.parent / "jobs" / k / "receipt.json")
            if root == PRIOR:
                sources.extend(root / "results" / k / n for n in ("metrics.json", "diagnostic.json", "fields.npz"))
            for p in sources:
                name = p.relative_to(root.parent).as_posix()
                digest = sha(p)
                require(digest == reg[name]["sha256"], name)
                rows[p.relative_to(HOME).as_posix()] = digest
    return dict(
        operands=rows,
        sources={p.relative_to(ROOT).as_posix(): sha(p) for p in BASE_FILES},
        wheel=WHEEL,
        archive=ARCHIVE,
        intake=sha(HOME / "setup/intake.json"),
        prior=plan["B3_archive"],
    )


def check_a():
    done = load(DATA / "phaseA.json")
    require(done["calls"] == 0 and sha(DATA / "phaseA/inputs.json") == done["registration"], "phase A")
    registration = load(DATA / "phaseA/inputs.json")
    require(registration["inputs"] == inputs(), "phase A inputs changed")
    for name, value in done["files"].items():
        require(sha(DATA / "phaseA" / name) == value, name)
    git("merge-base", "--is-ancestor", done["source_commit"], "HEAD")
    return done


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--series", required=True)
    label = parser.parse_args().series
    require(label.isalnum(), "series")
    with locked():
        require(not (DATA / "phaseA.json").exists() and not list(DATA.glob("*/reservation.json")), "already closed")
        destination = DATA / ("attempt-" + label)
        if not (DATA / "inventory.json").exists():
            require(job("inventory", [PY, "-I", "-B", B3 / "inventory.py", DATA], archive=DATA), "product inventory")
        frozen = inputs()
        destination.mkdir(exist_ok=False)
        head = git("rev-parse", "HEAD")
        write(
            destination / "inputs.json",
            dict(inputs=frozen, utc=utc(), commit=head, mode="No solve. Archived values only."),
        )
        jobs = []
        for key in ["DAM40", "AC40", "COL40", "cross"]:
            name = "A-" + label + "-" + key
            jobs.append(name)
            cmd = [PY, "-I", "-B"]
            if key == "cross":
                cmd.extend([B3 / "residuals.py", DATA, PAST, PRIOR, destination / "cross"])
            else:
                cmd.extend([B3 / "analyse.py", key, DATA, PAST, PRIOR, destination, "--wheel"])
            require(job(name, cmd, archive=destination, seconds=700), name)
            if key != "cross":
                row = load(destination / key / "review.json")
                require(
                    row["independent"] and row["global_calls"] == 0 and row["metrics"]["max_B3b_gap"] <= 1e-9,
                    "readback",
                )
        require(inputs() == frozen, "changed")
        require(not list(DATA.glob("*/started.json")), "no calls allowed")
        final = DATA / "phaseA"
        require(
            not final.exists() and destination.resolve().parent == final.resolve().parent == DATA.resolve(),
            "destination",
        )
        destination.rename(final)
        write(
            DATA / "phaseA.json",
            dict(
                utc=utc(),
                source_commit=head,
                original_folder=destination.name,
                jobs=jobs,
                elapsed=elapsed(),
                calls=0,
                registration=sha(final / "inputs.json"),
                files={p.relative_to(final).as_posix(): sha(p) for p in final.rglob("*") if p.is_file()},
            ),
        )
        check_a()
        print("Phase A sealed", sha(DATA / "phaseA.json"))


if __name__ == "__main__":
    main()
