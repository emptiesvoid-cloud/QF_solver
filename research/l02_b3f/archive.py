"""Package the frozen inputs, captured arrays, numerical history and witnesses."""

from pathlib import Path
import hashlib
import io
import json
import re
import sys
import tarfile

C = Path(__file__).parent
H = Path.cwd()
PUB = H / sys.argv[1]
PUB.mkdir()
evidence = PUB / "evidence.tar.xz"
digests = {}


def sha(b):
    return hashlib.sha256(b).hexdigest()


def encode(obj):
    return (json.dumps(obj, sort_keys=True, indent=2) + "\n").encode()


def add(name, data):
    assert name not in digests and name.split(".")[-1] in {
        "npz",
        "py",
        "log",
        "json",
        "csv",
        "md",
        "gitattributes",
        "txt",
    }
    if not name.endswith(".npz"):
        assert not re.search(rb"(?i)(\b[a-z]:[\\/]|[\\/]users[\\/][a-z0-9]|@gmail[.])", data), name
    meta = tarfile.TarInfo(name)
    meta.size = len(data)
    stream.addfile(meta, io.BytesIO(data))
    digests[name] = sha(data)


jobs = {}
with tarfile.open(evidence, "w:xz", preset=2) as stream:
    for folder, dest in [("native", "native"), ("source", "source"), ("incidents", "incidents"), ("out", "expected")]:
        for p in sorted((H / folder).rglob("*")):
            if p.is_file():
                add(dest + "/" + p.relative_to(H / folder).as_posix(), p.read_bytes())
    frozen = json.loads((C / "PREDICTION_MANIFEST.json").read_bytes())
    files = set(frozen["sources"]) | {p.name for p in C.glob("*.py")} | {"ERRATUM.json", "PREDICTION_MANIFEST.json"}
    for name in sorted(files):
        add("scripts/" + name, (C / name).read_bytes())
    for directory in sorted((H / "jobs").iterdir()):
        p = directory / "receipt.json"
        if not p.exists() or (
            directory.name.startswith(("pack", "play", "html", "close", "owner"))
            and directory.name not in {"pack", "pack02", "play"}
        ):
            continue
        receipt = json.loads(p.read_bytes())
        assert not receipt["active_processes_after"] and not receipt["stop_reason"]
        assert receipt["peak_job_commit_bytes"] < 2**31
        cmd = json.loads((directory / "command.json").read_bytes())
        assert sha((directory / "command.json").read_bytes()) == receipt["command_sha256"]
        prefix = "receipts/" + directory.name + "/"
        add(prefix + "receipt.json", p.read_bytes())
        arguments = [Path(cmd["argv"][3]).name, *cmd["argv"][4:]]
        jobs[directory.name] = dict(
            argv=arguments,
            elapsed=receipt["elapsed_seconds"],
            commit=receipt["peak_job_commit_bytes"],
            rss=receipt["peak_sampled_rss_bytes"],
            exit=receipt["exit_code"],
            after=receipt["active_processes_after"],
        )
        for log, h in receipt["logs"].items():
            data = (directory / "logs" / log).read_bytes()
            assert sha(data) == h
            for base, redaction in [(H, "<study>"), (Path.home(), "<home>"), (Path(sys.base_prefix), "<python>")]:
                for form in [str(base), base.as_posix(), str(base).replace("\\", "\\\\")]:
                    data = data.replace(form.encode(), redaction.encode())
            data = re.sub(rb'(?i)[a-z]:[\\/][^"\n]+', b"<local>", data)
            add(prefix + log, data)
    record = dict(
        events=jobs,
        total_seconds=sum(d["elapsed"] for d in jobs.values()),
        peak_commit=max(d["commit"] for d in jobs.values()),
        peak_rss=max(d["rss"] for d in jobs.values()),
        failed=[k for k, d in jobs.items() if d["exit"]],
    )
    add("receipts/RUNS.json", encode(record))
    add("INDEX.json", encode(digests))
(PUB / "RUNS.json").write_bytes(encode(record))
report = dict(
    file=evidence.name,
    size=evidence.stat().st_size,
    sha256=sha(evidence.read_bytes()),
    members=len(digests),
    index_sha256=digests["INDEX.json"],
    python=sys.version.split()[0],
)
(PUB / "ARCHIVE.json").write_bytes(encode(report))
print(report, record["total_seconds"], record["failed"])
