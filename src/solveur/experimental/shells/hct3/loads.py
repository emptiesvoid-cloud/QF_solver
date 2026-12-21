"""Prescribed P0 work, independent Q12 loads and the twelve pressure columns."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from ..contracts import GeneralizedLoad
from .geometry import CUBIC, QUADRATIC, PRESSURE, EDGES, gauss
from .q12 import polar, law as polar_law


def manufactured(points, kind):
    """Primary P0 field in SI. Return force and moment resultants, body pressure and couple."""
    from .operators import ELASTIC, constants

    A = 1e-4
    ext, D, S = constants(0.02, True)
    x, y = points.T
    z = np.zeros_like(x)
    one = z + 1
    if kind == QUADRATIC:
        eps = A * np.column_stack((one, 0.5 * one, 0.1 * one))
        chi = A * np.column_stack((-2 * one, 1.4 * one, -0.8 * one))
        g = np.column_stack((z, z))
        q, c = z, g
    elif kind == CUBIC:
        eps = np.zeros((len(x), 3))
        chi = A * np.column_stack((-2 - 2 * x + 0.5 * y, z, x))
        g = A * D / S * np.column_stack((1 + 0.4 * y + 0.6 * x, 0.4 * x))
        q = -0.6 * A * D * one
        c = A * D * np.column_stack((3 + 0.4 * y + 0.6 * x, 0.4 * x - 0.5))
    else:
        raise ValueError("Unrecognised manufactured field")
    return ext * (eps @ ELASTIC), D * (chi @ ELASTIC), S * g, q, c


def _independent_field(points, kind):
    """Physical stress polynomials obtained by differentiating the P0 exact solutions."""
    C = np.asarray(polar_law(20), float) * 1e-4
    x, y = points.T
    z = np.zeros_like(x)
    o = np.ones_like(x)
    if kind == QUADRATIC:
        N = np.tile(C[5:8, 5:8] @ np.array([1.0, 0.5, 0.1]), (len(x), 1))
        M = np.tile(C[:3, :3] @ np.array([-2.0, 1.4, -0.8]), (len(x), 1))
        return N, M, np.stack([z, z], axis=1), z, np.stack([z, z], axis=1)
    if kind != CUBIC:
        raise ValueError("Unrecognised independent load")
    b = C[0, 0]
    curvature = -2 * o - 2 * x + y / 2
    M = np.column_stack([b * curvature, C[1, 0] * curvature, C[2, 2] * x])
    shear = b * np.column_stack([o + 2 * y / 5 + 3 * x / 5, 2 * x / 5])
    divergence = np.column_stack([-2 * b * o, (C[1, 0] / 2 + C[2, 2]) * o])
    return np.zeros_like(M), M, shear, -3 * b * o / 5, shear - divergence


def _traction(tensor, n):
    return tensor[:, [0, 2]] * n[0] + tensor[:, [2, 1]] * n[1]


def _work(shape, force, weights):
    return np.einsum("qij,qi,q->j", shape, force, weights)


def _variation(w, p, B):
    W = np.zeros((len(w), 27))
    W[:, 9:21] = w
    V = B[:, 3:5].copy()
    V[:, :, 9:21] -= p
    return W, V


def _edge(cell, k, independent):
    tri = cell.triangle
    X = tri.points
    i, j = EDGES[k]
    a, w = gauss(12 if independent else 8)
    if not independent and tri.signs[k] < 0:
        a = 1 - a
    L = np.column_stack((1 - a, a, np.zeros_like(a)))
    basis = polar(tri) if independent else _primary_basis(tri)
    w0, p, B = basis.sample(k, L)
    Y = L @ tri.vertices(k) + cell.offset
    weights = w * np.linalg.norm(X[j] - X[i])
    n = -tri.normal(k)
    W, V = _variation(w0, p, B)
    U = np.zeros((len(L), 2, 27))
    U[:, 0, 3 * i] = U[:, 1, 3 * i + 1] = 1 - a
    U[:, 0, 3 * j] = U[:, 1, 3 * j + 1] = a
    return Y, weights, n, W, V, U


def _primary_basis(tri):
    from .basis import jets

    return jets(tri)


@dataclass(frozen=True)
class LocalLoad:
    volume: np.ndarray
    natural: np.ndarray
    excluded: np.ndarray
    edges: np.ndarray
    internal: np.ndarray

    @property
    def applied(self):
        return self.volume + self.natural


def _volumes(tri, rule):
    if rule is None:
        from .operators import samples

        for y, w, _, values in samples(tri):
            yield y, w, values
    else:
        points, weights = rule.mapped(tri)
        physical = polar(tri)
        for k in range(3):
            yield points[k], weights[k], physical.sample(k, rule.L)


def integrate(cell, kind, *, rule=None):
    """Integrate one cell only. The independent branch has no primary basis or weights."""
    independent = rule is not None
    if kind not in (PRESSURE, QUADRATIC, CUBIC):
        raise ValueError("Unknown plate action")
    source = _independent_field if independent else manufactured
    vol, natural, excluded, internal = np.zeros((4, 27))
    edge_actions = np.zeros((3, 27))
    for points, weights, (w, p, B) in _volumes(cell.triangle, rule):
        xy = points + cell.offset
        if kind == PRESSURE:
            if independent:
                pressure = -np.sin(np.pi * xy[:, 0]) * np.sin((5 * np.pi / 4) * xy[:, 1])
                vol[9:21] += np.einsum("q,qi,q->i", pressure, w, weights, optimize=False)
            else:
                pressure = -np.sin(np.pi * xy[:, 0]) * np.sin((np.pi / 0.8) * xy[:, 1])
                vol[9:21] += (pressure * weights) @ w
        else:
            N, M, shear, q, couple = source(xy, kind)
            W, V = _variation(w, p, B)
            if independent:
                vol += np.sum(weights[:, None] * (W * q[:, None] + np.einsum("qij,qi->qj", V, couple)), axis=0)
            else:
                vol += W.T @ (weights * q) + _work(V, couple, weights)
            internal += _work(B[:, :3], M, weights) + _work(B[:, 3:5], shear, weights) + _work(B[:, 5:8], N, weights)
    if kind != PRESSURE:
        for k in range(3):
            xy, w, n, W, V, U = _edge(cell, k, independent)
            N, M, shear, _, _ = source(xy, kind)
            if independent:
                load = np.sum(
                    w[:, None] * (W * (shear @ n)[:, None] + np.einsum("qij,qi->qj", V, _traction(M, n))), axis=0
                )
            else:
                load = W.T @ (w * (shear @ n)) + _work(V, _traction(M, n), w)
            load += _work(U, _traction(N, n), w)
            edge_actions[k] = load
            if cell.boundary[k]:
                if kind == CUBIC and np.all(xy[:, 0] == 0):
                    excluded += load
                else:
                    natural += load
    if not all(np.isfinite(v).all() for v in (vol, natural, excluded, internal, edge_actions)):
        raise ArithmeticError("Non-finite local load")
    return LocalLoad(vol, natural, excluded, edge_actions, internal)


def checked_loads(geo, kind, rule):
    primary = integrate(geo, kind)
    secondary = integrate(geo, kind, rule=rule)
    for name in ("volume", "natural", "excluded", "applied"):
        left, right = getattr(primary, name), getattr(secondary, name)
        if np.max(abs(left - right)) > 1e-12 * np.max(abs(right)):
            raise ArithmeticError("Load mismatch on " + name)
    return primary, secondary


def emit_loads(port, parent, geo, kind, loads):
    # P0 volume and natural are accumulated separately by I4 before addition.
    # B1 primary uses bincount, independent add.at. Keep all conjugate columns.
    for channel, load in zip(("primary", "independent"), loads, strict=True):
        prefix = f"load/{parent}/{channel}"
        for name in ("excluded", "edges", "internal"):
            port.array(prefix + "/" + name, getattr(load, name) * geo.triangle.dual, "N,Nm")
        for support in ("volume",) if kind == PRESSURE else ("volume", "natural"):
            name = prefix + "/" + support
            values = getattr(load, support) * geo.triangle.dual
            ref = port.array(name, values, "N,Nm")
            if port.vector(ref, name, (27,), "N,Nm").tobytes() != values.tobytes():
                raise ValueError("Changed stored load")
            yield GeneralizedLoad(port.scope, parent, channel, support, ref)
