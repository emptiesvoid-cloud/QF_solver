"""Local readback and controlled artifact helpers."""

from pathlib import Path
import csv, hashlib, json, sys
import numpy as np
from threadpoolctl import threadpool_info

C = Path(__file__).resolve().parent
H = Path.cwd()
R = H / "repo"
I = H / "inputs"


def digest(b):
    return hashlib.sha256(b).hexdigest()


def sha(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def load(p):
    return json.loads(p.read_bytes())


def encode(d):
    return (
        json.dumps(d, indent=2, sort_keys=True, allow_nan=False, ensure_ascii=False, default=lambda v: v.tolist())
        + "\n"
    ).encode()


def save(p, d):
    p.write_bytes(encode(d))


def rows(p):
    with p.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def table(p, data):
    with p.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(dict.fromkeys(k for row in data for k in row)), lineterminator="\n")
        writer.writeheader()
        writer.writerows(data)


def arr(p):
    with np.load(p, allow_pickle=False) as z:
        return {k: z[k] for k in z.files}


def check():
    assert sys.flags.isolated and sys.flags.dont_write_bytecode and __debug__
    assert all(t["num_threads"] == 1 for t in threadpool_info())


def peak(x):
    return float(np.max(np.abs(x)))


def norm(x):
    return float(np.linalg.norm(x))
