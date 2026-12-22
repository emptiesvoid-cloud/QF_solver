"""Recover hash-bound historical Git blobs into a new external directory."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
from urllib.parse import quote
from urllib.request import urlopen


MANIFEST = Path(__file__).with_name("qfusion-b2f4c09.json")
COLLECTION_MANIFESTS = {"j8": "j8-737538d.json", "j24b": "j24b-de3f39c.json"}


def safe_path(root: Path, value: str) -> Path:
    path = PurePosixPath(value)
    if path.is_absolute() or ".." in path.parts or "\\" in value:
        raise ValueError(f"Unsafe archive path: {value}")
    return root.joinpath(*path.parts)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path, help="new directory outside the checkout")
    parser.add_argument("--collection", choices=("qfusion", *COLLECTION_MANIFESTS), default="qfusion")
    args = parser.parse_args()
    output = args.output.resolve()
    checkout = MANIFEST.resolve().parents[2]
    if output == checkout or checkout in output.parents:
        raise ValueError("Output must be outside the checkout")
    manifest = MANIFEST
    if args.collection != "qfusion":
        manifest = MANIFEST.with_name(COLLECTION_MANIFESTS[args.collection])
    payload = json.loads(manifest.read_text(encoding="utf-8"))
    commit = payload["commit"]
    output.mkdir()
    for entry in payload["files"]:
        source_commit = entry.get("source_commit", commit)
        url = f"https://raw.githubusercontent.com/emptiesvoid-cloud/QF_solver/{source_commit}/{quote(entry['source_path'])}"
        with urlopen(url, timeout=60) as response:
            source = response.read(entry["source_bytes"] + 1)
        if len(source) != entry["source_bytes"] or hashlib.sha256(source).hexdigest() != entry["source_sha256"]:
            raise ValueError(f"Source bytes differ: {entry['source_path']}")
        target = source
        if entry["transform"] == "lf_to_crlf":
            target = source.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")
        elif entry["transform"] != "identity":
            raise ValueError("Unknown transformation")
        if hashlib.sha256(target).hexdigest() != entry["output_sha256"]:
            raise ValueError(f"Output bytes differ: {entry['target_path']}")
        for root, name, data in (
            (output / "git-blobs", entry["source_path"], source),
            (output / "replay-root", entry["target_path"], target),
        ):
            path = safe_path(root, name)
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("xb") as stream:
                stream.write(data)
        print(f"PASS {entry['target_path']} ({entry['transform']})")


if __name__ == "__main__":
    main()
