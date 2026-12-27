"""Independent elastic perturbation calculation for VV-063, with no solver imports.

The public model is a clamped unit cube with equal axial nodal forces, not
a spatially uniform traction. Recover the nodal basis by polynomial
interpolation in physical coordinates. Differentiate the elastic energy at
zero twice and three times. Solve only the two linear coefficient systems.
"""
from __future__ import annotations

from itertools import product

import numpy as np


def mesh(family):
    x = [(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0),
         (0, 0, 1), (1, 0, 1), (1, 1, 1), (0, 1, 1)]
    if family.startswith("TET"):
        tets = [(0, 1, 3, 4), (1, 2, 3, 6), (1, 3, 4, 6), (1, 4, 5, 6), (3, 4, 6, 7)]
        pairs = [(0, 1), (1, 2), (2, 0), (0, 3), (1, 3), (2, 3)]
    else:
        tets = [tuple(range(8))]
        pairs = [(a, b) for a in range(8) for b in range(a+1, 8)
                 if sum(abs(i-j) for i, j in zip(x[a], x[b])) == 1]
    cells = []
    for vertices in tets:
        ids = list(vertices)
        if family in ("TET10", "HEX20"):
            for a, b in pairs:
                mid = tuple((i+j)/2 for i, j in zip(x[vertices[a]], x[vertices[b]]))
                if mid not in x:
                    x.append(mid)
                ids.append(x.index(mid))
        cells.append(ids)
    return np.array(x, dtype=float), cells


def rule(family, coords, refined):
    if family.startswith("TET"):
        base = coords[:4]
        volume = abs(np.linalg.det(base[1:] - base[0]))/6
        if family == "TET4":
            yield base.mean(axis=0), volume
        elif refined:
            # Degree-three tetrahedral rule. Only used for comparing the
            # cubic energy coefficient, not for estimating a stability bound.
            yield base.mean(axis=0), -0.8*volume
            for point in base:
                yield (base.sum(axis=0)+2*point)/6, 0.45*volume
        else:
            for index in range(4):
                weights = np.full(4, (1-1/np.sqrt(5))/4)
                weights[index] += 1/np.sqrt(5)
                yield weights @ base, volume/4
    else:
        order = 2 if family == "HEX8" else (4 if refined else 3)
        roots, weights = np.polynomial.legendre.leggauss(order)
        for indices in product(range(order), repeat=3):
            yield (roots[list(indices)]+1)/2, np.prod(weights[list(indices)])/8


def poly_basis(family, coords):
    if family.startswith("TET"):
        degree = 1 if family == "TET4" else 2
        powers = [p for p in product(range(degree+1), repeat=3) if sum(p) <= degree]
    elif family == "HEX8":
        powers = list(product(range(2), repeat=3))
    else:
        powers = [p for p in product(range(3), repeat=3) if p.count(2) <= 1]
    exponents = np.asarray(powers)
    values = np.prod(coords[:, None, :] ** exponents, axis=-1)
    coeffs = np.linalg.solve(values, np.eye(len(coords)))

    def gradients(point):
        deriv = np.array([exponents[:, j]*np.prod(point**np.maximum(exponents-axis, 0), axis=1)
                          for j, axis in enumerate(np.eye(3, dtype=int))])
        return (deriv @ coeffs).T

    return gradients


def stress(strain, nu=0.3):
    return 1000/(1+nu)*(strain + nu/(1-2*nu)*np.trace(strain, axis1=-2, axis2=-1)[..., None, None]*np.eye(3))


def coefficients(family, refined=False):
    x, cells = mesh(family)
    free = np.flatnonzero(np.repeat(x[:, 0] > 0, 3))
    loaded = 3*np.flatnonzero(x[:, 0] == 1)
    f = np.zeros(x.size)
    f[loaded] = 1/len(loaded)
    basis = np.eye(x.size)[free].reshape(len(free), -1, 3)
    samples = []
    k = np.zeros((len(free), len(free)))
    for cell in cells:
        coords = x[cell]
        grad = poly_basis(family, coords)
        for pt, weight in rule(family, coords, refined):
            deriv = grad(pt)
            np.testing.assert_allclose(coords.T @ deriv, np.eye(3), atol=1e-13)
            b = basis[:, cell, :].transpose(0, 2, 1) @ deriv
            eps = (b+b.transpose(0, 2, 1))/2
            k += weight * (eps.reshape(len(free), 9) @ stress(eps).reshape(len(free), 9).T)
            samples.append((weight, b, eps))
    assert abs(sum(weight for weight, _, _ in samples)-1) < 1e-13
    assert np.linalg.eigvalsh(k).min() > 0
    v = np.linalg.solve(k, f[free])
    g = np.zeros_like(v)
    for weight, b, eps in samples:
        h = np.einsum("a,aij->ij", v, b)
        # Directional derivative of (sym H):C:(H^T H)/2.
        quadratic = h.T @ h / 2
        g += weight * (np.einsum("aij,ij->a", eps, stress(quadratic))
                       + np.einsum("aij,ij->a", h.T @ b, stress((h+h.T)/2)))
    w = np.linalg.solve(k, -g)
    assert np.linalg.norm(k @ v-f[free])/np.linalg.norm(f[free]) < 1e-12
    assert np.linalg.norm(k @ w+g)/np.linalg.norm(g) < 1e-12
    assert f[free] @ w < 0
    return x, free, f, k, v, w, samples


def evaluate(u, samples):
    """Gradient of the exact polynomial energy on the selected discrete rule."""
    force = np.zeros_like(u)
    low = np.inf
    peak = 0.
    for weight, b, eps in samples:
        h = np.einsum("a,aij->ij", u, b)
        green = (h + h.T + h.T @ h)/2
        s = stress(green)
        force += weight * np.einsum("aij,ij->a", eps + h.T @ b, s)
        low = min(low, np.linalg.det(np.eye(3)+h))
        peak = max(peak, np.sqrt(1.5)*np.linalg.norm(s - np.trace(s)*np.eye(3)/3))
    return force, low, peak


def elastic_bar():
    """Independent affine check for Poisson ratio zero and unit area.

    P/E = s + 3s^2/2 + s^3/2. For t = P/E the inverse is
    s = t - 3t^2/2 + O(t^3).
    """
    for t in (1e-4, 1e-5, 1e-6):
        strain = t-1.5*t*t
        h = np.diag([strain, 0., 0.])
        p = (np.eye(3)+h) @ stress((h+h.T+h.T@h)/2, nu=0.)
        assert abs(p[0, 0]/1000-t) < 5*t**3
        assert np.count_nonzero(p) == 1


if __name__ == "__main__":
    elastic_bar()
    for name in ("TET4", "TET10", "HEX8", "HEX20"):
        for higher in (False, True):
            _, indices, load, _, linear, correction, _ = coefficients(name, higher)
            print(name, "degree check" if higher else "discrete",
                  np.linalg.norm(linear), np.linalg.norm(correction)/np.linalg.norm(linear),
                  load[indices] @ correction)
