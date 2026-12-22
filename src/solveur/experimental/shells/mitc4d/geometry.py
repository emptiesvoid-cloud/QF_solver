"""Bilinear Q4 chart, M2-E orientation certificate and proper frame changes (SI)."""

from __future__ import annotations

import numpy as np


class DomainError(ValueError):
    """Reject the local input before emitting any contribution."""

    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


def require(condition, code: str) -> None:
    if not condition:
        raise DomainError(code)


def frozen(value):
    out = np.asarray(value, dtype=np.float64)
    require(np.isfinite(out).all(), "NONFINITE")
    out.flags.writeable = False
    return out


CORNERS = frozen([[-1, -1], [1, -1], [1, 1], [-1, 1]])
GAUSS = frozen(CORNERS / np.sqrt(3.0))
TIES = frozen([[0, -1], [0, 1], [-1, 0], [1, 0]])
SITES = frozen(np.vstack(([0.0, 0.0], CORNERS, GAUSS)))


def dot(a, b):
    return np.sum(a * b, axis=-1)


def length(v):
    return np.linalg.norm(v, axis=-1)


def unit(v):
    norm = length(v)
    require(np.isfinite(norm).all() and (norm > 0).all(), "DEGENERATE")
    return v / norm[..., None]


def shape(points):
    """Values (site, corner) and natural derivatives (site, axis, corner)."""
    pts = np.asarray(points, dtype=float)
    require(pts.ndim == 2 and pts.shape[1] == 2 and len(pts) and np.max(np.abs(pts)) <= 1, "SITE")
    xi, eta = pts.T
    i, j = CORNERS.T
    x = 1 + xi[:, None] * i
    y = 1 + eta[:, None] * j
    return x * y / 4, np.stack((i * y, j * x), axis=1) / 4


def certify(x, directors):
    """Return the largest edge and all 16 dimensionless area/director products.

    The area vector is affine in the reference square. Positivity on every
    pair of corners extends to the two convex combinations in the interior.
    """
    x, directors = np.asarray(x, dtype=float), np.asarray(directors, dtype=float)
    require(x.shape == directors.shape == (4, 3), "SHAPE")
    require(np.isfinite(x).all() and np.isfinite(directors).all(), "NONFINITE")
    require(np.max(np.abs(length(directors) - 1)) <= 1e-10, "NOT_UNIT")
    edges = length(x - np.roll(x, 1, axis=0))
    require(np.isfinite(edges).all() and np.min(edges) > 0, "DEGENERATE")
    size = float(np.max(edges))
    tangents = shape(CORNERS)[1] @ ((x - x[:1]) / size)
    products = np.cross(tangents[:, 0], tangents[:, 1]) @ directors.T
    require(np.min(products) > 512 * np.finfo(float).eps, "UNCERTIFIED_FACE")
    return size, frozen(products)


def transport(vectors, frame):
    """Active triplets stored by row. The axes of the new frame are the rows of Q."""
    q = np.asarray(frame, dtype=float)
    require(q.shape == (3, 3) and np.max(abs(q @ q.T - np.eye(3))) < 1e-12 and np.linalg.det(q) > 0, "FRAME")
    a = np.asarray(vectors, dtype=float)
    require(a.ndim and a.shape[-1] in (3, 6, 24) and np.isfinite(a).all(), "VECTOR")
    return (a.reshape(-1, 3) @ q.T).reshape(a.shape)


def pull_effort(efforts, frame):
    return transport(efforts, np.asarray(frame).T)


def pull_stiffness(local, frame):
    """Return T.T K T for this element only, without identifying or assembling vertices."""
    transform = transport(np.eye(24), frame).T
    k = np.asarray(local, dtype=float)
    require(k.shape[-2:] == (24, 24) and np.isfinite(k).all(), "STIFFNESS")
    return transform.T @ k @ transform


def _axes(points, left, right):
    """Integer candidate directions for supporting planes of two convex hulls."""
    unit_axes = ((1, 0, 0), (0, 1, 0), (0, 0, 1))
    yield from unit_axes
    directions = list(unit_axes)
    for i in left:
        for j in right:
            if i == j:
                continue
            x, y, z = (u - v for u, v in zip(points[i], points[j]))
            yield x, y, z
            for a, b, c in directions:
                yield y * c - z * b, z * a - x * c, x * b - y * a
            directions.append((x, y, z))


def _separate(points, left, right):
    """Discard vertices strictly outside every possible contact, using exact dyadics.

    Q4 images lie in their corner hulls. Each supporting plane restricts any
    common point to the convex hulls of the remaining vertices on that plane.
    Only the declared common vertex or edge may remain. Failure is inconclusive
    for the actual surfaces and therefore blocks this input.
    """
    shared = set(left) & set(right)
    if len(shared) > 1:
        for cell in (left, right):
            require(any({v, cell[i - 1]} == shared for i, v in enumerate(cell)), "AMBIGUOUS_CONTACT")
    while set(left) != shared or set(right) != shared:
        for x, y, z in _axes(points, left, right):
            values = {i: x * points[i][0] + y * points[i][1] + z * points[i][2] for i in (*left, *right)}
            a, b = [values[i] for i in left], [values[i] for i in right]
            low, high = max(min(a), min(b)), min(max(a), max(b))
            if low > high:
                return
            if low == high and (max(a) == min(b) or max(b) == min(a)) and min(values.values()) != max(values.values()):
                left = tuple(i for i in left if values[i] == low)
                right = tuple(i for i in right if values[i] == low)
                break
        else:
            raise DomainError("AMBIGUOUS_CONTACT")


def require_disjoint_interiors(nodes, cells):
    """Sweep closed boxes, then prove separation on every overlapping pair."""
    ratios = [[float(v).as_integer_ratio() for v in node] for node in nodes]
    denominator = max(b for row in ratios for _, b in row)
    points = [tuple(a * (denominator // b) for a, b in row) for row in ratios]
    boxes = nodes[cells]
    low, high = boxes.min(1), boxes.max(1)
    active: list[int] = []
    for idx in np.argsort(low[:, 0]):
        i = int(idx)
        active = [j for j in active if high[j, 0] >= low[i, 0]]
        for j in active:
            if any(high[j, k] < low[i, k] or high[i, k] < low[j, k] for k in (1, 2)):
                continue
            _separate(points, tuple(cells[i]), tuple(cells[j]))
        active.append(i)
