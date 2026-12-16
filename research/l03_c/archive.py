"""Archive study files, raw CI evidence and local receipts."""
import hashlib
import json
import sys
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import HERE, ROOT, REPO, WHEEL, WHEEL_NAME, read, save, sha

PUBLIC = "L03-C-public.zip"
OWNER = "L03-C-Owner.zip"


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
    for folder in sorted((ROOT/"jobs").iterdir()):
        receipt = folder/"receipt.json"
        if not receipt.is_file():
            continue
        data = read(receipt)
        command = read(folder/"command.json")
        data["command"] = [Path(command["argv"][0]).name, "-I", "-B", Path(command["argv"][3]).name]
        data["transport_sha256"] = command["transport_sha256"]
        data["script_sha256"] = command["script_sha256"]
        data["blas_controls"] = {key: value for key, value in command["controls"].items()
                                 if key.endswith(("NUM_THREADS", "THREAD_LIMIT"))}
        summaries[folder.name] = data
        for path in folder.glob("logs/*.log"):
            original[path.relative_to(ROOT).as_posix()] = path.read_bytes()
        original[receipt.relative_to(ROOT).as_posix()] = receipt.read_bytes()
        original[(folder/"command.json").relative_to(ROOT).as_posix()] = (folder/"command.json").read_bytes()
    elapsed = sum(x["elapsed_seconds"] for x in summaries.values())
    commit = max(x["peak_job_commit_bytes"] for x in summaries.values())
    descendants = max(x["active_processes_after"] for x in summaries.values())
    assert elapsed <= 600 and commit <= 2**31 and descendants == 0
    return dict(scientific_readings_seconds=elapsed, max_peak_job_commit_bytes=commit,
                max_active_processes_after=descendants, jobs=summaries), original


def main():
    summary, job_sources = receipts()
    save(HERE/"RECEIPTS.json", summary)
    for stream in ("stderr", "stdout"):
        raw = ROOT/f"jobs/newmark/logs/{stream}.log"
        (HERE/f"evidence/NEWMARK_{stream.upper()}.txt").write_bytes(raw.read_bytes().replace(b"\r\n", b"\n"))
    files = {path.relative_to(HERE).as_posix(): path.read_bytes()
             for path in HERE.rglob("*")
             if path.is_file() and "__pycache__" not in path.parts
             and path.name not in (PUBLIC, "SHA256SUMS", "OWNER_ARCHIVE.json")}
    auth = read(HERE/"PROVENANCE.json")
    originals = [(name+".zip", ROOT/(name+".zip"), details["sha256"]) for name, details in auth["pipe_archives"].items()]
    originals.append((WHEEL_NAME, ROOT/"ci-wheel/direct"/WHEEL_NAME, WHEEL))
    evidence = {}
    for name, path, digest in originals:
        assert sha(path) == digest
        evidence[f"original-artifacts/{name}"] = path.read_bytes()
    for name in ("development_autonomous_l01_windows.py", "ci_windows_job_synthetic.py"):
        evidence[f"supervisor/{name}"] = (REPO/"scripts"/name).read_bytes()
    owner_dir = ROOT/"owner"
    owner_dir.mkdir(exist_ok=True)
    owner_metadata = write_zip(owner_dir/OWNER, {
        **{"study/" + name: content for name, content in files.items()}, **job_sources, **evidence,
    })
    save(HERE/"OWNER_ARCHIVE.json", owner_metadata)
    files["OWNER_ARCHIVE.json"] = (HERE/"OWNER_ARCHIVE.json").read_bytes()
    public_metadata = write_zip(HERE/PUBLIC, files)
    (HERE/"SHA256SUMS").write_bytes(manifest({**files, PUBLIC: (HERE/PUBLIC).read_bytes()}))
    print(json.dumps(dict(public=public_metadata, owner=owner_metadata), indent=2))


if __name__ == "__main__":
    main()
