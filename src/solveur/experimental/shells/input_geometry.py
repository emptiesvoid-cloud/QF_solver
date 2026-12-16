"""Geometric input guards only. These checks do not certify a mechanical operator."""

from __future__ import annotations

from collections import defaultdict
from fractions import Fraction
import math
import sys

from .catalog import ExperimentalShellError as Error
from .model import Cell, DirectorAtlas, Edge, PlateFrame, Vector

# M2-E director and full-chart criteria on dimensionless coordinates.
_UNIT = 1e-10
_TRACE = 1e-12
_FACE_MARGIN = 512 * sys.float_info.epsilon


def dot(a: Vector, b: Vector) -> float:
    return math.fsum(x * y for x, y in zip(a, b))


def _cross(a: Vector, b: Vector) -> Vector:
    x, y, z = a
    u, v, w = b
    return y * w - z * v, z * u - x * w, x * v - y * u


def _delta(a: Vector, b: Vector, scale: float = 1.0) -> Vector:
    d = (a[0] - b[0]) / scale, (a[1] - b[1]) / scale, (a[2] - b[2]) / scale
    if not all(map(math.isfinite, d)):
        raise Error("GEOMETRIC_SCALE", "$.nodes", "Cannot represent these coordinate differences.")
    return d


def _connected(owners: set[int], neighbors: dict[int, set[int]]) -> bool:
    pending = [next(iter(owners))]
    reached = set(pending)
    while pending:
        for index in neighbors.get(pending.pop(), ()):
            if index not in reached:
                pending.append(index)
                reached.add(index)
    return reached == owners


def _topology(cells: tuple[Cell, ...], count: int) -> set[Edge]:
    owners: dict[int, set[int]] = defaultdict(set)
    joins: dict[Edge, list[tuple[int, int]]] = defaultdict(list)
    faces: set[frozenset[int]] = set()
    for i, cell in enumerate(cells):
        vertices = cell.nodes
        key = frozenset(vertices)
        if key in faces:
            raise Error("DUPLICATE_CELL", f"$.elements[{i}]", "Repeated cell support.")
        faces.add(key)
        for u, v in zip(vertices, vertices[1:] + vertices[:1]):
            owners[u].add(i)
            joins[min(u, v), max(u, v)].append((i, u))
    if len(owners) != count:
        raise Error("ORPHAN", "$.nodes", "Every vertex must belong to a cell.")
    neighbors: dict[int, set[int]] = defaultdict(set)
    fans: dict[int, dict[int, set[int]]] = defaultdict(lambda: defaultdict(set))
    for edge, uses in joins.items():
        if len(uses) > 2:
            raise Error("NONMANIFOLD", "$.elements", f"More than two cells share edge {edge}.")
        if len(uses) == 1:
            continue
        (i, start), (j, other) = uses
        if start == other:
            raise Error("EDGE_ORDER", f"$.elements[{j}]", f"Equal directions on shared edge {edge}.")
        if cells[i].sector != cells[j].sector:
            raise Error("SECTOR_LINK", f"$.elements[{j}].sector", "A smooth edge requires a common sector.")
        neighbors[i].add(j)
        neighbors[j].add(i)
        for vertex in edge:
            fans[vertex][i].add(j)
            fans[vertex][j].add(i)
    for vertex, uses_at_node in owners.items():
        if len(uses_at_node) > 1 and not _connected(uses_at_node, fans[vertex]):
            raise Error("PINCHED_VERTEX", f"$.nodes[{vertex}]", "Disconnected incident fan.")
    if not _connected(set(range(len(cells))), neighbors):
        raise Error("DISCONNECTED", "$.elements", "Only one connected sheet is covered.")
    return set(joins)


def _rounds_from_plane(point: Vector, origin: Vector, normal: Vector) -> bool:
    """Does the binary64 rounding cell intersect the declared plane?

    Origin and normal are fixed as supplied. Compute the support of the
    rounding cell towards the plane, using exact products and the directional
    spacing (asymmetric at powers of two). No coordinates are changed.
    """
    axes = [(x, o, n) for x, o, n in zip(point, origin, normal) if n]
    if len(axes) == 1:
        return axes[0][0] == axes[0][1]
    distance = sum((Fraction(x) - Fraction(o)) * Fraction(n) for x, o, n in axes)
    if not distance:
        return True
    reach = Fraction()
    closed = True
    for x, _, n in axes:
        toward = -math.inf if (distance > 0) == (n > 0) else math.inf
        adjacent = math.nextafter(x, toward)
        gap = abs(adjacent - x) if math.isfinite(adjacent) else math.ulp(x)
        reach += abs(Fraction(n)) * Fraction(gap) / 2
        # At a midpoint, ties round to the even significand. The outer
        # endpoint of the largest finite float rounds to infinity.
        closed = closed and math.isfinite(adjacent) and float((Fraction(x) + Fraction(adjacent)) / 2) == x
    return abs(distance) < reach or (closed and abs(distance) == reach)


def _plate(nodes: tuple[Vector, ...], cells: tuple[Cell, ...], frame: PlateFrame) -> None:
    x, y, n = frame.axes
    if (
        any(abs(math.hypot(*axis) - 1) > _UNIT for axis in frame.axes)
        or abs(dot(x, y)) > _TRACE
        or math.dist(_cross(x, y), n) > _TRACE
    ):
        raise Error("FRAME", "$.geometry.axes", "Expected a direct orthonormal plate frame.")
    for i, p in enumerate(nodes):
        if not _rounds_from_plane(p, frame.origin, n):
            raise Error("FALSE_PLANE", f"$.nodes[{i}]", "A common plane must be represented without projection.")
    for i, cell in enumerate(cells):
        a, b, c = (nodes[j] for j in cell.nodes)
        scale = max(math.dist(a, b), math.dist(b, c), math.dist(c, a))
        if not math.isfinite(scale) or dot(_cross(_delta(b, a, scale), _delta(c, a, scale)), n) <= 0:
            raise Error("UNCERTIFIED_FACE", f"$.elements[{i}]", "Use nondegenerate, positively oriented triangles.")


def is_planar_chart(nodes: tuple[Vector, ...], directors: dict[int, Vector], longest: float) -> bool:
    # Pairwise bounds. No distinguished vertex or director, even at the
    # edge of trace agreement. Most curved charts return at the first test.
    if any(max(axis) - min(axis) >= _TRACE for axis in zip(*directors.values())):
        return False
    origin = min(nodes)
    offsets = tuple(_delta(p, origin, longest) for p in nodes)
    for normal in set(directors.values()):
        levels = [dot(v, normal) for v in offsets]
        if max(levels) - min(levels) > _TRACE:
            return False
    return True


def _chart(nodes: tuple[Vector, ...], cells: tuple[Cell, ...], atlas: DirectorAtlas) -> None:
    # Topology has already ruled out a disconnected sheet or a change of sector.
    if len(atlas.sectors) != 1 or atlas.sectors[0].name != cells[0].sector:
        raise Error("SECTOR_REQUIRED", "$.geometry.sectors", "Require exactly the referenced smooth sector.")
    directors = dict(atlas.sectors[0].directors)
    if len(directors) != len(nodes):
        raise Error("MISSING_DIRECTOR", "$.geometry.sectors[0]", "Missing vertex director.")
    for vertex, d in directors.items():
        if abs(math.hypot(*d) - 1) > _UNIT:
            raise Error("NOT_UNIT", "$.geometry.sectors[0].directors", f"Director at vertex {vertex} is not unit.")
    longest = 0.0
    for i, cell in enumerate(cells):
        corners = [nodes[j] for j in cell.nodes]
        length = max(math.dist(corners[j], corners[j - 1]) for j in range(4))
        if not math.isfinite(length) or length <= 0:
            raise Error("GEOMETRIC_SCALE", f"$.elements[{i}]", "Invalid edge scale.")
        longest = max(longest, length)
        # At a corner the oriented chart area is the cross product of the
        # outgoing and reversed incoming edges divided by four. Test all
        # sixteen area/director pairs, including nonincident corner pairs.
        for j, p in enumerate(corners):
            area = _cross(_delta(corners[(j + 1) % 4], p, length), _delta(corners[j - 1], p, length))
            if any(dot(area, directors[k]) / 4 <= _FACE_MARGIN for k in cell.nodes):
                raise Error("UNCERTIFIED_FACE", f"$.elements[{i}]", "Bilinear orientation certificate failed.")
    if atlas.surface == "plane" and not is_planar_chart(nodes, directors, longest):
        raise Error("FALSE_PLANE", "$.geometry.surface", "Coordinates and directors must describe one plane.")


def check_geometry(
    nodes: tuple[Vector, ...], cells: tuple[Cell, ...], geometry: PlateFrame | DirectorAtlas
) -> set[Edge]:
    if len(set(nodes)) != len(nodes):
        raise Error("COINCIDENT_VERTEX", "$.nodes", "Repeated point or lost coordinate resolution.")
    edges = _topology(cells, len(nodes))
    try:
        if isinstance(geometry, PlateFrame):
            _plate(nodes, cells, geometry)
        else:
            _chart(nodes, cells, geometry)
    except (OverflowError, ZeroDivisionError) as exc:
        raise Error("GEOMETRIC_SCALE", "$.nodes", "Unrepresentable geometric input.") from exc
    return edges
