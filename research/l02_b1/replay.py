"""Offline verification of an extracted bundle. This program never imports the product."""

import argparse
import hashlib
from pathlib import Path
import sys
import json

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))


def verify(bundle):
    inventory = json.loads((bundle / "SHA256.json").read_text(encoding="utf-8"))
    for name, item in inventory["files"].items():
        p = bundle / name
        if not p.resolve().is_relative_to(bundle.resolve()):
            raise ValueError(name)
        with p.open("rb") as f:
            if hashlib.file_digest(f, "sha256").hexdigest() != item["sha256"] or p.stat().st_size != item["bytes"]:
                raise ValueError(name)
    print("verified", len(inventory["files"]), "members")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bundle", type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--cell")
    args = parser.parse_args()
    verify(args.bundle)
    if not args.output:
        return
    from evidence import load, save
    from post import process

    root = args.bundle / "campaign"
    if args.output.resolve().is_relative_to(args.bundle.resolve()):
        raise ValueError("use a new output directory outside the extracted bundle")
    args.output.mkdir(parents=True, exist_ok=False)
    comparisons = {}
    for c in load(root / "manifest.json")["cases"]:
        key = c["id"]
        if args.cell and key != args.cell:
            continue
        if not (root / key / "metrics.json").exists():
            comparisons[key] = "MISSING"
            continue
        folder = args.output / key
        folder.mkdir()
        result = process(root, c, root / key, folder)
        historical = load(root / key / "metrics.json")
        comparisons[key] = {
            field: abs(n - historical["errors"][field])
            for field, n in result["errors"].items()
            if n is not None and historical["errors"][field] is not None
        }
    if not comparisons:
        raise ValueError("unknown cell")
    save(args.output / "absolute_differences.json", comparisons)


if __name__ == "__main__":
    main()
