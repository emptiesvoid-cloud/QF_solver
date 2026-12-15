"""Create, inspect and replay a self-contained numerical record, never invoke QF."""

import hashlib
import io
import json
import os
import re
import subprocess
import sys
import tarfile
from pathlib import Path, PurePosixPath

H = Path.cwd()
CODE = Path(__file__).resolve().parent
TAGS = ["AC40", "DAM40", "AC80", "DAM80"]


def digest(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def sha(data):
    return hashlib.sha256(data).hexdigest()


def encode(obj):
    return (json.dumps(obj, indent=2, sort_keys=True, allow_nan=False, ensure_ascii=False) + "\n").encode()


def load(path):
    return json.loads(path.read_bytes())


def sources():
    for path in CODE.iterdir():
        if path.suffix == ".py" or path.name in (
            "PROTOCOL.md",
            "contract.json",
            "EXECUTION_MANIFEST.json",
            "requirements.txt",
        ):
            yield "scripts/" + path.name, path
    for name in ("development_autonomous.py", "development_autonomous_l01_windows.py", "ci_windows_job_synthetic.py"):
        yield "supervisor/" + name, H / "repo/scripts" / name
    for name in (
        "intake.json",
        "readiness.json",
        "seal.json",
        "reproduced.json",
        "clock.json",
        "preflight01/preflight.json",
        "preflight01/oracle.json",
    ):
        yield name, H / name
    for folder in (
        "tables",
        "counter",
        "preflight01/models",
        "jobs",
        "input/campaign/frozen/research",
        "dproof/scripts",
    ):
        for p in (H / folder).rglob("*"):
            if not p.is_file():
                continue
            if folder == "jobs" and (
                "/tmp/" in p.as_posix()
                or not (H / "jobs" / p.relative_to(H / "jobs").parts[0] / "receipt.json").is_file()
            ):
                continue
            if folder == "input/campaign/frozen/research" and p.suffix not in (".py", ".ini", ".json"):
                continue
            if folder == "dproof/scripts" and p.name not in ("common.py", "readback.py", "algebra.py"):
                continue
            yield p.relative_to(H).as_posix(), p
    for tag in TAGS:
        history = {"DAM40": "history/campaign/MITC3-T2-N3", "AC40": "prior/campaign/AC"}.get(tag, "campaign/" + tag)
        for k in ("K.npz", "primary.npz"):
            n = f"input/{history}/{k}"
            yield n, H / n
        for p in (H / "campaign" / tag).iterdir():
            if p.name not in ("native.jsonl", "imports.json"):
                yield p.relative_to(H).as_posix(), p
        for f in ("imposed01", "history", "results"):
            for p in (H / f / tag).iterdir():
                if p.suffix == ".json" or p.name in (
                    "fields.npz",
                    "consistency.npz",
                    "actions.npz",
                    "triangle.npz",
                    "distance.csv",
                    "rotation_zones.csv",
                    "term_zones.csv",
                    "regions.csv",
                    "decimal.csv",
                    "native_rings.csv",
                ):
                    yield p.relative_to(H).as_posix(), p
    for n in ("recheck_failed01.py", "source_v02/recheck.py", "source_v02/imposed.py"):
        yield "incidents/" + n, H / n


def privacy(n, data):
    if n.endswith(".npz"):
        return data
    raw = data
    if n.startswith("jobs/") or n.endswith(".xml"):
        for root, alias in ((H, "<study>"), (Path(sys.base_prefix), "<python>"), (Path.home(), "<home>")):
            for name in (str(root).replace("\\", "\\\\"), str(root), root.as_posix()):
                raw = raw.replace(name.encode(), alias.encode())
        if n.endswith(".xml"):
            raw = re.sub(rb'hostname="[^"]+"', b'hostname="redacted"', raw)
        raw = raw.replace(os.environ["COMPUTERNAME"].encode(), b"<host>")
    for k in ("USERNAME", "COMPUTERNAME"):
        key = os.environ.get(k, "").encode()
        if key:
            assert not re.search(rb"(?i)(?<![a-z0-9])" + re.escape(key) + rb"(?![a-z0-9])", raw), n
    assert not re.search(rb"(?i)\b[a-z]:[\\/]+[a-z0-9_]", raw), n
    assert not re.search(rb"(?:gh[pousr]_[a-zA-Z0-9]{28,}|github_pat_[a-zA-Z0-9_]{35,})", raw), n
    if n.endswith(".json"):
        json.loads(raw)
    return raw


def add(tar, n, data):
    info = tarfile.TarInfo(n)
    info.mtime = 0
    info.size = len(data)
    info.mode = 0o644
    tar.addfile(info, io.BytesIO(data))


def pack(target):
    target.mkdir()
    idx = {}
    path = target / "evidence.tar.xz"
    entries = sorted(sources())
    with tarfile.open(path, "x:xz", preset=2) as tar:
        for n, p in entries:
            assert n not in idx and p.is_file() and not p.is_symlink()
            data = p.read_bytes()
            raw = privacy(n, data)
            idx[n] = dict(original=sha(data), sha256=sha(raw), size=len(raw))
            add(tar, n, raw)
        inv = encode(dict(study="L02-B3e", files=idx))
        add(tar, "SHA256.json", inv)
    receipt = dict(
        sha256=digest(path),
        inventory=sha(inv),
        bytes=path.stat().st_size,
        members=len(idx),
        aliases=[n for n, f in idx.items() if f["original"] != f["sha256"]],
    )
    assert receipt["bytes"] < 100 * 2**20
    (target / "archive.json").write_bytes(encode(receipt))
    print("B3e archive", receipt["bytes"], receipt["sha256"], len(idx), len(receipt["aliases"]))


def unpack(path, out):
    info = load(path.with_name("archive.json"))
    assert digest(path) == info["sha256"] and path.stat().st_size == info["bytes"]
    out.mkdir(exist_ok=False, parents=True)
    observed = {}
    size = 0
    with tarfile.open(path, "r|xz") as a:
        for m in a:
            n = m.name
            rel = PurePosixPath(n)
            assert m.isfile() and rel.as_posix() == n and not rel.is_absolute() and ".." not in rel.parts
            assert n not in observed and "\\" not in n and ":" not in n and 0 <= m.size <= 100 * 2**20
            size += m.size
            assert size <= 500 * 2**20
            p = out.joinpath(*rel.parts)
            assert p.resolve().is_relative_to(out.resolve())
            p.parent.mkdir(parents=True, exist_ok=True)
            data = a.extractfile(m).read()
            assert len(data) == m.size
            with p.open("xb") as f:
                f.write(data)
            observed[n] = (len(data), sha(data))
    assert observed.pop("SHA256.json")[1] == info["inventory"]
    expected = load(out / "SHA256.json")["files"]
    assert observed == {k: (v["size"], v["sha256"]) for k, v in expected.items()} and len(observed) == info["members"]
    assert digest(out / "scripts/EXECUTION_MANIFEST.json") == load(out / "seal.json")["manifest"]
    for row in load(out / "scripts/EXECUTION_MANIFEST.json")["cases"]:
        tag = row["id"]
        assert digest(out / "preflight01/models" / tag / "model.json") == row["model"]
        src = out / "campaign" / tag
        receipt = load(src / "receipt.json")
        assert receipt["invocations"] == 1 and receipt["job"] and receipt["junit"]
        for n, v in receipt["files"].items():
            if n not in ("native.jsonl", "imports.json"):
                assert expected[f"campaign/{tag}/{n}"]["original"] == v, n
    print("Checked", len(expected), "members and four unique native receipts.")


def replay(out):
    env = os.environ.copy()
    for k in (
        "OMP_NUM_THREADS",
        "OPENBLAS_NUM_THREADS",
        "MKL_NUM_THREADS",
        "BLIS_NUM_THREADS",
        "NUMEXPR_NUM_THREADS",
        "VECLIB_MAXIMUM_THREADS",
        "GOTO_NUM_THREADS",
    ):
        env[k] = "1"
    subprocess.run(
        [sys.executable, "-I", "-B", str(out / "scripts/read_again.py"), "results", "replayed"],
        cwd=out,
        env=env,
        check=True,
    )
    for t in TAGS:
        a, b = [digest(out / sub / (t + ".json")) for sub in ("replayed", "counter")]
        assert a == b, (t, a, b)
        print(t, a, "identical")
    print("Independent arithmetic replay with zero global calls and no QF import.")


if __name__ == "__main__":
    cmd, *args = sys.argv[1:]
    paths = [Path(a).resolve() for a in args]
    {"pack": pack, "unpack": unpack, "replay": replay}[cmd](*paths)
