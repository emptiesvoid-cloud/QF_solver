"""Verify the frozen J33S, J33U and J33V result packets through the J34C consumer."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import stat

from research.j33.archive_consumer import validate_j33q_artifacts


CASES = json.loads(Path(__file__).with_name("archive_cases.json").read_bytes())


def _check_archive_layout(archive: Path, expected_count: int, expected_size: int) -> None:
    count = size = 0

    def fail(error: OSError) -> None:
        raise error

    for folder, directories, files in os.walk(archive, followlinks=False, onerror=fail):
        for name in directories + files:
            path = Path(folder) / name
            info = path.lstat()
            # A directory junction on Windows can be a reparse point without being a symlink.
            if path.is_symlink() or getattr(info, "st_file_attributes", 0) & 0x400:
                raise ValueError(f"Symbolic link or reparse point in archive: {name}")
            if stat.S_ISDIR(info.st_mode):
                continue
            if not stat.S_ISREG(info.st_mode):
                raise ValueError(f"Non-regular archive member: {name}")
            count += 1
            size += info.st_size
            if count > expected_count or size > expected_size:
                raise ValueError("Archive exceeds the historical file count or size")
    if (count, size) != (expected_count, expected_size):
        raise ValueError("Archive file count or size differs from the historical receipt")


def inspect_archive(case: str, archive: Path, contract: Path) -> dict:
    entry = dict(CASES[case])
    root = archive.resolve(strict=True)
    if not root.is_dir():
        raise ValueError("The result archive must be a directory")
    _check_archive_layout(root, entry["expected_file_count"], entry["expected_bytes"])
    contract = contract.resolve(strict=True)
    entry["contract_path"] = contract.name
    ok, errors, metadata = validate_j33q_artifacts(contract.parent, entry, root)
    return {
        "case": case,
        "offline_status": "PASS_OFFLINE_ARCHIVE_REPLAY_ONLY" if ok else "ARCHIVE_REFUSED",
        "official_status_preserved": entry["official_status"],
        "mechanical_balances": "NOT_RECOMPUTED",
        "errors": errors,
        **metadata,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case", required=True, choices=sorted(CASES))
    parser.add_argument("--archive", required=True, type=Path, help="directory with the saved summary.json")
    parser.add_argument("--contract", required=True, type=Path, help="the frozen original contract")
    args = parser.parse_args()
    try:
        report = inspect_archive(args.case, args.archive, args.contract)
    except (OSError, ValueError, KeyError, TypeError, OverflowError) as error:
        parser.exit(2, f"J33 archive refused: {error}\n")
    print(json.dumps(report, indent=2, allow_nan=False))
    if report["errors"]:
        parser.exit(2)


if __name__ == "__main__":
    main()
