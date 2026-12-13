from __future__ import annotations

import hashlib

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
