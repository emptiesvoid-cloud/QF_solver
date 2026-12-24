"""Bounded exact residual evaluation for represented real binary64 systems."""
from __future__ import annotations

from decimal import Context, Decimal, localcontext
from fractions import Fraction
from time import perf_counter

import numpy as np
from scipy.sparse import isspmatrix_csr

MAX_DIMENSION = 4096
MAX_TERMS = 250_000
MAX_SECONDS = 3.0


def real_residual_metrics(matrix, rhs, solution, limit):
    """Return acceptance, norm, relative norm and the accurately evaluated b-Ax.

    The calculation concerns the stored system only. It does not bound the
    forward error or errors introduced during finite element assembly.
    """
    rhs, solution = np.asarray(rhs), np.asarray(solution)
    if (not isspmatrix_csr(matrix) or matrix.shape != (rhs.size, solution.size)
            or rhs.ndim != 1 or solution.ndim != 1 or max(matrix.shape) > MAX_DIMENSION
            or matrix.nnz > MAX_TERMS or any(a.dtype != np.float64 for a in (matrix.data, rhs, solution))
            or not all(np.isfinite(a).all() for a in (matrix.data, rhs, solution))):
        raise ValueError("Exact real residual outside bounded binary64 CSR domain")
    deadline = perf_counter() + MAX_SECONDS
    x = [Fraction(float(v)) for v in solution]
    residual2 = rhs2 = product2 = Fraction(0)
    defect = []
    for i, b in enumerate(rhs):
        if perf_counter() > deadline:
            raise TimeoutError("Exact real residual time budget exceeded")
        product = sum((Fraction(float(matrix.data[j])) * x[matrix.indices[j]]
                       for j in range(matrix.indptr[i], matrix.indptr[i+1])), Fraction(0))
        b = Fraction(float(b))
        delta = b - product
        residual2 += delta * delta
        rhs2 += b*b
        product2 += product*product
        defect.append(float(delta))
    reference2 = max(rhs2, product2)
    accepted = residual2 <= Fraction(float(limit))**2 * reference2
    with localcontext(Context(prec=40)):
        def root(q):
            return float((Decimal(q.numerator) / Decimal(q.denominator)).sqrt())
        norm = root(residual2)
        relative = root(residual2/reference2) if reference2 else (0. if not residual2 else float("inf"))
    return accepted, norm, relative, np.asarray(defect, dtype=float)
