"""Deterministic publication from an immutable dataset, with internal member hashes."""

import hashlib
import json
from pathlib import Path
import shutil
import sys
import zipfile

home, out = map(Path, sys.argv[1:3])
here = Path(__file__).parent.resolve()
repo = here.parents[1]


def sha(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def listed(root):
    return [p for p in root.rglob("*") if p.is_file() and "__pycache__" not in p.parts]


def selected(paths):
    return {f.relative_to(home).as_posix(): f for f in paths}


def write(archive, members):
    index = {k: dict(bytes=v.stat().st_size, sha256=sha(v)) for k, v in sorted(members.items())}

    def meta(key):
        entry = zipfile.ZipInfo(key, date_time=(2026, 12, 15, 0, 0, 0))
        entry.create_system = 3
        entry.external_attr = 0o100644 << 16
        entry.compress_type = zipfile.ZIP_DEFLATED
        return entry

    with zipfile.ZipFile(archive, "x", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        z.writestr(meta("SHA256.json"), (json.dumps(index, sort_keys=True, indent=2) + "\n").encode())
        for name, f in sorted(members.items()):
            with z.open(meta(name), "w") as stream, f.open("rb") as src:
                shutil.copyfileobj(src, stream, 2**20)
    with zipfile.ZipFile(archive) as z:
        assert set(z.namelist()) == set(index) | {"SHA256.json"}
        for k, r in index.items():
            with z.open(k) as stream:
                assert hashlib.file_digest(stream, "sha256").hexdigest() == r["sha256"]
    print(archive.name, len(index), archive.stat().st_size, sha(archive), flush=True)


receipt = json.loads((here / "receipts.json").read_bytes())
files = [f for f in listed(here) if f.suffix != ".zip" and f not in (here / "SHA256SUMS.txt", here / "delivery.json")]
files += [
    repo / "tests/unit/test_mitc4_transport.py",
    repo / "scripts/development_autonomous.py",
    repo / "scripts/development_autonomous_l01_windows.py",
    repo / "scripts/ci_windows_job_synthetic.py",
]
files.extend(
    [p for p in (here.parent / "l02_b1").iterdir() if p.suffix in (".py", ".ini") or p.name == "contract.json"]
)
for k in receipt["records"]:
    job = home / "jobs" / k
    files.extend([job / "command.json", job / "receipt.json", *list((job / "logs").glob("*.log"))])
for name in (
    "historical",
    "counter",
    "elementary-fixture",
    "package-check-resume",
    "package-preflight-audit",
    "package-gate",
    "package-analysis",
):
    files.extend(listed(home / name))
files.extend([p for p in (home / "build-data").iterdir() if p.is_file()])
files.extend(p for p in (home / "package-supplement").glob("*.json"))
files.extend(
    p
    for p in listed(home / "prepare")
    if p.name not in ("native.json", "reduced.npz", "metrics.json", "native-fields.npz")
)
files.extend(p for p in listed(home / "states") if p.name != "native.json")
files.extend(p for p in (home / "B4a").iterdir() if p.is_file() and p.suffix in (".py", ".json", ".md"))
files.extend([home / "B4a/data/history.json", home / "L02-B4a-public.zip"])
for case in (home / "states").iterdir():
    for stage in ("verify", "review"):
        files.extend(listed(home / (stage + "-" + case.name)))
public = selected(files)
write(out / "L02-B4b-public.zip", public)
complete = public.copy()
complete.update(selected(listed(home / "states") + listed(home / "prepare") + listed(home / "B4a")))
complete.update(selected([p for p in home.iterdir() if p.is_file() and p.name != "campaign.lock"]))
complete.update(selected([home / "build/source.zip"]))
write(out / "L02-B4b-full.zip", complete)
