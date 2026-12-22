"""Bounded exact arithmetic for the opt-in complex residual countercheck."""
from decimal import Decimal, localcontext
from fractions import Fraction
from time import perf_counter

import numpy as np


def exact_complex_residual(matrix, rhs, solution, limit, *, deadline=None):
    """Compare squared norms of the represented binary64 system, with no new solve."""
    if (matrix.nnz > 250_000 or max(matrix.shape) > 4_096
            or matrix.dtype != np.complex128 or rhs.dtype != np.complex128
            or solution.dtype != np.complex128):
        raise ValueError("Exact residual countercheck is unavailable for this system")
    if any(not np.all(np.isfinite(a)) for a in (matrix.data, rhs, solution)):
        raise ValueError("Exact residual countercheck requires finite coefficients")

    def parts(value):
        return Fraction(float(value.real)), Fraction(float(value.imag))

    def squared(real, imag):
        return real * real + imag * imag

    x = [parts(z) for z in solution]
    residual_sq = rhs_sq = product_sq = Fraction(0)
    for row, value in enumerate(rhs):
        if deadline is not None and perf_counter() >= deadline:
            raise TimeoutError("Exact residual evaluation deadline exceeded")
        pr = pi = Fraction(0)
        for k in range(matrix.indptr[row], matrix.indptr[row + 1]):
            ar, ai = parts(matrix.data[k])
            xr, xi = x[matrix.indices[k]]
            if ar:
                pr += ar * xr
                pi += ar * xi
            if ai:
                pr -= ai * xi
                pi += ai * xr
        br, bi = parts(value)
        residual_sq += squared(pr - br, pi - bi)
        rhs_sq += squared(br, bi)
        product_sq += squared(pr, pi)
    denominator_sq = max(rhs_sq, product_sq)
    accepted = residual_sq <= Fraction(limit)**2 * denominator_sq
    if denominator_sq == 0:
        precise_ratio = "0" if residual_sq == 0 else "Infinity"
    else:
        ratio_sq = residual_sq / denominator_sq
        with localcontext() as context:
            context.prec = 40
            precise_ratio = (Decimal(ratio_sq.numerator) / Decimal(ratio_sq.denominator)).sqrt()
    if deadline is not None and perf_counter() >= deadline:
        raise TimeoutError("Exact residual evaluation deadline exceeded")
    return accepted, str(precise_ratio)
