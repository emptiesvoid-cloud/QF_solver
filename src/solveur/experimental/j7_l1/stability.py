"""A bounded positive-definiteness test on the matrix actually assembled for J7."""

from decimal import Decimal
from fractions import Fraction
from math import isqrt

import numpy as np
from scipy.linalg import solve_triangular

from solveur.core.errors import NumericalConvergenceError


def _dyadic(a):
    ratios = [float(v).as_integer_ratio() for v in a.flat]
    scale = max(d for _, d in ratios)
    return np.array([n * (scale // d) for n, d in ratios], dtype=object).reshape(a.shape), scale


def certify_positive(matrix):
    """Prove positivity without deciding it from the generic numerical SVD rank.

    Let A be the stored Decimal matrix, B its binary64 rounding and W a
    candidate inverse Cholesky factor of B. Exact integer products give
    rho >= ||W B W.T - I||_F. For rho < 1, W is nonsingular and
    lambda_min(B) >= (1-rho)/||W||_F**2. Subtract the rational infinity
    norm of the symmetric rounding error. A floating Cholesky success alone
    is insufficient, including when a truly singular A rounds to SPD.
    """
    if (
        matrix.ndim != 2
        or matrix.shape[0] != matrix.shape[1]
        or not 1 <= len(matrix) <= 432
        or not np.array_equal(matrix, matrix.T)
    ):
        raise NumericalConvergenceError("L1 needs a symmetric bounded reduced matrix.")
    rounded = np.asarray(matrix, dtype=float)
    if not np.all(np.isfinite(rounded)):
        raise NumericalConvergenceError("Non-finite L1 reduction.")
    try:
        witness = solve_triangular(np.linalg.cholesky(rounded), np.eye(len(matrix)), lower=True)
    except (ValueError, np.linalg.LinAlgError) as exc:
        raise NumericalConvergenceError("L1 cannot establish a positive Cholesky witness.") from exc
    if not np.all(np.isfinite(witness)):
        raise NumericalConvergenceError("Invalid L1 positivity witness.")
    b, db = _dyadic(rounded)
    w, dw = _dyadic(witness)
    gram = (w @ b) @ w.T
    scale = db * dw * dw
    for i in range(len(gram)):
        gram[i, i] -= scale
    rho = Fraction(isqrt(sum(v * v for v in gram.flat)) + 1, scale)
    square = Fraction(sum(v * v for v in w.flat), dw * dw)
    gap = max(
        sum(
            (abs(Fraction(a) - Fraction(float(b))) for a, b in zip(row, r, strict=True) if a != Decimal(0) or b != 0),
            Fraction(0),
        )
        for row, r in zip(matrix, rounded, strict=True)
    )
    if rho >= 1 or square == 0 or (1 - rho) / square <= gap:
        raise NumericalConvergenceError("L1 congruence cannot prove strict positivity after rounding.")
    lower = (1 - rho) / square - gap
    singular = np.linalg.svd(rounded, compute_uv=False)
    threshold = len(matrix) * np.finfo(float).eps * singular[0]
    return witness, {
        "certified_rank": len(matrix),
        "residual_frobenius_upper": str(rho),
        "w_frobenius_squared": str(square),
        "rounding_inf_N_m": str(gap),
        "lambda_min_lower_N_m": str(lower),
        "svd_rank_K64": int(np.count_nonzero(singular > threshold)),
        "svd_threshold_N_m": float(threshold),
        "sigma_min_N_m": float(singular[-1]),
    }
