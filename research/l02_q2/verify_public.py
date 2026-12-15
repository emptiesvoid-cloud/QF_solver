"""Validate and safely extract the public Q2 archive for offline arithmetic."""
import hashlib
import json
from pathlib import Path, PurePosixPath
import sys
import zipfile


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream,"sha256").hexdigest()


def main(path, destination=None):
    if destination:
        destination.mkdir(exist_ok=False,parents=True)
    with zipfile.ZipFile(path) as archive:
        manifest=json.loads(archive.read("ARCHIVE_SHA256.json"))
        names=archive.namelist()
        assert len(names)==len(set(names)) and set(names)==set(manifest)|{"ARCHIVE_SHA256.json"}
        for n in names:
            parts=PurePosixPath(n)
            assert not parts.is_absolute() and ".." not in parts.parts and "\\" not in n and ":" not in n
            with archive.open(n) as stream:
                h=hashlib.sha256()
                count=0
                out=None
                if destination:
                    dest=destination.joinpath(*parts.parts)
                    assert dest.resolve().is_relative_to(destination.resolve())
                    dest.parent.mkdir(parents=True,exist_ok=True)
                    out=dest.open("xb")
                try:
                    while block:=stream.read(2*2**20):
                        h.update(block)
                        count+=len(block)
                        if out:
                            out.write(block)
                finally:
                    if out:
                        out.close()
                if n in manifest:
                    assert manifest[n]==dict(sha256=h.hexdigest(),bytes=count),n
        exported=json.loads(archive.read("state/export.json"))
        assert exported["export_sha256"]==manifest["state/native.json"]["sha256"]
        frozen=json.loads(archive.read("freeze.json"))
        assert all(manifest[n]["sha256"]==digest for n,digest in frozen["source_sha256"].items())
        reservation=json.loads(archive.read("state/reservation.json"))
        start=json.loads(archive.read("state/started.json"))
        assert start["public_calls"] == reservation["attempt"] == 1
        assert reservation["freeze_sha256"]==manifest["freeze.json"]["sha256"]
        assert start["token_sha256"]==manifest["state/reservation.json"]["sha256"]
        assert frozen["wheel"]==manifest["qf_solver-0.3.0-py3-none-any.whl"]["sha256"]
    print(sha(path),len(manifest),"members verified")


if __name__=="__main__":
    main(Path(sys.argv[1]),Path(sys.argv[2]) if len(sys.argv)>2 else None)
