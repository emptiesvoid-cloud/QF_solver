"""Oriented incidence data and first variation of the normalized physical director."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from ..contracts import DirectorBinding, Scope
from ..input_geometry import is_planar_chart
from ..model import DirectorAtlas, ExperimentalShellModel, Vector
from ..preflight import Availability, inspect_experimental_model
from ..catalog import ExperimentalShellError
from .geometry import certify, dot, frozen, length, require, require_disjoint_interiors, unit


@dataclass(frozen=True)
class ApprovedInput:
    """Injected by the integrator for ONE independently reviewed physical request.

    Scope binds the approved actions, supports, material, ordering and selection.
    The local coordinates precede translation/rounding of the global model.
    There is deliberately no constructor inferring approval from a request.
    """

    scope: Scope
    expected: DirectorBinding
    source_record: bytes
    local_nodes: tuple[Vector, ...]
    origin: Vector

    def incidences(self, model: ExperimentalShellModel):
        inspection = inspect_experimental_model(model)
        if Availability.THIN_ROUTE_NOT_ADMITTED in inspection.causes:
            raise ExperimentalShellError(
                inspection.status.value,
                ", ".join(inspection.affected_fields),
                inspection.reason,
                stage="preflight",
                other_causes=tuple(v.value for v in inspection.causes[1:]),
            )
        req = model.request
        require(isinstance(req.geometry, DirectorAtlas) and not req.selection.plate, "DIRECTOR_ATLAS")
        require(
            self.scope.selection == req.selection
            and self.scope.semantic_sha256 == model.semantic_sha256
            and self.scope.domain_revision == inspection.domain_revision,
            "UNAPPROVED_REQUEST",
        )
        require(isinstance(self.expected, DirectorBinding), "MISSING_DIRECTOR")
        self.expected.require_model(model, self.source_record)
        (sector,) = req.geometry.sectors
        by_node = dict(sector.directors)
        cells = np.array([cell.nodes for cell in req.elements])
        nodes = np.asarray(req.nodes)
        local = np.asarray(self.local_nodes, dtype=float)
        origin = np.asarray(self.origin, dtype=float)
        require(
            local.shape == nodes.shape
            and origin.shape == (3,)
            and np.isfinite(local).all()
            and np.isfinite(origin).all(),
            "LOCAL_CHART",
        )
        require(np.array_equal(local + origin, nodes), "LOCAL_CHART")
        directors = np.asarray([by_node[i] for i in range(len(nodes))])[cells]
        check_incidence(
            nodes,
            cells,
            directors,
            kind=req.geometry.surface,
            source=sector.source,
            sectors=tuple(cell.sector for cell in req.elements),
        )
        # Never recover a lost digit by translating already quantized coordinates.
        for cell, sides in zip(cells, directors):
            size, _ = certify(local[cell], sides)
            delta = (nodes[cell] - nodes[cell[0]]) - (local[cell] - local[cell[0]])
            require(np.max(abs(delta)) <= 1e-12 * size, "ORIGIN_PRECISION")
        return frozen(directors)


def check_incidence(nodes, cells, directors, *, kind, source, sectors, fold_edges=()):
    """M2-E incidence guards. BIS checks mesh topology before this second check.

    The two-sided crease is retained as a rejection and a local test oracle.
    It cannot be converted to an admissible single-sector patch.
    """
    require(kind in ("plane", "smooth", "warped", "fold"), "UNDECLARED_SURFACE")
    require(isinstance(source, str) and source.strip() and directors is not None, "MISSING_DIRECTOR")
    x, c, d = np.asarray(nodes, dtype=float), np.asarray(cells), np.asarray(directors, dtype=float)
    require(
        x.ndim == 2
        and x.shape[1] == 3
        and c.ndim == 2
        and c.shape[1] == 4
        and len(c)
        and np.issubdtype(c.dtype, np.integer),
        "CONNECTIVITY",
    )
    require(np.isfinite(x).all() and c.min() >= 0 and c.max() < len(x), "NODE_INDEX")
    require(len(np.unique(c)) == len(x), "UNUSED_NODE")
    require(np.all(np.diff(np.sort(c, axis=1), axis=1) > 0), "REPEATED_NODE")
    require(len({tuple(sorted(v)) for v in c}) == len(c), "DUPLICATE_CELL")
    require(
        sectors is not None and len(sectors) == len(c) and all(isinstance(s, str) and s.strip() for s in sectors),
        "SECTOR_REQUIRED",
    )
    folds = {tuple(sorted(edge)) for edge in fold_edges}
    require((kind == "fold") == bool(folds) and len(folds) == len(fold_edges), "UNDECLARED_SEAM")
    require(d.shape == (len(c), 4, 3), "SHAPE")
    largest = max(certify(x[ids], side)[0] for ids, side in zip(c, d))
    seen: dict = {}
    edges: dict = {}
    for parent, corners in enumerate(c):
        for j, node in enumerate(corners):
            key = int(node), sectors[parent]
            previous = seen.setdefault(key, d[parent, j])
            require(np.max(abs(previous - d[parent, j])) <= 1e-12, "SPLIT_TRACE")
            other = int(corners[(j + 1) % 4])
            edges.setdefault(tuple(sorted((int(node), other))), []).append((parent, int(node)))
    require(folds <= edges.keys(), "UNKNOWN_SEAM")
    for edge, uses in edges.items():
        require(len(uses) <= 2, "NONMANIFOLD")
        if len(uses) == 1:
            require(edge not in folds, "BOUNDARY_SEAM")
            continue
        (i, u), (j, v) = uses
        require(u != v, "EDGE_ORDER")
        require((sectors[i] != sectors[j]) == (edge in folds), "SECTOR_LINK")
        if edge in folds:
            for vertex in edge:
                a, b = seen[vertex, sectors[i]], seen[vertex, sectors[j]]
                require(length(np.cross(a, b)) > 512 * np.finfo(float).eps, "UNRESOLVED_FOLD")
    require(not folds, "PHYSICAL_FOLD_NOT_ADMITTED")
    require(len(set(sectors)) == 1, "SECTOR_LINK")
    require_disjoint_interiors(x, c)
    if kind == "plane":
        table = {i: tuple(seen[i, sectors[0]]) for i in range(len(x))}
        require(is_planar_chart(tuple(map(tuple, x)), table, largest), "FALSE_PLANE")


def director_columns(values, gradients, directors, rotations):
    """Differentiate d=m/|m| and v=P sum H_i(theta_i x D_i), including dP."""
    m = values @ directors
    rho = length(m)[:, None, None]
    d = unit(m)
    projection = (np.eye(3) - d[:, :, None] * d[:, None, :]) / rho
    dm = gradients @ directors
    ds = dm @ projection
    drho = dot(dm, d[:, None])
    dp = (
        -(
            ds[..., None] * d[:, None, None, :]
            + d[:, None, :, None] * ds[..., None, :]
            + projection[:, None] * drho[..., None, None]
        )
        / rho[:, None]
    )
    nodal = np.cross(rotations, directors)
    variation = np.einsum("gi,fij->gfj", values, nodal)
    derivative = np.einsum("gai,fij->gfaj", gradients, nodal)
    v = variation @ projection
    vs = derivative @ projection[:, None] + np.einsum("gaij,gfj->gfai", dp, variation)
    return d, ds, v, vs
