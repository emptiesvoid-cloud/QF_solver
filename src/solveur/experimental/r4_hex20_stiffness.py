"""Exact formation of the frozen affine HEX20 R4 stiffness.

The Gauss coordinates, combined weights and constitutive coefficients are
the binary64 values computed by the ordinary element and material classes.
The geometric and stiffness contractions are exact on these operands.
"""

from fractions import Fraction
from math import prod

import numpy as np

from solveur.elements.solid.hex20 import Hex20Element

_AXES = range(3)


def _dot(left, right):
    return sum(a * b for a, b in zip(left, right, strict=True))


def _reference_derivatives(element, point):
    derivatives = []
    for signs in element.node_signs:
        signs = tuple(map(int, signs))
        factors = [1 + sign * coordinate for sign, coordinate in zip(signs, point, strict=True)]
        linear = _dot(signs, point) - 2
        derivatives.append([
            signs[axis] * prod(factors[j] for j in _AXES if j != axis) * (linear + factors[axis]) / 8
            for axis in _AXES
        ])
    for free, fixed, signs in element.edge_data:
        factors = {axis: 1 + int(sign) * point[axis] for axis, sign in zip(fixed, signs, strict=True)}
        row = [Fraction()] * 3
        row[free] = -point[free] * prod(factors.values()) / 2
        for axis, sign in zip(fixed, signs, strict=True):
            row[axis] = int(sign) * (1 - point[free] ** 2) * prod(
                factors[j] for j in fixed if j != axis
            ) / 4
        derivatives.append(row)
    return derivatives


def _integer_rows(rows):
    # The exact inputs and gradients for this affine patch are dyadic.
    scale = max(value.denominator for row in rows for value in row)
    if scale & (scale - 1):
        raise ValueError("R4 stiffness expects dyadic operands")
    return [[value.numerator * (scale // value.denominator) for value in row] for row in rows], scale


def form_r4_stiffness(element: Hex20Element, coordinates: np.ndarray) -> np.ndarray:
    """Form Bᵀ C B at all 27 Gauss points and round the assembled block once."""
    if type(element) is not Hex20Element or coordinates.shape != (20, 3):
        raise ValueError("R4 stiffness requires the affine HEX20 element")
    xyz = [list(map(Fraction, node.tolist())) for node in coordinates]
    columns = tuple(zip(*xyz, strict=True))
    elasticity = [list(map(Fraction, row)) for row in element.material.elasticity_matrix.tolist()]
    if elasticity != list(map(list, zip(*elasticity, strict=True))):
        raise ValueError("R4 stiffness requires symmetric material elasticity")
    integer_c, c_scale = _integer_rows(elasticity)
    half_identity = [[Fraction(i == j, 2) for j in _AXES] for i in _AXES]
    stiffness = [[Fraction() for _ in range(60)] for _ in range(60)]
    for point, weight in zip(element.integration_points, element.integration_weights, strict=True):
        natural = tuple(map(Fraction, point))
        derivative = _reference_derivatives(element, natural)
        jacobian = [[_dot(row, column) for column in columns] for row in zip(*derivative, strict=True)]
        if jacobian != half_identity:
            raise ValueError("R4 stiffness requires the unit cube in the registered orientation")
        # Inverse Jacobian is 2 I and det(J) is 1/8 for the verified patch.
        b_columns = []
        for dx, dy, dz in derivative:
            x, y, z = 2 * dx, 2 * dy, 2 * dz
            zero = Fraction()
            b_columns.extend(((x, zero, zero, y, zero, z), (zero, y, zero, x, z, zero),
                              (zero, zero, z, zero, y, x)))
        integer_b, b_scale = _integer_rows(b_columns)
        c_b = [[_dot(row, column) for row in integer_c] for column in integer_b]
        weighted_det = Fraction(weight) / 8
        scale = c_scale * b_scale ** 2 * weighted_det.denominator
        for i, b_i in enumerate(integer_b):
            for j in range(i, 60):
                stiffness[i][j] += Fraction(_dot(b_i, c_b[j]) * weighted_det.numerator, scale)
    for i in range(60):
        for j in range(i):
            stiffness[i][j] = stiffness[j][i]
    return np.asarray([[float(value) for value in row] for row in stiffness], dtype="<f8")
