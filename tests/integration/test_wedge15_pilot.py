"""Dormant physical witnesses for a future, separately authorized FEM pilot.

A normal pytest invocation skips before the kernel is imported. The approved
development controller must supply a manifest-bound plugin for one exact item.
No such production registration is part of this research branch.
"""

from __future__ import annotations

from fractions import Fraction as Q
from itertools import product
from math import factorial

import numpy as np
import pytest


@pytest.fixture
def admitted(request):
    plugin = request.config.pluginmanager.get_plugin("qf_innovation033_admission")
    if plugin is None:
        pytest.skip("WEDGE15 FEM pilot requires a separately admitted controller.")
    if plugin.authorized_node() != request.node.nodeid:
        pytest.fail("WEDGE15 pilot selection differs from the admitted node.")
    from solveur.elements.solid.wedge15 import Wedge15Element
    from solveur.materials.solid import SolidMaterial

    return Wedge15Element, SolidMaterial


def _reference():
    return np.array(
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
        ],
        dtype=float,
    )


def _exact_stiffness():
    """Independent rational moments for J rows (2,0,0), (1,1,0), (1,0,1).

    Transform only after forming the moment table of reference monomials.
    No production shape functions, quadrature, B or Voigt operations.
    This oracle itself is reserved for the admitted pilot.
    """
    powers = [(i, n - i, k) for k in range(3) for n in range(3 if k < 2 else 2) for i in range(n + 1)]
    v = []
    for m, pt in enumerate(_reference()):
        r, s, t = map(Q, pt.tolist())
        v.append([r**i * s**j * t**k for i, j, k in powers] + [Q(m == n) for n in range(15)])
    for col in range(15):
        pivot = next(i for i in range(col, 15) if v[i][col])
        v[col], v[pivot] = v[pivot], v[col]
        v[col] = [x / v[col][col] for x in v[col]]
        for i in range(15):
            if i != col:
                v[i] = [x - v[i][col] * z for x, z in zip(v[i], v[col])]
    inverse = np.array([row[15:] for row in v], dtype=object)
    moments = np.empty((3, 3, 15, 15), dtype=object)
    for a, b, i, j in product(range(3), range(3), range(15), range(15)):
        f = powers[i][a] * powers[j][b]
        r, s, t = [powers[i][d] + powers[j][d] - int(d == a) - int(d == b) for d in range(3)]
        moments[a, b, i, j] = (
            Q(0) if not f or t % 2 else Q(4 * f * factorial(r) * factorial(s), factorial(r + s + 2) * (t + 1))
        )
    transform = np.array([[Q(1, 2), 0, 0], [-Q(1, 2), 1, 0], [-Q(1, 2), 0, 1]], dtype=object)
    gram = np.empty_like(moments)
    for a, b in product(range(3), repeat=2):
        weighted = sum(transform[a, c] * transform[b, d] * moments[c, d] for c, d in product(range(3), repeat=2))
        gram[a, b] = inverse.T @ weighted @ inverse
    out = np.empty((45, 45), dtype=object)
    trace = sum(gram[k, k] for k in range(3))
    # E=120, nu=1/4 -> lambda=mu=48.
    for a, b in product(range(3), repeat=2):
        out[a::3, b::3] = 48 * (gram[a, b] + gram[b, a] + (trace if a == b else 0))
    return out.astype(float)


def test_free_kernel(admitted) -> None:
    element, material = admitted
    x = _reference() @ [[2, 0, 0], [1, 1, 0], [1, 0, 1]] + [2, -4, 8]
    obj = element(material(E=120.0, nu=0.25))
    k = obj.stiffness(x)
    want = _exact_stiffness()
    assert k.shape == (45, 45) and np.isfinite(k).all()
    np.testing.assert_allclose(k, want, atol=1e-11, rtol=1e-10)
    raw = sum(w * det * (b.T @ obj.material.elasticity_matrix @ b) for _, w, b, det in obj.integration_data(x))
    scale = np.linalg.norm(want, 2)
    assert np.linalg.norm(raw - raw.T, 2) <= 1e-12 * scale
    modes = [np.tile(e, 15) for e in np.eye(3)] + [np.cross(e, x - x.mean(axis=0)).ravel() for e in np.eye(3)]
    rigid = np.linalg.qr(np.column_stack(modes))[0]
    eig, vec = np.linalg.eigh(k)
    assert max(abs(eig[:6])) <= 1e-10 * scale and eig[6] > 1e-8 * scale
    assert np.linalg.norm(k @ rigid, 2) <= 1e-10 * scale
    assert np.linalg.norm(vec[:, :6] @ vec[:, :6].T - rigid @ rigid.T, 2) <= 1e-8
    print("eigenvalues", eig.tolist(), "rigid residual", np.linalg.norm(k @ rigid, 2) / scale)


def test_body_and_faces(admitted) -> None:
    element, material = admitted
    obj = element(material(E=120.0, nu=0.25))
    x = _reference()
    b = np.array([1.0, -2.0, 3.0])
    f = obj.body_force_vector(x, b).reshape(15, 3)
    weights = np.array([-1 / 9] * 6 + [1 / 6] * 6 + [2 / 9] * 3)
    np.testing.assert_allclose(f, weights[:, None] * b, atol=1e-11, rtol=1e-10)
    np.testing.assert_allclose(np.cross(x, f).sum(axis=0), np.cross([1 / 3, 1 / 3, 0], b), atol=1e-11)
    faces = [
        [0, 2, 1, 8, 7, 6],
        [3, 4, 5, 9, 10, 11],
        [0, 1, 4, 3, 6, 13, 9, 12],
        [1, 2, 5, 4, 7, 14, 10, 13],
        [2, 0, 3, 5, 8, 12, 11, 14],
    ]
    areas = np.array([[0, 0, -0.5], [0, 0, 0.5], [0, -2, 0], [2, 2, 0], [-2, 0, 0]])
    for i, ids in enumerate(faces):
        expected = np.zeros_like(x)
        coeff = [0] * 3 + [1 / 3] * 3 if i < 2 else [-1 / 12] * 4 + [1 / 3] * 4
        for load, force in ((dict(pressure=3.0), -3 * areas[i]), (dict(traction=b), np.linalg.norm(areas[i]) * b)):
            expected[ids] = np.outer(coeff, force)
            value = obj.face_load_vector(x, i, **load).reshape(15, 3)
            np.testing.assert_allclose(value, expected, atol=1e-11, rtol=1e-10)
            np.testing.assert_allclose(np.cross(x, value).sum(axis=0), np.cross(x[ids].mean(axis=0), force), atol=1e-11)


def test_affine_patch(admitted) -> None:
    element, material = admitted
    obj = element(material(E=120.0, nu=0.25))
    x = _reference() @ [[2, 0, 0], [1, 1, 0], [1, 0, 1]] + [2, -4, 8]
    k = obj.stiffness(x)
    for a, b in ((0, 0), (1, 1), (2, 2), (0, 1), (1, 2), (0, 2)):
        for sign in (-1, 1):
            grad = np.zeros((3, 3))
            grad[a, b] = 0.001 * sign
            u = (x @ grad.T + [0.1, 0.2, -0.25]).ravel()
            strain = (grad + grad.T) / 2
            stress = 48 * np.trace(strain) * np.eye(3) + 96 * strain
            voigt = stress[[0, 1, 2, 0, 1, 0], [0, 1, 2, 1, 2, 2]]
            rows = obj.integration_point_results(x, u)
            assert len(rows) == 18
            for row in rows:
                np.testing.assert_allclose(row["stress"], voigt, atol=1e-11, rtol=1e-10)
            assert abs(sum(row["weight"] for row in rows) - 2) < 1e-11
            assert abs(float(u @ k @ u) - 2 * np.sum(strain * stress)) < 1e-11


def test_pure_bending_work(admitted) -> None:
    element, material = admitted
    obj = element(material(E=1200.0, nu=0.0))
    x = _reference()
    a, _, z = x.T
    u = np.column_stack((-0.005 * z * z, np.zeros(15), 0.01 * (a - 1 / 3) * z)).ravel()
    f = np.zeros(45)
    for i, ids, sign in ((0, [0, 2, 1, 8, 7, 6], -1), (1, [3, 4, 5, 9, 10, 11], 1)):
        traction = np.zeros((6, 3))
        traction[:, 2] = sign * 12 * (a[ids] - 1 / 3)
        f += obj.face_load_vector(x, i, traction=traction)
    np.testing.assert_allclose(obj.stiffness(x) @ u, f, atol=1e-11, rtol=1e-10)
    assert abs(float(f @ u) - 1200 * 0.01**2 * 2 / 36) < 1e-11
    for row in obj.integration_point_results(x, u):
        xx = row["coordinates"][0]
        np.testing.assert_allclose(row["stress"], [0, 0, 12 * (xx - 1 / 3), 0, 0, 0], atol=1e-11, rtol=1e-10)


def test_contract_refusals(admitted) -> None:
    element, material = admitted
    from solveur.materials.solid import NonlinearSolidMaterial

    with pytest.raises(TypeError, match="linear isotropic"):
        element(NonlinearSolidMaterial(E=120.0, nu=0.25, hardening=2.0))
    obj = element(material(E=120.0, nu=0.25))
    x = _reference()
    for bad in (x[:6], x * [1, 1, -1], x * [1, 1, 0], x * [1, 1, 2**-35]):
        with pytest.raises(ValueError, match="WEDGE15"):
            obj.stiffness(bad)
    for field in ("MIDPOINT", "NON_AFFINE"):
        y = x.copy()
        y[6 if field == "MIDPOINT" else 4, 0] += 1 / 32
        with pytest.raises(ValueError, match=field):
            obj.stiffness(y)
    for kwargs in (
        {},
        dict(pressure=2.0, traction=np.ones(3)),
        dict(traction=np.ones((3, 3))),
        dict(pressure=float("nan")),
    ):
        with pytest.raises(ValueError, match="WEDGE15"):
            obj.face_load_vector(x, 0, **kwargs)
    assert not hasattr(obj, "mass")
