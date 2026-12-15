"""Verify the public B3c archive and the original chain of receipts. No product import."""

import hashlib
import json
import sys
import tarfile
import xml.etree.ElementTree as ET
from pathlib import Path, PurePosixPath


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def load(path):
    return json.loads(path.read_bytes())


def verify(folder):
    files = load(folder / "SHA256.json")["files"]

    def original(name):
        return files[name]["original"]

    def check(mapping, root):
        for name, value in mapping.items():
            assert original(root + name) == value, (root, name)

    data = folder / "campaign"
    src = load(data / "sources.json")
    man = load(data / "manifest.json")
    mha = original("campaign/manifest.json")
    assert mha == load(folder / "model-seal.json")["sha256"]
    assert original("campaign/sources.json") == man["source_sha256"] == load(folder / "source-seal.json")["sha256"]
    check(src["files"], "campaign/frozen/")
    check(src["history"], "")
    check(man["inputs"], "campaign/")
    plan = load(data / "frozen/research/l02_b3c/contract.json")
    assert plan["wheel"] == src["wheel"] == man["wheel_sha256"] == load(folder / "setup/wheel.json")["sha256"]
    assert plan["B1_archive"] == src["archive"] and plan["owner"] == load(folder / "setup/intake.json")["owner"]
    phaseA = load(data / "phaseA.json")
    assert phaseA["calls"] == 0 and phaseA["utc"] < src["utc"] < man["utc"]
    check(phaseA["files"], "campaign/phaseA/")
    snapshot = load(data / "phaseA/inputs.json")["inputs"]
    check(snapshot["operands"], "")
    check(snapshot["sources"], "campaign/frozen/")
    assert snapshot["prior"] == plan["B3_archive"]
    closed = load(data / "closed.json")
    assert closed["calls"] == 2
    end = man["utc"]
    assert [c["id"] for c in man["cases"]] == ["AC80", "DAM80"]
    for i, c in enumerate(man["cases"], 1):
        key = c["id"]
        a = data / key
        item = load(a / "receipt.json")
        token = load(a / "reservation.json")
        begin = load(a / "started.json")
        assert token["manifest"] == mha and token["sequence"] == i and token["maximum"] == 1
        assert token["model"] == c["model_sha256"] == original(f"campaign/models/{key}/model.json")
        assert token["nodeid"] == c["nodeid"] == plan["cases"][i - 1]["nodeid"]
        assert begin["token_sha256"] == original(f"campaign/{key}/reservation.json")
        assert begin["enforce_policy"] and item["invocations"] == begin["public_calls"] == 1
        assert end < token["utc"] <= begin["utc"] < item["utc"] < closed["utc"]
        end = item["utc"]
        check(item["files"], f"campaign/{key}/")
        assert load(a / "export.json")["export_sha256"] == original(f"campaign/{key}/native.jsonl")
        tests = list(ET.parse(a / "junit.xml").getroot().iter("testcase"))
        assert len(tests) == 1 and tests[0].get("name") == c["nodeid"].split("::")[-1]
        assert not any(tests[0].find(x) is not None for x in ("error", "failure", "skipped"))
        check(closed["checks"][key]["files"], f"campaign/phaseB/{key}/")
    receipts = sorted((folder / "jobs").glob("*/receipt.json"))
    failures = []
    for p in receipts:
        rec = load(p)
        key = p.parent.name
        command = load(p.parent / "command.json")
        assert rec["command_sha256"] == original(f"jobs/{key}/command.json")
        check(rec["files"], f"jobs/{key}/logs/")
        assert (
            rec["active_processes_after"] == 0
            and rec["peak_job_commit_bytes"] <= rec["job_commit_limit_bytes"] == 2**32
        )
        assert rec["active_process_limit"] == 256 and command["limits"]["seconds"] <= 1800 and rec["elapsed"] <= 7200
        assert all(
            command["environment"][s] == "1" for s in ["MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS"]
        )
        if rec["exit_code"] or rec["stop_reason"]:
            failures.append(key)
    assert failures == ["A-01-DAM40", "A-02-DAM40", "A-03-cross"], failures
    assert len(list(data.glob("*/started.json"))) == len(list(data.glob("*/reservation.json"))) == 2
    print(len(files), "files,", len(receipts), "Jobs, 2 unique public calls, preserved failures", failures)


def unpack(path, out):
    assert __debug__
    receipt = load(path.with_name("archive.json"))
    with path.open("rb") as f:
        assert hashlib.file_digest(f, "sha256").hexdigest() == receipt["sha256"]
    assert path.stat().st_size == receipt["bytes"]
    out.mkdir(exist_ok=False, parents=True)
    entries = {}
    with tarfile.open(path, "r|xz") as a:
        for m in a:
            name = m.name
            rel = PurePosixPath(name)
            assert m.isfile() and name == rel.as_posix() and not rel.is_absolute() and ".." not in rel.parts
            assert name not in entries and "\\" not in name and ":" not in name and 0 <= m.size < 128 * 2**20
            dest = out.joinpath(*rel.parts)
            assert dest.resolve().is_relative_to(out.resolve())
            dest.parent.mkdir(parents=True, exist_ok=True)
            data = a.extractfile(m).read()
            assert len(data) == m.size
            with dest.open("xb") as f:
                f.write(data)
            entries[name] = (digest(data), m.size)
    assert entries.pop("SHA256.json")[0] == receipt["inventory"]
    index = load(out / "SHA256.json")["files"]
    assert entries == {k: (r["sha256"], r["size"]) for k, r in index.items()}
    assert len(index) == receipt["members_without_index"]
    verify(out)


if __name__ == "__main__":
    unpack(*map(Path, sys.argv[1:]))
