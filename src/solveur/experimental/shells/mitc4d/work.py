"""Two-part local work evidence. Never added to the engine stiffness or used to clear a refusal."""

from __future__ import annotations

from fractions import Fraction
import math

import numpy as np

from .geometry import require

PREFIX = "work-low/v1/"
_LIMIT = Fraction(1, 100000000)
_HISTORICAL = Fraction.from_float(1e-8)


def _dyadic(a):
    """Integer array and common power-of-two denominator, including subnormals."""
    a = np.asarray(a)
    require(a.dtype == np.dtype("<f8") and np.isfinite(a).all(), "WORK_OPERAND")
    pairs = [float(v).as_integer_ratio() for v in a.flat]
    scale = max(d for _, d in pairs)
    return np.array([n * (scale // d) for n, d in pairs], dtype=object).reshape(a.shape), scale


def _inputs(rows, law, weights, high):
    require(rows.shape in ((4, 24, 1), (4, 24, 2), (4, 24, 3)), "WORK_OPERATOR")
    require(law.shape == (rows.shape[-1],) * 2 and np.array_equal(law, law.T), "WORK_LAW")
    require(weights.shape == (4,) and np.all(weights > 0) and high.shape == (24, 24), "WORK_SHAPE")
    return tuple(_dyadic(x) for x in (rows, law, weights, high))


def low_coefficients(rows, law, weights, high):
    """Producer. Round G-H once per coefficient before receiving any state."""
    (b, db), (c, dc), (w, dw), (h, dh) = _inputs(rows, law, weights, high)
    gram = np.sum(((b @ c) @ b.swapaxes(1, 2)) * w[:, None, None], axis=0)
    dg = db * db * dc * dw
    common = max(dg, dh)
    remainder = gram * (common // dg) - h * (common // dh)
    # Both operands of / are Python integers. Converting either first would lose bits.
    low = np.array([x / common for x in remainder.flat], dtype="<f8").reshape(24, 24)
    require(np.isfinite(low).all(), "WORK_OVERFLOW")
    return low


def _check_rounding(remainder, scale, low):
    """Check the rounding cell independently by integer midpoint comparisons."""
    # The exact difference must lie within half the spacing towards it.
    # frexp(0) reports exponent 0. Its rounding cell instead ends at half a subnormal.
    for r, value in zip(remainder.flat, low.flat, strict=True):
        if not r:
            require(value != 0 or not np.signbit(value), "WORK_ZERO_SIGN")
            continue
        x = float(value)
        if not x:
            require(bool(np.signbit(value)) == (r < 0), "WORK_ZERO_SIGN")
            # At the midpoint the even significand is zero. Keep the sign of G-H.
            require((abs(r) << 1075) <= scale, "WORK_LOW_ROUNDING")
            continue
        m, e = math.frexp(abs(x))
        step = max(-1074, e - 53 - int(m == 0.5 and (r < 0) == (x > 0)))
        delta = 2 * abs(r)
        spacing = scale
        if step < 0:
            delta <<= -step
        else:
            spacing <<= step
        require(delta <= spacing, "WORK_LOW_ROUNDING")
        if delta == spacing:
            n, d = x.as_integer_ratio()
            require(((n << max(0, -step)) // (d << max(0, step))) % 2 == 0, "WORK_LOW_TIE")


def _number(x):
    v = float(x)
    require(math.isfinite(v), "WORK_OVERFLOW")
    return v


def _outward(bound):
    value = _number(bound)
    if value < bound:
        value = math.nextafter(value, math.inf)
    require(math.isfinite(value), "WORK_BOUND_OVERFLOW")
    return value


def evaluate(rows, law, weights, high, low, q, direct):
    """Consumer behind the independent high/operator check in balance.

    The exact matrix contractions use only H, L and q. Neither the oracle
    strain work nor the construction residual supplies a matrix work term.
    """
    require(low.shape == (24, 24) and q.shape == (24,) and math.isfinite(direct), "WORK_STATE")
    (b, db), (c, dc), (w, dw), (h, dh) = _inputs(rows, law, weights, high)
    tail, dl = _dyadic(low)
    u, du = _dyadic(q)
    # Different contraction order from the producer. Stack all Gauss rows.
    left = b.transpose(1, 0, 2).reshape(24, -1)
    right = (c @ b.swapaxes(1, 2)) * w[:, None, None]
    gram = left @ right.reshape(-1, 24)
    dg = db * db * dc * dw
    common = max(dg, dh, dl)
    projection = gram * (common // dg) - h * (common // dh)
    remainder = projection - tail * (common // dl)
    _check_rounding(remainder, common, low)
    denom = 2 * du * du
    stored = Fraction(u @ (h @ u), denom * dh)
    correction = Fraction(u @ (tail @ u), denom * dl)
    enriched = stored + correction
    absolute = abs(u)
    projected_bound = Fraction(absolute @ (abs(projection) @ absolute), denom * common)
    bound = Fraction(absolute @ (abs(remainder) @ absolute), denom * common)
    e = u @ b
    reference = Fraction(np.sum((e @ c) * e * w[:, None]), denom * dg)
    require(abs(stored - reference) <= projected_bound, "WORK_PROJECTION")
    require(abs(enriched - reference) <= bound and reference >= 0, "WORK_CLOSURE")
    d = Fraction.from_float(float(direct))
    gap = abs(enriched - d)
    relative = None
    status = "INCONCLUSIVE"
    if d > 0 and reference > 0:
        relative = gap / d
        if gap + bound <= _LIMIT * d:
            status = "WITHIN"
        elif gap - bound > _HISTORICAL * d:
            status = "OUTSIDE"
    elif d == reference == enriched == bound == 0:
        status = "EXACT_ZERO"
    # The floats below are for display. Decisions above use exact fractions.
    return dict(
        stored_exact_J=_number(stored),
        low_exact_J=_number(correction),
        enriched_J=_number(enriched),
        reference_J=_number(reference),
        reference_zero=reference == 0,
        stored_relative=None if not reference else _number(abs(stored - reference) / reference),
        direct_relative=None if not reference else _number(abs(d - reference) / reference),
        projected_bound_J=_outward(projected_bound),
        bound_J=_outward(bound),
        residual_J=_number(enriched - reference),
        gap_J=_number(gap),
        relative=None if relative is None else _number(relative),
        diagnostic=status,
    )
