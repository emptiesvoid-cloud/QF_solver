"""Generate the HCT3 triangle rule from Legendre polynomials, with no input table.

SPDX-License-Identifier: Apache-2.0
Run this file with --check to compare the bundled resource, or --output NEW_FILE.
Only the Python standard library is needed. The solver never runs this generator.
"""

from __future__ import annotations

import argparse
from fractions import Fraction
import hashlib
from io import BytesIO
from pathlib import Path
import struct
from zipfile import ZIP_STORED, ZipFile, ZipInfo

ORDER = 12
RESOURCE = Path(__file__).resolve().parents[1] / "src/solveur/experimental/shells/hct3/data/q12.npz"


def legendre(x: Fraction) -> tuple[Fraction, Fraction]:
    """Return P_12(x) and P_11(x) by the three-term recurrence."""
    a, b = Fraction(1), x
    for n in range(2, ORDER + 1):
        a, b = b, ((2 * n - 1) * x * b - (n - 1) * a) / n
    return b, a


def interval_rule() -> list[tuple[Fraction, Fraction]]:
    """Bracket all roots on a dyadic mesh, then bisect using exact sign tests."""
    mesh = [Fraction(i, 64) for i in range(-64, 65)]
    values = [legendre(x)[0] for x in mesh]
    result = []
    for i, left in enumerate(mesh[:-1]):
        right = mesh[i + 1]
        if values[i] * values[i + 1] >= 0:
            continue
        negative = values[i] < 0
        for _ in range(128):
            mid = (left + right) / 2
            if (legendre(mid)[0] < 0) == negative:
                left = mid
            else:
                right = mid
        x = (left + right) / 2
        pn, previous = legendre(x)
        derivative = ORDER * (previous - x * pn) / (1 - x * x)
        # Affine change from [-1,1] to [0,1] halves the original weight.
        result.append(((1 + x) / 2, 1 / ((1 - x * x) * derivative**2)))
    if len(result) != ORDER:
        raise ArithmeticError("Incomplete Legendre root isolation")
    return result


def tables() -> tuple[bytes, bytes]:
    """Store (1-r, r(1-s), rs) in ascending r, then ascending s order."""
    rule = interval_rule()
    nodes, weights = bytearray(), bytearray()
    for r, wr in rule:
        for s, ws in rule:
            nodes.extend(struct.pack("<3d", float(1 - r), float(r * (1 - s)), float(r * s)))
            weights.extend(struct.pack("<d", float(r * wr * ws)))
    return bytes(nodes), bytes(weights)


def npy(shape: tuple[int, ...], data: bytes) -> bytes:
    """NPY 1.0, ASCII header with newline and a 128-byte data offset."""
    header = f"{{'descr': '<f8', 'fortran_order': False, 'shape': {shape}, }}".encode("ascii")
    header = header.ljust(117, b" ") + b"\n"
    if len(header) != 118:
        raise ValueError("Unexpected NPY header size")
    return b"\x93NUMPY\x01\x00" + struct.pack("<H", len(header)) + header + data


def generate() -> bytes:
    nodes, weights = tables()
    output = BytesIO()
    with ZipFile(output, "w", compression=ZIP_STORED) as archive:
        for name, shape, raw in (("L.npy", (144, 3), nodes), ("w.npy", (144,), weights)):
            entry = ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            entry.create_system = 3
            entry.external_attr = 0o100644 << 16
            archive.writestr(entry, npy(shape, raw))
    return output.getvalue()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check", action="store_true")
    mode.add_argument("--output", type=Path, help="Create a new file without overwriting existing data")
    args = parser.parse_args()
    data = generate()
    if args.check:
        if data != RESOURCE.read_bytes():
            raise SystemExit("Packaged quadrature differs from the independent generation")
    else:
        with args.output.open("xb") as stream:
            stream.write(data)
    print(hashlib.sha256(data).hexdigest())


if __name__ == "__main__":
    main()
