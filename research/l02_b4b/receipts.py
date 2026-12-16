"""Check hashes of console logs and commands across all scientific and preparation jobs."""

import hashlib
import json
from pathlib import Path

here = Path(__file__).parent.resolve()
home = here.parents[2]


def sha(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


jobs = {}
for p in (home / "jobs").glob("*/receipt.json"):
    k = p.parent.name
    if k in ("package-archive-resume", "package-replay-resume"):
        continue
    data = json.loads(p.read_bytes())
    cm = p.with_name("command.json")
    assert data["command_sha256"] == sha(cm)
    assert data["active_processes_after"] == 0 and data["job_commit_limit_bytes"] == 2**32
    assert data["peak_job_commit_bytes"] <= 2**32 and data["charged_s"] <= 1200
    assert not data["stop_reason"]
    for key, v in data["logs"].items():
        assert sha(p.parent / "logs" / key) == v
    ctrl = json.loads(cm.read_bytes())
    assert all(v == "1" for k, v in ctrl["controlled"].items() if k.endswith("_NUM_THREADS"))
    jobs[k] = dict(receipt=data, command=ctrl, sha256=sha(p))
assert set(k for k, v in jobs.items() if v["receipt"]["exit_code"]) == {"elementary", "build", "package-preflight"}
total = sum(v["receipt"]["charged_s"] for v in jobs.values())
assert total < 7200
summary = dict(
    jobs=len(jobs),
    charged_s=total,
    public_calls=sum(v["receipt"]["stage"] == "native" for v in jobs.values()),
    peak_bytes=max(v["receipt"]["peak_job_commit_bytes"] for v in jobs.values()),
)
print(summary)
(here / "receipts.json").write_text(
    json.dumps(dict(summary=summary, records=jobs), indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n"
)
