"""Frozen study paths, simple data I/O and identifiers."""
import csv
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
ROOT = REPO.parent
B1 = "602fc2e121ae290f62cc74f4eb636affd4cc13e2"
BASE = "6aef7a4064f8898ac47af9afa8ebb260a65f9050"
TREE = "376a2088d5b4e30f89c6f377eb1b523199fa2772"
SRC = "b60d0c3b331f5e320a0bf038f2606135c1926e44"
PR200 = "4a8e2f90cba1cd23b87fbdca4ee1889f06369b92"
B1_MODEL = "cefe3e5a590e871434deb9ff6610b6bc3dc71503"
WHEEL = "a20ad14ee20b985e35874b1cda98fac16fa7d18531bccc7ee0a0ef7ba6d252d1"
PI = "3.141592653589793238462643383279502884197169399375105820974944592307816406286208998628034825342117"
AXES = ("UX", "UY", "UZ")
FREE = [3, 4, 5]
FIXED = [0, 1, 2, 6, 7, 8, 9, 10, 11]
FORCE = [1, 2, -3]
CASES = (("H1", "YZ", "0.95"), ("H2", "YZ", "1.05"), ("H3", "X", "0.95"), ("H4", "X", "1.05"))


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def save(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes((json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False) + "\n").encode())


def write_csv(path, rows):
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def blob_id(data):
    return hashlib.sha1(f"blob {len(data)}\0".encode() + data).hexdigest()
