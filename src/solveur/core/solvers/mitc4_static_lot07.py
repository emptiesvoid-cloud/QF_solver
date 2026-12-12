"""One direct correction for the frozen Lot 07 thin-plate witness."""

from dataclasses import replace
from fractions import Fraction

import numpy as np

from solveur.core.errors import NumericalConvergenceError


MODEL_SHA256 = "051fda966c7a4ec47b4a1a64d963dd9ec7d56c2687083c9e01ba8cca38b47992"
LIMIT = 1e-8
MAX_TERMS = 250_000
DIAGNOSTIC = "mitc4_lot07_free_residual"


def applies(model):
    settings = model.analysis
    if (
        (settings.type, settings.method) != ("linear_static", "direct")
        or settings.parameters
        or model.node_count != 1353
        or len(model.elements) != 1280
    ):
        return False
    from solveur.compatibility.mitc3_public_scope import model_sha256

    try:
        return model_sha256(model) == MODEL_SHA256
    except (TypeError, ValueError):
        return False


def _exact_action(matrix, displacement):
    if matrix.nnz > MAX_TERMS:
        raise NumericalConvergenceError("MITC4 Lot 07 residual exceeds its sparse term budget.")
    if any(v.dtype != np.float64 or not np.isfinite(v).all() for v in (matrix.data, displacement)):
        raise NumericalConvergenceError("MITC4 Lot 07 residual requires finite binary64 operands.")
    values = [Fraction(float(v)) for v in displacement]
    coefficients = matrix.data.tolist()
    indices = matrix.indices.tolist()
    ptr = matrix.indptr.tolist()
    return [
        sum(Fraction(coefficients[j]) * values[indices[j]] for j in range(start, end))
        for start, end in zip(ptr, ptr[1:])
    ]


def _measure(free_rows, loads, displacement):
    # Lc = 1 m for this witness. Force-equivalent scaling is the identity.
    exact_action = _exact_action(free_rows, displacement)
    exact_loads = [Fraction(float(v)) for v in loads]
    numerator = max(abs(a - f) for a, f in zip(exact_action, exact_loads, strict=True))
    denominator = max(max(map(abs, exact_action)), max(map(abs, exact_loads)))
    floating_action = free_rows @ displacement
    floating_denominator = max(np.max(abs(floating_action)), np.max(abs(loads)))
    if not denominator or not np.isfinite(floating_denominator) or floating_denominator == 0:
        raise NumericalConvergenceError("MITC4 Lot 07 residual normalization is undefined.")
    floating = float(np.max(abs(floating_action - loads)) / floating_denominator)
    passed = numerator * 100_000_000 <= denominator and floating <= LIMIT
    return {"exact": float(numerator / denominator), "binary64": floating, "pass": passed}


def correct(stiffness, loads, reduction, solution, info, solver, parameters):
    """Measure the returned full state, and attempt at most one reduced correction."""
    free = reduction.independent
    if (
        reduction.full_size != 8118
        or free.size != 7823
        or reduction.diagnostics["mpc_count"]
        or np.any(reduction.offset)
        or not np.array_equal(reduction.rhs, loads[free])
        or not np.isfinite(loads).all()
    ):
        raise NumericalConvergenceError("MITC4 Lot 07 residual requires the frozen homogeneous reduction.")
    return _correct(stiffness[free, :], loads[free], reduction, solution, info, solver, parameters)


def _correct(free_rows, free_loads, reduction, solution, info, solver, parameters):
    displacement = reduction.expand(solution)
    initial = _measure(free_rows, free_loads, displacement)
    summary = {
        "threshold": LIMIT,
        "corrections": 0,
        "initial": initial,
        "final": initial,
        "initial_native_l2": info.relative_residual_norm,
    }
    if initial["pass"]:
        return displacement, info, summary

    # Keep SciPy's historical initial spsolve. Its factor is not returned.
    action = _exact_action(reduction.matrix, solution)
    rhs = -np.array([float(a - Fraction(float(f))) for f, a in zip(reduction.rhs, action, strict=True)])
    summary["corrections"] = 1
    try:
        correction, _ = solver.solve(reduction.matrix, rhs, method="direct", parameters=parameters)
        corrected = solution + correction
        displacement = reduction.expand(corrected)
        summary["final"] = _measure(free_rows, free_loads, displacement)
        if not summary["final"]["pass"]:
            raise NumericalConvergenceError("MITC4 Lot 07 free residual exceeds 1e-8 after one correction.")
        residual, relative = solver._validated_residual_metrics(
            reduction.matrix, reduction.rhs, corrected, "direct", parameters
        )
    except NumericalConvergenceError as exc:
        exc.diagnostics[DIAGNOSTIC] = summary
        raise
    return displacement, replace(
        info, residual_norm=residual, relative_residual_norm=relative,
        residual_history=[*info.residual_history, residual], direct_refinement_iterations=1,
    ), summary
