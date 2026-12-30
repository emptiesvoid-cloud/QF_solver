"""Shared admissibility tests for small discrete energy operators."""

from __future__ import annotations

import numpy as np

from solveur.core.errors import InputValidationError


def passive_matrix(matrix: np.ndarray, name: str, *, inertia: bool = False) -> np.ndarray:
    """Validate a spring or a central inertia and return its symmetric part.

    The old relative budget is applied to dimensionless quantities only.
    Scaling a degree of freedom changes rows and columns by congruence.
    A physical inertia also needs a triangle check in its orthonormal frame.
    """
    if not matrix.size or not np.all(np.isfinite(matrix)):
        raise InputValidationError(f"{name} must be finite and nonempty.")
    diagonal = np.diag(matrix)
    invalid = f"{name} must be positive semidefinite."
    if np.any(diagonal < 0):
        raise InputValidationError(invalid)
    # A null diagonal in a PSD matrix forces the entire row and column
    # to vanish by its two-by-two principal minors. Avoid dividing by zero.
    null = diagonal == 0
    if np.any(matrix[null, :]) or np.any(matrix[:, null]):
        raise InputValidationError(invalid)
    if np.all(null):
        return matrix.copy()
    scale = np.sqrt(diagonal[~null])
    bound = np.outer(scale, scale)
    active = matrix[np.ix_(~null, ~null)]
    # Before normalizing, rule out ratios so large that division might
    # overflow. A PSD pair must satisfy |a_ij| <= sqrt(a_ii*a_jj).
    if np.any(0.5 * np.abs(active) > bound):
        raise InputValidationError(invalid)
    unit = active / bound
    if not np.allclose(unit, unit.T, rtol=0.0, atol=1e-12):
        raise InputValidationError(f"{name} must be symmetric.")
    if np.linalg.eigvalsh(0.5 * (unit + unit.T))[0] < -1e-12:
        raise InputValidationError(invalid)
    symmetric = matrix + 0.5 * (matrix.T - matrix)
    if inertia:
        # Only a common multiplier preserves the principal moment ratios.
        moments = np.linalg.eigvalsh(symmetric / np.max(diagonal))
        if moments[2] > moments[0] + moments[1] + moments[2] * 1e-12:
            raise InputValidationError(f"{name} violates the principal-moment triangle inequality.")
    return symmetric
