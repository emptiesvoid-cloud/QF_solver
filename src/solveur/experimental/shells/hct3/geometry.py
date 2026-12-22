"""Source coordinates, translated plate templates and the primary Duffy rule."""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
import math

import numpy as np

from ..model import ExperimentalShellModel, PlateAction, PlateFrame
from ..model_io import verified_document

EDGES = ((0, 1), (1, 2), (2, 0))
PRESSURE = "hct_sinusoidal_pressure"
QUADRATIC = "hct_quadratic_patch"
CUBIC = "hct_cubic_patch"


@dataclass(frozen=True)
class Triangle:
    xy: tuple[tuple[float, float], ...]
    signs: tuple[int, int, int]

    @classmethod
    def from_points(cls, points, labels=(0, 1, 2)):
        if len(set(labels)) != 3 or len(labels) != 3:
            raise ValueError("Three distinct vertex labels required")
        return cls(
            tuple(tuple(map(float, p)) for p in points), tuple(1 if labels[i] < labels[j] else -1 for i, j in EDGES)
        )

    def __post_init__(self):
        x = self.points
        if x.shape != (3, 2) or not np.isfinite(x).all():
            raise ValueError("Invalid plate template")
        if len(self.signs) != 3 or set(self.signs) != {-1, 1}:
            raise ValueError("Invalid edge orientation")
        a, b = x[1:] - x[0]
        area = a[0] * b[1] - a[1] * b[0]
        if not math.isfinite(area) or area <= 0:
            raise ValueError("Degenerate or reversed triangle")
        for i, j in EDGES:
            d = x[j] - x[i]
            if not 0 < d @ d < math.inf:
                raise ValueError("Unrepresentable edge")

    @property
    def points(self):
        return np.asarray(self.xy, dtype=float)

    @property
    def dual(self):
        return np.array((1,) * 18 + self.signs + (1,) * 6, dtype=float)

    def vertices(self, k):
        x = self.points
        return np.array([x[k], x[(k + 1) % 3], x.mean(axis=0)])

    def normal(self, k):
        i, j = EDGES[k]
        d = self.points[j] - self.points[i]
        return np.array([-d[1], d[0]]) / np.linalg.norm(d)


@dataclass(frozen=True)
class CellGeometry:
    triangle: Triangle
    offset: tuple[float, float]
    category: tuple[int, ...]
    boundary: tuple[bool, bool, bool]


@dataclass(frozen=True)
class Plate:
    law: str
    xy: tuple[tuple[float, float], ...]
    lattice: tuple[tuple[int, int], ...]
    cells: tuple[CellGeometry, ...]
    nx: int
    ny: int
    distorted: bool

    @property
    def p0(self):
        return self.law != PRESSURE


def forward(frame, xy):
    return np.asarray(frame.origin) + np.asarray(xy) @ np.asarray(frame.axes[:2])


def check_return(frame, xy, nodes):
    """The declared local source must survive both transports. Never project the input."""
    source = np.asarray(xy, float)
    world = np.asarray(nodes, float)
    if not np.array_equal(forward(frame, source), world):
        raise ValueError("Source coordinates do not reproduce the supplied vertices")
    back = (world - frame.origin) @ np.asarray(frame.axes[:2]).T
    if not np.isfinite(back).all() or np.max(abs(back - source)) >= 1e-14:
        raise ValueError("Lost plate coordinates on frame transport")


def _vertices(nx, ny, p0, distorted):
    for i in range(nx + 1):
        for j in range(ny + 1):
            x, y = i / nx, j * 0.8 / ny
            if distorted:
                hx, hy = 1 / nx, 0.8 / ny
                if not p0:
                    x, y = i * hx, j * hy
                if 0 < i < nx and 0 < j < ny:
                    # Preserve each source's parenthesization before adding the displacement.
                    x += (0.1 / nx if p0 else 0.1 * hx) * (-1) ** (i + j)
                    y += (0.1 * 0.8 / ny if p0 else 0.1 * hy) * (-1) ** i
            yield (i, j), (x, y)


def _template(xy, ids, anchor, nx, distorted, kind, p0):
    if p0:
        return xy[list(ids)], (0.0, 0.0), (kind,)
    origin = xy[anchor]
    if distorted:
        # Only vertices authenticated by _vertices reach this branch.
        delta = np.rint(xy[list(ids)] * (10 * nx)).astype(int) - np.rint(origin * (10 * nx)).astype(int)
        x = delta / (10 * nx)
        category = (*map(int, delta.flat), kind)
    else:
        x = np.rint((xy[list(ids)] - origin) * nx) * (1 / nx)
        category = (kind,)
    if np.max(abs(xy[list(ids)] - origin - x)) >= 1e-14:
        raise ValueError("Template does not reproduce the physical triangle")
    return x, tuple(map(float, origin)), category


def certify(model: ExperimentalShellModel) -> Plate:
    """Match physical topology and coordinates, independent of user labels and case names."""
    verified_document(model)
    req = model.request
    frame = req.geometry
    if not req.selection.plate or not isinstance(frame, PlateFrame) or len(req.distributed_loads) != 1:
        raise ValueError("One documented HCT3 law and a single plane are required")
    action = req.distributed_loads[0]
    if not isinstance(action, PlateAction):
        raise ValueError("Expected a plate action")
    p0 = action.kind != PRESSURE
    mat = req.material
    if (mat.E, mat.nu) != (70e9, 0.30):
        raise ValueError("Unattested plate material")
    sizes = (
        [(8, 6, True, 0.02)]
        if p0
        else (
            [(n, 4 * n // 5, d, 0.002) for n in (10, 20, 40, 80) for d in (False, True) if n != 80 or not d]
            + [(40, 32, False, t) for t in (0.02, 0.2)]
        )
    )
    labels = {tuple(x): i for i, x in enumerate(req.nodes)}
    for nx, ny, distorted, t in sizes:
        if mat.t != t or len(labels) != (nx + 1) * (ny + 1) or len(req.elements) != 2 * nx * ny:
            continue
        lattice, coords = zip(*_vertices(nx, ny, p0, distorted))
        world = forward(frame, coords)
        if set(map(tuple, world)) == labels.keys():
            break
    else:
        raise ValueError("No matching source geometry, thickness or plate law")
    order = np.array([labels[tuple(p)] for p in world])
    xy = np.empty((len(order), 2))
    xy[order] = coords
    check_return(frame, xy, req.nodes)
    lat = np.empty_like(xy, dtype=int)
    lat[order] = lattice
    by_support = {frozenset(e.nodes): p for p, e in enumerate(req.elements)}
    pattern = ((0, 1, 2), (0, 2, 3), (0, 1, 3), (1, 2, 3))
    by_node = {q: int(i) for q, i in zip(lattice, order)}
    allowed = {"DAM"} if p0 else {"AC", "DAM"}
    cells = [None] * len(req.elements)
    for i in range(nx):
        for j in range(ny):
            square = [by_node[i + u, j + v] for u, v in ((0, 0), (1, 0), (1, 1), (0, 1))]
            pairs = [by_support.get(frozenset(square[k] for k in side)) for side in pattern]
            ac = pairs[0] is not None
            if not ac:
                allowed.discard("AC")
            if ac != ((i + j) % 2 == 0):
                allowed.discard("DAM")
            if not allowed:
                raise ValueError("Unsupported diagonal pattern")
            for kind in (0, 1) if ac else (2, 3):
                parent = pairs[kind]
                if parent is None:
                    raise ValueError("Missing or overlapping triangle")
                ids = req.elements[parent].nodes
                x, offset, category = _template(xy, ids, square[0], nx, distorted, parent if p0 else kind, p0)
                exterior = tuple(
                    any(lat[ids[u], k] == lat[ids[v], k] and lat[ids[u], k] in (0, n) for k, n in enumerate((nx, ny)))
                    for u, v in EDGES
                )
                cells[parent] = CellGeometry(Triangle.from_points(x, ids), offset, category, exterior)
    if None in cells:
        raise ValueError("Incomplete coverage")
    return Plate(
        action.kind,
        tuple(tuple(map(float, x)) for x in xy),
        tuple(tuple(map(int, x)) for x in lat),
        tuple(cells),
        nx,
        ny,
        distorted,
    )


@lru_cache(maxsize=3)
def gauss(n):
    if n not in (3, 8, 12):
        raise ValueError("Unknown rule")
    z, w = np.polynomial.legendre.leggauss(n)
    a, weight = (z + 1) * 0.5, w * 0.5
    a.flags.writeable = weight.flags.writeable = False
    return a, weight


def duffy(vertices, n, *, weights8=None):
    """Primary order only. Q12 has its own sealed rule and mapping."""
    if n not in (3, 8):
        raise ValueError("Invalid primary order")
    a, w = gauss(n)
    if weights8 is not None:
        if n != 8 or len(weights8) != n:
            raise ValueError("Invalid archived Q8 line rule")
        w = np.asarray(weights8, dtype=float)
    r = np.repeat(a, n)
    s = np.tile(a, n) * (1 - r)
    L = np.column_stack([1 - r - s, r, s])
    X = np.asarray(vertices, float)
    weights = np.outer(w, w).ravel() * (1 - r) * abs(np.linalg.det(X[1:] - X[0]))
    points = L @ X if n == 3 else X[0] + r[:, None] * (X[1] - X[0]) + s[:, None] * (X[2] - X[0])
    if not np.all(weights > 0) or not np.isfinite(points).all() or not np.isfinite(weights).all():
        raise ValueError("Invalid Duffy map")
    return L, points, weights
