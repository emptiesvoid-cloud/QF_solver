"""Bounded exact residual arithmetic shared by frozen modal witnesses."""

from __future__ import annotations

from dataclasses import dataclass, field
import hashlib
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


@dataclass(frozen=True)
class ResidualLimits:
    scope: str
    tolerance: float
    dimension: int
    pairs: int
    terms: int
    operations: int
    bits: int
    seconds: float
    estimated_bytes: int
    row_work: int = 10


class _Refuse(Exception):
    pass


@dataclass(frozen=True)
class WitnessValidation(ModalEigenpairValidation):
    limits: ResidualLimits = field(kw_only=True)

    def to_dict(self):
        return {
            "status": self.status,
            "reason": self.reason,
            "scope": self.limits.scope,
            "experimental": True,
            "tolerance": self.limits.tolerance,
            "arithmetic": "bounded dyadic integer arithmetic on binary64 inputs",
            "operation_count": self.operation_count,
            "max_dimension": self.limits.dimension,
            "max_eigenpairs": self.limits.pairs,
            "max_stored_terms": self.limits.terms,
            "max_operations": self.limits.operations,
            "max_integer_bits": self.limits.bits,
            "max_elapsed_seconds": self.limits.seconds,
            "max_estimated_memory_bytes": self.limits.estimated_bytes,
            "checks": [check.to_dict() for check in self.checks],
        }


def _check_time(deadline):
    if perf_counter() >= deadline:
        raise _Refuse("witness_time_budget")


@dataclass
class _IntegerBudget:
    max_bits: int
    peak_bits: int = 0

    def check(self, value):
        bits = value.bit_length()
        if bits > self.max_bits:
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
    scaled = []
    for index, (numerator, exponent) in enumerate(pairs):
        if index % 256 == 0:
            _check_time(deadline)
        scaled.append(budget.check(numerator << (shift - exponent)))
    return scaled, shift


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


def _matrix_data(matrix, dimension, max_terms):
    if not isspmatrix_csr(matrix) or matrix.shape != (dimension, dimension) or matrix.dtype != np.float64:
        raise _Refuse("witness_matrix_format")
    if matrix.data.size > max_terms:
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


def dense_operator_digest(matrix):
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


def evaluate_bounded(stiffness, mass, values, vectors, *, limits, tolerance,
                     seconds, operator_digests=None, digest=dense_operator_digest,
                     allow_equal_eigenvalues=False, strict_order_pairs=()):
    """Evaluate every pair or return INCONCLUSIVE when any guard is reached."""
    deadline = perf_counter() + min(seconds, limits.seconds)
    work = 0
    try:
        _check_time(deadline)
        if not math.isfinite(seconds):
            raise _Refuse("witness_time_budget")
        if not _has_supported_binary64() or not math.isfinite(tolerance) or tolerance <= 0:
            raise _Refuse("witness_arithmetic_format")
        if (not isinstance(values, np.ndarray) or not isinstance(vectors, np.ndarray)
                or values.ndim != 1 or vectors.ndim != 2 or vectors.shape[1] != values.size
                or values.dtype != np.float64 or vectors.dtype != np.float64):
            raise _Refuse("witness_pair_format")
        dimension, count = vectors.shape
        if not (0 < dimension <= limits.dimension and 0 < count <= limits.pairs):
            raise _Refuse("witness_size_budget")
        if operator_digests is not None and (dimension, count) != (limits.dimension, limits.pairs):
            raise _Refuse("witness_pair_coverage")
        terms = _matrix_data(stiffness, dimension, limits.terms) + _matrix_data(mass, dimension, limits.terms)
        per_pair = 2 * terms + limits.row_work * dimension + 3
        work = count * per_pair
        if terms > limits.terms or work > limits.operations:
            raise _Refuse("witness_work_budget")
        # Conservative allowance for encoding lists/tuples, integer operands,
        # CSR copies and one dense fingerprint at a time (inputs excluded).
        integer_bytes = sys.getsizeof(1 << (limits.bits - 1))
        estimate = (2 * dimension**2 * 8 + terms * (2 * integer_bytes + 128)
                    + dimension * (8 * integer_bytes + 128) + 256 * 1024)
        if estimate > limits.estimated_bytes:
            raise _Refuse("witness_memory_budget")
        if not np.isfinite(values).all() or not np.isfinite(vectors).all():
            raise _Refuse("witness_nonfinite")
        if operator_digests is not None:
            if tuple(digest(matrix) for matrix in (stiffness, mass)) != operator_digests:
                raise _Refuse("witness_operator_identity")
            if not isinstance(allow_equal_eigenvalues, bool):
                raise _Refuse("witness_pair_order")
            if not isinstance(strict_order_pairs, tuple) or any(
                isinstance(index, bool) or not isinstance(index, int)
                or index < 0 or index + 1 >= count
                for index in strict_order_pairs
            ):
                raise _Refuse("witness_pair_order")
            ordered = (np.all(values[1:] >= values[:-1]) if allow_equal_eigenvalues
                       else np.all(values[1:] > values[:-1]))
            strict_pairs_pass = all(values[index] < values[index + 1] for index in strict_order_pairs)
            if values[0] <= 0 or not ordered or not strict_pairs_pass:
                raise _Refuse("witness_pair_order")
        matrix_budget = _IntegerBudget(limits.bits)
        coefficients = tuple(_scaled(matrix.data, deadline, matrix_budget) for matrix in (stiffness, mass))
        checks = tuple(
            _pair_check(stiffness, mass, coefficients, value, vector, tolerance, per_pair, deadline,
                        _IntegerBudget(limits.bits, matrix_budget.peak_bits))
            for value, vector in zip(values, vectors.T)
        )
        _check_time(deadline)
    except _Refuse as exc:
        return WitnessValidation("INCONCLUSIVE", str(exc), (), work, limits=limits)
    except (ArithmeticError, MemoryError, ValueError) as exc:
        return WitnessValidation("INCONCLUSIVE", type(exc).__name__, (), work, limits=limits)
    if any(check.status == "FAIL" for check in checks):
        return WitnessValidation("FAIL", "one_or_more_represented_residuals_fail", checks, work, limits=limits)
    return WitnessValidation("PASS_CERTIFIED", "all_represented_residuals_certified", checks, work, limits=limits)
