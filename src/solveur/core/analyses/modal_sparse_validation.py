"""Sparse, bounded modal checks for the ordinary modal analysis route.

The exact residual check covers represented coefficients. The mass factorization
and orthogonality checks are numerical screens. Neither proves spectral
completeness or bounds errors in the continuum model.
"""
from __future__ import annotations

from dataclasses import replace
from fractions import Fraction
from time import monotonic

import numpy as np
from scipy.sparse import csc_matrix, csr_matrix, diags, isspmatrix_csc, isspmatrix_csr
from scipy.sparse.linalg import splu

from solveur.core.analyses.modal_residual_validation import (
    ModalEigenpairValidation, ModalResidualCheck, _check_fraction, _fraction,
    _Refuse, _modal_eigenpair_preflight, validate_modal_eigenpairs,
)

MAX_DIMENSION = 4096
MAX_PAIRS = 64
MAX_TERMS = 100_000
MAX_OPERATIONS = 2_000_000
MAX_SECONDS = 5.0


def sparse_route_available(stiffness: object, mass: object) -> bool:
    return all(isspmatrix_csr(a) or isspmatrix_csc(a) for a in (stiffness, mass))


def _maximum(matrix: csr_matrix | csc_matrix) -> float:
    return float(np.max(np.abs(matrix.data), initial=0.0))


def _screen_operators(k: csr_matrix, m: csr_matrix, n: int) -> str | None:
    for label, a in (("stiffness", k), ("mass", m)):
        if not np.all(np.isfinite(a.data)):
            return f"nonfinite_{label}"
        scale = _maximum(a)
        if scale == 0:
            return f"zero_{label}"
        if _maximum(a - a.T) > 64 * np.finfo(float).eps * scale:
            return f"nonsymmetric_{label}"
    diagonal = m.diagonal()
    if np.any(diagonal <= 0):
        return "nonpositive_mass_diagonal"
    scaling = diags(1.0 / np.sqrt(diagonal))
    scaled = (scaling @ m @ scaling).tocsc()
    if not np.all(np.isfinite(scaled.data)):
        return "nonfinite_scaled_mass"
    try:
        # With identical row/column permutations, U = D L^T is the
        # numerical LDL^T representation of this symmetric matrix.
        factor = splu(scaled, permc_spec="MMD_AT_PLUS_A", diag_pivot_thresh=0.0,
                      options={"SymmetricMode": True})
        if not np.array_equal(factor.perm_r, factor.perm_c):
            return "mass_pivoting_inconclusive"
        pivots = factor.U.diagonal()
        floor = 64 * np.finfo(float).eps * max(n, 1) * max(_maximum(scaled), 1.0)
        if not np.all(np.isfinite(pivots)) or np.any(pivots <= floor):
            return "mass_not_numerically_positive_definite"
        discrepancy = factor.U - diags(pivots) @ factor.L.T
        if not np.all(np.isfinite(discrepancy.data)):
            return "mass_ldlt_screen_inconclusive"
        if _maximum(discrepancy) > 256 * np.finfo(float).eps * max(n, 1) * max(_maximum(factor.U), 1.0):
            return "mass_ldlt_screen_inconclusive"
    except (RuntimeError, ValueError, FloatingPointError):
        return "mass_factorization_inconclusive"
    return None


def _screen_pairs(mass: object, values: np.ndarray, vectors: np.ndarray) -> str | None:
    if np.any(values < 0):
        return "negative_eigenvalue"
    if np.any(values == 0):
        return "rigid_mode_requires_separate_classification"
    # Remove arbitrary column scales before products. Keep the original
    # coefficients and vectors untouched for exact rational residuals.
    columns = np.asarray(vectors, dtype=np.float64)
    scales = np.max(np.abs(columns), axis=0)
    if np.any(scales == 0):
        return "nonpositive_modal_mass"
    columns = columns / scales
    gram = columns.T @ (mass @ columns)
    if not np.all(np.isfinite(gram)):
        return "nonfinite_modal_gram"
    diagonal = np.diag(gram)
    if np.any(diagonal <= 0):
        return "nonpositive_modal_mass"
    norms = np.sqrt(diagonal)
    correlation = gram / norms[:, None] / norms[None, :]
    if not np.all(np.isfinite(correlation)):
        return "nonfinite_modal_correlation"
    tolerance = max(1e-10, 256 * np.finfo(float).eps * vectors.shape[0])
    if np.max(np.abs(correlation - np.eye(values.size)), initial=0.) > tolerance:
        return "mass_orthogonality_failed"
    return None


def _numerical_screen(
    k: object, m: object, values: np.ndarray, vectors: np.ndarray, operations: int,
) -> ModalEigenpairValidation | None:
    # Promote before subtraction, sparse matvecs and the Gram product.
    with np.errstate(over="ignore", invalid="ignore", divide="ignore", under="ignore"):
        k64 = csr_matrix(k, dtype=np.float64)
        m64 = csr_matrix(m, dtype=np.float64)
        reason = _screen_operators(k64, m64, vectors.shape[0])
        if reason is None:
            reason = _screen_pairs(m64, values, vectors)
    if reason is None:
        return None
    status = "FAIL" if reason in {"negative_eigenvalue", "mass_orthogonality_failed",
                                  "nonsymmetric_stiffness", "nonsymmetric_mass",
                                  "nonpositive_modal_mass", "nonpositive_mass_diagonal"} else "INCONCLUSIVE"
    return ModalEigenpairValidation(status, reason, (), operations)


def _validate_modal_for_analysis(
    stiffness: object, mass: object, eigenvalues: object, eigenvectors: object,
    tolerance: object, *, legacy_residuals: object | None = None,
) -> ModalEigenpairValidation:
    """Validate available pairs without claiming that lower modes are complete."""
    if not isinstance(eigenvalues, np.ndarray) or not isinstance(eigenvectors, np.ndarray):
        return ModalEigenpairValidation("INCONCLUSIVE", "unsupported_eigenpair_container", ())
    v, p = eigenvalues, eigenvectors
    if (v.ndim != 1 or p.ndim != 2 or p.shape[1] != v.size or not v.size
            or p.dtype.kind not in "fiu" or v.dtype.kind not in "fiu"
            or p.dtype.itemsize > 8 or v.dtype.itemsize > 8):
        return ModalEigenpairValidation("INCONCLUSIVE", "invalid_eigenpair_data", ())
    n, count = p.shape
    if n <= 0 or n > MAX_DIMENSION or count > MAX_PAIRS:
        return ModalEigenpairValidation("INCONCLUSIVE", "sparse_dimension_budget", ())
    if not np.all(np.isfinite(v)) or not np.all(np.isfinite(p)):
        return ModalEigenpairValidation("INCONCLUSIVE", "invalid_eigenpair_data", ())
    if legacy_residuals is not None:
        if isinstance(legacy_residuals, np.ndarray):
            if legacy_residuals.shape != v.shape or legacy_residuals.dtype.kind not in "fiu" or legacy_residuals.dtype.itemsize > 8:
                return ModalEigenpairValidation("INCONCLUSIVE", "invalid_legacy_diagnostic", ())
        elif isinstance(legacy_residuals, (list, tuple)):
            if len(legacy_residuals) != v.size or any(isinstance(x, (bool, np.bool_)) or not isinstance(x, (int, float, np.integer, np.floating)) for x in legacy_residuals):
                return ModalEigenpairValidation("INCONCLUSIVE", "invalid_legacy_diagnostic", ())
        else:
            return ModalEigenpairValidation("INCONCLUSIVE", "invalid_legacy_diagnostic", ())
        try:
            if not np.all(np.isfinite(np.asarray(legacy_residuals, dtype=float))):
                return ModalEigenpairValidation("INCONCLUSIVE", "nonfinite_legacy_diagnostic", ())
        except (ValueError, TypeError, OverflowError):
            return ModalEigenpairValidation("INCONCLUSIVE", "invalid_legacy_diagnostic", ())
    k, m = stiffness, mass
    if k.shape != (n, n) or m.shape != (n, n):
        return ModalEigenpairValidation("INCONCLUSIVE", "matrix_shape", ())
    terms = int(k.nnz + m.nnz)
    operations = count * (2 * terms + 8 * n + 3)
    if terms > MAX_TERMS or operations > MAX_OPERATIONS:
        return ModalEigenpairValidation("INCONCLUSIVE", "sparse_work_budget", (), operations)
    if any(a.dtype.kind not in "fiu" or a.dtype.itemsize > 8 for a in (k, m)):
        return ModalEigenpairValidation("INCONCLUSIVE", "unsupported_sparse_coefficients", (), operations)
    # Sparse Schur products can permute indices. Sort private copies only
    # after bounding the work. Never add duplicate floating-point entries.
    # A caller may have changed the index arrays since SciPy cached its
    # format flags. Recompute on copies of the actual compressed arrays.
    k, m = k.copy(), m.copy()
    k.sort_indices()
    m.sort_indices()
    if not k.has_canonical_format or not m.has_canonical_format:
        return ModalEigenpairValidation("INCONCLUSIVE", "unsupported_sparse_coefficients", (), operations)
    k, m = k.tocsr(), m.tocsr()
    rejection = _numerical_screen(k, m, v, p, operations)
    if rejection is not None:
        return rejection
    if n <= 128:
        # Keep the existing exact checker and its historical limits.
        prior = validate_modal_eigenpairs(k, m, v, p, tolerance, legacy_residuals=legacy_residuals)
        if prior.status != "INCONCLUSIVE":
            return prior
        # Sparse inputs may exceed the old stored-term limit even at small n.
        if prior.reason not in {"aggregate_work_budget", "combined_stored_term_budget",
                                "estimated_memory_budget"}:
            return prior
    deadline = monotonic() + MAX_SECONDS
    seen = [0]
    checks = []
    try:
        tol = _fraction(tolerance, seen_bits=seen)
        if tol <= 0:
            raise ValueError("invalid_tolerance")
        for value, vector in zip(v, p.T, strict=True):
            if monotonic() >= deadline:
                raise TimeoutError("sparse_time_budget")
            lam = _fraction(value, seen_bits=seen)
            x = [_fraction(a, seen_bits=seen) for a in vector]
            if not any(x):
                raise ValueError("zero_vector")
            def product(a):
                result = []
                for i in range(n):
                    if monotonic() >= deadline:
                        raise TimeoutError("sparse_time_budget")
                    acc = Fraction(0)
                    for j in range(a.indptr[i], a.indptr[i+1]):
                        term = _fraction(a.data[j], seen_bits=seen) * x[a.indices[j]]
                        acc = _check_fraction(acc + term, seen_bits=seen)
                    result.append(acc)
                return result
            kx, mx = product(k), product(m)
            residual2 = reference_k = reference_m = Fraction(0)
            for a, b in zip(kx, mx, strict=True):
                b = _check_fraction(lam * b, seen_bits=seen)
                residual2 = _check_fraction(residual2 + (a-b)**2, seen_bits=seen)
                reference_k = _check_fraction(reference_k + a*a, seen_bits=seen)
                reference_m = _check_fraction(reference_m + b*b, seen_bits=seen)
            reference = max(reference_k, reference_m)
            if not reference:
                raise ValueError("zero_reference")
            ratio = _check_fraction(residual2 / reference, seen_bits=seen)
            passed = residual2 <= tol*tol*reference
            checks.append(ModalResidualCheck(
                "PASS_CERTIFIED" if passed else "FAIL",
                "exact_represented_input_comparison" if passed else "exact_represented_input_residual_exceeds_tolerance",
                n, terms, 2 * terms + 8*n + 3, seen[0],
                f"{ratio.numerator}/{ratio.denominator}",
            ))
            if monotonic() >= deadline:
                raise TimeoutError("sparse_time_budget")
    except (ArithmeticError, ValueError, TimeoutError, MemoryError, _Refuse) as exc:
        reason = str(exc) or type(exc).__name__
        if any(c.status == "FAIL" for c in checks):
            return ModalEigenpairValidation(
                "FAIL", "one_or_more_represented_residuals_fail", tuple(checks), operations,
                interruption_reason=reason,
            )
        return ModalEigenpairValidation("INCONCLUSIVE", reason, tuple(checks), operations)
    if any(c.status == "FAIL" for c in checks):
        return ModalEigenpairValidation("FAIL", "one_or_more_represented_residuals_fail", tuple(checks), operations)
    return ModalEigenpairValidation("PASS_CERTIFIED", "all_represented_residuals_certified", tuple(checks), operations)


def validate_modal_for_analysis(stiffness, mass, eigenvalues, eigenvectors, tolerance, *, legacy_residuals=None):
    """Report the limits of the selected validation route with the result."""
    sparse = sparse_route_available(stiffness, mass)
    # A small system with >64 pairs may still fit *all* original budgets.
    # Never split an over-budget request into individually admissible batches.
    use_original = not sparse
    if sparse and isinstance(eigenvalues, np.ndarray) and eigenvalues.size > MAX_PAIRS:
        reason, _ = _modal_eigenpair_preflight(stiffness, mass, eigenvalues, eigenvectors)
        use_original = reason is None
    if use_original:
        result = validate_modal_eigenpairs(
            stiffness, mass, eigenvalues, eigenvectors, tolerance, legacy_residuals=legacy_residuals,
        )
        if result.status != "PASS_CERTIFIED":
            return result
        if any((isspmatrix_csr(op) or isspmatrix_csc(op)) and not op.has_canonical_format
               for op in (stiffness, mass)):
            return ModalEigenpairValidation("INCONCLUSIVE", "unsupported_sparse_coefficients", ())
        rejection = _numerical_screen(stiffness, mass, eigenvalues, eigenvectors, result.operation_count)
        return rejection or result
    result = _validate_modal_for_analysis(
        stiffness, mass, eigenvalues, eigenvectors, tolerance, legacy_residuals=legacy_residuals,
    )
    return replace(result, sparse_limits=True)
