"""Seal publication after archive verification. Only copy files, check receipts and hash delivered bytes."""

import shutil
from publish import HERE, HOME, ledger, read, sha, write

dest = HOME / "delivery"
dest.mkdir(exist_ok=True)
data = ledger()
receipts = read(HERE / "RECEIPTS.json")
assert data["jobs"][: len(receipts["jobs"])] == receipts["jobs"]
data["receipts_before_packaging"] = len(receipts["jobs"])
data["jobs"] = data["jobs"][len(receipts["jobs"]) :]
data["archives"] = {}
for row in data["jobs"]:
    path = HOME / "jobs" / row["receipt"]["label"] / "logs"
    row["log_text"] = {f.name: f.read_bytes().decode("utf-8") for f in path.glob("*.log")}
for name in ("public", "full"):
    f = HOME / "package" / ("L02-B4d-" + name + ".zip")
    assert not (dest / f.name).exists()
    shutil.copyfile(f, dest / f.name)
    digest = sha(f)
    assert sha(dest / f.name) == digest
    data["archives"][name] = dict(name=f.name, bytes=f.stat().st_size, sha256=digest)
    if name == "public":
        shutil.copyfile(f, HERE / f.name)
        assert sha(HERE / f.name) == digest
assert read(HOME / "replay/rechecked/review.json") == read(HOME / "review/review.json")
data["public_replay_identical"] = True
data["counts"] = {}
for o in (0, 1):
    trace = HOME / "spectrum" / f"inverse{o}.jsonl"
    import json

    journal = [json.loads(line) for line in trace.read_bytes().splitlines()]
    before = [v["index"] for v in journal if v["kind"] == "before"]
    after = [v["index"] for v in journal if v["kind"] == "after"]
    assert before == after == list(range(1, 116)) and sum(v["kind"] == "factored" for v in journal) == 1
    ordinary = {
        stage: len((HOME / stage / f"actions{o}.jsonl").read_bytes().splitlines())
        for stage in ("checkdata", "spectrum", "analysis", "figures-localize")
    }
    ordinary["compensated"] = len((HOME / "analysis" / f"compensated{o}.jsonl").read_bytes().splitlines())
    for directory in ("review", "replay/rechecked"):
        ordinary[directory] = len(read(HOME / directory / f"actions{o}.json"))
    assert (HOME / "review" / f"actions{o}.json").read_bytes() == (
        HOME / "replay/rechecked" / f"actions{o}.json"
    ).read_bytes()
    assert sum(ordinary.values()) == 432
    data["counts"][str(o)] = dict(
        ordinary=ordinary,
        total=sum(ordinary.values()),
        factorizations=1,
        inverse=len(after),
        triangular=2 * len(after),
        columns=12,
    )
write(HERE / "DELIVERY.json", data)
paths = sorted(f for f in HERE.rglob("*") if f.is_file() and "__pycache__" not in f.parts and f.name != "SHA256SUMS")
(HERE / "SHA256SUMS").write_text(
    "".join(sha(f) + "  " + f.relative_to(HERE).as_posix() + "\n" for f in paths), encoding="utf-8", newline="\n"
)
for name in ("SHA256SUMS", "DELIVERY.json", "RECEIPTS.json", "REPORT.html", "REPORT.md"):
    shutil.copyfile(HERE / name, dest / name)
print(
    "receipts",
    len(data["jobs"]) + len(receipts["jobs"]),
    data["seconds"],
    data["peak_bytes"],
    data["archives"],
    len(paths),
)
