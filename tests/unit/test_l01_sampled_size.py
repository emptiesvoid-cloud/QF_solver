"""Deterministic ephemeral-entry tests; no solver is invoked."""

import importlib.util
import os
from pathlib import Path
import sys

import pytest


pytest.importorskip("msvcrt", reason="Windows Job Object adapter")
SCRIPTS = Path(__file__).resolve().parents[2] / "scripts"
sys.path.insert(0, str(SCRIPTS))
SPEC = importlib.util.spec_from_file_location(
    "l01_windows_sample_test", SCRIPTS / "development_autonomous_l01_windows.py"
)
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


def test_normal_sizes(tmp_path):
    (tmp_path / "a").write_bytes(b"abc")
    (tmp_path / "sub").mkdir()
    (tmp_path / "sub" / "b").write_bytes(b"12345")
    assert MODULE.sampled_size([tmp_path]) == 8


@pytest.mark.parametrize("error", [FileNotFoundError, PermissionError])
def test_file_disappears_or_other_errors_propagate(tmp_path, monkeypatch, error):
    (tmp_path / "a").write_bytes(b"abc")
    real_scandir = os.scandir

    class Entry:
        def __init__(self, wrapped):
            self.wrapped = wrapped
            self.path = wrapped.path

        def is_dir(self, **kwargs):
            return self.wrapped.is_dir(**kwargs)

        def is_file(self):
            return self.wrapped.is_file()

        def stat(self):
            raise error("simulated stat race")

    class Scan:
        def __init__(self, path):
            self.entries = real_scandir(path)

        def __enter__(self):
            return (Entry(item) for item in self.entries)

        def __exit__(self, *exc):
            self.entries.close()

    monkeypatch.setattr(MODULE.os, "scandir", Scan)
    if error is FileNotFoundError:
        assert MODULE.sampled_size([tmp_path]) == 0
    else:
        with pytest.raises(PermissionError):
            MODULE.sampled_size([tmp_path])


@pytest.mark.parametrize("error", [FileNotFoundError, PermissionError])
def test_subdirectory_disappears_or_other_errors_propagate(tmp_path, monkeypatch, error):
    sub = tmp_path / "sub"
    sub.mkdir()
    (tmp_path / "a").write_bytes(b"abc")
    original = os.scandir

    def scan(path):
        if Path(path) == sub:
            raise error("simulated directory race")
        return original(path)

    monkeypatch.setattr(MODULE.os, "scandir", scan)
    if error is FileNotFoundError:
        assert MODULE.sampled_size([tmp_path]) == 3
    else:
        with pytest.raises(PermissionError):
            MODULE.sampled_size([tmp_path])


def test_missing_campaign_root_propagates(tmp_path):
    with pytest.raises(FileNotFoundError):
        MODULE.sampled_size([tmp_path / "missing"])


def test_campaign_root_disappears_during_scan(tmp_path, monkeypatch):
    original = os.scandir

    def scan(path):
        if Path(path) == tmp_path:
            tmp_path.rmdir()
            raise FileNotFoundError("root disappeared")
        return original(path)

    monkeypatch.setattr(MODULE.os, "scandir", scan)
    with pytest.raises(FileNotFoundError):
        MODULE.sampled_size([tmp_path])


@pytest.mark.parametrize("error", [FileNotFoundError, PermissionError])
def test_error_during_directory_enumeration(tmp_path, monkeypatch, error):
    sub = tmp_path / "sub"
    sub.mkdir()
    original = os.scandir

    class InterruptedScan:
        def __enter__(self):
            return self

        def __iter__(self):
            return self

        def __next__(self):
            raise error("simulated enumeration race")

        def __exit__(self, *exc):
            return False

    def scan(path):
        if Path(path) == sub:
            return InterruptedScan()
        return original(path)

    monkeypatch.setattr(MODULE.os, "scandir", scan)
    if error is FileNotFoundError:
        assert MODULE.sampled_size([tmp_path]) == 0
    else:
        with pytest.raises(PermissionError):
            MODULE.sampled_size([tmp_path])
