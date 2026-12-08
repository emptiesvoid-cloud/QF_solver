"""Experimental exact reduced-residual fallback for one frozen MITC4 sweep."""

from time import perf_counter

import numpy as np
from scipy.sparse import isspmatrix_csr

from solveur.core.errors import InputValidationError
from solveur.core.solvers.exact_residual import exact_complex_residual

OPTION = "experimental_exact_mitc4_harmonic_guard"
MODEL_SHA256 = "8ed6d246b4b753754ad02c32208291695c497dbfc83aedbee68fd6e35d7ff014"
TOLERANCE = 1e-7
DIMENSION = 120
MAX_TERMS = DIMENSION**2
MAX_POINTS = 7
MAX_SECONDS_PER_POINT = 2.0


def witness_requested(model):
    """Match the complete canonical opt-in model before any assembly."""
    setting = model.analysis.parameters.get(OPTION, False)
    if type(setting) is not bool:
        raise InputValidationError(f"{OPTION} must be a boolean.")
    if not setting:
        return False
    message = f"{OPTION} requires the frozen MITC4 harmonic 8x2 model and seven-point sweep."
    if (model.analysis.type, model.analysis.method) != ("harmonic_response", "direct_frequency"):
        raise InputValidationError(message)
    from solveur.compatibility.mitc3_public_scope import model_sha256

    try:
        fingerprint = model_sha256(model)
    except (TypeError, ValueError) as exc:
        raise InputValidationError(message) from exc
    if fingerprint != MODEL_SHA256:
        raise InputValidationError(message)
    return True


class SweepExactResidual:
    """At most seven checks with a fixed represented-input and time envelope."""

    def __init__(self) -> None:
        self.remaining = MAX_POINTS

    def __call__(self, matrix, rhs, solution, limit):
        if self.remaining == 0:
            raise TimeoutError("MITC4 exact sweep evaluation budget exhausted")
        self.remaining -= 1
        deadline = perf_counter() + MAX_SECONDS_PER_POINT
        if (limit != TOLERANCE or not isspmatrix_csr(matrix)
                or matrix.shape != (DIMENSION, DIMENSION)
                or not isinstance(rhs, np.ndarray) or not isinstance(solution, np.ndarray)
                or rhs.shape != (DIMENSION,) or solution.shape != (DIMENSION,)):
            raise ValueError("Invalid MITC4 exact residual operands or tolerance")
        pointers, columns = matrix.indptr, matrix.indices
        if (pointers.shape != (DIMENSION + 1,) or pointers[0] != 0
                or not (pointers[-1] == columns.size == matrix.data.size <= MAX_TERMS)
                or np.any(pointers[1:] < pointers[:-1])
                or np.any(np.diff(pointers) > DIMENSION)
                or np.any(columns < 0) or np.any(columns >= DIMENSION)):
            raise ValueError("Invalid or oversized MITC4 exact residual CSR storage")
        return exact_complex_residual(matrix, rhs, solution, limit, deadline=deadline)
