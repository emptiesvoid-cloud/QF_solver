from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from scripts.j5c_modal_postprocess import _validate_inputs, run_campaign


def test_archived_input_hash_mismatch_is_rejected(tmp_path):
    payload = tmp_path / "input.npz"
    payload.write_bytes(b"changed")
    contract = {"copied_inputs": {"files_sha256": {"input.npz": hashlib.sha256(b"original").hexdigest()}}}
    with pytest.raises(ValueError, match="SHA-256 mismatch"):
        _validate_inputs(contract, tmp_path)


def test_output_directory_must_be_new_and_separate_from_inputs(tmp_path):
    inputs = tmp_path / "inputs"
    inputs.mkdir()
    with pytest.raises(ValueError, match="separate"):
        run_campaign(inputs, inputs / "results")
    existing = tmp_path / "existing"
    existing.mkdir()
    with pytest.raises(FileExistsError):
        run_campaign(inputs, existing)


def test_historical_contract_git_blob_reconstructs_frozen_pre_run_bytes():
    root = Path(__file__).resolve().parents[2] / "research/j5c/contracts"
    raw = (root / "independent_modal_postprocess.json").read_bytes()
    manifest = json.loads((root / "execution_manifest.json").read_bytes())
    assert hashlib.sha256(raw).hexdigest() == "f0b2024a4a13504ed0aaa290c2f8df2657bb61a5f5b22a5176e9cc660bddabdb"
    windows_bytes = raw.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")
    assert hashlib.sha256(windows_bytes).hexdigest() == manifest["pre_run_contract_sha256"]
