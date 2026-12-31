"""Scalar polynomial and geometry checks. No element operator or solver is imported."""

from __future__ import annotations

from fractions import Fraction as Q
from itertools import permutations, product
from math import factorial, fsum
from pathlib import Path

import numpy as np
import pytest

from solveur.elements.solid import wedge15_reference as ref

# Independently tabulated. No midpoint construction from the implementation.
XYZ = np.array(
    [
        [0, 0, -1],
        [1, 0, -1],
        [0, 1, -1],
        [0, 0, 1],
        [1, 0, 1],
        [0, 1, 1],
        [0.5, 0, -1],
        [0.5, 0.5, -1],
        [0, 0.5, -1],
        [0.5, 0, 1],
        [0.5, 0.5, 1],
        [0, 0.5, 1],
        [0, 0, 0],
        [1, 0, 0],
        [0, 1, 0],
    ]
)
EXP = [(i, n - i, k) for k in range(3) for n in range(3 if k < 2 else 2) for i in range(n + 1)]
SAMPLES = [*XYZ, [0.125, 0.25, -0.75], [0.13, 0.62, 0.81], [0.5, 0.5, 0.25], [0, 0.6, 0.8]]
TOL = 2e-13
N = ref.shape_functions
D = ref.shape_derivatives_reference


def close(actual, expected) -> None:
    np.testing.assert_allclose(actual, expected, atol=TOL, rtol=TOL, equal_nan=False)


def _monomials(point, axis=None):
    """Values or formal partials, evaluated without a shape expression."""
    r, s, t = map(lambda x: Q(float(x)), point)
    result = []
    for powers in EXP:
        p = list(powers)
        coef = 1 if axis is None else p[axis]
        if axis is not None and coef:
            p[axis] -= 1
        result.append(coef * r ** p[0] * s ** p[1] * t ** p[2])
    return result


def _inverse():
    """Exact interpolation by elimination in monomial space."""
    rows = [_monomials(p) + [Q(i == j) for j in range(15)] for i, p in enumerate(XYZ)]
    for j in range(15):
        i = next(i for i in range(j, 15) if rows[i][j])
        rows[j], rows[i] = rows[i], rows[j]
        rows[j] = [x / rows[j][j] for x in rows[j]]
        for k in range(15):
            if k != j:
                rows[k] = [x - rows[k][j] * v for x, v in zip(rows[k], rows[j])]
    return np.array([row[15:] for row in rows], dtype=object)


def test_identities() -> None:
    expected_path = Path(__file__).resolve().parents[2] / "src/solveur/elements/solid/wedge15_reference.py"
    assert Path(ref.__file__).resolve() == expected_path
    np.testing.assert_array_equal(ref.NODES, XYZ)
    np.testing.assert_array_equal([N(p) for p in XYZ], np.eye(15))
    samples = [*SAMPLES, *(p for p, _ in ref.RULE)]
    coeff = np.array([_monomials(p) for p in XYZ], dtype=float)
    for p in samples:
        close(N(p).sum(), 1)
        close(D(p).sum(axis=0), np.zeros(3))
        close(N(p) @ coeff, np.array(_monomials(p), dtype=float))
        close(D(p).T @ XYZ, np.eye(3))

    # A missing WEDGE18 mode has all 15 values zero and a nonzero face centre.
    def bubble(r, s, t):
        return r * s * (1 - t**2)

    assert all(bubble(*p) == 0 for p in XYZ)
    assert bubble(0.5, 0.5, 0) == 0.25


def test_derivatives() -> None:
    inverse = _inverse()
    for p in [*SAMPLES, *(p for p, _ in ref.RULE)]:
        exact = np.array([_monomials(p, a) for a in range(3)], dtype=object) @ inverse
        close(D(p), np.array(exact.T, dtype=float))
        close(N(p), np.array(_monomials(p) @ inverse, dtype=float))


def test_symmetries() -> None:
    """All six positive maps and the six orientation-reversing counterparts."""
    accepted = 0
    p = np.array([0.25, 0.125, -0.5])
    for perm, swap in product(permutations(range(3)), (False, True)):

        def transform(q):
            lmb = (1 - q[0] - q[1], q[0], q[1])
            return np.array([lmb[perm[1]], lmb[perm[2]], -q[2] if swap else q[2]])

        mapped = np.array([transform(x) for x in XYZ])
        order = [XYZ.tolist().index(x.tolist()) for x in mapped]
        assert sorted(order) == list(range(15))
        jac = np.array([transform(axis) - transform(np.zeros(3)) for axis in np.eye(3)])
        close(N(transform(p))[order], N(p))
        close(D(transform(p))[order] @ jac.T, D(p))
        if np.linalg.det(jac) > 0:
            close(ref.affine_geometry(mapped)[0], jac)
            accepted += 1
        else:
            with pytest.raises(ValueError, match="ORIENTATION"):
                ref.affine_geometry(mapped)
    assert accepted == 6


def _face_basis(count, u, v):
    if count == 6:
        a, b, c = 1 - u - v, u, v
        return np.array([a * (2 * a - 1), b * (2 * b - 1), c * (2 * c - 1), 4 * a * b, 4 * b * c, 4 * c * a])
    x, y = 2 * u - 1, 2 * v - 1
    corners = [(1 + i * x) * (1 + j * y) * (i * x + j * y - 1) / 4 for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    return np.array(
        [
            *corners,
            (1 - x * x) * (1 - y) / 2,
            (1 + x) * (1 - y * y) / 2,
            (1 - x * x) * (1 + y) / 2,
            (1 - x) * (1 - y * y) / 2,
        ]
    )


def test_faces() -> None:
    assert [face[: len(face) // 2] for face in ref.FACES] == [
        (0, 2, 1),
        (3, 4, 5),
        (0, 1, 4, 3),
        (1, 2, 5, 4),
        (2, 0, 3, 5),
    ]
    for face in ref.FACES:
        m = len(face) // 2
        corners = face[:m]
        a, b, c = XYZ[[corners[0], corners[1], corners[-1]]]
        tangent = np.array([b - a, c - a])
        assert np.dot(np.cross(*tangent), a - XYZ[:6].mean(axis=0)) > 0
        for u, v in ((0.25, 0.5), (0.125, 0.25), (0.625, 0.25), (0.5, 0.5)):
            p = a + np.array([u, v]) @ tangent
            want = np.zeros(15)
            want[list(face)] = _face_basis(len(face), u, v)
            close(N(p), want)
            # Degree <= 2 in either parameter, so a centred slope is exact here.
            for j, (du, dv) in enumerate(((0.125, 0), (0, 0.125))):
                plus = _face_basis(len(face), u + du, v + dv)
                minus = _face_basis(len(face), u - du, v - dv)
                want[list(face)] = (plus - minus) * 4
                close(D(p) @ tangent[j], want)


def test_traces() -> None:
    incidence = {frozenset(edge): [] for edge in ref.EDGES}
    for face in ref.FACES:
        m = len(face) // 2
        for h in range(m):
            i, j, k = face[h], face[(h + 1) % m], face[m + h]
            incidence[frozenset((i, j))].append((i, j, k))
            for u in (0.125, 0.375, 0.75):
                want = np.zeros(15)
                want[[i, j, k]] = [(1 - u) * (1 - 2 * u), u * (2 * u - 1), 4 * u * (1 - u)]
                close(N((1 - u) * XYZ[i] + u * XYZ[j]), want)
    for (i, j, k), other in incidence.values():
        assert other == (j, i, k)


def test_moments() -> None:
    """75 tensor moments and two controls against insufficient exactness."""
    assert len(ref.RULE) == 18
    assert all(w > 0 and r > 0 and s > 0 and r + s < 1 and abs(t) < 1 for (r, s, t), w in ref.RULE)
    for n in range(5):
        for i in range(n + 1):
            for k in range(5):
                exact = Q(factorial(i) * factorial(n - i) * (1 + (-1) ** k), factorial(n + 2) * (k + 1))
                got = fsum(w * r**i * s ** (n - i) * t**k for (r, s, t), w in ref.RULE)
                assert abs(got - float(exact)) < 3e-15
    # In the unit reference volume the row sums are the first scalar moments.
    close(sum(w * N(p) for p, w in ref.RULE), [-1 / 9] * 6 + [1 / 6] * 6 + [2 / 9] * 3)
    assert sum(Q(r, 6) ** 4 for r in (1, 1, 4)) / 3 != Q(1, 15)
    assert Q(1, 9) != Q(1, 5)


def test_geometry() -> None:
    for jac in (np.eye(3), np.array([[2, 1, 0], [0, 2, 0], [1, 1, 4]])):
        for scale in (2.0**-20, 1.0, 2.0**20):
            x = (XYZ @ jac + [1, 2, -3]) * scale
            j, det = ref.affine_geometry(x)
            close(j / scale, jac)
            close(det / scale**3, np.linalg.det(jac))
            for p in SAMPLES:
                close(N(p) @ x / scale, np.asarray(p) @ jac + [1, 2, -3])
                close(D(p).T @ x / scale, jac)


def test_numerics() -> None:
    """Covariance under an exact scaled rotation and translation, plus a large origin."""
    q = np.array([[3, 4, 0], [-4, 3, 0], [0, 0, 5]])
    x = XYZ @ q + [2**40, -(2**39), 8]
    j, det = ref.affine_geometry(x)
    close(j, q)
    close(det, 125)
    for p in SAMPLES:
        # Scalar gradient transformation, no mechanical operator.
        close(np.linalg.solve(j, D(p).T).T @ q.T, D(p))
    close(ref.affine_geometry(XYZ * [1, 1, 2.0**-20])[1], 2.0**-20)


def test_refusal() -> None:
    for h in range(6, 15):
        x = XYZ.copy()
        x[h, h % 3] = np.nextafter(x[h, h % 3], 2.0)
        with pytest.raises(ValueError, match="MIDPOINT"):
            ref.affine_geometry(x)
    for offset in (0.125, -1, -3):
        x = XYZ.copy()
        x[4, 0] += offset
        for h, (a, b) in enumerate(ref.EDGES):
            x[h + 6] = (x[a] + x[b]) / 2
        with pytest.raises(ValueError, match="NON_AFFINE"):
            ref.affine_geometry(x)
    for scale, code in ((-1, "ORIENTATION"), (0, "ORIENTATION"), (2.0**-35, "ILL_CONDITIONED")):
        with pytest.raises(ValueError, match=code):
            ref.affine_geometry(XYZ * [1, 1, scale])


def test_types() -> None:
    for bad in (XYZ[:-1], XYZ.T, XYZ.astype(complex), XYZ.astype(str), XYZ.astype(bool), XYZ * np.nan):
        with pytest.raises(ValueError, match="WEDGE15"):
            ref.affine_geometry(bad)
    for point in ([-0.1, 0, 1], [0, -0.01, 0], [0.75, 0.75, 0], [0, 0, 1.1], [0, 0, np.inf], [0, np.nan, 0], [1, 2]):
        for fun in (N, D):
            with pytest.raises(ValueError, match="WEDGE15"):
                fun(point)


def test_limits() -> None:
    for size in (2.0**400, 2.0**-400):
        with pytest.raises(ValueError, match="RANGE"):
            ref.affine_geometry(XYZ * size)
    # Strict affine certification may refuse ordinary rounded decimal coordinates.
    with pytest.raises(ValueError, match="MIDPOINT"):
        ref.affine_geometry(XYZ * 0.1 + [0.1, 0, 0])
