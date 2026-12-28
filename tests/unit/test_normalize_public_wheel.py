"""Non-mechanical contracts for prospective wheel normalization."""
import base64
import csv
import hashlib
import io
import stat
import zipfile
from pathlib import Path

import pytest

from scripts.normalize_public_wheel import normalize_wheel


def _wheel(path: Path, *, crlf: bool = False, order: bool = False, extra: str | None = None) -> None:
    root = "example-1.0.dist-info"
    files = {"example/__init__.py": b"VALUE = 1\n", root + "/METADATA": b"Name: example\nVersion: 1.0\n\nBody\n",
             root + "/WHEEL": b"Wheel-Version: 1.0\n"}
    if crlf:
        files[root + "/METADATA"] = files[root + "/METADATA"].replace(b"\n", b"\r\n")
    if extra:
        files[extra] = b"bad"
    record = root + "/RECORD"
    rows = []
    for name, data in files.items():
        digest = base64.urlsafe_b64encode(hashlib.sha256(data).digest()).rstrip(b"=").decode()
        rows.append((name, "sha256=" + digest, str(len(data))))
    rows.append((record, "", ""))
    buf = io.StringIO(newline="")
    csv.writer(buf, lineterminator="\n").writerows(reversed(rows) if order else rows)
    files[record] = buf.getvalue().encode()
    with zipfile.ZipFile(path, "w") as archive:
        for name in reversed(files) if order else files:
            info = zipfile.ZipInfo(name)
            info.create_system = 0 if order else 3
            info.external_attr = (stat.S_IFREG | 0o644) << 16
            archive.writestr(info, files[name])


def test_normalization_is_independent_of_order_and_metadata_newlines(tmp_path: Path) -> None:
    a, b = tmp_path / "a.whl", tmp_path / "b.whl"
    _wheel(a, crlf=True, order=True)
    _wheel(b)
    x, y = tmp_path / "x.whl", tmp_path / "y.whl"
    assert normalize_wheel(a, x, 1700000000, frozenset())["metadata_line_endings_changed"]
    assert not normalize_wheel(b, y, 1700000000, frozenset())["metadata_line_endings_changed"]
    assert x.read_bytes() == y.read_bytes()
    with zipfile.ZipFile(x) as archive:
        assert archive.read("example/__init__.py") == b"VALUE = 1\n"
        assert all(i.create_system == 3 for i in archive.infolist())


@pytest.mark.parametrize("name", ["../escape", "/absolute", "a\\b", "a:b"])
def test_unsafe_paths_refused(tmp_path: Path, name: str) -> None:
    source = tmp_path / "a.whl"
    _wheel(source, extra=name)
    with pytest.raises(ValueError):
        normalize_wheel(source, tmp_path / "out.whl", 1700000000, frozenset())


def test_tampered_record_and_existing_output_refused(tmp_path: Path) -> None:
    source, out = tmp_path / "a.whl", tmp_path / "out.whl"
    _wheel(source)
    out.write_bytes(b"existing")
    with pytest.raises(ValueError):
        normalize_wheel(source, out, 1700000000, frozenset())
    assert out.read_bytes() == b"existing"
    with zipfile.ZipFile(source) as archive:
        members = [(i, archive.read(i)) for i in archive.infolist()]
    with zipfile.ZipFile(source, "w") as archive:
        for info, data in members:
            archive.writestr(info, b"tampered" if info.filename == "example/__init__.py" else data)
    with pytest.raises(ValueError, match="RECORD"):
        normalize_wheel(source, tmp_path / "new.whl", 1700000000, frozenset())


def test_signed_wheel_and_invalid_epoch_refused(tmp_path: Path) -> None:
    source = tmp_path / "a.whl"
    _wheel(source, extra="example-1.0.dist-info/RECORD.jws")
    with pytest.raises(ValueError, match="Signed"):
        normalize_wheel(source, tmp_path / "out.whl", 1700000000, frozenset())
    with pytest.raises(ValueError, match="SOURCE_DATE_EPOCH"):
        normalize_wheel(source, tmp_path / "out.whl", 0, frozenset())
