"""Bounded refinement and independent residual checks for the regular J7 case."""

from fractions import Fraction
from math import sqrt

import numpy as np
from scipy.sparse.linalg import splu

from solveur.core.errors import NumericalConvergenceError
from solveur.core.solvers.linear import LinearSystemSolver
from solveur.experimental.newton_exact_csr import check_residual

from .producer import ObservedDirect, RejectedCandidate, prepare_regular_system, word_hash


REGULAR_MECHANICS_SHA256 = "cc998835b727aa4a03205f773b9fe8aee787c7eb85fdd9aeccf59e5c68c0e2d2"


def solve_regular_j7():
    """Explicitly run the experimental exact route for the fixed, regular J7 witness."""
    system = prepare_regular_system()
    if system.mechanics.digest() != REGULAR_MECHANICS_SHA256:
        raise NumericalConvergenceError("regular J7 mechanics differ from the confirmed operator")
    matrix, rhs = system.direct_matrix, system.legacy_reduction.rhs
    try:
        seed, info = ObservedDirect().solve(matrix.copy(), rhs, method="direct", parameters={})
    except RejectedCandidate as exc:
        matrix, rhs, seed = exc.matrix, exc.rhs, exc.candidate
    else:
        if not info.converged:
            raise NumericalConvergenceError("regular J7 direct solver did not converge")
    candidate, trials, _, stop = refine(matrix, rhs, seed, exact_gate=True)
    if candidate is None:
        raise NumericalConvergenceError(
            "regular J7 experimental exact guard did not admit a candidate",
            diagnostics={"stop": stop, "trials": trials},
        )
    return system._corrected_result(candidate, origin="computed_refined_exact")


def refine(matrix, rhs, seed, *, exact_gate):
    if matrix.shape != (432, 432) or not matrix.has_canonical_format or matrix.nnz != 19294:
        raise ValueError("outside the frozen regular J7 system")
    q = Fraction.from_float
    exact_rhs = [q(float(v)) for v in rhs]
    coefficients = [q(float(v)) for v in matrix.data]
    rhs2 = sum(v * v for v in exact_rhs)
    trials, words = [], []
    factor = None
    previous = None
    x = seed.copy()
    for step in range(5):
        exact_x = [q(float(v)) for v in x]
        products = [
            sum(coefficients[k] * exact_x[matrix.indices[k]] for k in range(i, j))
            for i, j in zip(matrix.indptr[:-1], matrix.indptr[1:])
        ]
        residual = [b - a for b, a in zip(exact_rhs, products)]
        norm2 = sum(v * v for v in residual)
        scale2 = max(rhs2, sum(v * v for v in products))
        ratio2 = norm2 / scale2
        cert = check_residual(matrix.data, matrix.indices, matrix.indptr, rhs, x, tolerance=1e-7)
        expected = "PASS" if ratio2 <= q(1e-7) ** 2 else "FAIL"
        if cert["status"] != expected or ratio2 != Fraction(*(int(v, 16) for v in cert["relative_squared_hex"])):
            raise ValueError("independent exact certificate disagrees")
        raw, relative = LinearSystemSolver._raw_residual_metrics(matrix, rhs, x)
        try:
            LinearSystemSolver._validated_residual_metrics(matrix, rhs, x, "direct", {})
        except NumericalConvergenceError as exc:
            if "backward_error_eta_inf" in exc.diagnostics:
                branch = "raw_relative"
            elif "relative_residual_upper_bound" in exc.diagnostics:
                branch = "roundoff_bound"
            else:
                raise
            indicator = exc.diagnostics.get("relative_residual_upper_bound", relative)
            message = str(exc)
            historic = "FAIL"
        else:
            branch, indicator, message, historic = "accepted", None, None, "PASS"
        words.append(x.copy())
        trials.append(
            dict(
                step=step,
                sha256=word_hash(x),
                raw_n=raw,
                raw_ratio=relative,
                exact_n=sqrt(norm2),
                exact_reference_n=sqrt(scale2),
                exact_ratio=sqrt(ratio2),
                exact=expected,
                historical=historic,
                branch=branch,
                compared_on_rejection=indicator,
                message=message,
                gain=sqrt(previous / ratio2) if previous and ratio2 else None,
            )
        )
        if (expected if exact_gate else historic) == "PASS":
            return x, trials, words, "accepted"
        if previous is not None and ratio2 >= previous:
            return None, trials, words, "stagnation"
        if step == 4:
            return None, trials, words, "iteration_limit"
        if factor is None:
            factor = splu(matrix.tocsc())
        delta = factor.solve(np.asarray(residual, dtype=float))
        next_x = x + delta
        if not np.isfinite(next_x).all():
            raise ValueError("nonfinite correction")
        if np.array_equal(next_x, x):
            return None, trials, words, "unchanged"
        previous, x = ratio2, next_x
