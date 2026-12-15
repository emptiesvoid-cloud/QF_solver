"""Record post-archive checks independently of the sealed science. No solver imports."""

import hashlib
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from publish import JOBS, encode, redact


def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def record(home):
    check = home / "check-public"
    public = check / "extract"
    p = HERE / "receipts"
    p.mkdir(exist_ok=False)
    extra = ["package", "verify-public", "read-public", "readout", "check-readout"]
    jobs = {}
    assert sorted(JOBS + extra) == sorted(x.name for x in (home / "jobs").iterdir())
    for name in JOBS + extra:
        folder = home / "jobs" / name
        cmd = read(folder / "command.json")
        if name == "replay":
            jobs[name] = dict(error=read(folder / "exception.json"), start=cmd["utc"], elapsed_at_start=cmd["elapsed"])
            continue
        r = read(folder / "receipt.json")
        assert r["command_sha256"] == sha(folder / "command.json")
        assert r["active_processes_after"] == r["exit_code"] == 0 and not r["stop_reason"]
        assert r["peak_job_commit_bytes"] <= r["job_commit_limit_bytes"] == 2**32
        assert r["peak_sampled_process_count"] <= r["active_process_limit"] == 256
        assert r["elapsed_seconds"] <= cmd["limits"]["seconds"] <= 1200
        for log, digest in r["files"].items():
            assert sha(folder / "logs" / log) == digest
        jobs[name] = dict(
            start=cmd["utc"],
            end=r["utc"],
            elapsed_at_end=r["elapsed"],
            seconds=r["elapsed_seconds"],
            commit=r["peak_job_commit_bytes"],
            rss=r["peak_sampled_rss_bytes"],
            observed_processes=r["peak_sampled_process_count"],
            exit=r["exit_code"],
            head=cmd["head"],
        )
        if name in extra:
            x = p / name
            x.mkdir()
            links = {}
            for leaf in ["command.json", "receipt.json", "logs/stdout.log", "logs/stderr.log"]:
                src = folder / leaf
                dst = x / src.name
                dst.write_bytes(redact(leaf, src.read_bytes()))
                links[leaf] = dict(original=sha(src), public=sha(dst))
            jobs[name]["links"] = links
    for name in [
        "source-seal.json",
        "model-seal.json",
        "campaign/closed.json",
        "setup/b3a.json",
        "campaign/AC/receipt.json",
        "campaign/COL/receipt.json",
    ]:
        src = public / name
        dst = p / (src.parent.name + "-" + src.name if src.name == "receipt.json" else src.name)
        dst.write_bytes(src.read_bytes())
    matches = {}
    for name in [
        "states.csv",
        "projections.csv",
        "rotation_terms.csv",
        "crossed.json",
        "phases.png",
        "facettes.png",
        "effets.png",
    ]:
        path = HERE / "results" / name
        assert sha(path) == sha(check / "replayed" / name) == sha(public / "campaign/results" / name)
        matches[name] = sha(path)
    assert sha(check / "readout.json") == sha(check / "readout-checked.json")
    (HERE / "readout.json").write_bytes((check / "readout-checked.json").read_bytes())
    stamp = time.time() - read(home / "clock.json")["epoch"]
    assert stamp < 3600
    info = dict(
        utc=datetime.now(timezone.utc).isoformat(),
        elapsed_to_receipt=stamp,
        complete_jobs=sum("exit" in j for j in jobs.values()),
        seconds_completed=sum(j.get("seconds", 0) for j in jobs.values()),
        peak_commit_completed=max(j.get("commit", 0) for j in jobs.values()),
        peak_observed_processes=max(j.get("observed_processes", 0) for j in jobs.values()),
        note="Offline replay exception has no normal receipt. Peak and job sums exclude it. Wall clock includes it. Readout adds only arithmetic tables and checks.",
        replayed_from_public_bundle=matches,
        readout=sha(HERE / "readout.json"),
        jobs=jobs,
    )
    (p / "delivery.json").write_bytes(encode(info))
    print({k: v for k, v in info.items() if isinstance(v, (int, float))})


if __name__ == "__main__":
    record(Path(sys.argv[1]))
