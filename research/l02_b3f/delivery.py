"""Verify the publication tree or package an Owner copy in the dedicated study root."""

from pathlib import Path
import base64
import csv
import hashlib
import json
import re
import sys
import zipfile

C = Path(__file__).parent.resolve()
H = Path.cwd()
SUMS = C / "SHA256SUMS"


def sha(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def load(p):
    return json.loads(p.read_bytes())


def check():
    listing = {}
    for p in sorted(C.rglob("*")):
        if not p.is_file() or p == SUMS:
            continue
        assert p.suffix not in (".whl", ".pyd", ".pyc", ".exe") and not p.is_symlink()
        if p.suffix == ".md":
            for ref in re.findall(r"\]\(([^)]+)\)", p.read_text("utf-8")):
                assert ref.startswith("https://") or (C / ref).is_file() or ref == "SHA256SUMS", ref
        if p.suffix not in {".xz", ".png"}:
            assert not re.search(rb"(?i)(\b[a-z]:[\\/]|[\\/]users[\\/][a-z0-9]|@gmail[.])", p.read_bytes()), p.name
        listing[p.relative_to(C).as_posix()] = sha(p)
    for k, h in load(C / "EXECUTION_MANIFEST.json")["files"].items():
        assert listing[k] == h, k
    amendments = load(C / "ERRATUM.json")["new"]
    for k, h in load(C / "PREDICTION_MANIFEST.json")["sources"].items():
        assert listing[k] == amendments.get(k, h), k
    assert listing["evidence.tar.xz"] == load(C / "ARCHIVE.json")["sha256"]
    assert load(C / "REPLAY.json")["archive"] == load(C / "ARCHIVE.json")
    pngs = re.findall(rb"src=\"data:image/png;base64,([^\"]+)\"", (C / "RAPPORT.html").read_bytes())
    assert len(pngs) == len(list((C / "figures").glob("*.png"))) == 9
    for b, p in zip(pngs, sorted((C / "figures").glob("*.png")), strict=True):
        assert base64.b64decode(b, validate=True) == p.read_bytes()
    for name, n in dict(
        POLYNOMIAL_REPRODUCTION=1280,
        ELEMENT_OPERATOR_CHECKS=16,
        RIGID=96,
        INTERFACE_VIRTUAL_WORK=12816,
        CONDENSATION_TERMS=1424,
        PREDICTIONS=12800,
        D5_PRODUCTS=7120,
        SHEAR_ENERGY_ROUNDOFF=12,
    ).items():
        with (C / (name + ".csv")).open(encoding="utf-8") as f:
            assert len(list(csv.DictReader(f))) == n
    data = "".join(f"{h}  {k}\n" for k, h in listing.items()).encode()
    if sys.argv[1] == "seal":
        with SUMS.open("xb") as f:
            f.write(data)
    assert SUMS.read_bytes() == data
    print("Verified", len(listing), "public files", sha(SUMS))


def local():
    assert H == C.parents[2]
    items = {}

    def add(p):
        assert p.is_file() and p.resolve().is_relative_to(H) and not p.is_symlink()
        key = "L02-B3f/" + p.relative_to(H).as_posix()
        assert key not in items
        items[key] = p

    for folder in [
        C,
        *[H / d for d in ("review", "setup", "source", "data", "native", "out", "incidents", "public01", "public02")],
    ]:
        for p in folder.rglob("*"):
            if p.is_file():
                add(p)
    for folder in (H / "jobs").iterdir():
        if not (folder / "receipt.json").exists():
            continue
        for p in folder.rglob("*"):
            if p.is_file() and "tmp" not in p.relative_to(folder).parts:
                add(p)
    for p in [*H.glob("*.json"), *H.glob("*.py")]:
        add(p)
    for name in ("ci_windows_job_synthetic.py", "development_autonomous_l01_windows.py"):
        add(H / "repo/scripts" / name)
    dest = H / "L02-B3f-Owner.zip"
    idx = "L02-B3f/SHA256SUMS.txt"
    members = {n: sha(p) for n, p in sorted(items.items())}
    with zipfile.ZipFile(dest, "x", compression=zipfile.ZIP_DEFLATED, compresslevel=2) as z:
        for name in members:
            p = items[name]
            z.write(
                p,
                name,
                compress_type=zipfile.ZIP_STORED
                if p.suffix in (".xz", ".whl", ".png", ".npz")
                else zipfile.ZIP_DEFLATED,
            )
        z.writestr(idx, "".join(f"{h}  {n}\n" for n, h in members.items()))
    with zipfile.ZipFile(dest) as z:
        verified = {r[66:]: r[:64] for r in z.read(idx).decode().splitlines()}
        assert verified == members and len(z.namelist()) == 1 + len(members)
        for name, h in verified.items():
            assert hashlib.sha256(z.read(name)).hexdigest() == h, name
    d = sha(dest)
    (H / (dest.name + ".sha256")).write_bytes(f"{d}  {dest.name}\n".encode())
    print("Owner verified", len(members) + 1, "entries", dest.stat().st_size, "bytes", d)


if __name__ == "__main__":
    assert sys.argv[1] in ("seal", "verify", "owner")
    check()
    if sys.argv[1] == "owner":
        local()
