"""Linear system solution methods from the numerical literature."""

from __future__ import annotations

import warnings
from dataclasses import dataclass, field
from math import fsum
from time import perf_counter
from typing import Any

import numpy as np
from scipy.sparse import csr_matrix
from scipy.sparse.linalg import MatrixRankWarning, LinearOperator, bicgstab, cg, gmres, minres, spilu, splu, spsolve

from solveur.core.errors import InputValidationError, NumericalConvergenceError
from solveur.core.solvers.backend import select_backend, solve_with_petsc


def stable_l2_norm(values: np.ndarray) -> float:
    """Compute a Euclidean norm without squaring unscaled magnitudes."""
    array = np.asarray(values)
    if array.size == 0:
        return 0.0
    if not np.all(np.isfinite(array)):
        return float("inf")

    if np.iscomplexobj(array):
        real = np.asarray(array.real, dtype=float).ravel()
        imag = np.asarray(array.imag, dtype=float).ravel()
        scale = max(
            float(np.max(np.abs(real), initial=0.0)),
            float(np.max(np.abs(imag), initial=0.0)),
        )
        if scale == 0.0:
            return 0.0
        scaled_real = real / scale
        scaled_imag = imag / scale
        sum_squares = float(np.dot(scaled_real, scaled_real) + np.dot(scaled_imag, scaled_imag))
    else:
        flat = np.asarray(array, dtype=float).ravel()
        scale = float(np.max(np.abs(flat), initial=0.0))
        if scale == 0.0:
            return 0.0
        scaled = flat / scale
        sum_squares = float(np.dot(scaled, scaled))

    with np.errstate(over="ignore", invalid="ignore"):
        norm = scale * np.sqrt(sum_squares)
    return float(norm)


def _round_up_nonnegative(value: float) -> float:
    """Round a nonnegative bound outward without perturbing exact zero."""
    if value == 0.0 or np.isposinf(value):
        return float(value)
    return float(np.nextafter(value, float("inf")))


def _round_down_nonnegative(value: float) -> float:
    """Round a nonnegative lower bound downward and clamp it at zero."""
    if value <= 0.0:
        return 0.0
    return max(float(np.nextafter(value, float("-inf"))), 0.0)


def validate_residual_failure_tolerance(parameters: dict[str, Any], key: str = "residual_failure_tolerance") -> float:
    """Return a configured residual limit after requiring a finite positive scalar."""
    raw_value = parameters.get(key, 1.0e-7)
    if isinstance(raw_value, (bool, np.bool_)) or not isinstance(
        raw_value, (int, float, np.integer, np.floating)
    ):
        raise InputValidationError(f"{key} must be a finite positive number.")
    try:
        value = float(raw_value)
    except (TypeError, ValueError, OverflowError) as exc:
        raise InputValidationError(f"{key} must be a finite positive number.") from exc
    if not np.isfinite(value) or value <= 0.0:
        raise InputValidationError(f"{key} must be a finite positive number.")
    return value


def relative_residual_ratio(residual_norm: float, reference_norm: float) -> float:
    """Scale a residual without a unit-dependent floor; define the zero case."""
    if (
        not np.isfinite(residual_norm)
        or not np.isfinite(reference_norm)
        or residual_norm < 0.0
        or reference_norm < 0.0
    ):
        return float("inf")
    if reference_norm == 0.0:
        return 0.0 if residual_norm == 0.0 else float("inf")
    with np.errstate(over="ignore", under="ignore", divide="ignore", invalid="ignore"):
        ratio = float(np.divide(residual_norm, reference_norm))
    if residual_norm > 0.0 and ratio == 0.0:
        return float(np.nextafter(0.0, 1.0))
    return ratio


def _require_exact_integer_input(values: np.ndarray, method: str) -> None:
    """Reject integers whose conversion to the solver's float64 changes their value."""
    array = np.asarray(values)
    if np.issubdtype(array.dtype, np.integer) and any(int(float(value)) != int(value) for value in array.flat):
        raise NumericalConvergenceError(
            f"{method} cannot demonstrate residual convergence: integer input is not exactly representable as float64."
        )


def _promotion_preserves_values(converted: np.ndarray, original: np.ndarray) -> bool:
    """Compare a widened array with its source without lossy cast warnings."""
    if np.iscomplexobj(converted) and not np.iscomplexobj(original):
        if np.any(converted.imag != 0.0):
            return False
        with np.errstate(over="ignore", under="ignore", invalid="ignore"):
            restored_real = converted.real.astype(original.dtype, copy=False)
        return bool(np.array_equal(restored_real, original))
    if not np.iscomplexobj(converted) and np.iscomplexobj(original):
        if np.any(original.imag != 0.0):
            return False
        with np.errstate(over="ignore", under="ignore", invalid="ignore"):
            restored_real = converted.astype(original.real.dtype, copy=False)
        return bool(np.array_equal(restored_real, original.real))
    with np.errstate(over="ignore", under="ignore", invalid="ignore"):
        restored = converted.astype(original.dtype, copy=False)
    return bool(np.array_equal(restored, original))


def _promote_array_exact(
    values: np.ndarray,
    target_dtype: np.dtype,
    method: str,
    label: str,
) -> np.ndarray:
    """Convert one numeric array only when all represented values survive."""
    array = np.asarray(values)
    if array.dtype.kind not in "biufc":
        raise NumericalConvergenceError(
            f"{method} cannot demonstrate residual convergence: {label} must have a real or complex numeric dtype."
        )
    if not np.all(np.isfinite(array)):
        raise NumericalConvergenceError(
            f"{method} cannot demonstrate residual convergence: {label} contains non-finite values."
        )
    if target_dtype.kind != "c" and np.iscomplexobj(array):
        if np.any(array.imag != 0.0):
            raise NumericalConvergenceError(
                f"{method} cannot demonstrate residual convergence: {label} loses its imaginary component when promoted to {target_dtype.name}."
            )
        array_to_convert = array.real
    else:
        array_to_convert = array
    try:
        with np.errstate(over="ignore", under="ignore", invalid="ignore"):
            converted = array_to_convert.astype(target_dtype, copy=False)
    except (TypeError, ValueError, OverflowError) as exc:
        raise NumericalConvergenceError(
            f"{method} cannot demonstrate residual convergence: {label} cannot be promoted exactly."
        ) from exc
    if not np.all(np.isfinite(converted)) or not _promotion_preserves_values(converted, array):
        raise NumericalConvergenceError(
            f"{method} cannot demonstrate residual convergence: {label} loses represented values when promoted to {target_dtype.name}."
        )
    return converted


def _require_exact_array_promotion(
    values: np.ndarray,
    target_dtype: np.dtype,
    method: str,
    label: str,
) -> None:
    """Check exact promotion in bounded chunks without retaining a full copy."""
    array = np.asarray(values)
    if array.dtype.kind not in "biufc":
        raise NumericalConvergenceError(
            f"{method} cannot demonstrate residual convergence: {label} must have a real or complex numeric dtype."
        )
    if not np.all(np.isfinite(array)):
        raise NumericalConvergenceError(
            f"{method} cannot demonstrate residual convergence: {label} contains non-finite values."
        )
    if target_dtype.kind != "c" and np.iscomplexobj(array) and np.any(array.imag != 0.0):
        raise NumericalConvergenceError(
            f"{method} cannot demonstrate residual convergence: {label} loses its imaginary component when promoted to {target_dtype.name}."
        )

    source = array.real if target_dtype.kind != "c" and np.iscomplexobj(array) else array
    flat_source = source.reshape(-1)
    flat_original = array.reshape(-1)
    chunk_size = 65_536
    for start in range(0, array.size, chunk_size):
        stop = min(start + chunk_size, array.size)
        original_chunk = flat_original[start:stop]
        try:
            with np.errstate(over="ignore", under="ignore", invalid="ignore"):
                converted = flat_source[start:stop].astype(target_dtype, copy=False)
        except (TypeError, ValueError, OverflowError) as exc:
            raise NumericalConvergenceError(
                f"{method} cannot demonstrate residual convergence: {label} cannot be promoted exactly."
            ) from exc
        if not np.all(np.isfinite(converted)) or not _promotion_preserves_values(converted, original_chunk):
            raise NumericalConvergenceError(
                f"{method} cannot demonstrate residual convergence: {label} loses represented values when promoted to {target_dtype.name}."
            )


def _promote_residual_inputs(
    matrix: csr_matrix,
    rhs: np.ndarray,
    solution: np.ndarray,
    method: str,
) -> tuple[csr_matrix, np.ndarray, np.ndarray]:
    """Promote represented inputs before certification without discarding bits.

    The solver may use single precision, but its residual certificate is based
    on float64/complex128 arithmetic. Widening float32/complex64 is exact. A
    wider dtype is accepted only when a round trip proves every represented
    value survives the promotion unchanged.
    """
    arrays = (np.asarray(matrix.data), np.asarray(rhs), np.asarray(solution))
    _require_exact_integer_input(arrays[0], method)
    _require_exact_integer_input(arrays[1], method)
    _require_exact_integer_input(arrays[2], method)
    if any(array.dtype.kind not in "biufc" for array in arrays):
        raise NumericalConvergenceError(
            f"{method} cannot demonstrate residual convergence: inputs must have real or complex numeric dtypes."
        )

    target_dtype = np.dtype(np.complex128 if any(np.iscomplexobj(array) for array in arrays) else np.float64)
    _require_exact_array_promotion(arrays[0], target_dtype, method, "matrix")
    promoted_rhs = _promote_array_exact(arrays[1], target_dtype, method, "right-hand side")
    promoted_solution = _promote_array_exact(arrays[2], target_dtype, method, "solution")

    # Exactness was checked in bounded chunks before this cast. Avoid a
    # positional .data comparison after conversion: CSC-to-CSR reorders it.
    promoted_matrix = matrix.astype(target_dtype, copy=False)
    return promoted_matrix.tocsr(), promoted_rhs, promoted_solution


def _sparse_matvec_roundoff_bound(
    matrix: csr_matrix,
    rhs: np.ndarray,
    solution: np.ndarray,
    product: np.ndarray,
) -> np.ndarray:
    """Bound dot-product and final subtraction error row by row.

    Real float64 CSR rows use the standard ``gamma_m`` forward-error bound
    with ``m = 2*k`` for at most one product and one accumulation per stored
    entry. The absolute product sum is rounded upward and underflow gets an
    additive allowance. Complex and non-float64 direct helper inputs retain
    the broader legacy bound. If a bound cannot be represented, convergence
    cannot be certified.
    """
    matrix = matrix.tocsr()
    # The validated solver path has already exactly promoted these arrays to
    # native float64. Keep direct calls with wider/integer inputs on the legacy
    # branch rather than silently narrowing them here.
    if (
        matrix.dtype == np.dtype(np.float64)
        and np.asarray(rhs).dtype == np.dtype(np.float64)
        and np.asarray(solution).dtype == np.dtype(np.float64)
        and np.asarray(product).dtype == np.dtype(np.float64)
        and not np.iscomplexobj(rhs)
        and not np.iscomplexobj(solution)
        and not np.iscomplexobj(product)
    ):
        return _real_float64_sparse_matvec_roundoff_bound(matrix, rhs, solution, product)

    eps = np.finfo(float).eps
    smallest = np.nextafter(0.0, 1.0)
    row_bounds = np.zeros(matrix.shape[0], dtype=float)
    matrix = matrix.tocsr()
    vector_values = np.asarray(solution)
    vector_magnitude = np.abs(
        vector_values.astype(float) if np.issubdtype(vector_values.dtype, np.integer) else vector_values
    )
    rhs_values = np.asarray(rhs)
    rhs_magnitude = np.abs(rhs_values.astype(float) if np.issubdtype(rhs_values.dtype, np.integer) else rhs_values)
    product_magnitude = np.abs(product)

    for row in range(matrix.shape[0]):
        start, stop = matrix.indptr[row], matrix.indptr[row + 1]
        columns = matrix.indices[start:stop]
        row_data = matrix.data[start:stop]
        # abs(int64 minimum) overflows in integer arithmetic. Convert first.
        magnitudes = np.abs(row_data.astype(float)) if np.issubdtype(row_data.dtype, np.integer) else np.abs(row_data)
        with np.errstate(over="ignore", under="ignore", invalid="ignore"):
            terms = magnitudes * vector_magnitude[columns]
        if not np.all(np.isfinite(terms)):
            row_bounds[row] = float("inf")
            continue
        try:
            absolute_sum = fsum(float(term) for term in terms)
        except OverflowError:
            row_bounds[row] = float("inf")
            continue
        if not np.isfinite(absolute_sum):
            row_bounds[row] = float("inf")
            continue

        operations = max(stop - start, 1)
        factor = 32.0 * eps * (operations + 1)
        if factor >= 1.0:
            row_bounds[row] = float("inf")
            continue
        nonzero_operands = (magnitudes > 0.0) & (vector_magnitude[columns] > 0.0)
        underflow_terms = int(np.count_nonzero(nonzero_operands & (terms < np.finfo(float).tiny)))
        subtraction_underflow = int(float(rhs_magnitude[row]) > 0.0 or float(product_magnitude[row]) > 0.0)
        with np.errstate(over="ignore", under="ignore", invalid="ignore"):
            bound = (
                factor * absolute_sum
                + 32.0 * eps * (float(rhs_magnitude[row]) + float(product_magnitude[row]))
                + 32.0 * smallest * (underflow_terms + subtraction_underflow)
            )
        if np.isfinite(bound) and bound > 0.0:
            bound = float(np.nextafter(bound * (1.0 + 32.0 * eps), float("inf")))
        row_bounds[row] = bound
    return row_bounds


def _real_float64_sparse_matvec_roundoff_bound(
    matrix: csr_matrix,
    rhs: np.ndarray,
    solution: np.ndarray,
    product: np.ndarray,
) -> np.ndarray:
    """Return a componentwise forward-error bound for a real float64 CSR matvec.

    Under IEEE-754 round-to-nearest with gradual underflow, a row containing
    ``k`` stored entries performs at most ``2*k`` rounded scalar operations
    (multiplication and accumulation). For normal-range operations, the
    standard bound is ``gamma_(2k) * sum(abs(a_j*x_j))``. The additive terms
    cover underflow in products/accumulations and the final ``product-rhs``
    subtraction. This bounds the represented-system residual calculation; it
    does not bound the forward error of the linear-system solution.
    """
    eps = np.finfo(np.float64).eps
    unit_roundoff = eps / 2.0
    smallest = np.nextafter(np.float64(0.0), np.float64(1.0))
    one_minus_u = 1.0 - unit_roundoff
    row_bounds = np.zeros(matrix.shape[0], dtype=np.float64)
    vector = np.asarray(solution, dtype=np.float64)
    rhs_values = np.asarray(rhs, dtype=np.float64)
    product_values = np.asarray(product, dtype=np.float64)
    vector_magnitude = np.abs(vector)
    rhs_magnitude = np.abs(rhs_values)
    product_magnitude = np.abs(product_values)

    if not (
        np.all(np.isfinite(matrix.data))
        and np.all(np.isfinite(vector_magnitude))
        and np.all(np.isfinite(rhs_magnitude))
        and np.all(np.isfinite(product_magnitude))
    ):
        return np.full(matrix.shape[0], float("inf"), dtype=np.float64)

    for row in range(matrix.shape[0]):
        start, stop = int(matrix.indptr[row]), int(matrix.indptr[row + 1])
        row_data = np.abs(matrix.data[start:stop])
        columns = matrix.indices[start:stop]
        count = stop - start
        operation_count = 2 * count
        operation_product = (
            0.0
            if operation_count == 0
            else float(np.nextafter(operation_count * unit_roundoff, float("inf")))
        )
        if operation_product >= 0.5:
            row_bounds[row] = float("inf")
            continue

        with np.errstate(over="ignore", under="ignore", invalid="ignore"):
            vector_row = vector_magnitude[columns]
            nonzero_products = (row_data > 0.0) & (vector_row > 0.0)
            rounded_products = row_data * vector_row

        if not np.any(nonzero_products):
            # Every product and accumulation is exactly zero, even if the CSR
            # row stores explicit zeros.
            dot_bound = 0.0
        else:
            with np.errstate(over="ignore", under="ignore", invalid="ignore"):
                # If p=fl(|a*x|), then the exact product is bounded by
                # (p + eta)/(1-u). eta is deliberately a full minimum
                # subnormal, covering the <= eta/2 underflow error with slack.
                product_plus_underflow = np.where(
                    nonzero_products,
                    np.nextafter(rounded_products + smallest, float("inf")),
                    0.0,
                )
                product_upper = np.where(
                    nonzero_products,
                    np.nextafter(product_plus_underflow / one_minus_u, float("inf")),
                    0.0,
                )
            if not np.all(np.isfinite(product_upper)):
                row_bounds[row] = float("inf")
                continue

            try:
                absolute_sum_upper = fsum(float(value) for value in product_upper)
            except OverflowError:
                row_bounds[row] = float("inf")
                continue
            if not np.isfinite(absolute_sum_upper):
                row_bounds[row] = float("inf")
                continue
            # math.fsum is faithfully rounded on supported CPython builds;
            # two outward steps cover its documented rare double-rounding
            # case and the final conversion to binary64.
            absolute_sum_upper = _round_up_nonnegative(absolute_sum_upper)
            absolute_sum_upper = _round_up_nonnegative(absolute_sum_upper)

            denominator_lower = float(
                np.nextafter(1.0 - operation_product, float("-inf"))
            )
            if denominator_lower <= 0.0:
                row_bounds[row] = float("inf")
                continue
            gamma = float(
                np.nextafter(operation_product / denominator_lower, float("inf"))
            )
            # At most m additive eta/2 underflow errors may be amplified by
            # later operations. Since m*u < 1/2 here, m*eta is a conservative
            # allowance for that amplification.
            underflow_allowance = float(
                np.nextafter(operation_count * smallest, float("inf"))
            )
            with np.errstate(over="ignore", under="ignore", invalid="ignore"):
                relative_dot_bound = _round_up_nonnegative(gamma * absolute_sum_upper)
                dot_bound = _round_up_nonnegative(relative_dot_bound + underflow_allowance)

        # The residual subtraction is separately rounded after the matvec.
        # Add eta rather than eta/2 to cover gradual underflow conservatively.
        with np.errstate(over="ignore", under="ignore", invalid="ignore"):
            subtraction_scale = float(
                np.nextafter(
                    float(rhs_magnitude[row]) + float(product_magnitude[row]),
                    float("inf"),
                )
            )
            subtraction_relative_bound = _round_up_nonnegative(
                unit_roundoff * subtraction_scale
            )
            subtraction_underflow = (
                0.0
                if float(rhs_values[row]) == float(product_values[row])
                else float(smallest)
            )
            subtraction_bound = (
                _round_up_nonnegative(subtraction_relative_bound + subtraction_underflow)
            )
            row_bound = _round_up_nonnegative(dot_bound + subtraction_bound)
        if np.isfinite(row_bound) and row_bound > 0.0:
            row_bound = float(np.nextafter(row_bound, float("inf")))
        row_bounds[row] = row_bound
    return row_bounds


@dataclass(frozen=True)
class LinearSolveInfo:
    """Metadata for one linear solve."""

    method: str
    iterations: int
    residual_norm: float
    converged: bool
    preconditioner: str = "none"
    residual_history: list[float] = field(default_factory=list)
    backend: str = "scipy"
    initial_residual_norm: float = 0.0
    relative_residual_norm: float = 0.0
    tolerance: float | None = None
    termination_reason: str = "converged"
    direct_refinement_iterations: int = 0

    def to_dict(self) -> dict[str, float | int | str | bool | list[float] | None]:
        return {
            "method": self.method,
            "iterations": self.iterations,
            "residual_norm": self.residual_norm,
            "converged": self.converged,
            "preconditioner": self.preconditioner,
            "residual_history": self.residual_history,
            "backend": self.backend,
            "initial_residual_norm": self.initial_residual_norm,
            "relative_residual_norm": self.relative_residual_norm,
            "tolerance": self.tolerance,
            "termination_reason": self.termination_reason,
            "direct_refinement_iterations": self.direct_refinement_iterations,
        }


class ReusableSparseFactorization:
    """Factorize one sparse matrix once and solve multiple right-hand sides."""

    def __init__(self, matrix: csr_matrix, parameters: dict[str, Any] | None = None) -> None:
        _require_exact_integer_input(matrix.data, "splu_reuse")
        self.matrix = matrix.tocsr()
        self.parameters = dict(parameters or {})
        validate_residual_failure_tolerance(self.parameters)
        self.factorization_count = 1
        self.solve_count = 0
        self.factorization_seconds = 0.0
        self.solve_seconds_total = 0.0
        self.last_solve_seconds = 0.0
        started = perf_counter()
        try:
            self._factor = splu(self.matrix.tocsc())
        except (RuntimeError, ValueError) as exc:
            raise NumericalConvergenceError(f"Sparse LU factorization failed: {exc}") from exc
        self.factorization_seconds = perf_counter() - started

    def solve(self, rhs: np.ndarray) -> tuple[np.ndarray, LinearSolveInfo]:
        """Solve one right-hand side and validate the normalized residual."""
        _require_exact_integer_input(rhs, "splu_reuse")
        rhs_original = np.asarray(rhs)
        rhs_array = _promote_array_exact(
            rhs_original, np.dtype(np.float64), "splu_reuse", "right-hand side"
        )
        started = perf_counter()
        try:
            solution = np.asarray(self._factor.solve(rhs_array), dtype=float)
        except (FloatingPointError, RuntimeError, ValueError) as exc:
            raise NumericalConvergenceError(f"Reusable sparse solve failed: {exc}") from exc
        elapsed = perf_counter() - started
        self.solve_count += 1
        self.last_solve_seconds = elapsed
        self.solve_seconds_total += elapsed
        residual, relative = LinearSystemSolver._validated_residual_metrics(
            self.matrix,
            rhs_original,
            solution,
            "splu_reuse",
            self.parameters,
        )
        return solution, LinearSolveInfo(
            "splu_reuse",
            1,
            residual,
            True,
            residual_history=[residual],
            initial_residual_norm=stable_l2_norm(rhs_array),
            relative_residual_norm=relative,
            tolerance=_reported_tolerance("splu_reuse", self.parameters),
        )


class LinearSystemSolver:
    """Solve sparse linear systems with selectable algorithms."""

    @staticmethod
    def factorize(
        matrix: csr_matrix,
        *,
        parameters: dict[str, Any] | None = None,
    ) -> ReusableSparseFactorization:
        """Return a reusable direct sparse factorization."""
        return ReusableSparseFactorization(matrix, parameters)

    def solve(
        self,
        matrix: csr_matrix,
        rhs: np.ndarray,
        *,
        method: str,
        parameters: dict[str, Any] | None = None,
    ) -> tuple[np.ndarray, LinearSolveInfo]:
        parameters = parameters or {}
        _require_exact_integer_input(matrix.data, method)
        _require_exact_integer_input(rhs, method)
        validate_residual_failure_tolerance(parameters)
        normalized = method.lower()
        if normalized == "auto":
            raise ValueError("LinearSystemSolver.solve requires an effective method; resolve 'auto' through LinearSolverPolicy.")
        backend = select_backend(parameters.get("backend", "auto"), problem_size=matrix.shape[0], parameters=parameters)
        if backend.selected == "petsc":
            solution, iterations, _ = solve_with_petsc(matrix, rhs, normalized, parameters)
            residual, relative = self._validated_residual_metrics(matrix, rhs, solution, normalized, parameters)
            initial = stable_l2_norm(np.asarray(rhs, dtype=float))
            return solution, LinearSolveInfo(
                normalized,
                iterations,
                residual,
                True,
                str(parameters.get("preconditioner", "none")),
                residual_history=[residual],
                backend="petsc",
                initial_residual_norm=initial,
                relative_residual_norm=relative,
                tolerance=_reported_tolerance(normalized, parameters),
            )
        if normalized in {"direct", "spsolve"}:
            try:
                with warnings.catch_warnings():
                    warnings.simplefilter("error", MatrixRankWarning)
                    solution = np.asarray(spsolve(matrix, rhs), dtype=float)
            except MatrixRankWarning as exc:
                raise NumericalConvergenceError("Direct sparse solve failed because the matrix is singular.") from exc
            except (FloatingPointError, RuntimeError, ValueError) as exc:
                raise NumericalConvergenceError(f"Direct sparse solve failed: {exc}") from exc
            solution, refinement_iterations = self._refine_direct_solution(matrix, rhs, solution, parameters)
            try:
                residual, relative = self._validated_residual_metrics(matrix, rhs, solution, normalized, parameters)
            except NumericalConvergenceError as exc:
                exc.diagnostics.update(
                    {
                        "direct_refinement_enabled": refinement_iterations > 0,
                        "direct_refinement_iterations": refinement_iterations,
                    }
                )
                raise
            initial = stable_l2_norm(np.asarray(rhs, dtype=float))
            return solution, LinearSolveInfo(
                normalized,
                1,
                residual,
                True,
                residual_history=[residual],
                initial_residual_norm=initial,
                relative_residual_norm=relative,
                tolerance=_reported_tolerance(normalized, parameters),
                direct_refinement_iterations=refinement_iterations,
            )
        if normalized in {"cg", "conjugate_gradient"}:
            return self._iterative(cg, matrix, rhs, "cg", parameters)
        if normalized == "gmres":
            return self._iterative(gmres, matrix, rhs, "gmres", parameters)
        if normalized == "bicgstab":
            return self._iterative(bicgstab, matrix, rhs, "bicgstab", parameters)
        if normalized == "minres":
            return self._iterative_minres(matrix, rhs, parameters)
        raise ValueError(f"Unsupported linear method {method!r}.")

    def solve_complex(
        self,
        matrix: csr_matrix,
        rhs: np.ndarray,
        *,
        parameters: dict[str, Any] | None = None,
        experimental_exact_residual: bool = False,
        guard_observer=None,
        exact_residual_check=None,
        rejected_operands_observer=None,
    ) -> tuple[np.ndarray, LinearSolveInfo]:
        """Solve one complex sparse system used by harmonic response."""

        params = parameters or {}
        _require_exact_integer_input(matrix.data, "direct_frequency")
        _require_exact_integer_input(rhs, "direct_frequency")
        validate_residual_failure_tolerance(params)
        backend = select_backend("scipy", problem_size=matrix.shape[0], parameters=params)
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("error", MatrixRankWarning)
                solution = np.asarray(spsolve(matrix.tocsc(), np.asarray(rhs, dtype=complex)), dtype=complex)
        except MatrixRankWarning as exc:
            raise NumericalConvergenceError("Complex sparse solve failed because the matrix is singular.") from exc
        except (FloatingPointError, RuntimeError, ValueError) as exc:
            raise NumericalConvergenceError(f"Complex sparse solve failed: {exc}") from exc
        options = {}
        if experimental_exact_residual or guard_observer is not None:
            options.update(experimental_exact_residual=experimental_exact_residual, guard_observer=guard_observer)
        if exact_residual_check is not None:
            options["exact_residual_check"] = exact_residual_check
        try:
            residual, relative = self._validated_residual_metrics(
                matrix, rhs, solution, "direct_frequency", params, **options,
            )
        except NumericalConvergenceError as exc:
            if rejected_operands_observer is not None:
                rejected_operands_observer(matrix, rhs, solution, exc)
            raise
        return solution, LinearSolveInfo(
            "direct_frequency",
            1,
            residual,
            True,
            backend=backend.selected,
            initial_residual_norm=stable_l2_norm(np.asarray(rhs, dtype=complex)),
            relative_residual_norm=relative,
            tolerance=_reported_tolerance("direct_frequency", params),
        )

    @staticmethod
    def _iterative(
        solver: object,
        matrix: csr_matrix,
        rhs: np.ndarray,
        method: str,
        parameters: dict[str, Any],
    ) -> tuple[np.ndarray, LinearSolveInfo]:
        iterations = 0
        residual_history: list[float] = []
        preconditioner = LinearSystemSolver._preconditioner(matrix, parameters)

        def callback(state: object) -> None:
            nonlocal iterations
            iterations += 1
            residual_history.append(LinearSystemSolver._callback_residual(matrix, rhs, state))

        kwargs = {
            "rtol": float(parameters.get("rtol", 1.0e-10)),
            "atol": float(parameters.get("atol", 0.0)),
            "maxiter": parameters.get("maxiter"),
            "M": preconditioner,
            "callback": callback,
        }
        if method == "gmres":
            kwargs["callback_type"] = "legacy"
            if parameters.get("restart") is not None:
                kwargs["restart"] = int(parameters["restart"])
        solution, info = solver(matrix, rhs, **kwargs)
        if info != 0:
            reason = "iteration limit reached" if info > 0 else "illegal input or numerical breakdown"
            raise NumericalConvergenceError(
                f"{method} did not converge ({reason}, info={info}).",
                diagnostics={"iterations": iterations, "solver_info": int(info)},
            )
        residual, relative = LinearSystemSolver._validated_residual_metrics(matrix, rhs, solution, method, parameters)
        LinearSystemSolver._append_final_residual(residual_history, residual)
        return solution, LinearSolveInfo(
            method,
            iterations,
            residual,
            True,
            str(parameters.get("preconditioner", "none")),
            residual_history=residual_history,
            initial_residual_norm=stable_l2_norm(np.asarray(rhs, dtype=float)),
            relative_residual_norm=relative,
            tolerance=_reported_tolerance(method, parameters),
        )

    @staticmethod
    def _iterative_minres(
        matrix: csr_matrix,
        rhs: np.ndarray,
        parameters: dict[str, Any],
    ) -> tuple[np.ndarray, LinearSolveInfo]:
        iterations = 0
        residual_history: list[float] = []
        preconditioner = LinearSystemSolver._preconditioner(matrix, parameters)

        def callback(state: object) -> None:
            nonlocal iterations
            iterations += 1
            residual_history.append(LinearSystemSolver._callback_residual(matrix, rhs, state))

        solution, info = minres(
            matrix,
            rhs,
            rtol=float(parameters.get("rtol", 1.0e-10)),
            maxiter=parameters.get("maxiter"),
            M=preconditioner,
            callback=callback,
        )
        if info != 0:
            reason = "iteration limit reached" if info > 0 else "illegal input or numerical breakdown"
            raise NumericalConvergenceError(
                f"minres did not converge ({reason}, info={info}).",
                diagnostics={"iterations": iterations, "solver_info": int(info)},
            )
        residual, relative = LinearSystemSolver._validated_residual_metrics(matrix, rhs, solution, "minres", parameters)
        LinearSystemSolver._append_final_residual(residual_history, residual)
        return solution, LinearSolveInfo(
            "minres",
            iterations,
            residual,
            True,
            str(parameters.get("preconditioner", "none")),
            residual_history=residual_history,
            initial_residual_norm=stable_l2_norm(np.asarray(rhs, dtype=float)),
            relative_residual_norm=relative,
            tolerance=_reported_tolerance("minres", parameters),
        )

    @staticmethod
    def _preconditioner(matrix: csr_matrix, parameters: dict[str, Any]) -> LinearOperator | None:
        supplied = parameters.get("_preconditioner_operator")
        if supplied is not None:
            if not isinstance(supplied, LinearOperator):
                raise ValueError("_preconditioner_operator must be a scipy LinearOperator.")
            return supplied
        name = str(parameters.get("preconditioner", "none")).lower()
        if name in {"none", ""}:
            return None
        if name == "ilu":
            factor = spilu(
                matrix.tocsc(),
                drop_tol=float(parameters.get("ilu_drop_tol", 1.0e-4)),
                fill_factor=float(parameters.get("ilu_fill_factor", 10.0)),
            )

            def matvec_ilu(vector: np.ndarray) -> np.ndarray:
                return factor.solve(vector)

            return LinearOperator(matrix.shape, matvec=matvec_ilu, dtype=float)
        if name != "jacobi":
            raise ValueError(f"Unsupported preconditioner {name!r}.")
        diagonal = matrix.diagonal()
        inverse = np.zeros_like(diagonal, dtype=float)
        mask = np.abs(diagonal) > 1.0e-30
        inverse[mask] = 1.0 / diagonal[mask]

        def matvec(vector: np.ndarray) -> np.ndarray:
            return inverse * vector

        return LinearOperator(matrix.shape, matvec=matvec, dtype=float)

    @staticmethod
    def _callback_residual(matrix: csr_matrix, rhs: np.ndarray, state: object) -> float:
        value = np.asarray(state)
        if value.ndim == 0:
            return float(abs(value.item()))
        return stable_l2_norm(matrix @ value - rhs)

    @staticmethod
    def _append_final_residual(history: list[float], residual: float) -> None:
        if not history or not np.isclose(history[-1], residual, rtol=1.0e-12, atol=1.0e-30):
            history.append(float(residual))

    @staticmethod
    def _refine_direct_solution(
        matrix: csr_matrix,
        rhs: np.ndarray,
        solution: np.ndarray,
        parameters: dict[str, Any],
    ) -> tuple[np.ndarray, int]:
        """Optionally improve a direct solution without changing its gate.

        This is an opt-in R&D aid for ill-conditioned sparse tangents.  It
        never relaxes the residual threshold: the final candidate still goes
        through ``_validated_residual_metrics`` unchanged.  With the default
        of zero iterations the legacy direct path is bit-for-bit unchanged.
        """
        exact_refinement = parameters.get("_exact_direct_refinement", False) is True
        raw_steps = 2 if exact_refinement else parameters.get("experimental_direct_refinement_steps", 0)
        if isinstance(raw_steps, bool) or not isinstance(raw_steps, (int, np.integer)):
            raise ValueError("experimental_direct_refinement_steps must be a non-negative integer.")
        steps = int(raw_steps)
        if steps < 0:
            raise ValueError("experimental_direct_refinement_steps must be non-negative.")
        limit = validate_residual_failure_tolerance(parameters)
        if steps == 0:
            return solution, 0
        current = np.asarray(solution, dtype=float).copy()
        performed = 0
        for _ in range(steps):
            # Use the same gate as the returned solution. Cancellation can
            # make the rounded matvec look exact even when the gate rejects.
            defects: list[np.ndarray] = []
            try:
                LinearSystemSolver._validated_residual_metrics(
                    matrix, rhs, current, "direct", parameters, rejected_real_defects=defects,
                )
            except NumericalConvergenceError:
                if defects:
                    correction_rhs = defects[0]
                else:
                    # Only the experimental floating-point path may continue
                    # without an exact defect, and only for a raw failure.
                    _, relative = LinearSystemSolver._raw_residual_metrics(matrix, rhs, current)
                    if exact_refinement or not np.isfinite(relative) or relative <= limit:
                        raise
                    correction_rhs = np.asarray(rhs, dtype=float) - matrix @ current
            else:
                break
            try:
                with warnings.catch_warnings():
                    warnings.simplefilter("error", MatrixRankWarning)
                    correction = np.asarray(spsolve(matrix, correction_rhs), dtype=float)
            except MatrixRankWarning as exc:
                raise NumericalConvergenceError(
                    "Direct iterative refinement failed because the matrix is singular.",
                    diagnostics={"direct_refinement_iterations": performed},
                ) from exc
            except (FloatingPointError, RuntimeError, ValueError) as exc:
                raise NumericalConvergenceError(
                    f"Direct iterative refinement failed: {exc}",
                    diagnostics={"direct_refinement_iterations": performed},
                ) from exc
            if not np.all(np.isfinite(correction)):
                raise NumericalConvergenceError(
                    "Direct iterative refinement produced a non-finite correction.",
                    diagnostics={"direct_refinement_iterations": performed + 1},
                )
            current += correction
            performed += 1
        return current, performed

    @staticmethod
    def _raw_residual_metrics(
        matrix: csr_matrix,
        rhs: np.ndarray,
        solution: np.ndarray,
    ) -> tuple[float, float]:
        matrix_wide, rhs_wide, solution_wide = _promote_residual_inputs(
            matrix, rhs, solution, "residual calculation"
        )
        product = matrix_wide @ solution_wide
        residual = stable_l2_norm(product - rhs_wide)
        reference = max(stable_l2_norm(rhs_wide), stable_l2_norm(product))
        return residual, relative_residual_ratio(residual, reference)

    @staticmethod
    def _validated_residual(
        matrix: csr_matrix,
        rhs: np.ndarray,
        solution: np.ndarray,
        method: str,
        parameters: dict[str, Any],
    ) -> float:
        if not np.all(np.isfinite(solution)):
            raise NumericalConvergenceError(f"{method} produced a non-finite solution.")
        residual, _ = LinearSystemSolver._validated_residual_metrics(matrix, rhs, solution, method, parameters)
        return residual

    @staticmethod
    def _validated_residual_metrics(
        matrix: csr_matrix,
        rhs: np.ndarray,
        solution: np.ndarray,
        method: str,
        parameters: dict[str, Any],
        *,
        experimental_exact_residual: bool = False,
        guard_observer=None,
        exact_residual_check=None,
        rejected_real_defects: list[np.ndarray] | None = None,
    ) -> tuple[float, float]:
        solution_array = np.asarray(solution)
        if not np.all(np.isfinite(solution_array)):
            kind = "nan" if np.any(np.isnan(solution_array)) else "inf"
            raise NumericalConvergenceError(
                f"{method} produced a non-finite solution.", diagnostics={"nonfinite": kind}
            )
        matrix, rhs, solution = _promote_residual_inputs(matrix, rhs, solution, method)
        product = matrix @ solution
        residual_vector = product - rhs
        residual = stable_l2_norm(residual_vector)
        reference = max(stable_l2_norm(rhs), stable_l2_norm(product))
        relative = relative_residual_ratio(residual, reference)
        limit = validate_residual_failure_tolerance(parameters)
        if not np.isfinite(residual) or not np.isfinite(relative):
            raise NumericalConvergenceError(f"{method} produced a non-finite residual.")
        if relative > limit and method in {"direct", "spsolve"} and not np.iscomplexobj(solution):
            from solveur.core.solvers.exact_real_residual import real_residual_metrics
            try:
                accepted, precise_norm, precise_relative, defect = real_residual_metrics(matrix, rhs, solution, limit)
            except (ArithmeticError, ValueError, TimeoutError, MemoryError):
                pass
            else:
                if accepted:
                    if guard_observer is not None:
                        guard_observer(dict(decision="ACCEPT_EXACT_REAL", relative=precise_relative, limit=limit))
                    return precise_norm, precise_relative
                if rejected_real_defects is not None:
                    rejected_real_defects.append(defect)
        if relative > limit:
            if guard_observer is not None:
                guard_observer(dict(decision="REJECT_RAW", relative=relative, limit=limit))
            rhs_inf = float(np.max(np.abs(rhs), initial=0.0))
            solution_inf = float(np.max(np.abs(solution), initial=0.0))
            product_inf = float(np.max(np.abs(product), initial=0.0))
            matrix_inf = float(np.max(np.asarray(np.abs(matrix).sum(axis=1)).ravel(), initial=0.0))
            backward_denominator = matrix_inf * solution_inf + rhs_inf
            backward_error = (
                float(np.max(np.abs(residual_vector), initial=0.0)) / backward_denominator
                if backward_denominator > 0.0
                else float("inf")
            )
            raise NumericalConvergenceError(
                f"{method} residual is abnormal: relative={relative:.6e}, allowed={limit:.6e}.",
                diagnostics={
                    "matrix_shape": list(matrix.shape),
                    "matrix_nnz": int(matrix.nnz),
                    "matrix_inf_norm": matrix_inf,
                    "rhs_inf_norm": rhs_inf,
                    "solution_inf_norm": solution_inf,
                    "product_inf_norm": product_inf,
                    "residual_norm": residual,
                    "relative_residual": relative,
                    "residual_failure_tolerance": limit,
                    "backward_error_eta_inf": backward_error,
                },
            )
        roundoff_vector = _sparse_matvec_roundoff_bound(matrix, rhs, solution, product)
        roundoff_norm = stable_l2_norm(roundoff_vector)
        rhs_norm = stable_l2_norm(rhs)
        product_norm = stable_l2_norm(product)
        norm_factor = float(
            np.nextafter(
                32.0 * np.finfo(float).eps * max(rhs.size, product.size, 1),
                float("inf"),
            )
        )
        with np.errstate(over="ignore", under="ignore", invalid="ignore"):
            upper_norm_factor = float(
                np.nextafter(1.0 + norm_factor, float("inf"))
            )
            lower_norm_factor = float(
                np.nextafter(1.0 - norm_factor, float("-inf"))
            )
            roundoff_norm_upper = _round_up_nonnegative(roundoff_norm * upper_norm_factor)
            residual_sum_upper = _round_up_nonnegative(residual + roundoff_norm_upper)
            residual_upper_bound = _round_up_nonnegative(residual_sum_upper * upper_norm_factor)
            # stable_l2_norm scales by the maximum component before squaring.
            # The scaled norm is therefore at least one; 32*eps*n is a
            # conservative margin for component scaling, products, reduction,
            # sqrt and final rescaling. Large dimensions that invalidate this
            # margin fail closed.
            rhs_norm_lower = _round_down_nonnegative(rhs_norm * lower_norm_factor)
            product_minus_error_lower = _round_down_nonnegative(
                product_norm - roundoff_norm_upper
            )
            product_norm_lower = _round_down_nonnegative(
                product_minus_error_lower * lower_norm_factor
            )
            reference_lower_bound = max(rhs_norm_lower, product_norm_lower)
            relative_upper_bound = _round_up_nonnegative(
                relative_residual_ratio(residual_upper_bound, reference_lower_bound)
            )
        rejected_by_bound = norm_factor >= 1.0 or not np.isfinite(relative_upper_bound) or relative_upper_bound > limit
        if not rejected_by_bound:
            if guard_observer is not None:
                guard_observer(dict(decision="ACCEPT_FAST", relative=relative, limit=limit,
                                    upper_bound=relative_upper_bound))
            return residual, relative
        precise = None
        decision = "REJECT_BOUND"
        retry_seconds = None
        exact_unavailable = None
        if experimental_exact_residual and exact_residual_check is None:
            from solveur.core.solvers.exact_residual import exact_complex_residual

            exact_residual_check = exact_complex_residual
        if (exact_residual_check is not None and method == "direct_frequency" and limit == 1e-7
                and relative_upper_bound > limit):
            started = perf_counter()
            try:
                accepted, precise = exact_residual_check(matrix, rhs, solution, limit)
            except (ArithmeticError, ValueError, MemoryError, TimeoutError) as exc:
                decision = "REJECT_EXACT_UNAVAILABLE"
                if not experimental_exact_residual:
                    exact_unavailable = str(exc)
            else:
                decision = "ACCEPT_EXACT" if accepted else "REJECT_EXACT"
            retry_seconds = perf_counter() - started
        if method in {"direct", "spsolve"} and not np.iscomplexobj(solution):
            from solveur.core.solvers.exact_real_residual import real_residual_metrics
            try:
                accepted, precise_norm, precise_relative, defect = real_residual_metrics(matrix, rhs, solution, limit)
            except (ArithmeticError, ValueError, TimeoutError, MemoryError) as exc:
                exact_unavailable = str(exc)
            else:
                if accepted:
                    if guard_observer is not None:
                        guard_observer(dict(decision="ACCEPT_EXACT_REAL", relative=precise_relative,
                                            limit=limit, upper_bound=relative_upper_bound))
                    return precise_norm, precise_relative
                if rejected_real_defects is not None:
                    rejected_real_defects.append(defect)
                decision = "REJECT_EXACT_REAL"
        if guard_observer is not None:
            record = dict(decision=decision, relative=relative, limit=limit,
                          upper_bound=relative_upper_bound, precise_relative=precise,
                          exact_evaluation_seconds=retry_seconds)
            if exact_unavailable is not None:
                record["exact_unavailable_reason"] = exact_unavailable
            guard_observer(record)
        if decision != "ACCEPT_EXACT":
            raise NumericalConvergenceError(
                f"{method} cannot demonstrate residual convergence within floating-point roundoff "
                f"(relative upper bound={relative_upper_bound:.6e}, allowed={limit:.6e}).",
                diagnostics={
                    "residual_norm": residual,
                    "relative_residual": relative,
                    "matvec_roundoff_bound": roundoff_norm,
                    "norm_relative_roundoff_factor": norm_factor,
                    "relative_residual_upper_bound": relative_upper_bound,
                    "residual_failure_tolerance": limit,
                },
            )
        return residual, relative


def _reported_tolerance(method: str, parameters: dict[str, Any]) -> float | None:
    if method.lower() in {"direct", "spsolve", "splu", "direct_frequency"}:
        return float(parameters.get("residual_failure_tolerance", 1.0e-7))
    return float(parameters.get("rtol", 1.0e-10))
