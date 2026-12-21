"""Bounded archive-reader refusals; these tests never execute a solver."""

import hashlib
import json
from pathlib import Path
from unittest.mock import patch

import numpy as np
import pytest

from qf_solver.archive_tools import f36_prefix, j10_geometry, j34c_archive


def test_packaged_readers_match_reviewed_sources_except_namespace_imports():
    root = Path(__file__).resolve().parents[2]
    copied = root / "src/qf_solver/archive_tools"
    cases = (
        ("research/j10_hex8/plot_distortion_section.py", "j10_geometry.py"),
        ("research/f36_archive/inspect_prefix.py", "f36_prefix.py"),
        ("research/j33/inspect_saved_archive.py", "j34c_archive.py"),
        ("research/j33/archive_consumer.py", "archive_consumer.py"),
        ("research/j33/checker_archive.py", "checker_archive.py"),
        ("research/j33/restart_schema.py", "restart_schema.py"),
        ("research/j33/archive_cases.json", "archive_cases.json"),
    )
    for source, target in cases:
        original = (root / source).read_text(encoding="utf-8").replace("from research.j33.", "from .")
        assert (copied / target).read_text(encoding="utf-8") == original


def test_j10_renders_a_synthetic_archive_with_exact_matched_hashes(tmp_path):
    state = tmp_path / "state.npz"
    coordinates = np.zeros((45, 3))
    coordinates[:4] = [[0, 0.5, 0], [1, 0.5, 0], [1, 0.5, 1], [0, 0.5, 1]]
    np.savez(state, connectivity_hex8=np.tile(np.arange(8), (16, 1)),
             **{f"coordinates_alpha_{i}": coordinates for i in range(4)})
    state_sha = hashlib.sha256(state.read_bytes()).hexdigest()
    result = tmp_path / "result.json"
    result.write_text(json.dumps({"state_npz": {"sha256": state_sha},
                                  "levels": [{"alpha": i / 20} for i in range(4)]}), encoding="utf-8")
    with patch.multiple(j10_geometry, STATE_SHA256=state_sha,
                        RESULT_SHA256=hashlib.sha256(result.read_bytes()).hexdigest()):
        output = j10_geometry.create_figure(result, state, tmp_path / "out")
    assert (tmp_path / "out" / output["output_figure"]).read_bytes().startswith(b"\x89PNG\r\n\x1a\n")
    assert output["vertical_display_scale"] == 200


def test_f36_reads_synthetic_accepted_checkpoint():
    from test_f36_archive_prefix import make_checkpoint

    metadata, positions = f36_prefix._checkpoint(make_checkpoint("ACCEPTED"), 62, 62 / 6)
    assert metadata["completed_step"] == 62
    assert positions.shape == (10731,)


def test_j10_rejects_an_unrecognized_archive_before_creating_output(tmp_path):
    source = tmp_path / "result.json"
    source.write_bytes(b"{}")
    out = tmp_path / "out"
    with pytest.raises(ValueError, match="authenticated J10 archive"):
        j10_geometry.create_figure(source, tmp_path / "state.npz", out)
    assert not out.exists()


def test_f36_rejects_tampered_file(tmp_path):
    source = tmp_path / "state.npz"
    source.write_bytes(b"tampered")
    with pytest.raises(ValueError, match="SHA-256 mismatch"):
        f36_prefix._verified_bytes(source, hashlib.sha256(b"original").hexdigest())


def test_j34c_preserves_status_and_rejects_wrong_archive_layout(tmp_path):
    assert set(j34c_archive.CASES) == {"J33S-002", "J33U-003", "J33V-001"}
    assert "PYTEST_FAILED" in j34c_archive.CASES["J33U-003"]["official_status"]
    assert "RESULT_ARCHIVE_INCOMPLETE" in j34c_archive.CASES["J33V-001"]["official_status"]
    (tmp_path / "summary.json").write_bytes(b"{}")
    with pytest.raises(ValueError, match="historical"):
        j34c_archive._check_archive_layout(tmp_path, expected_count=2, expected_size=4)
