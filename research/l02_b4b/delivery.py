"""External receipts for the two archives. No native solver or tests."""

import hashlib
import json
from pathlib import Path
import shutil

here = Path(__file__).parent.resolve()
home = here.parents[2]
delivery = home / "delivery"
delivery.mkdir(exist_ok=True)


def digest(f):
    with f.open("rb") as s:
        return hashlib.file_digest(s, "sha256").hexdigest()


jobs = {}
for label in ("package-archive-resume", "package-replay-resume"):
    job = home / "jobs" / label
    receipt = json.loads((job / "receipt.json").read_bytes())
    assert not receipt["active_processes_after"] and not receipt["exit_code"] and not receipt["stop_reason"]
    assert digest(job / "command.json") == receipt["command_sha256"]
    assert all(digest(job / "logs" / k) == v for k, v in receipt["logs"].items())
    jobs[label] = dict(
        receipt=receipt,
        command=json.loads((job / "command.json").read_bytes()),
        stdout=(job / "logs/stdout.log").read_text(),
        stderr=(job / "logs/stderr.log").read_text(),
    )
archives = {}
for f in sorted((home / "package-archive-resume").glob("*.zip")):
    target = delivery / f.name
    shutil.copyfile(f, target)
    assert digest(f) == digest(target)
    archives[f.name] = dict(bytes=f.stat().st_size, sha256=digest(f))
    if "public" in f.name:
        shutil.copyfile(f, here / f.name)
s = json.loads((here / "receipts.json").read_bytes())["summary"]
elapsed = sum(d["receipt"]["charged_s"] for d in jobs.values()) + s["charged_s"]
assert elapsed < 7200 and s["public_calls"] == 8
assert len(list((home / "jobs").glob("*/receipt.json"))) == s["jobs"] + len(jobs)
report = dict(
    archives=archives, records=jobs, total_s=elapsed, total_jobs=s["jobs"] + len(jobs), public_calls=s["public_calls"]
)
(here / "delivery.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
inventory = {
    p.relative_to(here).as_posix(): digest(p)
    for p in here.rglob("*")
    if p.is_file() and p != here / "SHA256SUMS.txt" and "__pycache__" not in p.parts
}
(here / "SHA256SUMS.txt").write_text(
    "".join(f"{h}  {k}\n" for k, h in sorted(inventory.items())), encoding="utf-8", newline="\n"
)
print(archives, elapsed, len(inventory))
