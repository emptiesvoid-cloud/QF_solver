"""Verify the public bundle, its archived original links and optional B1 operands. Never load QF."""

import argparse
import hashlib
import json
import shutil
import sys
import tarfile
import xml.etree.ElementTree as ET
from datetime import datetime
from pathlib import Path, PurePosixPath

HERE = Path(__file__).resolve().parent
EXPECTED = "2d4c79cc8e15d7e91027078013e3c5f7b1d32ebde5ebcebbdc167b2fb13ccedd"
SEAL = "2115968532327933bdc9524ece29f2f0bffec826fb676be2a59923b967b3da3c"
HEAD = "6686a7f6e5535dd2344f4f6d9b910c4a6c59bfbd"
JOBS = "archive venv deps wheel check versions observer collect-0 collect-1 preflight AC COL analysis replay comparison".split()


def read(p):
    return json.loads(p.read_bytes())


def sha(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def require(ok, label):
    if not ok:
        raise ValueError(label)


def extract(out):
    arc = HERE / "evidence.tar.xz"
    receipt = read(HERE / "archive.json")
    require(sha(arc) == EXPECTED == receipt["sha256"] and arc.stat().st_size == receipt["bytes"], "archive")
    out.mkdir(parents=True, exist_ok=False)
    members = set()
    with tarfile.open(arc, "r|xz") as f:
        for m in f:
            n = m.name
            p = PurePosixPath(n)
            require(
                m.isfile()
                and not p.is_absolute()
                and ".." not in p.parts
                and ":" not in n
                and "\\" not in n
                and p.as_posix() == n
                and n not in members,
                n,
            )
            members.add(n)
            path = out / n
            path.parent.mkdir(parents=True, exist_ok=True)
            with f.extractfile(m) as source, path.open("xb") as target:
                shutil.copyfileobj(source, target)
    require(sha(out / "SHA256.json") == receipt["inventory"], "index")
    records = read(out / "SHA256.json")["files"]
    require(members == set(records) | {"SHA256.json"} and len(records) == receipt["members_without_index"], "members")
    require(
        sorted(receipt["original_different"]) == sorted(k for k, v in records.items() if v["original"] != v["sha256"]),
        "editions",
    )
    for name, r in records.items():
        path = out / name
        require(path.stat().st_size == r["size"] and sha(path) == r["sha256"], name)
    return records


def verify_a(out, plan):
    old = read(out / "setup/b3a.json")
    reg = read(out / "B3a/provenance.json")
    require(old["zip_sha256"] == reg["archive_owner"] == plan["B3a_zip"], "B3a archive")
    rows = (out / "B3a/SHA256SUMS.txt").read_text(encoding="utf-8").splitlines()
    originals = {k: v for v, k in (r.split("  ", 1) for r in rows)}
    originals["SHA256SUMS.txt"] = sha(out / "B3a/SHA256SUMS.txt")
    require(
        len(originals) == 77 == reg["archive_count"] == old["zip_members"] and originals == old["files"],
        "Owner manifest",
    )
    require(set(originals) == set(reg["mapping"]), "Owner tree")
    for k, item in reg["mapping"].items():
        require(
            item["original"] == originals[k]
            and item["public"] == sha(out / "B3a" / k) == sha(HERE.parent / "l02_b3a" / k),
            k,
        )
        require(item["different"] == (item["original"] != item["public"]), k)
    require(sha(out / "B3a/provenance.json") == sha(HERE.parent / "l02_b3a/provenance.json"), "A public map")


def verify(out, records, history):
    base = out / "campaign"
    manifest = read(base / "manifest.json")
    source = read(base / "sources.json")
    plan = read(HERE / "contract.json")
    closed = read(base / "closed.json")

    def original(p):
        return records[p.relative_to(out).as_posix()]["original"]

    require(
        sha(HERE / "manifest.json") == sha(base / "manifest.json") == SEAL == read(out / "model-seal.json")["sha256"],
        "model seal",
    )
    require(
        sha(HERE / "sources.json")
        == sha(base / "sources.json")
        == manifest["source_sha256"]
        == read(out / "source-seal.json")["sha256"],
        "source seal",
    )
    require(
        sha(HERE / "PROTOCOL.md") == manifest["protocol_sha256"]
        and sha(HERE / "contract.json") == manifest["contract_sha256"],
        "contract",
    )
    require(sha(out / "setup/b3a.json") == source["intake"], "intake")
    require(
        read(out / "setup/wheel.json")["sha256"] == plan["wheel_sha256"] == source["wheel"] == manifest["wheel_sha256"],
        "wheel",
    )
    require(sha(HERE.parent / "l02_b1/evidence.tar.xz") == source["archive"] == plan["archive_sha256"], "archive B1")
    require(source["commit"] == manifest["source_commit"] and manifest["one_attempt"] and manifest["policy"], "links")
    require(len(source["files"]) == 40, "frozen source count")
    for name, value in source["files"].items():
        require(sha(base / "frozen" / name) == value, name)
        if name.startswith("research/l02_b3b/"):
            require(sha(HERE / Path(name).name) == value, name)
    for name, value in manifest["inputs"].items():
        require(original(base / name) == value, name)
    verify_a(out, plan)
    if history:
        require(sha(history / "SHA256.json") == source["input_sha256"], "B1 inventory")
        for name, value in source["history"].items():
            require(sha(history / name) == value, name)
        require(
            sha(history / "setup/dist" / read(out / "setup/wheel.json")["filename"]) == source["wheel"],
            "actual B1 wheel",
        )
    require(read(base / "preflight.json")["global_calls"] == 0 and len(manifest["cases"]) == 2, "preflight")
    require(
        len(list(base.glob("*/reservation.json")))
        == len(list(base.glob("*/started.json")))
        == manifest["invocations"]
        == closed["calls"]
        == 2,
        "calls",
    )
    require(0 < closed["elapsed"] <= 3600 and closed["comparison_entry"] == sha(HERE / "finish_replay.py"), "closure")
    require(closed["previous_exception"] == original(out / "jobs/replay/exception.json"), "preserved exception")
    require(closed["summary"] == original(base / "results/summary.json"), "summary")
    for name, value in closed["replay"].items():
        require(sha(base / "results" / name) == sha(out / "comparison/results" / name) == value, name)
    for path in (HERE / "results").rglob("*"):
        if path.is_file():
            require(sha(path) == sha(base / path.relative_to(HERE)), path.name)
    previous = datetime.fromisoformat(manifest["utc"])
    for seq, (key, case) in enumerate(zip(("AC", "COL"), manifest["cases"], strict=True), 1):
        p = base / key
        token, start, receipt = [read(p / name) for name in ("reservation.json", "started.json", "receipt.json")]
        require(key == token["id"] == start["id"] == case["id"] == receipt["id"], key)
        require(
            token["sequence"] == seq
            and token["execution_head"] == HEAD
            and token["manifest"] == SEAL
            and token["wheel"] == source["wheel"],
            key,
        )
        require(token["nodeid"] == case["nodeid"] == plan["cases"][seq - 1]["nodeid"], key)
        require(
            sha(base / "models" / key / "model.json")
            == sha(HERE / "models" / key / "model.json")
            == token["model"]
            == case["model_sha256"],
            key,
        )
        require(
            token["maximum"] == start["public_calls"] == receipt["invocations"] == 1 and start["enforce_policy"], key
        )
        require(original(p / "reservation.json") == start["token_sha256"] and receipt["job"] and receipt["junit"], key)
        require(
            previous
            < datetime.fromisoformat(token["utc"])
            < datetime.fromisoformat(start["utc"])
            < datetime.fromisoformat(receipt["utc"]),
            key,
        )
        previous = datetime.fromisoformat(receipt["utc"])
        require(receipt["api"] == read(p / "api.json") and receipt["api"]["state"] == "RETURNED", key)
        for name, value in receipt["files"].items():
            require(original(p / name) == value, name)
        require(sha(p / "native.json") == read(p / "export.json")["export_sha256"], key)
        require(read(p / "observation.json")["audits"] == read(p / "observation.json")["reductions"] == 1, key)
        require({r["num_threads"] for r in read(p / "imports.json")["threads"]} == {1}, key)
        tests = list(ET.parse(p / "junit.xml").getroot().iter("testcase"))
        require(len(tests) == 1 and tests[0].get("name") == case["nodeid"].split("::")[-1] and not list(tests[0]), key)
    require({p.name for p in (out / "jobs").iterdir()} == set(JOBS), "jobs")
    reserved = []
    for name in JOBS:
        folder = out / "jobs" / name
        cmd = read(folder / "command.json")
        limits = cmd["limits"]
        require(limits["memory"] == 2**32 and limits["processes"] == 256 and 0 < limits["seconds"] <= 1200, name)
        require(cmd["supervisor"] == source["files"]["scripts/development_autonomous_l01_windows.py"], name)
        require(cmd["environment"]["OPENBLAS_NUM_THREADS"] == cmd["environment"]["OMP_NUM_THREADS"] == "1", name)
        if "B3B_RESERVATION" in cmd["environment"]:
            reserved.append(name)
            require(cmd["argv"][-1] == read(base / name / "reservation.json")["nodeid"] and cmd["head"] == HEAD, name)
        if name == "replay":
            require(
                "FileNotFoundError" in read(folder / "exception.json")["error"]
                and not (folder / "receipt.json").exists(),
                name,
            )
            require(cmd["argv"][:-1] == read(out / "jobs/comparison/command.json")["argv"][:-1], name)
            continue
        r = read(folder / "receipt.json")
        require(r["command_sha256"] == original(folder / "command.json"), name)
        require(not r["exit_code"] and not r["stop_reason"] and r["active_processes_after"] == 0, name)
        require(
            r["peak_job_commit_bytes"] <= r["job_commit_limit_bytes"] == 2**32
            and r["peak_sampled_process_count"] <= r["active_process_limit"] == 256,
            name,
        )
        require(r["elapsed_seconds"] <= limits["seconds"] and r["elapsed"] <= 3600, name)
        for log, digest in r["files"].items():
            require(original(folder / "logs" / log) == digest, name)
    require(reserved == ["AC", "COL"], "exclusive nodes")
    print(
        f"OK | {len(records)} members | 77 B3a records | 40 frozen sources | 2 serial public calls | 14 completed jobs | 1 archived offline exception | 4 replay matches"
    )
    if history:
        print(f"OK | B1 inventory, wheel and {len(source['history'])} archived operands")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("out", type=Path, help="New extraction directory")
    parser.add_argument("--history", type=Path, help="Optional verified B1 extraction root")
    args = parser.parse_args()
    require(sys.flags.optimize == 0, "optimized Python")
    verify(args.out, extract(args.out), args.history)


if __name__ == "__main__":
    main()
