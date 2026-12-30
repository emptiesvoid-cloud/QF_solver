"""Scalar comparison and convergence on stored, finite observations."""

from __future__ import annotations

import math
from collections.abc import Sequence
from decimal import Context, Decimal
from fractions import Fraction
from typing import Any

from solveur.core.errors import InputValidationError
from solveur.verification.vnv_types import VnvQuantitySpec


def _finite(value: object) -> bool:
    return type(value) is int or (type(value) is float and math.isfinite(value))


def _represent(value: Fraction | None) -> float | None:
    """Never serialize infinity or round a nonzero quotient to a displayed zero."""
    if value is None:
        return None
    try:
        shown = float(value)
    except OverflowError:
        return None
    return None if shown == 0 and value else shown


def metric_error(qf: float, reference: float, spec: VnvQuantitySpec) -> dict[str, Any]:
    """Evaluate the inequality before rounding errors for JSON and plotting."""
    if not all(_finite(value) for value in (qf, reference, spec.absolute_floor, spec.limit)):
        raise InputValidationError("Scalar observations, floors and limits must be finite numbers.")
    if spec.absolute_floor < 0 or spec.limit <= 0 or spec.metric not in {"absolute_error", "relative_error"}:
        raise InputValidationError("Invalid scalar error contract.")
    difference = abs(Fraction(qf) - Fraction(reference))
    magnitude = abs(Fraction(reference))
    scale = max(magnitude, Fraction(spec.absolute_floor))
    relative = difference / magnitude if magnitude else None
    scaled = difference / scale if scale else None
    applies_floor = scale > magnitude
    reason = "absolute_difference"
    metric: Fraction | None = difference
    if spec.metric == "relative_error":
        metric = scaled
        reason = "declared_floor" if applies_floor else "relative_difference"
        if not scale:
            reason = "undefined_relative_error"
        elif applies_floor and not spec.floor_declared:
            metric = None
            reason = "normalization_requires_explicit_floor"
    shown = _represent(metric)
    if metric is None:
        status = "INCONCLUSIVE"
    elif metric > Fraction(spec.limit):
        status = "FAIL"
    elif shown is None:
        status = "INCONCLUSIVE"
    else:
        status = "PASS"
    if metric is not None and shown is None:
        reason = "metric_outside_binary64_range"
    return {
        "absolute_error": _represent(difference),
        "relative_error": _represent(relative),
        "scaled_error": _represent(scaled),
        "absolute_floor": spec.absolute_floor,
        "floor_declared": spec.floor_declared,
        "normalization": float(scale) if spec.metric == "relative_error" and scale else None,
        "metric_value": shown,
        "metric_reason": reason,
        "status": status,
    }


def _centered_logs(samples: list[Fraction]) -> tuple[list[Fraction], Fraction]:
    """Enclose natural logs independently of the caller's decimal context.

    Decimal.ln is correctly rounded. Allow one last-place unit per nonzero
    logarithm, then bound the rounding of the mean by the largest radius.
    All sums and products after the logarithms are rational.
    """
    context = Context(prec=70)
    centers = []
    radius = Fraction(0)
    for value in samples:
        a = context.ln(Decimal(value.numerator))
        b = context.ln(Decimal(value.denominator))
        centers.append(Fraction(a) - Fraction(b))
        ulps = (Fraction(10) ** (z.adjusted() - context.prec + 1) for z in (a, b) if z)
        radius = max(radius, sum(ulps, Fraction(0)))
    mean = sum(centers, Fraction(0)) / len(centers)
    return [v - mean for v in centers], 2 * radius


def _equal_at_bound(x: list[Fraction], y: list[Fraction], bound: Fraction) -> bool:
    """Certify exact powers and reflected log samples by rational identities."""
    p, q = bound.as_integer_ratio()
    if max(p, q) > 32:
        return False  # Avoid huge integer powers for non-dyadic input thresholds.
    # If log(h) is symmetric about its mean, reflected samples have
    # opposite weights. Certify equality by testing that their residuals
    # q*log(e) - p*log(h) coincide, without evaluating any logarithms.
    # This includes the zero-weight centre of an odd-length series.
    if all(a * b == x[0] * x[-1] for a, b in zip(x, reversed(x), strict=True)):
        return all(
            (y[i] / y[-1 - i]) ** q == (x[i] / x[-1 - i]) ** p
            for i in range(len(x) // 2)
        )
    return all((v / y[0]) ** q == (u / x[0]) ** p for u, v in zip(x[1:], y[1:], strict=True))


def _slope(sizes: list[Fraction], errors: list[Fraction], minimum: float | None) -> tuple[float | None, str, str]:
    x, dx = _centered_logs(sizes)
    y, dy = _centered_logs(errors)
    denominator = sum(v * v for v in x)
    numerator = sum(u * v for u, v in zip(x, y, strict=True))
    if not denominator:
        return None, "INCONCLUSIVE", "unresolved_log_spacing"
    observed = float(numerator / denominator)
    if minimum is None:
        return observed, "NOT_APPLICABLE", "no_order_requirement"
    # Assess the sign of cov(log h, log e - minimum * log h) before
    # rounding the slope for display. An overlapping interval is not a pass.
    bound = Fraction(minimum)
    delta = numerator - bound * denominator
    dz = dy + bound * dx
    radius = sum(abs(u) * dz + abs(v - bound * u) * dx + dx * dz for u, v in zip(x, y, strict=True))
    if delta > radius or delta < -radius:
        return observed, "PASS" if delta > 0 else "FAIL", "resolved_log_bound"
    if _equal_at_bound(sizes, errors, bound):
        return float(bound), "PASS", "equal_by_power_ratios"
    return observed, "INCONCLUSIVE", "unresolved_log_bound"


def order_fit(
    sizes: list[float],
    errors: Sequence[float | Fraction | None],
    resolution: float,
    minimum: float | None = None,
) -> dict[str, Any]:
    """Estimate a sample log slope only on the complete, resolved series.

    The resolution is expressed in metric units. A fitted slope is not a
    certificate of an asymptotic regime or a proof of mathematical exactness.
    """
    result: dict[str, Any] = {
        "observed_order": None,
        "order_reason": "insufficient_levels",
        "order_status": "INCONCLUSIVE" if minimum is not None else "NOT_APPLICABLE",
        "order_comparison": "not_measured",
        "sample_count": len(errors),
        "resolved_count": 0,
        "error_resolution": resolution,
        "trend": "unavailable",
        "monotonic": None,
    }
    if minimum is not None and (not _finite(minimum) or minimum < 0):
        raise InputValidationError("Minimum order must be finite and non-negative.")
    if len(errors) != len(sizes) or len(errors) < 3:
        return result
    if not _finite(resolution) or resolution < 0:
        raise InputValidationError("Convergence resolution must be finite and non-negative.")
    if not all(_finite(h) and h > 0 for h in sizes) or any(b >= a for a, b in zip(sizes, sizes[1:])):
        result["order_reason"] = "invalid_refinement"
        return result
    if not all(
        value is not None and (isinstance(value, Fraction) or _finite(value)) and value >= 0 for value in errors
    ):
        result["order_reason"] = "missing_or_invalid_metric"
        return result

    values = [Fraction(value) for value in errors if value is not None]
    result["resolved_count"] = sum(e > resolution for e in values)
    increasing = any(b - a > resolution for a, b in zip(values, values[1:]))
    result["monotonic"] = not increasing
    if increasing:
        result["trend"] = "increase_detected"
    elif len(set(values)) == 1:
        result["trend"] = "plateau"
    else:
        result["trend"] = "nonincreasing_within_resolution"
    if not any(values):
        result["order_reason"] = "all_observed_errors_zero"
    elif not result["resolved_count"]:
        result["order_reason"] = "resolution_limited"
    elif result["resolved_count"] < len(values):
        result["order_reason"] = "censored_series"
    else:
        observed, status, comparison = _slope([Fraction(h) for h in sizes], values, minimum)
        result["observed_order"] = observed
        result["order_status"] = status
        result["order_comparison"] = comparison
        result["order_reason"] = "measured_log_fit" if observed is not None else comparison
    return result
