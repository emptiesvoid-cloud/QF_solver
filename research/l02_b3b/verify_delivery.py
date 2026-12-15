"""Verify the checked-in edition and, optionally, the numeric replay on the publication platform."""

import argparse
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent


def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def require(test, name):
    if not test:
        raise ValueError(name)


def verify(replay=None, readout=None):
    text = (HERE / "SHA256SUMS.txt").read_text(encoding="utf-8").splitlines()
    files = {p: h for h, p in (line.split("  ", 1) for line in text)}
    require(len(text) == len(files), "duplicate paths")
    for p, h in files.items():
        path = HERE / p
        require(path.resolve().is_relative_to(HERE) and sha(path) == h, p)
    a = HERE.parent / "l02_b3a"
    mapping = read(a / "provenance.json")
    owner = read(HERE / "receipts/b3a.json")
    require(owner["zip_sha256"] == mapping["archive_owner"] == read(HERE / "contract.json")["B3a_zip"], "Owner")
    require(set(mapping["mapping"]) == set(owner["files"]) and len(owner["files"]) == 77, "B3a files")
    for name, pair in mapping["mapping"].items():
        require(sha(a / name) == pair["public"] and owner["files"][name] == pair["original"], name)
    delivery = read(HERE / "receipts/delivery.json")
    for name, job in delivery["jobs"].items():
        if "links" not in job:
            continue
        folder = HERE / "receipts" / name
        for leaf, pair in job["links"].items():
            require(sha(folder / Path(leaf).name) == pair["public"], leaf)
        r = read(folder / "receipt.json")
        require(r["command_sha256"] == job["links"]["command.json"]["original"], name)
        require(not r["exit_code"] and not r["stop_reason"] and not r["active_processes_after"], name)
        for log, h in r["files"].items():
            require(h == job["links"]["logs/" + log]["original"], log)
    if replay:
        for name, value in delivery["replayed_from_public_bundle"].items():
            require(sha(replay / name) == value, name)
        print("Matched the four arithmetic files and three images byte for byte")
    if readout:
        require(sha(readout) == delivery["readout"], "readout")
        print("Matched the supplementary arithmetic tables")
    print(f"OK | {len(files)} B3b hashes | 77 B3a public files | 5 post-archive job receipts")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--replay", type=Path)
    p.add_argument("--readout", type=Path)
    args = p.parse_args()
    verify(args.replay, args.readout)
