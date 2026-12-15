"""Combine immutable supervisory records and index the final folder, without recomputation."""

import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from package import NAME, encode, entry, payload, sha, validate

HOME = Path(sys.argv[1]).resolve()
OUT = HOME / "delivery"
OUT.mkdir(exist_ok=True)


def save(name, value):
    with (OUT / name).open("xb") as f:
        f.write(encode(value))


def receipts(packaging):
    records = {}
    for folder in sorted((HOME / "jobs").iterdir()):
        if folder.name.startswith("package") != packaging:
            continue
        command = (folder / "command.json").read_bytes()
        raw = (folder / "receipt.json").read_bytes()
        cmd, receipt = map(json.loads, (command, raw))
        assert sha(command) == receipt["command_sha256"] and encode(cmd) == command and encode(receipt) == raw
        assert receipt["job_commit_limit_bytes"] == 2**31 and receipt["active_processes_after"] == 0
        assert receipt["peak_job_commit_bytes"] <= 2**31 and receipt["cumulative_s"] <= 1800
        assert receipt["exit_code"] == int(folder.name == "inputs") and receipt["stop_reason"] is None
        logs = {}
        for key, digest in receipt["logs"].items():
            data = (folder / "logs" / key).read_bytes()
            assert sha(data) == digest
            logs[key] = data.decode("utf-8")
        records[folder.name] = dict(command=cmd, receipt=receipt, receipt_sha256=sha(raw), logs=logs)
    return dict(
        jobs=records,
        job_count=len(records),
        peak_bytes=max(v["receipt"]["peak_job_commit_bytes"] for v in records.values()),
        cumulative_s=max(v["receipt"]["cumulative_s"] for v in records.values()),
    )


if sys.argv[2] == "receipts":
    report = receipts(False)
    report["initial_input_reader"] = (HOME / "jobs/inputs/inputs.py").read_bytes().decode("utf-8")
    report["lock_denials_before_job"] = 2
    save("receipts.json", report)
elif sys.argv[2] == "finish":
    path = HERE / NAME
    assert path.read_bytes() == (HOME / "package-repeat" / NAME).read_bytes()
    d = receipts(True)
    d.update(archive=entry(path.read_bytes()), members_excluding_index=validate(path), byte_identical_rebuild=True)
    save("delivery.json", d)
    members = {k: entry(v) for k, v in payload(HERE).items()}
    members[NAME] = d["archive"]
    members["delivery.json"] = entry((OUT / "delivery.json").read_bytes())
    save("SHA256.json", members)
    print(d["archive"], len(members), d["cumulative_s"])
else:
    raise ValueError("use receipts or finish")
