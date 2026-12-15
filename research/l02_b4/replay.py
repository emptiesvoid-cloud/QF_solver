"""Verify the public ZIP and read native evidence without QF or a solver."""

from pathlib import Path
import math
import argparse
import hashlib
import json
import sys
import zipfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))


def verify(archive, dest):
    with zipfile.ZipFile(archive) as z:
        hashes = json.loads(z.read("SHA256.json"))
        assert sorted(z.namelist()) == sorted(["SHA256.json", *hashes])
        if dest:
            dest.mkdir(exist_ok=False)
        for k, r in hashes.items():
            assert not Path(k).is_absolute() and ".." not in Path(k).parts
            with z.open(k) as f:
                assert hashlib.file_digest(f, "sha256").hexdigest() == r["sha256"], k
            assert z.getinfo(k).file_size == r["bytes"]
            if dest:
                z.extract(k, dest)
        print(len(hashes), "verified archive members")


def compare(a, b, name):
    if isinstance(a, dict):
        assert a.keys() == b.keys(), name
        for k in a:
            compare(a[k], b[k], name + "/" + k)
    elif isinstance(a, list):
        assert len(a) == len(b)
        for n, (x, y) in enumerate(zip(a, b)):
            compare(x, y, name + "/" + str(n))
    elif isinstance(a, float):
        assert math.isclose(a, b, abs_tol=1e-14, rel_tol=1e-11), (name, a, b)
    else:
        assert a == b, (name, a, b)


def replay(root):
    from crosscheck import review
    from evidence import load, sha
    from post import analyze
    from summarize import compare as pairs, ledger

    checks = review(root)
    compare(load(root / "crosscheck.json"), checks, "dyadic")
    manifest = load(root / "manifest.json")
    for path, digest in manifest["preflight_files"].items():
        assert sha(root / path) == digest, path
    rows = []
    for c in manifest["cases"]:
        key = c["id"]
        if (root / key / "metrics.json").exists():
            new = json.loads(json.dumps(analyze(root, key), default=lambda v: v.tolist()))
            compare(load(root / key / "metrics.json"), new, key)
        rows.append(ledger(root, c, checks))
    summary = {"cells": rows, "comparisons": pairs(root, rows)}
    compare(
        load(root / "summary/results.json"), json.loads(json.dumps(summary, default=lambda v: v.tolist())), "tables"
    )
    from validate import verify

    compare(load(root / "validation.json"), verify(root), "visual review")
    print("Replayed", len(checks), "states, 0 public calls")


if __name__ == "__main__":
    assert sys.flags.optimize == 0
    p = argparse.ArgumentParser()
    p.add_argument("--archive", type=Path)
    p.add_argument("--extract", type=Path, help="A new destination")
    p.add_argument("--campaign", type=Path, help="An already extracted campaign directory")
    args = p.parse_args()
    if args.archive:
        verify(args.archive, args.extract)
    if args.extract:
        replay(args.extract / "campaign")
    elif args.campaign:
        replay(args.campaign)
    elif not args.archive:
        p.error("specify --archive or --campaign")
