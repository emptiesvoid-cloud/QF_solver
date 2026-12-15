"""Package audited evidence without using the solver. Original and public hashes are separate."""

import hashlib
import io
import json
import os
import re
import sys
import tarfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
A = HERE.parent / "l02_b3a"
JOBS = "archive venv deps wheel check versions observer collect-0 collect-1 preflight AC COL analysis replay comparison".split()
DIRECT = {
    "facettes.png",
    "phases.png",
    "effets.png",
    "states.csv",
    "projections.csv",
    "rotation_terms.csv",
    "summary.json",
    "crossed.json",
    "metrics.json",
    "diagnostic.json",
    "crosscheck.json",
}


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def encode(info):
    return (json.dumps(info, indent=2, sort_keys=True, ensure_ascii=False) + "\n").encode()


def files(home):
    for p in (home / "campaign").rglob("*"):
        if p.is_file():
            assert p.suffix in {".json", ".ini", ".xml", ".md", ".py", ".csv", ".npz", ".png"}
            yield p.relative_to(home).as_posix(), p
    for name in JOBS:
        folder = home / "jobs" / name
        for leaf in [
            "command.json",
            "exception.json" if name == "replay" else "receipt.json",
            "logs/stdout.log",
            "logs/stderr.log",
        ]:
            p = folder / leaf
            yield p.relative_to(home).as_posix(), p
    for name in [
        "setup/source.json",
        "setup/wheel.json",
        "setup/requirements.txt",
        "setup/b3a.json",
        "clock.json",
        "source-seal.json",
        "model-seal.json",
    ]:
        yield name, home / name
    for p in (home / "comparison/results").glob("*"):
        if p.name in ["states.csv", "projections.csv", "rotation_terms.csv", "crossed.json"]:
            yield "comparison/results/" + p.name, p
    for name in [*json.loads((A / "provenance.json").read_bytes())["mapping"], "provenance.json"]:
        yield "B3a/" + name, A / name
    for name in ("finish_replay.py", "publish.py"):
        yield "delivery/" + name, HERE / name


def redact(name, raw):
    if name.endswith((".npz", ".png")):
        return raw
    # Public B1 source bytes (including its already published constant) stay frozen.
    if name.startswith(("campaign/frozen/", "B3a/", "delivery/")):
        return raw
    for key in ["COMPUTERNAME", "USERNAME"]:
        v = os.environ.get(key, "").encode()
        if v:
            assert not re.search(rb"(?i)(?<![A-Za-z0-9])" + re.escape(v) + rb"(?![A-Za-z0-9])", raw) or name.endswith(
                ".xml"
            ), name
    raw = re.sub(rb'hostname="[^"]*"', b'hostname="HOST"', raw)
    if len(raw) < 8000000:
        for pattern, value in [
            (rb"(?i)[a-z]:[\\/]+qf_l02_b3b_20261215", b"WORK_B3b"),
            (rb"(?i)[a-z]:[\\/]+Python313", b"CPYTHON313"),
            (rb"(?i)[a-z]:[\\/]+Users[\\/]+USER", b"HOME_B1"),
        ]:
            raw = re.sub(pattern, value, raw)
    assert not re.search(rb"(?i)\b[A-Z]:[\\/]+[a-z0-9_]", raw), name
    assert b"@github.com" not in raw and b"ghp_" not in raw and b"github_pat_" not in raw
    if name.endswith(".json") and len(raw) < 8000000:
        json.loads(raw)
    return raw


def member(archive, name, raw):
    info = tarfile.TarInfo(name)
    info.size = len(raw)
    info.mode = 0o644
    info.mtime = 0
    archive.addfile(info, io.BytesIO(raw))


def package(home, target):
    assert json.loads((home / "campaign/closed.json").read_bytes())["calls"] == 2
    path = target / "evidence.tar.xz"
    assert not path.exists()
    records = {}
    with tarfile.open(path, "w:xz", preset=3, format=tarfile.USTAR_FORMAT) as tar:
        for name, p in sorted(files(home)):
            assert name not in records and not p.is_symlink()
            raw = p.read_bytes()
            public = redact(name, raw)
            if raw != public:
                assert (
                    p.name
                    in {
                        "source.json",
                        "preflight.json",
                        "imports.json",
                        "inventory.json",
                        "summary.json",
                        "command.json",
                        "stdout.log",
                        "stderr.log",
                    }
                    or p.suffix == ".xml"
                ), name
            records[name] = dict(original=digest(raw), sha256=digest(public), size=len(public))
            member(tar, name, public)
            if name.startswith("campaign/results/") and p.name in DIRECT:
                q = target / name.removeprefix("campaign/")
                q.parent.mkdir(exist_ok=True, parents=True)
                q.write_bytes(public)
            del raw, public
        inventory = encode(
            dict(
                files=records,
                format="B3ab-public-1",
                note="Only public paths or host aliases may differ. The source digests in original receipts remain unchanged.",
            )
        )
        member(tar, "SHA256.json", inventory)
    receipt = dict(
        file=path.name,
        bytes=path.stat().st_size,
        sha256=digest(path.read_bytes()),
        inventory=digest(inventory),
        members_without_index=len(records),
        original_different=[n for n, v in records.items() if v["original"] != v["sha256"]],
    )
    (target / "archive.json").write_bytes(encode(receipt))
    print(path.name, receipt["bytes"], receipt["sha256"], len(records), len(receipt["original_different"]))


if __name__ == "__main__":
    package(Path(sys.argv[1]), Path(sys.argv[2]) if len(sys.argv) > 2 else HERE)
