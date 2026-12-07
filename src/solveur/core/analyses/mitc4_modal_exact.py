"""Experimental residual evaluation for one frozen MITC4 modal witness."""

from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
import math
import sys
from time import perf_counter

import numpy as np
from scipy.sparse import isspmatrix_csr

from solveur.core.analyses.modal_residual_validation import (
    ModalEigenpairValidation,
    ModalResidualCheck,
    _has_supported_binary64,
)
from solveur.core.errors import InputValidationError


OPTION = "experimental_exact_mitc4_modal_guard"
SCOPE = "MITC4-MODAL-030-16x4-REFINE1"
MODEL_SHA256 = "9d253f9ff5e59fc1e93914763783966ae85edced5b7c7f93b379451fd00f3ccc"
OPERATOR_SHA256 = (
    "c806e1020234cbb83e44ddebd59f20bce7d87b1353cd80b67f0768ab90724dab",
    "b315b195bfbd699366ca3a2823226aa2b08594b29fce8baef9a79e96e24bd266",
)
TOLERANCE = 1e-8
MAX_DIMENSION = 400
MAX_PAIRS = 4
MAX_TERMS = 36_000
MAX_OPERATIONS = 320_000
MAX_BITS = 1024
MAX_SECONDS = 2.0
MAX_ESTIMATED_BYTES = 24 * 1024**2


class _Refuse(Exception):
    pass


@dataclass(frozen=True)
class WitnessValidation(ModalEigenpairValidation):
    def to_dict(self):
        return {
            "status": self.status,
            "reason": self.reason,
            "scope": SCOPE,
            "experimental": True,
            "tolerance": TOLERANCE,
            "arithmetic": "bounded dyadic integer arithmetic on binary64 inputs",
            "operation_count": self.operation_count,
            "max_dimension": MAX_DIMENSION,
            "max_eigenpairs": MAX_PAIRS,
            "max_stored_terms": MAX_TERMS,
            "max_operations": MAX_OPERATIONS,
            "max_integer_bits": MAX_BITS,
            "max_elapsed_seconds": MAX_SECONDS,
            "max_estimated_memory_bytes": MAX_ESTIMATED_BYTES,
            "checks": [check.to_dict() for check in self.checks],
        }


def witness_requested(model):
    """Validate opt-in and match all serialized input fields before assembly."""
    setting = model.analysis.parameters.get(OPTION, False)
    if type(setting) is not bool:
        raise InputValidationError(f"{OPTION} must be a boolean.")
    if not setting:
        return False
    if model.node_count != 85 or len(model.elements) != 64:
        raise InputValidationError(f"{OPTION} requires the frozen {SCOPE} model.")
    from solveur.io.model_writer import model_to_dict

    record = model_to_dict(model)
    parameters = dict(record["analysis"]["parameters"])
    del parameters[OPTION]
    record["analysis"]["parameters"] = parameters
    try:
        encoded = json.dumps(record, sort_keys=True, separators=(",", ":"), allow_nan=False)
    except (TypeError, ValueError) as exc:
        raise InputValidationError(f"{OPTION} requires the frozen {SCOPE} model.") from exc
    if hashlib.sha256(encoded.encode()).hexdigest() != MODEL_SHA256:
        raise InputValidationError(f"{OPTION} requires the frozen {SCOPE} model.")
    return True


def _check_time(deadline):
    if perf_counter() >= deadline:
        raise _Refuse("witness_time_budget")


@dataclass
class _IntegerBudget:
    peak_bits: int = 0

    def check(self, value):
        bits = value.bit_length()
        if bits > MAX_BITS:
            raise _Refuse("witness_integer_budget")
        self.peak_bits = max(self.peak_bits, bits)
        return value


def _dyadic(value):
    numerator, denominator = float(value).as_integer_ratio()
    return numerator, denominator.bit_length() - 1


def _scaled(values, deadline, budget):
    shift = 0
    pairs = []
    for index, value in enumerate(values):
        if index % 256 == 0:
            _check_time(deadline)
        numerator, exponent = _dyadic(value)
        shift = max(shift, exponent)
        pairs.append((numerator, exponent))
    return [budget.check(n << (shift - e)) for n, e in pairs], shift


def _action(matrix, coefficients, vector, deadline, budget):
    result = []
    for start, end in zip(matrix.indptr[:-1], matrix.indptr[1:]):
        _check_time(deadline)
        total = 0
        for i in range(start, end):
            term = budget.check(coefficients[i] * vector[matrix.indices[i]])
            total = budget.check(total + term)
        result.append(total)
    return result


def _matrix_data(matrix, dimension):
    if not isspmatrix_csr(matrix) or matrix.shape != (dimension, dimension) or matrix.dtype != np.float64:
        raise _Refuse("witness_matrix_format")
    if matrix.data.size > MAX_TERMS:
        raise _Refuse("witness_term_budget")
    if (matrix.data.ndim != 1 or matrix.indices.dtype.kind not in "iu" or matrix.indptr.dtype.kind not in "iu"
            or matrix.indptr.shape != (dimension + 1,) or matrix.indices.shape != matrix.data.shape
            or matrix.indptr[0] != 0 or matrix.indptr[-1] != matrix.data.size
            or np.any(matrix.indptr[1:] < matrix.indptr[:-1])
            or np.any(matrix.indices < 0) or np.any(matrix.indices >= dimension)):
        raise _Refuse("witness_sparse_structure")
    if not np.isfinite(matrix.data).all():
        raise _Refuse("witness_nonfinite")
    return matrix.data.size


def _operator_digest(matrix):
    ordered = matrix.sorted_indices()
    if not ordered.has_canonical_format:
        raise _Refuse("witness_duplicate_terms")
    array = ordered.toarray()
    header = str(array.dtype).encode("ascii") + repr(array.shape).encode("ascii")
    value = hashlib.sha256(header)
    value.update(memoryview(array).cast("B"))
    return value.hexdigest()


def _pair_check(stiffness, mass, coefficients, value, vector, tolerance, operations, deadline, budget):
    (k_coeff, k_shift), (m_coeff, m_shift) = coefficients
    phi, _ = _scaled(vector, deadline, budget)
    if not any(phi):
        raise _Refuse("witness_zero_vector")
    lam, lam_shift = _dyadic(value)
    k_phi = _action(stiffness, k_coeff, phi, deadline, budget)
    m_phi = _action(mass, m_coeff, phi, deadline, budget)
    # Phi's common scale cancels from the ratio. Align the remaining exponents.
    m_shift += lam_shift
    shift = max(k_shift, m_shift)
    residual_sq = k_sq = lm_sq = 0
    for a, b in zip(k_phi, m_phi):
        _check_time(deadline)
        a = budget.check(a << (shift - k_shift))
        b = budget.check(budget.check(lam * b) << (shift - m_shift))
        residual_sq = budget.check(residual_sq + budget.check(budget.check(a - b) ** 2))
        k_sq = budget.check(k_sq + budget.check(a**2))
        lm_sq = budget.check(lm_sq + budget.check(b**2))
    reference_sq = max(k_sq, lm_sq)
    if not reference_sq:
        raise _Refuse("witness_zero_reference")
    numerator, shift = _dyadic(tolerance)
    left = budget.check(residual_sq << (2 * shift))
    right = budget.check(reference_sq * numerator**2)
    passed = left <= right
    divisor = math.gcd(residual_sq, reference_sq)
    return ModalResidualCheck(
        "PASS_CERTIFIED" if passed else "FAIL",
        "exact_represented_input_comparison" if passed else "exact_represented_input_residual_exceeds_tolerance",
        len(phi),
        stiffness.data.size + mass.data.size,
        operations,
        budget.peak_bits,
        f"{residual_sq // divisor}/{reference_sq // divisor}",
    )


def evaluate_exact(stiffness, mass, values, vectors, *, tolerance=TOLERANCE,
                   require_frozen_operators=False, seconds=MAX_SECONDS):
    """Evaluate every pair or return INCONCLUSIVE when any guard is reached."""
    deadline = perf_counter() + min(seconds, MAX_SECONDS)
    work = 0
    try:
        _check_time(deadline)
        if not _has_supported_binary64() or not math.isfinite(tolerance) or tolerance <= 0:
            raise _Refuse("witness_arithmetic_format")
        if (not isinstance(values, np.ndarray) or not isinstance(vectors, np.ndarray)
                or values.ndim != 1 or vectors.ndim != 2 or vectors.shape[1] != values.size
                or values.dtype != np.float64 or vectors.dtype != np.float64):
            raise _Refuse("witness_pair_format")
        dimension, count = vectors.shape
        if not (0 < dimension <= MAX_DIMENSION and 0 < count <= MAX_PAIRS):
            raise _Refuse("witness_size_budget")
        if require_frozen_operators and (dimension, count) != (MAX_DIMENSION, MAX_PAIRS):
            raise _Refuse("witness_pair_coverage")
        terms = _matrix_data(stiffness, dimension) + _matrix_data(mass, dimension)
        per_pair = 2 * terms + 8 * dimension + 3
        work = count * per_pair
        if terms > MAX_TERMS or work > MAX_OPERATIONS:
            raise _Refuse("witness_work_budget")
        # Conservative allowance for encoding lists/tuples, integer operands,
        # CSR copies and one dense fingerprint at a time (inputs excluded).
        integer_bytes = sys.getsizeof(1 << (MAX_BITS - 1))
        estimate = (2 * dimension**2 * 8 + terms * (2 * integer_bytes + 128)
                    + dimension * (8 * integer_bytes + 128) + 256 * 1024)
        if estimate > MAX_ESTIMATED_BYTES:
            raise _Refuse("witness_memory_budget")
        if not np.isfinite(values).all() or not np.isfinite(vectors).all():
            raise _Refuse("witness_nonfinite")
        if require_frozen_operators:
            if tuple(_operator_digest(matrix) for matrix in (stiffness, mass)) != OPERATOR_SHA256:
                raise _Refuse("witness_operator_identity")
            if values[0] <= 0 or not np.all(values[1:] > values[:-1]):
                raise _Refuse("witness_pair_order")
        matrix_budget = _IntegerBudget()
        coefficients = tuple(_scaled(matrix.data, deadline, matrix_budget) for matrix in (stiffness, mass))
        checks = tuple(
            _pair_check(stiffness, mass, coefficients, value, vector, tolerance, per_pair, deadline,
                        _IntegerBudget(matrix_budget.peak_bits))
            for value, vector in zip(values, vectors.T)
        )
        _check_time(deadline)
    except _Refuse as exc:
        return WitnessValidation("INCONCLUSIVE", str(exc), (), work)
    except (ArithmeticError, MemoryError, ValueError) as exc:
        return WitnessValidation("INCONCLUSIVE", type(exc).__name__, (), work)
    if any(check.status == "FAIL" for check in checks):
        return WitnessValidation("FAIL", "one_or_more_represented_residuals_fail", checks, work)
    return WitnessValidation("PASS_CERTIFIED", "all_represented_residuals_certified", checks, work)


def validate_witness(stiffness, mass, values, vectors, *, method, iterations):
    if method != "eigh" or iterations != 1:
        return WitnessValidation("INCONCLUSIVE", "witness_runtime_route", ())
    return evaluate_exact(stiffness, mass, values, vectors, require_frozen_operators=True)
