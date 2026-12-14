"""Nominal common J7 meshes and consistent tip-traction weights.

This module constructs geometry and load data only. It never imports a solver,
assembles an operator or runs a finite-element calculation.
"""

from fractions import Fraction


MESHES = ((2, 1, 1), (4, 2, 2), (8, 4, 4), (16, 2, 2))
FORCE = Fraction(1, 100000)


def hat_weights(intervals):
    """Integrate |t-1/2| times each linear shape function on [0,1]."""
    if intervals < 1:
        raise ValueError("positive number of intervals required")
    weights = [Fraction(0) for _ in range(intervals + 1)]
    midpoint = Fraction(1, 2)
    for i in range(intervals):
        left = Fraction(i, intervals)
        right = Fraction(i + 1, intervals)
        bounds = [left] + ([midpoint] if left < midpoint < right else []) + [right]
        for a, b in zip(bounds, bounds[1:]):
            sign = 1 if a >= midpoint else -1

            # Integrate sign*(t-1/2)*(right-t)/(right-left).
            def primitive(t):
                return sign * (-(t**3) / 3 + (right + midpoint) * t**2 / 2 - midpoint * right * t) / (right - left)

            first = primitive(b) - primitive(a)
            total = sign * ((b * b - a * a) / 2 - midpoint * (b - a))
            weights[i] += first
            weights[i + 1] += total - first
    if sum(weights) != Fraction(1, 4) or any(value <= 0 for value in weights):
        raise ArithmeticError("traction integration failed")
    return [4 * value for value in weights]


def build_mesh(nx, ny, nz):
    if (nx, ny, nz) not in MESHES or nx % 2:
        raise ValueError("unregistered mesh")

    def node(i, j, k):
        return k * (ny + 1) * (nx + 1) + j * (nx + 1) + i

    coordinates = []
    for k in range(nz + 1):
        for j in range(ny + 1):
            for i in range(nx + 1):
                x, y, w = Fraction(20 * i, nx), Fraction(j, ny), Fraction(k, nz)
                coordinates.append((x, y, w / 25 + Fraction(3, 10000) * x * (y - Fraction(1, 2))))

    cells = []
    for k in range(nz):
        for j in range(ny):
            for i in range(nx):
                cells.append(
                    (
                        node(i, j, k),
                        node(i + 1, j, k),
                        node(i + 1, j + 1, k),
                        node(i, j + 1, k),
                        node(i, j, k + 1),
                        node(i + 1, j, k + 1),
                        node(i + 1, j + 1, k + 1),
                        node(i, j + 1, k + 1),
                    )
                )
    pairs = []
    for a, b in zip(cells[::2], cells[1::2]):
        nodes = (a[0], a[3], a[4], a[7], a[1], a[2], a[5], a[6], b[1], b[2], b[5], b[6])
        if len(set(nodes)) != 12:
            raise ValueError("invalid paired sections")
        pairs.append(nodes)
    wy, wz = hat_weights(ny), hat_weights(nz)
    tip = [(node(nx, j, k), wy[j] * wz[k]) for k in range(nz + 1) for j in range(ny + 1)]
    fixed = [node(0, j, k) for k in range(nz + 1) for j in range(ny + 1)]
    return {
        "coordinates": coordinates,
        "cells": cells,
        "pairs": pairs,
        "tip": tip,
        "fixed": fixed,
        "total_force_N": -FORCE,
        "young_Pa": Fraction(1000000),
        "poisson": Fraction(99, 200),
    }
