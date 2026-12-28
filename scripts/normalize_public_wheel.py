"""Canonicalize a newly built unsigned wheel before sealing it.

Only METADATA line endings and the corresponding RECORD digest may change.
All other member payloads are preserved. Never use on a published artifact.
"""
from __future__ import annotations

import argparse
import base64
import csv
import datetime as dt
import hashlib
import io
import json
import stat
import zipfile
from pathlib import Path, PurePosixPath

MAX_MEMBER = 128 * 1024 * 1024
MAX_TOTAL = 512 * 1024 * 1024
MAX_FILES = 100_000


def _digest(data: bytes) -> str:
    return "sha256=" + base64.urlsafe_b64encode(hashlib.sha256(data).digest()).rstrip(b"=").decode("ascii")


def _read(source: Path) -> tuple[dict[str, bytes], dict[str, int], str]:
    files: dict[str, bytes] = {}
    modes: dict[str, int] = {}
    folded: set[str] = set()
    total = 0
    with zipfile.ZipFile(source) as archive:
        if archive.comment or len(archive.infolist()) > MAX_FILES:
            raise ValueError("Unsupported wheel comment or member count")
        for item in archive.infolist():
            name = item.filename
            path = PurePosixPath(name)
            if (not name or "\\" in name or ":" in name or path.is_absolute()
                    or path.as_posix() != name or any(p in (".", "..") for p in path.parts)
                    or name.casefold() in folded or item.is_dir() or item.flag_bits & 1):
                raise ValueError("Unsafe, duplicate or unsupported wheel member")
            mode = item.external_attr >> 16
            if stat.S_IFMT(mode) not in (0, stat.S_IFREG):
                raise ValueError("Non-regular wheel member")
            if name.endswith((".dist-info/RECORD.jws", ".dist-info/RECORD.p7s")):
                raise ValueError("Signed wheels cannot be normalized")
            total += item.file_size
            if item.file_size > MAX_MEMBER or total > MAX_TOTAL:
                raise ValueError("Wheel exceeds configured size limits")
            folded.add(name.casefold())
            files[name] = archive.read(item)
            modes[name] = 0o755 if mode & 0o111 else 0o644
    records = [name for name in files if name.endswith(".dist-info/RECORD")]
    if len(records) != 1:
        raise ValueError("Expected one wheel RECORD")
    record = records[0]
    root = record.rsplit("/", 1)[0]
    if "/" in root or root + "/METADATA" not in files or root + "/WHEEL" not in files:
        raise ValueError("Invalid wheel dist-info")
    if any(".dist-info/" in name and not name.startswith(root + "/") for name in files):
        raise ValueError("Multiple wheel dist-info directories")
    rows = list(csv.reader(io.StringIO(files[record].decode("utf-8"), newline="")))
    seen: set[str] = set()
    for row in rows:
        if len(row) != 3 or row[0] in seen or row[0] not in files:
            raise ValueError("Invalid RECORD inventory")
        name, digest, size = row
        seen.add(name)
        if name == record:
            if digest or size:
                raise ValueError("Invalid RECORD self entry")
        elif digest != _digest(files[name]) or size != str(len(files[name])):
            raise ValueError("RECORD hash or size mismatch")
    if seen != files.keys():
        raise ValueError("RECORD does not cover every wheel member")
    return files, modes, record


def normalize_wheel(source: Path, destination: Path, source_date_epoch: int,
                    executables: frozenset[str]) -> dict[str, object]:
    source = source.resolve(strict=True)
    destination = destination.resolve()
    if source == destination or destination.exists():
        raise ValueError("The normalized wheel output must be a new path")
    if not 315532800 <= source_date_epoch <= 4354819199:
        raise ValueError("SOURCE_DATE_EPOCH must be representable in ZIP")
    files, _input_modes, record = _read(source)
    if not executables <= files.keys():
        raise ValueError("Executable inventory contains unknown members")
    modes = {name: 0o755 if name in executables else 0o644 for name in files}
    metadata = record.rsplit("/", 1)[0] + "/METADATA"
    original = files[metadata]
    normalized = original.replace(b"\r\n", b"\n")
    if b"\r" in normalized:
        raise ValueError("METADATA contains bare carriage returns")
    files[metadata] = normalized
    root = record.rsplit("/", 1)[0]
    names = sorted(files, key=lambda n: (n.startswith(root + "/"), n == record, n))
    rows = [(name, _digest(files[name]), str(len(files[name]))) if name != record
            else (name, "", "") for name in names]
    buffer = io.StringIO(newline="")
    csv.writer(buffer, lineterminator="\n").writerows(rows)
    files[record] = buffer.getvalue().encode("utf-8")
    timestamp = dt.datetime.fromtimestamp(source_date_epoch, dt.timezone.utc)
    date = (timestamp.year, timestamp.month, timestamp.day, timestamp.hour, timestamp.minute, timestamp.second)
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("xb") as raw, zipfile.ZipFile(raw, "w", compression=zipfile.ZIP_DEFLATED,
                                                         compresslevel=9) as output:
        for name in names:
            info = zipfile.ZipInfo(name, date_time=date)
            info.create_system = 3
            info.external_attr = (stat.S_IFREG | modes[name]) << 16
            info.compress_type = zipfile.ZIP_DEFLATED
            output.writestr(info, files[name], compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)
    observed, observed_modes, _ = _read(destination)
    if observed != files or observed_modes != modes:
        raise ValueError("Normalized wheel failed payload verification")
    return {"path": destination.name, "sha256": hashlib.sha256(destination.read_bytes()).hexdigest(),
            "files": len(files), "metadata_line_endings_changed": original != normalized,
            "source_date_epoch": source_date_epoch}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--source-date-epoch", type=int, required=True)
    parser.add_argument("--executable-inventory", type=Path, required=True,
                        help="JSON list of executable wheel members, reviewed against source")
    args = parser.parse_args()
    try:
        inventory = json.loads(args.executable_inventory.read_text(encoding="utf-8"))
        if not isinstance(inventory, list) or not all(isinstance(n, str) for n in inventory) or len(set(inventory)) != len(inventory):
            raise ValueError("Executable inventory must be a list of unique member names")
        print(json.dumps(normalize_wheel(args.input, args.output, args.source_date_epoch, frozenset(inventory)), indent=2))
    except (OSError, ValueError, UnicodeError, csv.Error, zipfile.BadZipFile) as exc:
        parser.exit(1, f"FAIL_CLOSED: {type(exc).__name__}: {exc}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
