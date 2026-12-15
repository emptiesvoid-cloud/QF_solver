"""Package and check public reproducibility and the separate local Owner archive."""
import hashlib
import json
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
PUBLIC = "L03-B1-public.zip"
OWNER = "L03-B1-Owner.zip"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def save(path, data):
    path.write_bytes((json.dumps(data, indent=2, allow_nan=False) + "\n").encode())


def manifest(entries):
    return "".join(f"{sha(data)}  {name}\n" for name, data in sorted(entries.items())).encode()


def write_archive(path, entries):
    complete = {**entries, "SHA256SUMS": manifest(entries)}
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=8) as bundle:
        for name, data in sorted(complete.items()):
            item = zipfile.ZipInfo(name, date_time=(2026, 12, 15, 0, 0, 0))
            item.compress_type = zipfile.ZIP_DEFLATED
            item.external_attr = 0o100644 << 16
            bundle.writestr(item, data)
    with zipfile.ZipFile(path) as check:
        if check.testzip() is not None or len(check.namelist()) != len(complete):
            raise ValueError(f"Invalid ZIP {path.name}")
        for name, data in complete.items():
            if sha(check.read(name)) != sha(data):
                raise ValueError(f"Archive member differs for {name}")
    return dict(filename=path.name, bytes=path.stat().st_size, sha256=sha(path.read_bytes()),
                internal_manifest_items=len(entries))


def local_receipts():
    summaries, raw = {}, {}
    for folder in sorted((ROOT / "jobs").iterdir()):
        receipt = folder / "receipt.json"
        if not receipt.is_file():
            continue
        data = json.loads(receipt.read_bytes())
        command = json.loads((folder / "command.json").read_bytes())
        data["command"] = [Path(command["argv"][0]).name, "-I", "-B", Path(command["argv"][3]).name]
        data["script_sha256"] = command["script_sha256"]
        data["transport_sha256"] = command["transport_sha256"]
        data["blas_controls"] = {key: value for key, value in command["controls"].items()
                                 if key.endswith(("NUM_THREADS", "THREAD_LIMIT"))}
        summaries[folder.name] = data
        for file in sorted(folder.rglob("*")):
            if file.is_file() and (file.name in ("receipt.json", "command.json") or file.parent.name == "logs"):
                raw[file.relative_to(ROOT).as_posix()] = file.read_bytes()
    elapsed = sum(item["elapsed_seconds"] for item in summaries.values())
    commit = max(item["peak_job_commit_bytes"] for item in summaries.values())
    descendants = max(item["active_processes_after"] for item in summaries.values())
    assert elapsed <= 1800 and commit <= 2**31 and descendants == 0
    return dict(offline_seconds=elapsed, max_peak_job_commit_bytes=commit,
                max_active_processes_after=descendants, jobs=summaries), raw


def study_files():
    return {path.relative_to(HERE).as_posix(): path.read_bytes()
            for path in HERE.rglob("*")
            if path.is_file() and "__pycache__" not in path.parts
            and path.name not in (PUBLIC, "SHA256SUMS", "OWNER_ARCHIVE.json")}


def main():
    summaries, raw_jobs = local_receipts()
    save(HERE / "RECEIPTS.json", summaries)
    files = study_files()
    provenance = json.loads((HERE / "PROVENANCE.json").read_bytes())
    original_artifacts = {f"original-artifacts/{name}.zip": (ROOT / f"{name}.zip").read_bytes()
                          for name in provenance["archive_artifacts"]}
    for name, info in provenance["archive_artifacts"].items():
        assert sha(original_artifacts[f"original-artifacts/{name}.zip"]) == info["sha256"]
    owner_dir = ROOT / "owner"
    owner_dir.mkdir(exist_ok=True)
    metadata = write_archive(owner_dir / OWNER, {
        **{"study/" + name: data for name, data in files.items()}, **raw_jobs, **original_artifacts,
    })
    metadata["verification"] = "Read SHA256SUMS after extraction and compare all entries with SHA-256."
    save(HERE / "OWNER_ARCHIVE.json", metadata)
    files["OWNER_ARCHIVE.json"] = (HERE / "OWNER_ARCHIVE.json").read_bytes()
    public = write_archive(HERE / PUBLIC, files)
    (HERE / "SHA256SUMS").write_bytes(manifest({**files, PUBLIC: (HERE / PUBLIC).read_bytes()}))
    print("Public:", public)
    print("Owner:", metadata)
    print("Supervised readings:", summaries["offline_seconds"], summaries["max_peak_job_commit_bytes"])


if __name__ == "__main__":
    main()
