"""Algebraic regressions for ordinary modal validation and direct refinement."""
from dataclasses import replace

import numpy as np
import pytest
from scipy.sparse import csr_matrix, diags, eye

from solveur.core.analyses import modal, modal_sparse_validation as sparse
from solveur.core.analyses.modal_options import ModalSolverOptions
from solveur.core.analyses.modal_residual_validation import (
    is_budget_limited_inconclusive,
    validate_modal_eigenpairs,
)
from solveur.core.analyses.rotating_input_validator import RotatingModalInputValidator
from solveur.core.errors import InputValidationError, NumericalConvergenceError
from solveur.core.model import FiniteElementModel
from solveur.core.solvers import linear
from solveur.core.solvers.exact_real_residual import real_residual_metrics


@pytest.mark.parametrize("dense", [False, True])
def test_shift_invert_target_uses_lambda_distance_even_on_arpack_fallback(monkeypatch, dense):
    # For target omega=10, 12 is closer in frequency than 7.8, but
    # |7.8**2 - 100| < |12**2 - 100|.
    values = np.array([1.0, 7.8**2, 12.0**2, 20.0**2])
    mass = diags([2., 3., 4., 5.], format="csr")
    stiffness = diags(values * mass.diagonal(), format="csr")
    calls = []

    def no_convergence(*args, **kwargs):
        calls.append((kwargs["sigma"], kwargs["which"]))
        raise modal.ArpackNoConvergence("forced", np.empty(0), np.empty((4, 0)))

    monkeypatch.setattr(modal, "eigsh", no_convergence)
    lam, phi, method = modal.ModalAnalysisSolver._solve_eigenproblem(
        stiffness, mass, 1, "eigsh", shift=100, which="SM", prefer_dense=dense,
    )
    assert method == "eigh"
    assert calls == ([] if dense else [(100, "LM")])
    np.testing.assert_allclose(lam, [7.8**2])
    np.testing.assert_allclose(stiffness @ phi, (mass @ phi) * lam)
    opts = ModalSolverOptions.from_parameters(
        dict(modal_shift_eigenvalue=100, arpack_which="SM"), method="eigsh", mode_count=1, system_size=4,
    )
    assert opts.to_dict(used_method="eigsh")["which"] == "LM"
    assert opts.to_dict(used_method=method)["which"] is None
    assert opts.to_dict(used_method=method)["requested_which"] == "SM"


@pytest.mark.parametrize("hz", [1e-250, 1e250, float("inf")])
def test_unrepresentable_spectral_target_is_refused(hz):
    with pytest.raises(InputValidationError, match="modal_shift_hz"):
        ModalSolverOptions.from_parameters(
            dict(modal_shift_hz=hz), method="eigsh", mode_count=1, system_size=4,
        )


@pytest.mark.parametrize("n,scale", [(129, 1.), (129, 1e-90), (3, 1.), (3, 1e-90),
                                     (3, 1e-290), (3, 1e290), (2, 300)])
def test_repeated_eigenvalue_requires_independent_columns(n, scale):
    dtype = np.int32 if n == 2 else np.float64
    mass = eye(n, format="csr", dtype=dtype)
    phi = np.eye(n, min(n, 3), dtype=dtype) * scale
    values = np.ones(phi.shape[1], dtype=dtype)
    for op in [mass, mass.tocsc()] + ([mass.toarray()] if n <= 3 else []):
        with np.errstate(all="raise"):
            independent = sparse.validate_modal_for_analysis(op, op, values, phi, 1e-7)
            repeated = phi.copy()
            repeated[:, 1] = repeated[:, 0]
            failed = sparse.validate_modal_for_analysis(op, op, values, repeated, 1e-7)
        assert independent.status == "PASS_CERTIFIED"
        assert failed.status == "FAIL"
        assert failed.reason == "mass_orthogonality_failed"
        assert not is_budget_limited_inconclusive(failed)


def test_mass_screen_handles_mixed_scales_and_nonfinite_products():
    # An index permutation is lossless. Adding duplicates could round away
    # a residual. Both CSR and CSC inputs must remain byte-for-byte intact.
    for fmt in ("csr", "csc"):
        op = csr_matrix([[2., 1.], [1., 2.]]).asformat(fmt)
        op.indices[:2] = [1, 0]
        op.data[:2] = [1., 2.]
        original = (op.indices.copy(), op.data.copy())
        vec = np.array([[1.], [1.]])
        for k, m, value in ((op, eye(2, format=fmt), 3.), (eye(2, format=fmt), op, 1. / 3.)):
            assert sparse.validate_modal_for_analysis(k, m, np.array([value]), vec, 1e-8).status == "PASS_CERTIFIED"
            assert sparse.validate_modal_for_analysis(k, m, np.array([2.]), vec, 1e-8).status == "FAIL"
        np.testing.assert_array_equal(op.indices, original[0])
        np.testing.assert_array_equal(op.data, original[1])
        op.indices[0] = 0
        refused = sparse.validate_modal_for_analysis(op, op, np.ones(1), vec, 1e-8)
        assert refused.status == "INCONCLUSIVE" and refused.reason == "unsupported_sparse_coefficients"
        assert not is_budget_limited_inconclusive(refused)

    phi = np.array([[1., 1.], [1., -1.]]) * [1e-200, 1e200]
    mass = eye(2, format="csr")
    assert sparse.validate_modal_for_analysis(mass, mass, np.ones(2), phi, 1e-7).status == "PASS_CERTIFIED"
    large = mass * np.finfo(float).max
    result = sparse.validate_modal_for_analysis(large, large, np.ones(2), phi, 1e-7)
    assert result.status == "INCONCLUSIVE"
    assert not is_budget_limited_inconclusive(result)
    phi[0, 0] = np.nan
    assert sparse.validate_modal_for_analysis(mass, mass, np.ones(2), phi, 1e-7).status == "INCONCLUSIVE"


@pytest.mark.parametrize("first", [2., 1.])
def test_timeout_keeps_completed_checks_and_never_waives_failure(monkeypatch, first):
    n = 129
    mass = eye(n, format="csr")
    # Expire just after both products and the first exact comparison.
    ticks = iter([0.] * (2 + 2 * n))
    monkeypatch.setattr(sparse, "monotonic", lambda: next(ticks, sparse.MAX_SECONDS + 1))
    result = sparse.validate_modal_for_analysis(mass, mass, np.array([first, 1.]), np.eye(n, 2), 1e-7)
    assert len(result.checks) == 1
    if first == 2:
        assert result.status == result.checks[0].status == "FAIL"
        assert result.checks[0].residual_ratio_squared == "1/4"
        assert result.to_dict()["interruption_reason"] == "sparse_time_budget"
        assert not is_budget_limited_inconclusive(result)
        inconsistent = replace(result, status="INCONCLUSIVE", reason="sparse_time_budget")
        assert not is_budget_limited_inconclusive(inconsistent)
    else:
        assert result.status == "INCONCLUSIVE"
        assert result.reason == "sparse_time_budget"
        assert is_budget_limited_inconclusive(result)


def test_failed_residual_dominates_invalid_legacy_diagnostic():
    result = validate_modal_eigenpairs(
        np.eye(2), np.eye(2), np.array([2., 1.]), np.eye(2), 1e-7, legacy_residuals=[np.nan, 0.],
    )
    assert result.status == "FAIL"


def test_original_budget_fallback_requires_the_whole_basis_to_fit():
    mass = eye(65, format="csr")
    phi = np.eye(65)
    result = sparse.validate_modal_for_analysis(mass, mass, np.ones(65), phi, 1e-7)
    assert result.status == "PASS_CERTIFIED"
    assert result.operation_count == 50895
    assert result.to_dict()["max_eigenpairs"] == 128
    assert result.to_dict()["spectral_completeness"] == "NOT_VERIFIED"
    phi[:, 1] = phi[:, 0]
    assert sparse.validate_modal_for_analysis(mass, mass, np.ones(65), phi, 1e-7).status == "FAIL"
    mass = eye(80, format="csr")
    refused = sparse.validate_modal_for_analysis(mass, mass, np.ones(80), np.eye(80), 1e-7)
    assert refused.status == "INCONCLUSIVE"
    assert refused.to_dict()["max_eigenpairs"] == 64
    assert not refused.checks


@pytest.mark.parametrize("control", [{"_exact_direct_refinement": True},
                                     {"experimental_direct_refinement_steps": 1}])
def test_exact_defect_corrects_a_zero_raw_residual(monkeypatch, control):
    matrix = csr_matrix([[3694326033., -4497440388.], [0.9163480195381779, 0.4809104283000786]])
    rhs = np.array([0., 36.71868439797079])
    # Freeze the observed SuperLU candidate independently of platform pivoting.
    initial = np.nextafter(np.array([28., 23.]), np.inf)
    np.testing.assert_array_equal(matrix @ initial, rhs)
    accepted, _, ratio, defect = real_residual_metrics(matrix, rhs, initial, 1e-8)
    assert not accepted and ratio == pytest.approx(7.770527189169155e-8, abs=1e-20)
    solve = linear.spsolve

    def first_candidate(system, vector):
        if vector is rhs:
            return initial.copy()
        np.testing.assert_array_equal(vector, defect)
        return solve(system, vector)

    monkeypatch.setattr(linear, "spsolve", first_candidate)
    solver = linear.LinearSystemSolver()
    parameters = {"residual_failure_tolerance": 1e-8}
    with pytest.raises(NumericalConvergenceError):
        solver.solve(matrix, rhs, method="direct", parameters=parameters)
    x, info = solver.solve(matrix, rhs, method="direct", parameters={**parameters, **control})
    np.testing.assert_array_equal(x, [28., 23.])
    assert info.direct_refinement_iterations == 1
    assert info.relative_residual_norm < 1e-15
    monkeypatch.setattr(linear, "spsolve", lambda system, vector: initial if vector is rhs else np.zeros(2))
    with pytest.raises(NumericalConvergenceError):
        solver.solve(matrix, rhs, method="direct", parameters={**parameters, **control})


def test_rotor_requires_equal_positive_finite_effective_shear_factors():
    section = dict(type="beam_isotropic", E=210e9, nu=0.3, density=7800,
                   A=0.01, Iy=2e-6, Iz=2e-6, J=4e-6)
    model = FiniteElementModel.from_raw(
        nodes=[[0, 0, 0], [2, 0, 0]], materials={"m": section},
        elements=[dict(type="BEAM2", nodes=[0, 1], material="m")],
    )
    validate = RotatingModalInputValidator._validate_materials
    validate(model)
    section.update(kappa_y=0.7)
    with pytest.raises(InputValidationError, match="kappa_y"):
        validate(model)
    section.update(kappa_z=0.7)
    validate(model)
    for bad in (0.9, 0., -1., np.nan, np.inf, "0.7", True):
        section["kappa_z"] = bad
        with pytest.raises(InputValidationError):
            validate(model)
