"""Reference interpolation and affine geometry only for the private WEDGE15 study.

The scalar polynomial module is deliberately independent of assembly, materials,
solution, and the element registry. Node and face indices in code start at zero.
"""

from __future__ import annotations

from fractions import Fraction
from itertools import combinations
from math import isfinite, sqrt

import numpy as np

Point = tuple[float, float, float]
BASE_EDGES = ((0, 1), (1, 2), (2, 0))
EDGES = BASE_EDGES + ((3, 4), (4, 5), (5, 3), (0, 3), (1, 4), (2, 5))
CORNERS = tuple((r, s, t) for t in (-1.0, 1.0) for r, s in ((0.0, 0.0), (1.0, 0.0), (0.0, 1.0)))
NODES = CORNERS + tuple(tuple((a + b) / 2 for a, b in zip(CORNERS[i], CORNERS[j])) for i, j in EDGES)
# Outward corner loops followed by consecutive edge midpoints.
FACES = (
    (0, 2, 1, 8, 7, 6),
    (3, 4, 5, 9, 10, 11),
    (0, 1, 4, 3, 6, 13, 9, 12),
    (1, 2, 5, 4, 7, 14, 10, 13),
    (2, 0, 3, 5, 8, 12, 11, 14),
)

# Symmetric degree-four rule. Weights include the triangle area 1/2.
TRIANGLE = tuple(
    (r, s, weight)
    for a, weight in ((0.4459484909159649, 0.11169079483900573), (0.09157621350977074, 0.05497587182766093))
    for r, s in ((a, a), (1 - 2 * a, a), (a, 1 - 2 * a))
)
LINE = ((-sqrt(0.6), 5 / 9), (0.0, 8 / 9), (sqrt(0.6), 5 / 9))
RULE = tuple(((r, s, t), w * v) for r, s, w in TRIANGLE for t, v in LINE)


def real_array(data: object, size: tuple[int, ...], field: str) -> np.ndarray:
    """Reject non-real, nonfinite or lossy coordinate/input conversions."""
    raw = np.asarray(data)
    if raw.shape != size or raw.dtype.kind not in "iuf" or raw.itemsize > 8:
        raise ValueError(f"WEDGE15 {field} must be a real array of shape {size}.")
    if raw.dtype.kind in "iu" and (np.any(raw > 2**53) or np.any(raw < -(2**53))):
        raise ValueError(f"WEDGE15 {field} exceeds the safe integer range.")
    values = np.asarray(raw, dtype=float)
    if not np.all(np.isfinite(values)):
        raise ValueError(f"WEDGE15 {field} must be finite.")
    return values


def _coordinates(point: Point | np.ndarray) -> tuple[np.ndarray, float]:
    r, s, t = real_array(point, (3,), "natural coordinates")
    if r < 0 or s < 0 or r + s > 1 or abs(t) > 1:
        raise ValueError("WEDGE15 point outside the reference prism.")
    return np.array([1 - r - s, r, s]), float(t)


def shape_functions(point: Point | np.ndarray) -> np.ndarray:
    """Return all 15 scalar values in NODES order."""
    lmb, t = _coordinates(point)
    values = np.empty(15)
    for k, sign in ((0, -1), (3, 1)):
        a = 1 + sign * t
        values[k : k + 3] = 0.5 * a * lmb * (2 * lmb - 2 + sign * t)
        for h, (i, j) in enumerate(BASE_EDGES):
            values[6 + k + h] = 2 * a * lmb[i] * lmb[j]
    values[12:] = lmb * (1 - t * t)
    return values


def shape_derivatives_reference(point: Point | np.ndarray) -> np.ndarray:
    """Return rows (dN/dr, dN/ds, dN/dt), including derivatives on faces."""
    lmb, t = _coordinates(point)
    g = np.array([[-1.0, -1.0], [1.0, 0.0], [0.0, 1.0]])
    deriv = np.empty((15, 3))
    for k, sign in ((0, -1), (3, 1)):
        a = 1 + sign * t
        deriv[k : k + 3, :2] = 0.5 * a * (4 * lmb[:, None] - 2 + sign * t) * g
        deriv[k : k + 3, 2] = 0.5 * sign * lmb * (2 * lmb - 1 + 2 * sign * t)
        for h, (i, j) in enumerate(BASE_EDGES):
            deriv[6 + k + h, :2] = 2 * a * (lmb[i] * g[j] + lmb[j] * g[i])
            deriv[6 + k + h, 2] = 2 * sign * lmb[i] * lmb[j]
    deriv[12:, :2] = (1 - t * t) * g
    deriv[12:, 2] = -2 * t * lmb
    return deriv


def affine_geometry(coords: np.ndarray) -> tuple[np.ndarray, float]:
    """Certify the supplied binary64 nodes exactly, without snapping.

    Return the constant row-natural Jacobian and its determinant. A conservative
    floating-point resolution check is separate from the exact orientation test.
    """
    x = real_array(coords, (15, 3), "coordinates")
    q = [[Fraction(float(v)) for v in node] for node in x]
    for axis in range(3):
        for i in (1, 2):
            if q[i + 3][axis] - q[i][axis] != q[3][axis] - q[0][axis]:
                raise ValueError("WEDGE15_NON_AFFINE: the end triangles must be exact translates.")
        for h, (i, j) in enumerate(EDGES):
            if 2 * q[6 + h][axis] != q[i][axis] + q[j][axis]:
                raise ValueError(f"WEDGE15_MIDPOINT: node {7 + h} is not the exact midpoint of {i + 1}-{j + 1}.")
    a, b, c = [[q[i][k] - q[0][k] for k in range(3)] for i in (1, 2, 3)]
    triple = sum(a[i] * (b[j] * c[k] - b[k] * c[j]) for i, j, k in ((0, 1, 2), (1, 2, 0), (2, 0, 1)))
    if triple <= 0:
        raise ValueError("WEDGE15_JACOBIAN_ORIENTATION_INVALID: nonpositive signed volume.")
    try:
        det = float(triple / 2)
    except OverflowError as exc:
        raise ValueError("WEDGE15_RANGE: determinant overflow.") from exc
    if not isfinite(det) or det < np.finfo(float).tiny:
        raise ValueError("WEDGE15_RANGE: determinant outside normal binary64 range.")
    with np.errstate(over="ignore", invalid="ignore"):
        jac = np.array([x[1] - x[0], x[2] - x[0], (x[3] - x[0]) / 2])
        spans = np.array([x[i] - x[j] for i, j in combinations(range(6), 2)])
    if not np.isfinite(spans).all():
        raise ValueError("WEDGE15_RANGE: nonfinite edge differences.")
    # Pair differences make this guard invariant to vertex numbering and origin.
    singular = np.linalg.svd(spans / np.max(np.abs(spans)), compute_uv=False)
    if singular[-1] <= sqrt(np.finfo(float).eps) * singular[0]:
        raise ValueError("WEDGE15_ILL_CONDITIONED: insufficient resolution of a geometric direction.")
    return jac, det
