"""Post-campaign packaging only. Does not call the product or change the sealed campaign."""

from pathlib import Path
import sys
import json
import hashlib
import os
import re
import zipfile


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def encode(record):
    return (json.dumps(record, indent=2, sort_keys=True, ensure_ascii=False) + "\n").encode()


def package(home):
    dest = home / "delivery"
    assert (home / "campaign/finished.json").is_file()
    private = dest / "L02-B2b-full.zip"
    public = dest / "L02-B2b-public.zip"
    source = [
        p
        for name in ("setup", "campaign")
        for p in (home / name).rglob("*")
        if p.is_file()
        and not {"tmp", "__pycache__", ".pytest_cache", "package", "public-replay", "private-verify"}.intersection(
            p.relative_to(home).parts
        )
    ]
    source.extend([home / "source-seal.json", home / "model-seal.json"])
    assert len(list((home / "campaign").glob("*/started.json"))) <= 4
    local, shared, changes = {}, {}, {}
    with (
        zipfile.ZipFile(private, "x", compression=zipfile.ZIP_DEFLATED, compresslevel=3) as full,
        zipfile.ZipFile(public, "x", compression=zipfile.ZIP_LZMA) as release,
    ):
        for path in sorted(source):
            name = path.relative_to(home).as_posix()
            raw = {"bytes": path.stat().st_size, "sha256": digest(path)}
            local[name] = raw
            full.write(path, name)
            if path.suffix == ".whl":
                changes[name] = dict(original=raw, public=None, reason="wheel available in pinned B2a archive")
                continue
            shared[name] = raw
            if path.suffix in {".log", ".xml", ".json"} and path.name != "native.json":
                content = path.read_bytes()
                clean = re.sub(rb'hostname="[^"]+"', b'hostname="PRIVATE"', content)
                clean = re.sub(rb'(?i)C:([/\\]+)Users([/\\]+)[^\\/\s"<>]+', rb"C:\1Users\2private", clean)
                if clean != content:
                    assert path.name in {"sources.json", "junit.xml", "command.json", "stdout.log", "stderr.log"}
                    shared[name] = dict(bytes=len(clean), sha256=hashlib.sha256(clean).hexdigest())
                    changes[name] = dict(original=raw, public=shared[name], reason="profile path or JUnit hostname")
                assert os.environ["COMPUTERNAME"].encode().lower() not in clean.lower(), name
                release.writestr(name, clean)
            else:
                release.write(path, name)
            if path.name == "native.json":
                print(name, raw["bytes"], release.getinfo(name).compress_size, flush=True)
        for z, manifest in ((full, local), (release, shared)):
            z.writestr("SHA256.json", encode(manifest))
    (dest / "redactions.json").write_bytes(encode(changes))
    (dest / "SHA256.json").write_bytes(encode(shared))
    report = {
        f.name: dict(bytes=f.stat().st_size, sha256=digest(f))
        for f in (private, public, dest / "redactions.json", dest / "SHA256.json")
    }
    (dest / "archives.json").write_bytes(encode(report))
    print(report, flush=True)


def deliver():
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
    from l02_b2b_job import HOME, DATA, PY, FROZEN, ANALYSIS, verify_checkout, child, write, wall, sha, load, utc

    verify_checkout()
    delivery = HOME / "delivery"
    delivery.mkdir()
    replay = FROZEN / ANALYSIS / "replay.py"
    assert sha(replay) == load(DATA / "sources.json")["files"]["research/l02_b2b/replay.py"]
    assert child("package", [PY, "-I", "-B", Path(__file__).resolve(), "--worker", HOME], archive=delivery)
    (HOME / "reread").mkdir()
    assert child(
        "public-replay",
        [PY, "-I", "-B", replay, "--archive", delivery / "L02-B2b-public.zip", "--extract", HOME / "reread" / "public"],
        archive=HOME / "reread",
    )
    assert child(
        "private-verify", [PY, "-I", "-B", replay, "--archive", delivery / "L02-B2b-full.zip"], archive=delivery
    )
    write(
        delivery / "delivery.json",
        dict(
            utc=utc(),
            elapsed_s=wall(),
            package_script=sha(__file__),
            invocations=len(list(DATA.glob("*/started.json"))),
            receipts={
                j: sha(DATA / "jobs" / j / "receipt.json") for j in ("package", "public-replay", "private-verify")
            },
        ),
    )


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--worker":
        package(Path(sys.argv[2]))
    else:
        deliver()
