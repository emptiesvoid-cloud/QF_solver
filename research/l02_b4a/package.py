"""Deterministic public archive. No solver or study imports."""

import hashlib
import json
from pathlib import Path
import sys
import zipfile

HERE = Path(__file__).resolve().parent
NAME = "L02-B4a-public.zip"
EXCLUDE = {NAME, "delivery.json", "SHA256.json", "members.json"}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def entry(raw):
    return dict(bytes=len(raw), sha256=sha(raw))


def encode(data):
    return (json.dumps(data, indent=2, sort_keys=True, ensure_ascii=False, allow_nan=False) + "\n").encode()


def payload(folder):
    files = [f for f in folder.iterdir() if f.is_file() and f.name not in EXCLUDE]
    files += list((folder / "data").glob("*"))
    return {f.relative_to(folder).as_posix(): f.read_bytes() for f in sorted(files) if f.is_file()}


def validate(path):
    with zipfile.ZipFile(path) as z:
        members = json.loads(z.read("members.json"))
        assert sorted(z.namelist()) == sorted(["members.json", *members])
        for name, value in members.items():
            assert entry(z.read(name)) == value and (HERE / name).read_bytes() == z.read(name), name
        assert set(payload(HERE)) == set(members)
        return len(members)


def package(out):
    contents = payload(HERE)
    contents["members.json"] = encode({k: entry(v) for k, v in contents.items()})
    target = out / NAME
    with zipfile.ZipFile(target, "x") as z:
        for name, raw in sorted(contents.items()):
            item = zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0))
            item.create_system = 3
            item.external_attr = 0o100644 << 16
            z.writestr(item, raw, compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)
    count = validate(target)
    if (HERE / NAME).exists():
        assert target.read_bytes() == (HERE / NAME).read_bytes()
    print(count, NAME, sha(target.read_bytes()))


if __name__ == "__main__":
    package(Path(sys.argv[2]))
