"""Bound det J on a closed TET10 by exact cubic simplex Bernstein subdivision."""

from __future__ import annotations

from functools import lru_cache
from itertools import combinations, permutations

import numpy as np


@lru_cache(maxsize=1)
def _corner_derivatives() -> np.ndarray:
    from solveur.elements.solid.tet10 import Tet10Element

    # All shape derivatives at the vertices are small integers.
    return np.array(
        [Tet10Element.shape_derivatives_reference(p).T for p in np.eye(4)],
        dtype=np.int64,
    ).astype(object)


def _coefficients(coords: np.ndarray) -> np.ndarray:
    # Float coordinates are exact dyadics. All integer scales below are positive.
    ratios = [float(v).as_integer_ratio() for v in coords.flat]
    scale = max(d for _, d in ratios)
    xyz = np.array([n * (scale // d) for n, d in ratios], dtype=object).reshape(10, 3)
    jac = _corner_derivatives() @ (xyz - xyz[0])
    # Each row of J is affine in the four barycentric coordinates. By
    # multilinearity, det J = sum D_ijk L_i L_j L_k. Symmetrize the mixed
    # determinants to obtain six times the degree-three Bernstein ordinates.
    a, b, c = jac[:, 0, :].T[:, :, None, None]
    d, e, f = jac[:, 1, :].T[:, None, :, None]
    g, h, i = jac[:, 2, :].T[:, None, None, :]
    mixed = a * (e*i - f*h) - b * (d*i - f*g) + c * (d*h - e*g)
    return sum(mixed.transpose(order) for order in permutations(range(3)))


def _bisect(net: np.ndarray, first: int, second: int) -> tuple[np.ndarray, np.ndarray]:
    """Replace either endpoint by its midpoint in each slot of the cubic blossom."""
    children = []
    for endpoint in (first, second):
        child = net.copy()
        for axis in range(3):
            rows = np.moveaxis(child, axis, 0)
            midpoint = rows[first] + rows[second]
            rows *= 2
            rows[endpoint] = midpoint
        children.append(child)
    return children[0], children[1]


def _classify(net: np.ndarray, *, max_depth: int = 48, max_cells: int = 4096) -> str:
    pending = [(net, 0)]
    vertices = np.arange(4)
    for _ in range(max_cells):
        if not pending:
            return "POSITIVE"
        cell, depth = pending.pop()
        if cell.min() > 0:
            continue
        if cell[vertices, vertices, vertices].min() <= 0:
            return "NONPOSITIVE"
        if depth >= max_depth:
            return "UNRESOLVED"
        # Bisect where the second directional derivative is largest.
        i, j = max(
            combinations(range(4), 2),
            key=lambda edge: np.abs(
                cell[edge[0], edge[0]] + cell[edge[1], edge[1]] - 2 * cell[edge]
            ).max(),
        )
        pending.extend((child, depth + 1) for child in _bisect(cell, i, j))
    return "UNRESOLVED" if pending else "POSITIVE"


@lru_cache(maxsize=512)
def _status(raw: bytes) -> str:
    return _classify(_coefficients(np.frombuffer(raw, dtype=np.float64).reshape(10, 3)))


def tet10_jacobian_status(coords: np.ndarray) -> str:
    values = np.asarray(coords, dtype=np.float64)
    if values.shape != (10, 3) or not np.isfinite(values).all():
        return "UNRESOLVED"
    return _status(values.tobytes())


def require_positive_jacobian(coords: np.ndarray) -> None:
    status = tet10_jacobian_status(coords)
    if status != "POSITIVE":
        raise ValueError(f"Invalid TET10 Jacobian on the closed tetrahedron: {status}.")
