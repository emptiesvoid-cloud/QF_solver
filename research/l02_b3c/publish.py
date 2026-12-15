"""Package B3c on a local copy with original hashes, public path aliases and a full row inventory."""

import hashlib
import io
import json
import os
import re
import sys
import tarfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
JOBS = """intake archive archive-b3 venv deps wheel check versions inventory
A-01-DAM40 A-02-DAM40 A-03-DAM40 A-03-AC40 A-03-COL40 A-03-cross
A-04-DAM40 A-04-AC40 A-04-COL40 A-04-cross observer collect-0 collect-1 preflight
AC80 DAM80 post-AC80 post-DAM80 comparison replay audit-tables""".split()


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def encode(x):
    return (json.dumps(x, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode()


def entries(home):
    for p in (home / "campaign").rglob("*"):
        if p.is_file():
            assert p.suffix in {".json", ".jsonl", ".csv", ".npz", ".xml", ".md", ".py", ".ini", ".png"}
            yield p.relative_to(home).as_posix(), p
    for name in json.loads((home / "campaign/sources.json").read_bytes())["history"]:
        assert name.startswith(("history/", "prior/"))
        yield name, home / name
    for k in JOBS:
        for ending in ("command.json", "receipt.json", "logs/stderr.log", "logs/stdout.log"):
            name = f"jobs/{k}/{ending}"
            yield name, home / name
    for name in (
        "setup/source.json",
        "setup/wheel.json",
        "setup/requirements.txt",
        "setup/intake.json",
        "clock.json",
        "model-seal.json",
        "source-seal.json",
        "replay/readback.json",
        "preflight-launch-01.log",
        "launch-AC80.log",
        "launch-DAM80.log",
        "close.log",
    ):
        yield name, home / name
    for k in ("publish.py", "compare.py", "audit_tables.py", "verify_archive.py", "replay.py"):
        yield "delivery/" + k, HERE / k


def redact(name, raw):
    if name.endswith((".npz", ".png")):
        return raw
    if name.endswith(".xml"):
        raw = re.sub(rb'hostname="[^"]*"', b'hostname="HOST"', raw)
    for k in ("COMPUTERNAME", "USERNAME"):
        token = os.environ.get(k, "").encode()
        if token:
            assert not re.search(rb"(?i)(?<![a-z0-9])" + re.escape(token) + rb"(?![a-z0-9])", raw), name
    for needle in (b"@" + b"github.com", b"gh" + b"p_", b"github" + b"_pat_"):
        assert needle not in raw, name
    if name.startswith(("campaign/frozen/", "delivery/")):
        # Keep pristine public sources, including B1's historical directory constant.
        return raw
    if b"\\" in raw or b":/" in raw:
        for pat, alias in [
            (rb"(?i)[a-z]:[\\/]+qf_l02_b3c_20261215", b"WORK_B3c"),
            (rb"(?i)[a-z]:[\\/]+qf_l02_b3b_20261215", b"WORK_B3b"),
            (rb"(?i)[a-z]:[\\/]+Python313", b"CPYTHON313"),
            (rb"(?i)[a-z]:[\\/]+Users[\\/]+USER", b"HOME_B1"),
        ]:
            raw = re.sub(pat, alias, raw)
        assert not re.search(rb"(?i)\b[A-Z]:[\\/]+[a-z0-9_]", raw), name
    if name.endswith(".json"):
        json.loads(raw)
    return raw


def member(a, name, raw):
    info = tarfile.TarInfo(name)
    info.size = len(raw)
    info.mode = 0o644
    info.mtime = 0
    a.addfile(info, io.BytesIO(raw))


def package(home, target):
    target.mkdir(parents=True, exist_ok=False)
    assert json.loads((home / "campaign/closed.json").read_bytes())["calls"] == 2
    path = target / "evidence.tar.xz"
    idx = {}
    with tarfile.open(path, "w:xz", preset=3, format=tarfile.USTAR_FORMAT) as a:
        for name, p in sorted(entries(home)):
            assert name not in idx and not p.is_symlink()
            raw = p.read_bytes()
            data = redact(name, raw)
            if data != raw:
                assert (
                    p.name
                    in {
                        "source.json",
                        "preflight.json",
                        "imports.json",
                        "inventory.json",
                        "review.json",
                        "command.json",
                        "stdout.log",
                        "stderr.log",
                    }
                    or p.suffix == ".xml"
                ), name
            idx[name] = dict(original=digest(raw), sha256=digest(data), size=len(data))
            member(a, name, data)
            del data, raw
        inv = encode(
            dict(
                format="L02-B3c-public-1",
                files=idx,
                note="Hashes in the frozen receipts address original bytes. Only host and path aliases may differ.",
            )
        )
        member(a, "SHA256.json", inv)
    record = dict(
        file=path.name,
        bytes=path.stat().st_size,
        sha256=digest(path.read_bytes()),
        members_without_index=len(idx),
        inventory=digest(inv),
        original_different=[n for n, v in idx.items() if v["original"] != v["sha256"]],
    )
    (target / "archive.json").write_bytes(encode(record))
    print(path.name, record["bytes"], record["sha256"], len(idx), len(record["original_different"]))


if __name__ == "__main__":
    package(*map(Path, sys.argv[1:]))
