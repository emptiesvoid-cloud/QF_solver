"""Targeted unit coverage for the opt-in Navier modal residual witness."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest
from scipy.sparse import csr_matrix, eye

from solveur.compatibility import preflight_model
from solveur.core.analyses import navier_modal_exact as navier
from solveur.core.analyses.bounded_modal_exact import ResidualLimits
from solveur.core.errors import InputValidationError
from solveur.io.json_reader import JsonModelReader
from solveur.verification.traceability import model_traceability_summary


MODEL_PATH = (
    Path(__file__).resolve().parents[2]
    / "research"
    / "navier_guard_030"
    / "model-optin.json"
)


def _witness(monkeypatch, eigenvalues=None):
    values = np.asarray(
        [4.0, 9.0, 16.0, 25.0, 36.0, 49.0] if eigenvalues is None else eigenvalues,
        dtype=np.float64,
    )
    stiffness = csr_matrix(np.diag(values))
    mass = eye(values.size, format="csr", dtype=np.float64)
    vectors = np.eye(values.size, dtype=np.float64)
    limits = ResidualLimits(
        scope=navier.SCOPE,
        tolerance=navier.COMPARATIVE_TOLERANCE,
        dimension=values.size,
        pairs=values.size,
        terms=2 * values.size,
        operations=1000,
        bits=1024,
        seconds=2.0,
        estimated_bytes=2 * 1024**2,
        row_work=8,
    )
    monkeypatch.setattr(navier, "LIMITS", limits)
    monkeypatch.setattr(
        navier,
        "OPERATOR_SHA256",
        (navier._canonical_csr_digest(stiffness), navier._canonical_csr_digest(mass)),
    )
    return stiffness, mass, values, vectors


def _validate(stiffness, mass, values, vectors):
    return navier.validate_witness(
        stiffness,
        mass,
        values,
        vectors,
        method="eigh",
        iterations=0,
        tolerance=navier.NATIVE_TOLERANCE,
    )


def test_six_supplied_pairs_certify_with_both_tolerances_reported(monkeypatch) -> None:
    stiffness, mass, values, vectors = _witness(monkeypatch)

    result = _validate(stiffness, mass, values, vectors)

    metadata = result.to_dict()
    assert result.status == "PASS_CERTIFIED"
    assert len(result.checks) == 6
    assert metadata["configured_native_tolerance"] == 1e-6
    assert metadata["certified_comparative_tolerance"] == 1e-7
    assert metadata["tolerance"] == 1e-7


def test_pair_perturbation_between_thresholds_fails_at_comparative_limit(monkeypatch) -> None:
    stiffness, mass, values, vectors = _witness(monkeypatch)
    values[0] *= 1.0 + 5.0e-7

    result = _validate(stiffness, mass, values, vectors)

    assert result.status == "FAIL"
    assert result.checks[0].status == "FAIL"
    assert result.reason == "one_or_more_represented_residuals_fail"


def test_eigenvector_sign_and_scale_are_recomputed_and_preserve_pass(monkeypatch) -> None:
    stiffness, mass, values, vectors = _witness(monkeypatch)
    vectors[:, 0] *= -3.0
    vectors[:, 4] *= 0.125

    result = _validate(stiffness, mass, values, vectors)

    assert result.status == "PASS_CERTIFIED"
    assert len(result.checks) == 6


def test_non_decreasing_order_allows_the_historical_doublet(monkeypatch) -> None:
    values = [4.0, 9.0, 9.0, 16.0, 36.0, 49.0]
    stiffness, mass, values, vectors = _witness(monkeypatch, values)

    result = _validate(stiffness, mass, values, vectors)

    assert result.status == "PASS_CERTIFIED"
    assert values[1] == values[2]


@pytest.mark.parametrize("pair", [(0, 1), (2, 3)])
def test_contract_requires_first_and_third_groups_to_be_strictly_ordered(monkeypatch, pair) -> None:
    stiffness, mass, values, vectors = _witness(monkeypatch)
    values[pair[1]] = values[pair[0]]

    result = _validate(stiffness, mass, values, vectors)

    assert result.status == "INCONCLUSIVE"
    assert result.reason == "witness_pair_order"


def test_missing_or_reordered_pair_set_is_refused(monkeypatch) -> None:
    stiffness, mass, values, vectors = _witness(monkeypatch)
    missing = _validate(stiffness, mass, values[:-1], vectors[:, :-1])
    reordered_values = values.copy()
    reordered_vectors = vectors.copy()
    reordered_values[[0, 1]] = reordered_values[[1, 0]]
    reordered_vectors[:, [0, 1]] = reordered_vectors[:, [1, 0]]
    reordered = _validate(stiffness, mass, reordered_values, reordered_vectors)

    assert missing.status == "INCONCLUSIVE"
    assert missing.reason == "witness_pair_coverage"
    assert reordered.status == "INCONCLUSIVE"
    assert reordered.reason == "witness_pair_order"


def test_operator_change_and_dimension_budget_fail_closed(monkeypatch) -> None:
    stiffness, mass, values, vectors = _witness(monkeypatch)
    changed = stiffness.copy()
    changed.data[0] += 1.0
    wrong_operator = _validate(changed, mass, values, vectors)

    small_limits = ResidualLimits(
        scope=navier.SCOPE,
        tolerance=navier.COMPARATIVE_TOLERANCE,
        dimension=5,
        pairs=6,
        terms=12,
        operations=1000,
        bits=1024,
        seconds=2.0,
        estimated_bytes=2 * 1024**2,
        row_work=8,
    )
    monkeypatch.setattr(navier, "LIMITS", small_limits)
    over_dimension = _validate(stiffness, mass, values, vectors)

    assert wrong_operator.status == "INCONCLUSIVE"
    assert wrong_operator.reason == "witness_operator_identity"
    assert over_dimension.status == "INCONCLUSIVE"
    assert over_dimension.reason == "witness_size_budget"


def test_budget_time_stop_is_reported_as_inconclusive(monkeypatch) -> None:
    stiffness, mass, values, vectors = _witness(monkeypatch)
    monkeypatch.setattr(navier, "LIMITS", ResidualLimits(
        scope=navier.SCOPE,
        tolerance=navier.COMPARATIVE_TOLERANCE,
        dimension=6,
        pairs=6,
        terms=12,
        operations=1000,
        bits=1024,
        seconds=0.0,
        estimated_bytes=2 * 1024**2,
        row_work=8,
    ))

    result = _validate(stiffness, mass, values, vectors)

    assert result.status == "INCONCLUSIVE"
    assert result.reason == "witness_time_budget"


def test_guard_path_does_not_densify_sparse_operators(monkeypatch) -> None:
    stiffness, mass, values, vectors = _witness(monkeypatch)

    def forbidden(*_args, **_kwargs):
        raise AssertionError("the Navier guard must not densify its sparse operators")

    monkeypatch.setattr(csr_matrix, "toarray", forbidden)
    result = _validate(stiffness, mass, values, vectors)

    assert result.status == "PASS_CERTIFIED"


def test_model_opt_in_is_exact_and_default_scope_is_unchanged() -> None:
    model = JsonModelReader().read(MODEL_PATH)
    assert navier.witness_requested(model) is True
    opt_in_report = preflight_model(model)
    assert opt_in_report.status == "SUPPORTED_ROUTE"
    assert opt_in_report.qualified_scope == navier.SCOPE
    assert model_traceability_summary(model) == {
        "status": "PASS",
        "scope": navier.SCOPE,
        "scope_status": "QUALIFIED_BOUNDED",
    }

    model.analysis.parameters.pop(navier.OPTION)
    assert navier.witness_requested(model) is False
    default_report = preflight_model(model)

    assert default_report.status == "EXPERIMENTAL_ROUTE"
    assert default_report.qualified_scope is None


@pytest.mark.parametrize("mutation", ["model", "option_type"])
def test_mismatched_opt_in_is_refused_in_compatibility_preflight(mutation) -> None:
    model = JsonModelReader().read(MODEL_PATH)
    if mutation == "model":
        model.nodes[0, 0] += 1.0e-4
    else:
        model.analysis.parameters[navier.OPTION] = "true"

    report = preflight_model(model)

    assert report.status == "UNSUPPORTED_ROUTE"
    assert report.results[0].reason == "NAVIER_MODAL_EXACT_SCOPE"
    with pytest.raises(InputValidationError, match=navier.OPTION):
        navier.witness_requested(model)
