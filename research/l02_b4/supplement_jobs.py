"""Supplemental arithmetic jobs, linked to the sealed B4 invocation ledger."""

from pathlib import Path
import shutil
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
from l02_b4_job import (
    ADAPTER,
    ROOT,
    DATA,
    ANALYSIS,
    PY,
    FROZEN,
    git,
    sha,
    load,
    write,
    verify_checkout,
    wall,
    child,
    utc,
)

FREEZE = "a730982383691767bc59dea40eea221db767bde2"


def main():
    verify_checkout()
    git("merge-base", "--is-ancestor", FREEZE, "HEAD")
    assert sha(ROOT / "scripts/development_autonomous_l01_windows.py") == ADAPTER
    assert not git("status", "--porcelain")
    assert len(list(DATA.glob("*/started.json"))) == 8
    for name, digest in load(DATA / "sources.json")["files"].items():
        assert sha(FROZEN / name) == digest
    assert sha(DATA / "summary/results.json") == load(DATA / "finished.json")["summary_sha256"]
    out = DATA / "supplement"
    out.mkdir()
    reader = out / "read_refusals.py"
    for script in ("read_refusals.py", "supplement_jobs.py"):
        shutil.copyfile(ROOT / ANALYSIS / script, out / script)
    write(
        out / "revision.json",
        dict(
            utc=utc(),
            commit=git("rev-parse", "HEAD"),
            previous=FREEZE,
            original_ledger=sha(DATA / "finished.json"),
            scripts={p.name: sha(p) for p in out.glob("*.py")},
            motive="The frozen summary covers only returned states. Also tabulate the four exception payloads, retaining refusals. Read-only, no native call.",
            attempts=0,
        ),
    )
    for stage in ("audit", "tables", "verify"):
        assert child("supplement-" + stage, [PY, "-I", "-B", reader, stage, DATA, out], archive=DATA, seconds=300)
    write(
        out / "end.json",
        dict(
            utc=utc(),
            cumulative_s=wall(),
            files={p.relative_to(out).as_posix(): sha(p) for p in out.rglob("*") if p.is_file()},
        ),
    )


if __name__ == "__main__":
    assert sys.flags.optimize == 0
    main()
