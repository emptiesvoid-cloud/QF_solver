"""Contract tests for the structural TET10 Code_Aster dynamic deck."""

from __future__ import annotations

import numpy as np

from solveur.api import solve_model
from solveur.core.errors import ModalResidualValidationError
from solveur.verification.code_aster_tet10_dynamic import (
    CodeAsterTet10DynamicsCampaign,
    _modal_analysis,
    _pulse_table,
    code_aster_tet10_dynamic_comm,
    code_aster_tet10_mesh,
)


def test_tet10_dynamic_mesh_preserves_quadratic_connectivity_and_node_groups(tmp_path) -> None:
    campaign = CodeAsterTet10DynamicsCampaign(tmp_path, mesh_size=0.80)
    model, root, tip = campaign._model(0.80, _modal_analysis())
    text = code_aster_tet10_mesh(model.nodes, model.elements, root, tip)

    assert set(element.type for element in model.elements) == {"TET10"}
    assert all(len(element.nodes) == 10 for element in model.elements)
    assert "TETRA10" in text
    assert "GROUP_NO\nROOT" in text
    assert "GROUP_NO\nTIP" in text


def test_tet10_dynamic_deck_uses_3d_mass_modal_newmark_and_harmonic(tmp_path) -> None:
    campaign = CodeAsterTet10DynamicsCampaign(tmp_path, mesh_size=0.80)
    _, _, tip = campaign._model(0.80, _modal_analysis())
    text = code_aster_tet10_dynamic_comm(tip, _pulse_table(0.001, 8), [1.0, 2.0])

    assert 'MODELISATION="3D"' in text
    assert 'OPTION="MASS_MECA"' in text
    assert "CALC_MODES" in text
    assert 'SCHEMA="NEWMARK", BETA=0.25, GAMMA=0.5' in text
    assert 'TYPE_CALCUL="HARM"' in text
    assert text.count('FZ=') == len(tip)


def test_tet10_dynamic_qf_modal_model_is_structural_and_finite(tmp_path) -> None:
    campaign = CodeAsterTet10DynamicsCampaign(tmp_path, mesh_size=0.80)
    model, root, tip = campaign._model(0.80, _modal_analysis())
    # This witness checks the computed spectrum. An explicit refusal must
    # retain the spectrum without certifying it or hiding a failed check.
    try:
        result = solve_model(model, enforce_policy=False)
    except ModalResidualValidationError as error:
        assert error.validation_status == "INCONCLUSIVE"
        diagnostics = error.diagnostics
        assert diagnostics["status"] == "INCONCLUSIVE"
        assert diagnostics["reason"] in {"dimension_budget", "sparse_time_budget"}
        candidate = error.computed_result
        assert isinstance(candidate, dict) and candidate["status"] == "INCONCLUSIVE"
        assert candidate["analysis"] == "modal"
        assert candidate["solver"]["modal_residual_validation"] == diagnostics
        if diagnostics["reason"] == "sparse_time_budget":
            assert diagnostics["max_seconds"] == 5.0
            assert candidate["solver"]["modal_use_policy"] == "CERTIFIED_ONLY"
            assert all(check["status"] == "PASS_CERTIFIED" for check in diagnostics["checks"])
        else:
            assert diagnostics["checks"] == []
        eigenvalues = candidate["eigenvalues"]
        frequencies = candidate["frequencies_hz"]
    else:
        assert result.status == "PASS"
        assert result.solver["modal_residual_validation"]["status"] == "PASS_CERTIFIED"
        eigenvalues = result.eigenvalues
        frequencies = result.frequencies_hz

    assert len(eigenvalues) == len(frequencies) == 6
    assert np.all(np.isfinite(eigenvalues)) and np.all(eigenvalues > 0.0)
    np.testing.assert_allclose(frequencies, np.sqrt(eigenvalues) / (2 * np.pi))

    assert model.node_count > 100
    assert len(model.elements) > 20
    assert len(root) > 3 and len(tip) > 3
    assert np.all(np.isfinite(frequencies))
    assert frequencies[0] > 0.0
