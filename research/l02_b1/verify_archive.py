"""Unpack an authenticated public bundle into a NEW directory and verify its original hash links."""

import argparse
import hashlib
import json
import sys
from pathlib import Path
import tarfile
import xml.etree.ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parent))
from replay import verify

PUBLIC_SHA256 = "ece99a88307cff843d2425a4fa504c777dabcf380cf20c441ac8ccb65b1ea541"


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def check(directory):
    verify(directory)
    mapping = read(directory / "public-mapping.json")["mapping"]
    records = read(directory / "SHA256.json")["files"]
    base = directory / "campaign"
    for path, entry in mapping.items():
        require(entry["public"] == records[path]["sha256"], path)

    def original(path):
        name = path.relative_to(directory).as_posix()
        return mapping[name]["original"] if name in mapping else records[name]["sha256"]

    source = read(base / "sources.json")
    models = read(base / "manifest.json")
    require(
        original(base / "sources.json") == read(directory / "source-seal.json")["sha256"] == models["source_sha256"],
        "sources",
    )
    require(original(base / "manifest.json") == read(directory / "model-seal.json")["sha256"], "models")
    require(original(directory / "setup/source.json") == source["product_inventory"], "source blobs")
    require(
        source["wheel"]
        == models["wheel_sha256"]
        == original(directory / "setup/dist/qf_solver-0.3.0-py3-none-any.whl"),
        "wheel",
    )
    for name, h in source["files"].items():
        require(h == original(base / "frozen" / name), name)
    for name, h in models["preflight_files"].items():
        require(h == original(base / name), name)
    calls = 0
    for case in models["cases"]:
        folder = base / case["id"]
        row = read(folder / "receipt.json")
        for name, h in row["files"].items():
            require(h == original(folder / name), case["id"] + "/" + name)
        token = read(folder / "reservation.json")
        require(token["nodeid"] == case["nodeid"] and token["manifest"] == original(base / "manifest.json"), "nodeid")
        require(token["wheel"] == source["wheel"] and token["model"] == case["model_sha256"], "input")
        if (folder / "started.json").exists():
            require(
                read(folder / "started.json")["token_sha256"] == original(folder / "reservation.json"), "reservation"
            )
            calls += 1
        if row["native_junit_ok"]:
            tests = list(ET.parse(folder / "junit.xml").getroot().iter("testcase"))
            require(len(tests) == 1 and tests[0].get("name") == case["nodeid"].split("::")[1], "JUnit identity")
            require(not any(tests[0].find(k) is not None for k in ("skipped", "failure", "error")), "JUnit outcome")
        if (folder / "export.json").exists():
            require(read(folder / "export.json")["export_sha256"] == original(folder / "native.json"), "export")
    done = read(base / "finished.json")
    require(calls == done["invocations"], "call markers")
    require(done["review_sha256"] == original(base / "crosscheck.json"), "crosscheck")
    require(done["summary_sha256"] == original(base / "summary/results.json"), "aggregate")
    require(read(base / "S1/link.json")["parent_manifest"] == original(base / "manifest.json"), "supplement link")
    require(read(base / "S1/link.json")["source_sha256"] == original(base / "S1/supplement.py"), "supplement source")
    jobs = list((base / "jobs").glob("*/receipt.json")) + list((directory / "setup").glob("*/receipt.json"))
    for path in jobs:
        receipt = read(path)
        require(receipt["command_sha256"] == original(path.parent / "command.json"), path)
        require(receipt["active_processes_after"] == 0, path)
        for log, h in receipt["files"].items():
            require(original(path.parent / "logs" / log) == h, log)
    print(f"{calls} unique calls, {len(jobs)} job receipts, {len(mapping)} mapped redactions, original links verified")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    require(digest(args.archive) == PUBLIC_SHA256, "archive SHA-256")
    args.directory.mkdir(exist_ok=False)
    with tarfile.open(args.archive, "r|xz") as tar:
        for member in tar:
            require(
                member.isfile() and not Path(member.name).is_absolute() and ".." not in Path(member.name).parts,
                "not a plain file",
            )
            tar.extract(member, path=args.directory, filter="data")
    check(args.directory)


if __name__ == "__main__":
    main()
