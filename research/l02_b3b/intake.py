"""Verify the Owner bundle before any numerical work. Read originals only."""

import hashlib
import json
import subprocess
import sys
import zipfile
from datetime import datetime, timezone
from pathlib import Path


def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def audit(home):
    review = home / "review"
    zipfile_path = home / "L02-B3a-Owner.zip"
    digest = sha(zipfile_path)
    assert (
        digest
        == (home / "L02-B3a-Owner.zip.sha256").read_text().split()[0]
        == "0d29ae6748f25b612ebb4aa395ce88d150b769eef91103d3ce66ce7fa427a7d3"
    )
    check = subprocess.check_output([sys.executable, "-I", "-B", review / "tools/check_delivery.py"], text=True)
    records = {p.relative_to(review).as_posix(): sha(p) for p in review.rglob("*") if p.is_file()}
    with zipfile.ZipFile(zipfile_path) as z:
        assert z.testzip() is None and len(z.namelist()) == len(records) == 77
        assert set(z.namelist()) == {"L02-B3a/" + name for name in records}
        for name, value in records.items():
            assert hashlib.sha256(z.read("L02-B3a/" + name)).hexdigest() == value
    for name in ("RAPPORT.html", "REPORT.md"):
        report = (review / name).read_text(encoding="utf8")
        for s in ("Toutes les diagonales AC", "Diagonales alternées par colonnes", "2 mm, N3", "σ = (−1)ⁱ"):
            assert s in report
    return dict(
        utc=datetime.now(timezone.utc).isoformat(),
        zip_sha256=digest,
        files=records,
        check=check.strip(),
        zip_members=77,
    )


if __name__ == "__main__":
    data = audit(Path(sys.argv[1]))
    with Path(sys.argv[2]).open("x") as out:
        json.dump(data, out, indent=2)
    print(data["check"], data["zip_sha256"])
