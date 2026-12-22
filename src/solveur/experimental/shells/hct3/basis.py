"""C1 macro triangle. Only the reference problem is eliminated.

The canonical columns act on the unsigned gather. Edge columns remain
rational numerators over sqrt(edge length squared) until evaluation.
"""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction as Q
from functools import lru_cache
import math

import numpy as np

from .geometry import Triangle

MONOMIALS = tuple((j, n - j) for n in range(4) for j in range(n + 1))
CORNERS = np.array([[Q(0), Q(0)], [Q(1), Q(0)], [Q(0), Q(1)]], dtype=object)
CENTER = CORNERS.sum(axis=0) / 3


def _monomial(point, dx=0, dy=0):
    x, y = point
    return np.array(
        [
            math.perm(i, dx) * math.perm(j, dy) * x ** (i - dx) * y ** (j - dy) if i >= dx and j >= dy else Q(0)
            for i, j in MONOMIALS
        ],
        dtype=object,
    )


@lru_cache(maxsize=1)
def reference():
    """Solve 33 exact equations for 30 coefficients against all 12 data."""
    equations, values = [], []

    def row(piece, point, direction=None):
        out = np.full(30, Q(0), object)
        out[10 * piece : 10 * piece + 10] = (
            _monomial(point)
            if direction is None
            else direction[0] * _monomial(point, 1, 0) + direction[1] * _monomial(point, 0, 1)
        )
        return out

    def impose(coeff, col=None):
        equations.append(coeff)
        values.append([Q(col == j) for j in range(12)])

    for i, x in enumerate(CORNERS):
        y, z = CORNERS[(i + 1) % 3], CORNERS[(i + 2) % 3]
        for j, d in enumerate((None, (1, 0), (0, 1))):
            impose(row(i, x, d), 3 * i + j)
        mid = (x + y) / 2
        q = z - mid
        impose((row(i, x, q) + 4 * row(i, mid, q) + row(i, y, q)) / 6, 9 + i)
        ray = CENTER - x
        for direction, n in [(None, 3), ((-ray[1], ray[0]), 2)]:
            for j in range(n + 1):
                p = x + Q(j, n) * ray
                impose(row(i, p, direction) - row((i + 2) % 3, p, direction))
    lhs, rhs = np.array(equations, object), np.array(values, object)
    augmented = np.column_stack([lhs, rhs])
    for j in range(30):
        pivot = next((k for k in range(j, 33) if augmented[k, j]), None)
        if pivot is None:
            raise ArithmeticError("Singular HCT reference data")
        augmented[[j, pivot]] = augmented[[pivot, j]]
        augmented[j] = augmented[j] / augmented[j, j]
        for k in range(33):
            if k != j and augmented[k, j]:
                augmented[k] -= augmented[k, j] * augmented[j]
    coeff = augmented[:30, 30:].copy()
    if not np.array_equal(lhs @ coeff, rhs):
        raise ArithmeticError("Inconsistent C1 or interpolation constraints")
    coeff.flags.writeable = False
    return coeff.reshape(3, 10, 12)


def divide_roots(array, rad):
    return np.asarray(array, dtype=float) / np.sqrt(np.asarray(rad, dtype=float))


@dataclass(frozen=True)
class Jets:
    polynomial: np.ndarray
    strain: np.ndarray
    inverse: np.ndarray
    rad: np.ndarray

    def sample(self, k, local):
        """Return w, p and (chi, g, eps, spin) on piece (k,k+1,O)."""
        L = np.asarray(local, float)
        if k not in range(3) or L.ndim != 2 or L.shape[1] != 3 or not np.isfinite(L).all():
            raise ValueError("Invalid piece coordinates")
        x, y = (L @ np.array([CORNERS[k], CORNERS[(k + 1) % 3], CENTER], float)).T
        C = divide_roots(self.polynomial[k], self.rad[9:21])

        def val(dx, dy):
            powers = np.column_stack(
                [
                    math.perm(i, dx) * math.perm(j, dy) * x ** (i - dx) * y ** (j - dy)
                    if i >= dx and j >= dy
                    else np.zeros(len(L))
                    for i, j in MONOMIALS
                ]
            )
            return powers @ C

        first, second = val(1, 0), val(0, 1)
        inv = np.asarray(self.inverse, float)
        p = np.stack([first * inv[0, j] + second * inv[1, j] for j in range(2)], axis=1)
        B = divide_roots(self.strain[k], self.rad)
        return val(0, 0), p, (L @ B.reshape(3, -1)).reshape(-1, 9, 27)


@lru_cache(maxsize=128)
def jets(triangle: Triangle) -> Jets:
    X = np.array([[Q(x) for x in v] for v in triangle.xy], object)
    a, b = X[1:] - X[0]
    det = a[0] * b[1] - a[1] * b[0]
    inv = np.array([[b[1], -b[0]], [-a[1], a[0]]], object) / det
    grad = np.column_stack([-inv.sum(axis=0), inv.T])
    transform = np.full((12, 12), Q(0), object)
    rad = np.full(27, Q(1), object)
    for i, sign in enumerate(triangle.signs):
        j = (i + 1) % 3
        d = X[j] - X[i]
        q = X[(i + 2) % 3] - (X[i] + X[j]) / 2
        factor = (q @ d) / (d @ d)
        transform[3 * i, 3 * i] = Q(1)
        transform[3 * i + 1 : 3 * i + 3, 3 * i + 1 : 3 * i + 3] = [a, b]
        transform[9 + i, 3 * i] = -factor
        transform[9 + i, 3 * j] = factor
        transform[9 + i, 9 + i] = sign * det
        rad[18 + i] = d @ d
    poly = reference() @ transform
    strain = np.full((3, 3, 9, 27), Q(0), object)
    for k in range(3):
        for j, p in enumerate((CORNERS[k], CORNERS[(k + 1) % 3], CENTER)):
            op = strain[k, j]
            for i, N in enumerate((1 - p.sum(), *p)):
                u, g = 3 * i, 21 + 2 * i
                dx, dy = grad[:, i]
                op[0, g] = op[2, g + 1] = op[5, u] = op[7, u + 1] = dx
                op[1, g + 1] = op[2, g] = op[6, u + 1] = op[7, u] = dy
                op[3, g] = op[4, g + 1] = op[8, u + 2] = N
                op[8, u] = dy / 2
                op[8, u + 1] = -dx / 2
            ss, st, tt = (_monomial(p, *d) @ poly[k] for d in ((2, 0), (1, 1), (0, 2)))
            for h, (i, axis) in enumerate(((0, 0), (1, 1), (0, 1))):
                derivative = (
                    inv[0, i] * inv[0, axis] * ss
                    + (inv[0, i] * inv[1, axis] + inv[1, i] * inv[0, axis]) * st
                    + inv[1, i] * inv[1, axis] * tt
                )
                op[h, 9:21] = (-2 if h == 2 else -1) * derivative
    for arr in (poly, strain, inv, rad):
        arr.flags.writeable = False
    return Jets(poly, strain, inv, rad)
