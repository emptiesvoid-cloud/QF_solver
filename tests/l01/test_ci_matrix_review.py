"""Synthetic independent review checks; no FEM or solver import."""
import copy
import importlib.util
import json
import math
from pathlib import Path
import sys

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import l01_ci_matrix_review as review  # noqa: E402


def test_cross_platform_doublet_compares_subspaces_not_bases():
    q = 1 / math.sqrt(review.MASS)
    def mode(vector, eigenvalue):
        return {"eigenvalue": eigenvalue, "frequency_hz": math.sqrt(eigenvalue) / (2 * math.pi),
                "shape": [{"node": 1, "dofs": dict(zip(("UX", "UY", "UZ"), vector))}]}
    doublet, axial = review.MU / (6 * review.MASS), review.K / review.MASS
    primary = {"status": "PASS", "modes": [mode([0, q, 0], doublet), mode([0, 0, q], doublet),
                                           mode([q, 0, 0], axial)]}
    rotated = copy.deepcopy(primary)
    q45 = q / math.sqrt(2)
    rotated["modes"][:2] = [mode([0, q45, q45], doublet), mode([0, -q45, q45], doublet)]
    reference = review.features("tet4_modal_three", primary)
    observed = review.features("tet4_modal_three", rotated)
    assert max(review.differences(reference, observed).values()) < review.LIMIT
    rotated["modes"][0]["shape"][0]["dofs"]["UX"] = q / 10
    with pytest.raises(ValueError, match="cross-platform"):
        review.differences(reference, review.features("tet4_modal_three", rotated))
    rotated["modes"][0]["eigenvalue"] = float("nan")
    with pytest.raises(ValueError, match="non-finite"):
        review.features("tet4_modal_three", rotated)


def test_review_rejects_missing_hidden_output(tmp_path):
    primary = tmp_path / "primary"
    primary.mkdir()
    hidden = primary / ".state.npz.tmp.npz"
    hidden.write_bytes(b"synthetic temporary checkpoint")
    (tmp_path / "receipt.json").write_text("{}", encoding="utf-8")
    expected = {"primary/.state.npz.tmp.npz": review.registration.sha(hidden)}
    review.verify_output_hashes(tmp_path, expected)
    hidden.unlink()
    with pytest.raises(ValueError, match="output or log hash differs"):
        review.verify_output_hashes(tmp_path, expected)


def test_independent_restart_recalculates_and_rejects_bad_primary(tmp_path):
    spec = importlib.util.spec_from_file_location("l01_synthetic_restart", ROOT / "tests/l01/test_compare_restart.py")
    assert spec is not None and spec.loader is not None
    synthetic = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(synthetic)
    full, resumed, checkpoint = synthetic.consistent()
    checkpoint_path = tmp_path / "state.npz"
    np.savez(checkpoint_path, metadata_json=json.dumps(checkpoint["metadata"]),
             **{name: checkpoint[name] for name in ("displacement", "velocity", "acceleration")})
    report = {"checkpoint_sha256": review.registration.sha(checkpoint_path), "restart_step": 8,
              "interruption_process_ids": [123], "interrupted_exit_code": 15}
    (tmp_path / "restart-comparison.json").write_text(json.dumps(report), encoding="utf-8")
    (tmp_path / "continuous-result.json").write_text(json.dumps(full), encoding="utf-8")
    resumed_path = tmp_path / "resumed-result.json"
    resumed_path.write_text(json.dumps(resumed), encoding="utf-8")
    assert review.independent_restart(tmp_path)["compared_steps"] == 992
    resumed["solver"]["time_history"][0]["probes"]["vertex_ux"]["velocity"] = float("nan")
    resumed_path.write_text(json.dumps(resumed), encoding="utf-8")
    with pytest.raises(ValueError, match="non-finite"):
        review.independent_restart(tmp_path)
    resumed["solver"]["time_history"][0]["probes"]["vertex_ux"]["velocity"] = 0.0
    resumed["solver"]["time_history"][0]["time"] += 1
    resumed_path.write_text(json.dumps(resumed), encoding="utf-8")
    with pytest.raises(ValueError, match="mistimed"):
        review.independent_restart(tmp_path)
