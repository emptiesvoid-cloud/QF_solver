"""Two independent evaluations of the C48 P2 StVK field. No QF dependencies."""

from __future__ import annotations

import numpy as np

EDGES = ((0, 1), (1, 2), (2, 0), (0, 3), (1, 3), (2, 3))
DL = np.array([[-1, -1, -1], [1, 0, 0], [0, 1, 0], [0, 0, 1]])
YOUNG = 2_100_000_000  # Pa, nu=0. The archive reader checks both material cards.


def transpose(a):
    return a.swapaxes(-1, -2)


def push(f, second, j):
    return (f @ second @ transpose(f)) / j[..., None, None]


def p2_derivatives(bary):
    """dN/dL for all 14 points, including the six edge midpoints."""
    partial = np.zeros((len(bary), 10, 4))
    for k in range(4):
        partial[:, k, k] = 4 * bary[:, k] - 1
    for k, (i, j) in enumerate(EDGES, 4):
        partial[:, k, i] = 4 * bary[:, j]
        partial[:, k, j] = 4 * bary[:, i]
    return partial


def binary64(x, u, cells, bary, *, center_u=True, center_x=True):
    """Mirror the v8 operation order from nodal data, without reading its fields."""
    dn = p2_derivatives(bary) @ DL
    xe, ue = x[cells], u[cells]
    if center_x:
        xe -= xe[:, :1].copy()
    if center_u:
        ue -= ue[:, :1].copy()
    jac = transpose(dn) @ xe[:, None]
    gradients = dn @ transpose(np.linalg.inv(jac))
    h = transpose(ue)[:, None] @ gradients
    f = h + np.eye(3)
    j = np.linalg.det(f)
    green = (h + transpose(h) + transpose(h) @ h) * 0.5
    second = YOUNG * green
    sigma = push(f, second, j)
    return f, green, second, j, (sigma + transpose(sigma)) * 0.5


def recover_local(x, u, cells, points):
    """Local reference-side alternative. Split P2 into affine and edge corrections.

    The correction at a midpoint m is ((m-i)+(m-j))/2. Subtracting the
    rounded average (i+j)/2 would erase small, real isoparametric terms.
    """
    bary = np.column_stack((1 - points.sum(axis=1), points))
    edge_grad = np.stack([2 * (bary[:, i, None] * DL[j] + bary[:, j, None] * DL[i]) for i, j in EDGES], axis=1)

    def derivative(values):
        v = values[cells]
        linear = v[:, 1:4] - v[:, :1]
        defects = np.stack([(v[:, m] - v[:, i]) + (v[:, m] - v[:, j]) for m, (i, j) in enumerate(EDGES, 4)], axis=1)
        return transpose(linear)[:, None] + transpose(defects)[:, None] @ edge_grad

    dx, du = derivative(x), derivative(u)
    h = du @ np.linalg.inv(dx)
    f = h + np.eye(3)
    j = np.linalg.det(f)
    green = (h + transpose(h) + transpose(h) @ h) * 0.5
    sigma = push(f, YOUNG * green, j)
    return (sigma + transpose(sigma)) * 0.5


def integers(values):
    """All finite binary64 entries have power-of-two denominators."""
    ratios = [float(v).as_integer_ratio() for v in values.flat]
    scale = max(d for _, d in ratios)
    return np.array([n * (scale // d) for n, d in ratios], dtype=object).reshape(values.shape), scale


def adjugate(a):
    """Exact 3x3 adjugate and determinant using integer cross products."""

    def cross(v, w):
        x, y, z = v
        i, j, k = w
        return y * k - z * j, z * i - x * k, x * j - y * i

    a0, a1, a2 = a
    cof = np.array([cross(a1, a2), cross(a2, a0), cross(a0, a1)], dtype=object)
    return cof.T, a0 @ cof[0]


def rational_fields(x, u, cells, points):
    """Exact on the supplied binary64 nodes, u and (r,s,t). Round only outputs.

    X and u use the same integer lattice. Shape gradients use a second lattice.
    Both scales cancel in F = (dX + du) inv(dX). For F = B / d, put
    G = B.T B - d² I. Then sigma = E_y B G B.T / (2 d det(B)) for nu=0.
    """
    xu, _ = integers(np.stack((x, u)))
    ref, scale = integers(points)
    grad_l = DL.astype(object)
    gradients = []
    for r, s, t in ref:
        lam = [scale - r - s - t, r, s, t]
        vertices = [(4 * lam[i] - scale) * grad_l[i] for i in range(4)]
        edges = [4 * (lam[i] * grad_l[j] + lam[j] * grad_l[i]) for i, j in EDGES]
        dn = np.stack(vertices + edges)
        if np.any(dn.sum(axis=0)):
            raise ArithmeticError("P2 partition of unity")
        gradients.append(dn)
    shape = (len(cells), len(points), 3, 3)
    f, green, sigma = (np.empty(shape) for _ in range(3))
    j = np.empty(shape[:2])
    identity = np.eye(3, dtype=int).astype(object)
    for e, ids in enumerate(cells):
        xx, uu = xu[:, ids]
        current = (xx + uu).T
        for q, dn in enumerate(gradients):
            adj, d = adjugate(xx.T @ dn)
            b = (current @ dn) @ adj
            _, det_b = adjugate(b)
            if d <= 0 or det_b <= 0:
                raise ArithmeticError(f"nonpositive determinant at {e}/{q}")
            g = b.T @ b - d * d * identity
            f[e, q] = b / d
            j[e, q] = det_b / (d**3)
            green[e, q] = g / (2 * d * d)
            sigma[e, q] = (YOUNG * (b @ g @ b.T)) / (2 * d * det_b)
    return f, green, j, sigma
