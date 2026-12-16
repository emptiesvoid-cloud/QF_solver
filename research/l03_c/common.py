"""Frozen L03-C campaign identifiers and evidence I/O."""
import csv
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
ROOT = REPO.parent
BASE = "77a92c88f8a85e94fdbf8f13ea2013d9db99a36a"
SOURCE_TREE = "b60d0c3b331f5e320a0bf038f2606135c1926e44"
COARSE_BASE = "5300c848c3908b248cdc355327105fc070441b3e"
MODEL_PATH = "tests/l01/tet4_newmark.json"
MODEL_BLOB = "3eb16e1232d8849175172ef87f067bd5f0ebe45c"
WHEEL = "6cfc60c9a27a4ee3914bc86cff5c7c1813b30dc91aef50b438ece08da7fb0eb5"
WHEEL_NAME = "qf_solver-0.3.0-py3-none-any.whl"
CELL = "windows-latest__3.13"
RUN = 49638318702
ARCHIVES = {
    "c-wheel": (49645279782, 16930745729, "922cdd5e42a6e200865e77a45cb35dc9b104f77dc4677f6f82498c21a0fa56a1"),
    "c-manifest": (49645279782, 16929831244, "76afb822276c168e456177d3edea5f5b801c625bc0310e3a2cab9a63985248cd"),
    "fallback-result": (RUN, 16928150751, "97adc762bd3f6dfbc51eb5722e5217bdf737ac7664e6e83c9fbd6616a4c1c07a"),
    "fallback-manifest": (RUN, 16927820322, "6f94eadb96dfd56168ab8300bc2eed03a83bfa5ac4bc26f707e012004bdb799a"),
    "fallback-wheel": (RUN, 16926987271, "a0a5ad088351a4a4429f43cb41c131654f767068f44610ca9aef8ced99465289"),
}
PI = "3.141592653589793238462643383279502884197169399375105820974944592307816406286208998628034825342117"


def read(path):
    return json.loads(path.read_bytes())


def save(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes((json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False) + "\n").encode())


def csv_rows(path, rows):
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()
