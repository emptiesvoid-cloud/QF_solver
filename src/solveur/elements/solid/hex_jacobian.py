"""Certify strict detJ positivity on the closed natural hexahedron.

The HEX8 map has coordinatewise degree 1, the HEX20 serendipity map
degree at most 2. Every determinant term differentiates once along each
axis, hence tensor degrees at most (2,2,2) and (5,5,5) respectively.
Unisolvent interpolation reconstructs the *whole polynomial*. A positive
grid alone is never used to certify it.

All sign decisions use integers. Each intermediate tensor is stored up
to a common, strictly positive scale. Coordinates are the exact binary64
values supplied to the element, including any midside offsets.
"""
from __future__ import annotations

from fractions import Fraction
from functools import lru_cache
from itertools import product
from math import comb, lcm

import numpy as np


def _bernstein_transform(grid: tuple[int, ...]) -> np.ndarray:
    """Map values at grid/grid[-1] to Bernstein ordinates, up to scale."""
    n = len(grid) - 1
    columns = []
    for i in grid:
        # Lagrange basis product. Expand each factor as
        # (grid[-1]*t-j) = (-j)*(1-t) + (grid[-1]-j)*t.
        coefficients = [1]
        denominator = 1
        for j in grid:
            if j != i:
                denominator *= i - j
                left = [-j * c for c in coefficients] + [0]
                right = [0] + [(grid[-1] - j) * c for c in coefficients]
                coefficients = [a + b for a, b in zip(left, right, strict=True)]
        columns.append([Fraction(c, denominator * comb(n, k)) for k, c in enumerate(coefficients)])
    scale = lcm(*(c.denominator for column in columns for c in column))
    return np.array([[int(scale * c) for c in column] for column in columns], dtype=object).T


@lru_cache(maxsize=2)
def _operators(nodes: int) -> tuple[np.ndarray, np.ndarray]:
    from solveur.elements.solid.hex8 import Hex8Element
    from solveur.elements.solid.hex20 import Hex20Element

    if nodes == 8:
        grid, element = (0, 1, 2), Hex8Element
    elif nodes == 20:
        grid, element = (0, 1, 3, 5, 7, 8), Hex20Element
    else:
        raise ValueError("Expected HEX8 or HEX20 coordinates.")
    # Natural coordinates are multiples of 1/4. The shape derivative
    # formulas use at most three such factors and a divisor of at most 8.
    # All products and sums here are small, exactly representable dyadics.
    points = [2 * i / grid[-1] - 1 for i in grid]
    derivatives = np.array([element.shape_derivatives_reference(p).T for p in product(points, repeat=3)])
    scaled = derivatives * 512
    if not np.array_equal(scaled, np.rint(scaled)):
        raise ValueError("Jacobian interpolation requires exact dyadic derivatives.")
    return scaled.astype(np.int64).astype(object), _bernstein_transform(grid)


def _coefficients(coords: np.ndarray) -> np.ndarray:
    derivatives, transform = _operators(len(coords))
    ratios = [float(v).as_integer_ratio() for v in coords.flat]
    scale = max(d for _, d in ratios)  # all denominators are powers of two
    xyz = np.array([n * (scale // d) for n, d in ratios], dtype=object).reshape(coords.shape)
    jac = derivatives @ (xyz - xyz[0])
    a, b, c, d, e, f, g, h, i = jac.reshape(-1, 9).T
    values = a * (e*i - f*h) - b * (d*i - f*g) + c * (d*h - e*g)
    size = len(transform)
    tensor = values.reshape((size,) * 3)
    for axis in range(3):
        lines = np.moveaxis(tensor, axis, -1)
        tensor = np.moveaxis(lines @ transform.T, -1, axis)
    return tensor


def _bisect(tensor: np.ndarray, axis: int) -> tuple[np.ndarray, np.ndarray]:
    """Integer de Casteljau at 1/2, scaling both children by 2**degree."""
    level = np.moveaxis(tensor, axis, 0)
    degree = len(level) - 1
    left, right = np.empty_like(level), np.empty_like(level)
    for k in range(degree + 1):
        factor = 1 << (degree - k)
        left[k] = level[0] * factor
        right[degree-k] = level[-1] * factor
        level = level[1:] + level[:-1]
    return np.moveaxis(left, 0, axis), np.moveaxis(right, 0, axis)


def _classify(coefficients: np.ndarray, *, max_depth: int = 48, max_boxes: int = 4096) -> str:
    pending = [(coefficients, 0)]
    for _ in range(max_boxes):
        if not pending:
            return "POSITIVE"
        box, depth = pending.pop()
        if box.min() > 0:  # convex hull property
            continue
        n = len(box) - 1
        if box[::n, ::n, ::n].min() <= 0:  # exact values at subdomain corners
            return "NONPOSITIVE"
        if depth >= max_depth:
            return "UNRESOLVED"
        # Split where curvature is largest. A determinant depending on
        # zeta alone never pays for a full octree of equivalent boxes.
        axis = max(range(3), key=lambda k: np.abs(np.diff(box, n=2, axis=k)).max())
        pending.extend((child, depth + 1) for child in _bisect(box, axis))
    return "UNRESOLVED" if pending else "POSITIVE"


@lru_cache(maxsize=512)
def _status(raw: bytes) -> str:
    # Key on all coordinates, never on a mutable array's identity.
    coords = np.frombuffer(raw, dtype=np.float64).reshape(-1, 3)
    return _classify(_coefficients(coords))


def hex_jacobian_status(coords: np.ndarray) -> str:
    values = np.asarray(coords, dtype=np.float64)
    if values.shape not in {(8, 3), (20, 3)} or not np.isfinite(values).all():
        return "UNRESOLVED"
    return _status(values.tobytes())


def require_positive_jacobian(coords: np.ndarray) -> None:
    status = hex_jacobian_status(coords)
    if status != "POSITIVE":
        reason = ("non-positive detJ in the natural cube" if status == "NONPOSITIVE"
                  else "strict positivity unresolved within the Bernstein subdivision limits")
        raise ValueError(f"Invalid HEX{len(coords)} Jacobian determinant: {reason}.")
