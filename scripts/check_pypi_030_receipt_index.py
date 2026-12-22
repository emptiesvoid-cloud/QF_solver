"""Bind a redacted 0.3.0 receipt index to the staged contract and matrix.

This validates the approved index, not the availability or authenticity of the
original Owner-held receipts. Each recorded digest can be checked against that
separately retained evidence; an installation receipt is not engineering CI.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
from pathlib import Path
import re

SHA256 = re.compile(r"[a-f0-9]{64}\Z")
WHEEL = "qf_solver-0.3.0-py3-none-any.whl"
SDIST = "qf_solver-0.3.0.tar.gz"
STATUS = "RECONCILED_EXISTING_RECEIPTS_NOT_ENGINEERING_PASS"


def unique_object(pairs: list[tuple[str, object]]) -> dict:
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON field: {key}")
        result[key] = value
    return result


def load_json(path: Path) -> dict:
    value = json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=unique_object)
    if not isinstance(value, dict):
        raise ValueError("JSON root must be an object")
    return value


def validate_index(contract: dict, matrix: bytes, index: dict) -> None:
    expected_keys = {"status", "source_sha", "source_tree", "direct_wheel_sha256", "sdist_sha256",
                     "matrix_sha256", "original_receipts_location", "parent_receipts", "cells"}
    if set(index) != expected_keys or index["status"] != STATUS:
        raise ValueError("receipt index schema or status differs")
    assets = contract["assets"]
    if (index["source_sha"] != contract["source_sha"] or index["source_tree"] != contract["source_tree"]
            or index["direct_wheel_sha256"] != assets[WHEEL]["sha256"]
            or index["sdist_sha256"] != assets[SDIST]["sha256"]
            or index["matrix_sha256"] != contract["installation_matrix_sha256"]
            or hashlib.sha256(matrix).hexdigest() != index["matrix_sha256"]):
        raise ValueError("receipt index does not bind the contract and matrix")
    if index["original_receipts_location"] != "Owner local evidence archive; paths and execution details not republished":
        raise ValueError("receipt index must retain its evidence-location limitation")
    reader = csv.DictReader(io.StringIO(matrix.decode("utf-8-sig"), newline=""))
    fields = {"os", "python_minor", "provenance", "wheel_sha256", "status", "global_fem"}
    if reader.fieldnames is None or set(reader.fieldnames) != fields or len(reader.fieldnames) != len(fields):
        raise ValueError("installation matrix fields differ")
    rows = list(reader)
    expected = {(os, str(v), provenance) for os in ("linux", "windows")
                for v in range(10, 14) for provenance in ("direct", "sdist")}
    matrix_by_cell = {(r["os"], r["python_minor"], r["provenance"]): r for r in rows}
    if len(rows) != 16 or set(matrix_by_cell) != expected:
        raise ValueError("installation matrix must contain the 16 unique expected cells")
    parents = index["parent_receipts"]
    if not isinstance(parents, list) or len(parents) != 8:
        raise ValueError("receipt index must contain eight parent receipts")
    parent_map = {}
    for item in parents:
        if (not isinstance(item, dict) or set(item) != {"cell", "receipt_sha256"}
                or item["cell"] in parent_map or not isinstance(item["receipt_sha256"], str)
                or SHA256.fullmatch(item["receipt_sha256"]) is None):
            raise ValueError("invalid parent receipt binding")
        parent_map[item["cell"]] = item["receipt_sha256"]
    if set(parent_map) != {f"{prefix}{v}" for prefix in ("L", "W") for v in range(10, 14)}:
        raise ValueError("parent receipt cells differ")
    cells = index["cells"]
    if not isinstance(cells, list) or len(cells) != 16:
        raise ValueError("receipt index must contain 16 cells")
    seen = set()
    cell_fields = fields | {"cell", "parent_receipt_sha256", "check_receipt_sha256"}
    for item in cells:
        if not isinstance(item, dict) or set(item) != cell_fields:
            raise ValueError("invalid receipt cell fields")
        key = (item["os"], item["python_minor"], item["provenance"])
        if key not in expected or key in seen:
            raise ValueError("duplicate or unexpected receipt cell")
        seen.add(key)
        parent = ("L" if key[0] == "linux" else "W") + key[1]
        if (item["cell"] != parent or item["parent_receipt_sha256"] != parent_map[parent]
                or not isinstance(item["check_receipt_sha256"], str)
                or SHA256.fullmatch(item["check_receipt_sha256"]) is None
                or any(item[k] != matrix_by_cell[key][k] for k in fields)
                or item["status"] != "PASS" or item["global_fem"] != "0"
                or not isinstance(item["wheel_sha256"], str)
                or SHA256.fullmatch(item["wheel_sha256"]) is None
                or key[2] == "direct" and item["wheel_sha256"] != index["direct_wheel_sha256"]):
            raise ValueError("receipt cell differs from parent, matrix or package")
    if seen != expected:
        raise ValueError("receipt index is incomplete")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--contract", type=Path, required=True)
    parser.add_argument("--matrix", type=Path, required=True)
    parser.add_argument("--index", type=Path, required=True)
    args = parser.parse_args()
    try:
        validate_index(load_json(args.contract), args.matrix.read_bytes(), load_json(args.index))
    except (OSError, ValueError, KeyError, TypeError) as error:
        parser.exit(1, f"0.3.0 receipt index refused: {error}\n")
    print("Receipt index matches the staging contract and 16-cell matrix; original receipts remain external.")


if __name__ == "__main__":
    main()
