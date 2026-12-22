"""Check the local package. Standard library only, no analysis or solver."""

import hashlib
import json
from pathlib import Path

base = Path(__file__).resolve().parents[1]


def sha(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def load(p):
    return json.loads(p.read_text(encoding="utf-8"))


def require(ok, where):
    if not ok:
        raise ValueError(where)


def files():
    return {
        p.relative_to(base).as_posix(): sha(p)
        for p in sorted(base.rglob("*"))
        if p.is_file() and p != base / "SHA256SUMS.txt" and "__pycache__" not in p.parts
    }


def check():
    lines = (base / "SHA256SUMS.txt").read_text(encoding="utf8").splitlines()
    expected = {line[66:]: line[:64] for line in lines}
    actual = files()
    require(
        len(expected) == len(lines) and actual == expected,
        [k for k in actual.keys() | expected.keys() if actual.get(k) != expected.get(k)],
    )
    rec = base / "receipts"
    require(
        sha(rec / "B1-SHA256.json") == load(base / "results/audit.json")["inventory_sha256"], "B1 inventory"
    )
    plan = load(base / "plan.json")
    phases = []
    jobs = list(rec.glob("*/*/receipt.json"))
    require(len(jobs) == 10, "receipts")
    for p in jobs:
        job = p.parent
        c = load(job / "command.json")
        r = load(p)
        require(sha(job / "command.json") == r["command"] and c["commit"] == plan["reference"], job)
        require(c["sha256"]["plan.json"] == sha(base / "plan.json"), job)
        require(
            r["active_processes_after"] == 0
            and r["job_commit_limit_bytes"] == 2**31
            and r["peak_job_commit_bytes"] <= 2**31,
            job,
        )
        require(all(sha(job / "logs" / k) == v for k, v in r["logs"].items()), job)
        if job.parent.name == "repro":
            require(r["exit_code"] == 0 and not r["stop_reason"], job)
            phases.append(job.name.split("-")[0])
            for source in base.glob("*.py"):
                require(c["sha256"][source.name] == sha(source), source)
    require(sorted(phases) == ["analyse", "audit", "maps", "verify"], "phases")
    print("OK:", len(actual), "files, 10 receipts, final scripts and B1 inventory.")


if __name__ == "__main__":
    check()
