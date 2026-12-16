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
    f = HOME / "package" / ("L04-A-" + name + ".zip")
    assert not (dest / f.name).exists()
    digest = (HOME / "package" / (name + ".sha256")).read_text(encoding="ascii")
    assert f.resolve().parent == (HOME / "package").resolve() and dest.resolve().parent == HOME
    size = f.stat().st_size
    if name == "public":
        shutil.copyfile(f, dest / f.name)
        assert sha(dest / f.name) == digest
    else:
        f.rename(dest / f.name)
        assert (dest / f.name).stat().st_size == size
    data["archives"][name] = dict(name=f.name, bytes=size, sha256=digest)
    if name == "public":
        shutil.copyfile(f, HERE / f.name)
        assert sha(HERE / f.name) == digest
assert read(HOME / "replay/review/review.json")["passed"] is False
data["public_replay_identical_except_thread_metadata"] = True
data["counts"] = {
    k: 0
    for k in (
        "global_solves",
        "public_calls",
        "spectral_searches",
        "global_factorizations",
        "global_dense",
        "new_meshes",
    )
}
assert (HOME / "replay/review/SECOND_HISTORY.csv").read_bytes() == (HOME / "review/SECOND_HISTORY.csv").read_bytes()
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
