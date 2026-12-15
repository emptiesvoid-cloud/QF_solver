"""Verify the frozen inputs, offline review and public Git tree. Archive the private run separately."""

import base64
import hashlib
import json
import re
import subprocess
import sys
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import archive

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
ROOT = REPO.parent


def get(p):
    return json.loads(p.read_bytes())


def git(*args):
    return subprocess.check_output(["git", "-C", str(REPO), *args]).decode("utf-8").strip()


def inventory(files):
    return "".join(f"{h}  {n}\n" for n, h in sorted(files.items())).encode()


def review():
    text = (HERE / "REVUE.html").read_text(encoding="utf-8")
    pictures = re.findall('src="data:image/png;base64,([^"]+)"', text)
    assert len(pictures) == 5 and text.count("<article ") == 4 and text.count("<table>") == 6
    assert {archive.sha(base64.b64decode(v, validate=True)) for v in pictures} == {
        archive.digest(f) for f in (HERE / "figures").glob("*.png")
    }
    assert all(f'id="{target}"' in text for target in re.findall('href="#([^"]+)"', text))
    for file in HERE.glob("*.md"):
        for target in re.findall(r"\[[^\]]+\]\(([^)]+)\)", file.read_text(encoding="utf-8")):
            if not target.startswith("https://"):
                assert (HERE / target).is_file() or target == "SHA256SUMS", target
    return re.sub('base64,[^"]+"', 'base64,"', text).encode()


def public(write=False):
    files = {}
    clean = review()
    for path in sorted(HERE.rglob("*")):
        if not path.is_file() or path.name == "SHA256SUMS" or "__pycache__" in path.parts:
            continue
        name = path.relative_to(HERE).as_posix()
        if path.suffix not in (".png", ".xz"):
            payload = clean if name == "REVUE.html" else path.read_bytes()
            assert archive.privacy(name, payload) == payload
        files[name] = archive.digest(path)
    assert files["evidence.tar.xz"] == get(HERE / "archive.json")["sha256"]
    manifest = HERE / "SHA256SUMS"
    if write:
        manifest.write_bytes(inventory(files))
    assert manifest.read_bytes() == inventory(files)
    print("Public", len(files), files["evidence.tar.xz"], "index", archive.digest(manifest), flush=True)
    return {**files, "SHA256SUMS": archive.digest(manifest)}


def gate():
    m = HERE / "EXECUTION_MANIFEST.json"
    assert archive.digest(m) == get(ROOT / "seal.json")["manifest"]
    inputs = get(m)["files"]
    for name, digest in inputs.items():
        assert archive.digest(ROOT / name) == digest, name
    assert len(list((ROOT / "campaign").glob("*/started.json"))) == 4
    for case in get(m)["cases"]:
        folder = ROOT / "campaign" / case["id"]
        rec = get(folder / "receipt.json")
        assert rec["invocations"] == 1 and rec["job"] and rec["junit"]
        for n, h in rec["files"].items():
            assert archive.digest(folder / n) == h, n
    print("Gate A inputs", len(inputs), "four sealed attempts verified", flush=True)


def committed():
    files = public()
    git_tree = git("ls-tree", "-r", "HEAD", "--", "research/l02_b3e").splitlines()
    assert len(git_tree) == len(files)
    for line in git_tree:
        meta, name = line.split("\t")
        path = REPO / name
        assert path.relative_to(HERE).as_posix() in files
        blob = path.read_bytes()
        assert hashlib.sha1(f"blob {len(blob)}\0".encode() + blob).hexdigest() == meta.split()[-1], name
    c = get(HERE / "contract.json")
    changes = git("diff", "--name-only", c["base"], "HEAD").splitlines()
    assert {n for n in changes if not n.startswith("research/l02_b3e/")} == {"scripts/development_autonomous.py"}
    assert not git("status", "--porcelain")
    print("Committed", len(git_tree), git("rev-parse", "HEAD"), flush=True)


def private():
    for path in ROOT.iterdir():
        if path.is_file() and path.suffix in (".py", ".json") and not path.name.startswith("owner-"):
            yield path
    for folder in (
        "art",
        "campaign",
        "check",
        "counter",
        "dproof",
        "fields",
        "figures",
        "history",
        "imposed01",
        "imposed02",
        "imposed03",
        "input",
        "jobs",
        "pending",
        "preflight01",
        "preflight02",
        "preflight03",
        "results",
        "review",
        "setup",
        "solves",
        "source_pre",
        "source_v02",
        "tables",
        "verified/replayed",
        "repo/research/l02_b3e",
    ):
        for path in sorted((ROOT / folder).rglob("*")):
            if not path.is_file() or "__pycache__" in path.parts:
                continue
            if folder == "jobs":
                job = ROOT / "jobs" / path.relative_to(ROOT / "jobs").parts[0]
                if not (job / "receipt.json").is_file() or "tmp" in path.relative_to(job).parts:
                    continue
            assert not path.is_symlink() and path.resolve().is_relative_to(ROOT.resolve())
            yield path
    for name in get(HERE / "EXECUTION_MANIFEST.json")["files"]:
        if name.startswith("repo/scripts/"):
            yield ROOT / name


def owner():
    ci = get(ROOT / "review/CI.json")
    assert ci["head"] == git("rev-parse", "HEAD") and ci["draft"] and not ci["merged"]
    contents = list(private())
    dest = ROOT / "L02-B3e-Owner.zip"
    idx = "L02-B3e/SHA256SUMS.txt"
    hashes = {}
    print(len(contents), sum(p.stat().st_size for p in contents), "bytes before compression", flush=True)
    with zipfile.ZipFile(dest, "x", compression=zipfile.ZIP_DEFLATED, compresslevel=1) as z:
        for path in contents:
            name = "L02-B3e/" + path.relative_to(ROOT).as_posix()
            assert name not in hashes and name != idx
            hashes[name] = archive.digest(path)
            z.write(path, name)
        z.writestr(idx, inventory(hashes))
    with zipfile.ZipFile(dest) as z:
        assert len(z.infolist()) == 1 + len(hashes) and z.read(idx) == inventory(hashes)
        for name, h in hashes.items():
            with z.open(name) as stream:
                assert hashlib.file_digest(stream, "sha256").hexdigest() == h, name
    h = archive.digest(dest)
    dest.with_suffix(".zip.sha256").write_bytes(inventory({dest.name: h}))
    data = dict(
        archive=dest.name,
        bytes=dest.stat().st_size,
        sha256=h,
        entries=1 + len(hashes),
        checked_files=len(hashes),
        inventory_sha256=archive.sha(inventory(hashes)),
        head=ci["head"],
        pr=ci["pr"],
    )
    (ROOT / "owner-receipt.json").write_bytes(archive.encode(data))
    print(data, flush=True)


if __name__ == "__main__":
    assert __debug__ and sys.flags.isolated
    mode = sys.argv[1]
    if mode == "verify":
        public()
    elif mode == "prepare":
        gate()
        public(write=True)
    elif mode in ("committed", "owner"):
        gate()
        committed()
        if mode == "owner":
            owner()
    else:
        raise ValueError(mode)
