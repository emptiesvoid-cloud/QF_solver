"""Package original B2a results locally and a portable subset for review."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import zipfile


def digest(b):
    return hashlib.sha256(b).hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def package(root, public, complete):
    proof = root / "out/replay-v2"
    assert read(proof / "replay.json")["globals_invoked"] == 0
    release = {
        "before.json",
        "source-inventory.json",
        "installed.json",
        "reference-v2.xml",
        "wheel-v2.xml",
        "prepare_build.py",
        "inventory.py",
        "requirements-windows.txt",
        "freeze-v2.zip",
    }
    witness_names = {"witness.json", "result.vtu", "csv/nodal_results.csv"}
    dirs = ("jobs", "setup-jobs", "dist", "frozen", "frozen-v2", "out")
    records, mapping = {}, {}
    secrets = (os.environ.get("USERPROFILE"), os.environ.get("COMPUTERNAME"))
    paths = [p for d in dirs for p in (root / d).rglob("*") if p.is_file() and "tmp" not in p.parts]
    paths.extend(p for p in root.iterdir() if p.is_file() and p.suffix in (".json", ".zip", ".xml", ".py", ".txt"))
    for zw, shared in ((complete, False), (public, True)):
        files = {}
        with zipfile.ZipFile(zw, "x", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
            for path in sorted(paths):
                relative = path.relative_to(root).as_posix()
                ext = path.suffix
                if shared:
                    tail = relative.split("/", 3)
                    selected = len(tail) == 4 and tail[0:2] == ["out", "replay-v2"] and tail[3] in witness_names
                    selected |= (
                        relative in release
                        or relative == "out/replay-v2/replay.json"
                        or relative.startswith("dist/")
                        or (relative.startswith(("jobs/", "setup-jobs/")) and ext in {".json", ".log"})
                        or relative == "frozen-v2/pytest.ini"
                    )
                    if not selected:
                        continue
                raw = path.read_bytes()
                if shared and ext in {".json", ".log", ".xml", ".py"} and not relative.startswith("out/replay-v2/"):
                    for secret in filter(None, secrets):
                        for source in (secret, secret.replace("\\", "/"), secret.replace("\\", "\\\\")):
                            for spelling in {source, source.lower(), source.upper()}:
                                raw = raw.replace(spelling.encode(), b"<REDACTED>")
                    if raw != path.read_bytes():
                        mapping[relative] = {"original": digest(path.read_bytes()), "public": digest(raw)}
                archive.writestr(relative, raw)
                files[relative] = {"bytes": len(raw), "sha256": digest(raw)}
            if shared:
                for folder in sorted(p for p in proof.iterdir() if p.is_dir()):
                    raw = read(folder / "result.json")
                    selected = {k: raw[k] for k in ("node_count", "element_count", "nodal_results")}
                    relative = "out/replay-v2/" + folder.name + "/result-nodal.json"
                    data = json.dumps(selected, ensure_ascii=False, indent=2, allow_nan=False).encode()
                    archive.writestr(relative, data)
                    files[relative] = {
                        "bytes": len(data),
                        "sha256": digest(data),
                        "full_source": digest((folder / "result.json").read_bytes()),
                    }
                mapped = json.dumps(mapping, sort_keys=True, indent=2).encode()
                archive.writestr("public-mapping.json", mapped)
                files["public-mapping.json"] = {"bytes": len(mapped), "sha256": digest(mapped)}
            archive.writestr("SHA256.json", json.dumps(files, indent=2, sort_keys=True))
        with zipfile.ZipFile(zw) as archive:
            assert len(archive.namelist()) == len(files) + 1 and json.loads(archive.read("SHA256.json")) == files
            for name, row in files.items():
                with archive.open(name) as stream:
                    assert hashlib.file_digest(stream, "sha256").hexdigest() == row["sha256"]
        with zw.open("rb") as stream:
            records[zw.name] = dict(
                bytes=zw.stat().st_size, files=len(files), sha256=hashlib.file_digest(stream, "sha256").hexdigest()
            )
    return records


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("public", type=Path)
    parser.add_argument("complete", type=Path)
    args = parser.parse_args()
    records = package(args.root, args.public, args.complete)
    print(json.dumps(records, indent=2))


if __name__ == "__main__":
    main()
