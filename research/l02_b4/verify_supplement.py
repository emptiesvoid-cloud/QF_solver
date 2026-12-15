"""Verify the display of rejected payloads, keeping the previous failed reader."""

from pathlib import Path
import shutil
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
from l02_b4_job import ADAPTER, ROOT, DATA, ANALYSIS, PY, git, sha, load, write, verify_checkout, wall, child, utc

if __name__ == "__main__":
    assert sys.flags.optimize == 0
    verify_checkout()
    assert sha(ROOT / "scripts/development_autonomous_l01_windows.py") == ADAPTER
    assert not git("status", "--porcelain")
    out = DATA / "supplement"
    assert load(out / "revision.json")["commit"] == "507c1b3aa05e7e0b41fdc32bb1abe5085b57e265"
    assert load(DATA / "jobs/supplement-verify/receipt.json")["exit_code"] == 1
    assert len(list(DATA.glob("*/started.json"))) == 8
    for name in (
        "post.py",
        "crosscheck.py",
        "summarize.py",
        "validate.py",
        "references.json",
        "evidence.py",
        "geometry.py",
    ):
        assert (
            sha(DATA / "frozen" / ANALYSIS / name) == load(DATA / "sources.json")["files"][(ANALYSIS / name).as_posix()]
        )
    revision = out / "v2"
    revision.mkdir()
    reader = revision / "read_refusals.py"
    for script in ("read_refusals.py", "verify_supplement.py"):
        shutil.copyfile(ROOT / ANALYSIS / script, revision / script)
    old = (out / reader.name).read_text(encoding="utf-8")
    new = reader.read_text(encoding="utf-8")
    assert new == old.replace(
        '        row["accuracy"] = row["distance_only"]\n',
        '        row["accuracy"] = row["distance_only"]\n        text["accuracy"] = text["distance_only"]\n',
    )
    files = {p.name: sha(p) for p in (out / "summary").iterdir()}
    write(
        revision / "revision.json",
        dict(
            utc=utc(),
            commit=git("rev-parse", "HEAD"),
            previous=load(out / "revision.json")["commit"],
            previous_failure=sha(DATA / "jobs/supplement-verify/logs/stderr.log"),
            motive="Match both temporary CSV and JSON distance-only fields for the frozen numerical plot verifier, after validating unchanged published NOT_VERIFIED fields.",
            before=files,
            scripts={p.name: sha(p) for p in revision.glob("*.py")},
            attempts=0,
        ),
    )
    assert child("supplement-display-v2", [PY, "-I", "-B", reader, "verify", DATA, out], archive=DATA, seconds=300)
    assert files == {p.name: sha(p) for p in (out / "summary").iterdir()}
    write(
        out / "end.json",
        dict(
            utc=utc(),
            cumulative_s=wall(),
            files={p.relative_to(out).as_posix(): sha(p) for p in out.rglob("*") if p.is_file()},
        ),
    )
