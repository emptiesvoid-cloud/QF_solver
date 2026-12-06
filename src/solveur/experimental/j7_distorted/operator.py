"""Eight-point deviatoric rule and the two rank-one volumetric rules for distorted J7."""

from hashlib import sha256
from itertools import product

import numpy as np

from solveur.elements.solid.hex8 import Hex8Element
from .words import Words, cross, stack


def check_mesh(x, cells, arm):
    if arm not in ("centre", "mean"):
        raise ValueError("select centre or mean for distorted J7")
    for a, shape, dtype, expected in (
        (x, (45, 3), "<f8", "ca5ae18f0cdf1abaa0ef68b866fd3c999f7e63e429b8c30485f561d223cb2898"),
        (cells, (16, 8), "<i8", "2bc28c0de18c8150428ad6767799f39b925bd714e442c650d281dd06e1e87a79"),
    ):
        if a.shape != shape or a.dtype != np.dtype(dtype) or sha256(a.tobytes()).hexdigest() != expected:
            raise ValueError("outside the frozen distorted J7 mesh")


def load_and_supports(x):
    f = np.zeros(135)
    f[3 * np.flatnonzero(x[:, 0] == 20.0) + 2] = -1.0 / 9
    return f, np.repeat(x[:, 0] == 0.0, 3)


def gradients(coords, point):
    signs = Hex8Element.node_signs
    factors = [Words.of(1.0) + Words.of(signs[:, i]) * point[i] for i in range(3)]
    d = [Words.of(signs[:, i] / 8) * factors[(i + 1) % 3] * factors[(i + 2) % 3] for i in range(3)]
    jac = [stack([(coords[:, :, j] * di).sum_last() for j in range(3)], -1) for di in d]
    cof = [cross(jac[(i + 1) % 3], jac[(i + 2) % 3]) for i in range(3)]
    det = (jac[0] * cof[0]).sum_last()
    if not np.all(det.hi > 0):
        raise ValueError("nonpositive distorted J7 Jacobian")
    grad = []
    for j in range(3):
        col = [cof[i][:, j, None] * d[i] for i in range(3)]
        grad.append((col[0] + col[1] + col[2]) / det[:, None])
    return stack(grad, -1), det


def outer(a):
    return a[..., :, None] * a[..., None, :]


def element_blocks(x, cells, arm):
    check_mesh(x, cells, arm)
    coords = Words.of(x[cells]) - Words.of(x[cells[:, 0], None, :])
    nu, one = Words.of(0.495), Words.of(1.0)
    mu = Words.of(5e5) / (one + nu)
    bulk = Words.of(1e6) / (Words.of(3.0) * (one - Words.of(2.0) * nu))
    t = Words.of(np.sqrt(1.0 / 3))
    # One Newton update from binary64 for the Gauss abscissa.
    t = (t + one / (Words.of(3.0) * t)) * Words.of(0.5)
    dev = Words.of(np.zeros((16, 24, 24)))
    volume = Words.of(np.zeros(16))
    h = Words.of(np.zeros((16, 24)))
    for point in product((-t, t), repeat=3):
        g, det = gradients(coords, point)
        div = g.reshape(16, 24)
        volume = volume + det
        h = h + det[:, None] * div
        third = div / Words.of(3.0)
        contribution = Words.of(np.zeros_like(dev.hi))
        for axis in range(3):
            row = Words.of(np.zeros_like(h.hi))
            row[:, axis::3] = g[:, :, axis]
            contribution = contribution + Words.of(2.0) * outer(row - third)
        for i, j in ((0, 1), (1, 2), (2, 0)):
            shear = Words.of(np.zeros_like(h.hi))
            shear[:, i::3] = g[:, :, j]
            shear[:, j::3] = g[:, :, i]
            contribution = contribution + outer(shear)
        dev = dev + (mu * det)[:, None, None] * contribution
    if arm == "centre":
        g, det = gradients(coords, (Words.of(0.0),) * 3)
        vol = (bulk * Words.of(8.0) * det)[:, None, None] * outer(g.reshape(16, 24))
    else:
        vol = (bulk / volume)[:, None, None] * outer(h)
    return dev + vol


def assemble(cells, blocks, *, single_word=False):
    k = Words.of(np.zeros((135, 135)))
    for cell, block in zip(cells, blocks):
        dofs = (3 * cell[:, None] + np.arange(3)).ravel()
        ix = np.ix_(dofs, dofs)
        total = k[ix] + block
        k[ix] = Words.of(total.hi) if single_word else total
    return k
