"""Package and verify public and private B2 evidence without solver calls."""
import hashlib
import json
import sys
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import HERE, ROOT, read, save, sha

PUBLIC = "L03-B2-public.zip"
OWNER = "L03-B2-Owner.zip"


def manifest(entries):
    return "".join(f"{hashlib.sha256(data).hexdigest()}  {name}\n"
                   for name, data in sorted(entries.items())).encode()


def write_zip(path, entries):
    complete = {**entries, "SHA256SUMS": manifest(entries)}
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=8) as archive:
        for name, content in sorted(complete.items()):
            item = zipfile.ZipInfo(name, date_time=(2026, 12, 15, 0, 0, 0))
            item.compress_type = zipfile.ZIP_DEFLATED
            item.external_attr = 0o100644 << 16
            archive.writestr(item, content)
    with zipfile.ZipFile(path) as archive:
        assert archive.testzip() is None and set(archive.namelist()) == set(complete)
        assert all(archive.read(name) == data for name, data in complete.items())
    return dict(filename=path.name, bytes=path.stat().st_size, sha256=sha(path), manifest_items=len(entries))


def receipts():
    summaries, original = {}, {}
    for folder in sorted((ROOT / "jobs").iterdir()):
        receipt = folder / "receipt.json"
        if not receipt.is_file():
            continue
        data = read(receipt)
        command = read(folder / "command.json")
        data["command"] = [Path(command["argv"][0]).name, "-I", "-B", Path(command["argv"][3]).name]
        data["transport_sha256"] = command["transport_sha256"]
        data["script_sha256"] = command["script_sha256"]
        data["blas_controls"] = {key: value for key, value in command["controls"].items()
                                 if key.endswith(("NUM_THREADS", "THREAD_LIMIT"))}
        summaries[folder.name] = data
        for path in folder.glob("logs/*.log"):
            original[path.relative_to(ROOT).as_posix()] = path.read_bytes()
        original[receipt.relative_to(ROOT).as_posix()] = receipt.read_bytes()
        original[(folder / "command.json").relative_to(ROOT).as_posix()] = (folder / "command.json").read_bytes()
    elapsed = sum(x["elapsed_seconds"] for x in summaries.values())
    commit = max(x["peak_job_commit_bytes"] for x in summaries.values())
    descendants = max(x["active_processes_after"] for x in summaries.values())
    assert elapsed <= 3600 and commit <= 2**31 and descendants == 0
    return dict(scientific_readings_seconds=elapsed, max_peak_job_commit_bytes=commit,
                max_active_processes_after=descendants, jobs=summaries), original


def main():
    summary, job_sources = receipts()
    save(HERE / "RECEIPTS.json", summary)
    for stream in ("stderr", "stdout"):
        raw = ROOT / f"jobs/harmonic/logs/{stream}.log"
        (HERE / f"evidence/HARMONIC_{stream.upper()}.txt").write_bytes(raw.read_bytes().replace(b"\r\n", b"\n"))
    files = {path.relative_to(HERE).as_posix(): path.read_bytes()
             for path in HERE.rglob("*")
             if path.is_file() and "__pycache__" not in path.parts
             and path.name not in (PUBLIC, "SHA256SUMS", "OWNER_ARCHIVE.json")}
    auth = read(HERE / "PREFLIGHT.json")
    originals = [("B1-public.zip", ROOT / "B1-public.zip", auth["b1_public_sha256"]),
                 ("baseline-wheel.zip", ROOT / "baseline-wheel.zip", auth["wheel_artifact_sha256"])]
    if auth["b1_owner"]["status"] == "VERIFIED":
        b1_owner = auth["b1_owner"]
        originals.append(("B1-Owner.zip", Path(b1_owner["path"]), b1_owner["sha256"]))
    owner_dir = ROOT / "owner"
    owner_dir.mkdir(exist_ok=True)
    evidence = {}
    for name, path, digest in originals:
        assert sha(path) == digest
        evidence[f"original-artifacts/{name}"] = path.read_bytes()
    owner_metadata = write_zip(owner_dir / OWNER, {
        **{"study/" + name: content for name, content in files.items()}, **job_sources, **evidence,
    })
    save(HERE / "OWNER_ARCHIVE.json", owner_metadata)
    files["OWNER_ARCHIVE.json"] = (HERE / "OWNER_ARCHIVE.json").read_bytes()
    public_metadata = write_zip(HERE / PUBLIC, files)
    (HERE / "SHA256SUMS").write_bytes(manifest({**files, PUBLIC: (HERE / PUBLIC).read_bytes()}))
    print(json.dumps(dict(public=public_metadata, owner=owner_metadata), indent=2))


if __name__ == "__main__":
    main()
