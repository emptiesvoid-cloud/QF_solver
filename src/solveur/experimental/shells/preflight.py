"""Availability policy. No solver, registry lookup, assembly or qualification route."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from fractions import Fraction
from itertools import combinations
import math
from typing import Literal, NoReturn

from .catalog import DOMAIN_REVISION, ExperimentalShellError, Selection, ShellIdentity
from .input_geometry import is_planar_chart
from .model import DirectorAtlas, ExperimentalShellModel, ShellRequest, Traction
from .model_io import verified_document


class Availability(str, Enum):
    KERNEL_NOT_IMPLEMENTED = "KERNEL_NOT_IMPLEMENTED"
    THIN_ROUTE_NOT_ADMITTED = "THIN_ROUTE_NOT_ADMITTED"


@dataclass(frozen=True, slots=True)
class ShellInspection:
    selection: Selection
    status: Availability
    reason: str
    affected_fields: tuple[str, ...]
    required_checks: tuple[str, ...]
    semantic_sha256: str
    source_sha256: str | None
    domain_revision: str = DOMAIN_REVISION
    experimental: Literal[True] = True
    available: Literal[False] = False
    domain_verified: Literal[False] = False
    qualification: Literal["NONE"] = "NONE"

    @property
    def causes(self) -> tuple[Availability, ...]:
        """Specific exclusion first, then the independent lack of a kernel."""
        kernel = Availability.KERNEL_NOT_IMPLEMENTED
        return (kernel,) if self.status is kernel else (self.status, kernel)

    @property
    def resolved_id(self) -> ShellIdentity:
        return self.selection.resolved_id


# Outer extent of M2-G ordinary-route planar transverse specimens in SI:
# max(diameter² / t²) = 4100. This can only exclude an extrapolation.
# It predicts neither conditioning nor success anywhere inside that extent.
_MAX_DOCUMENTED_SPAN_RATIO = math.sqrt(4100.0)


def _outside_planar_coverage(request: ShellRequest) -> bool:
    atlas = request.geometry
    if not isinstance(atlas, DirectorAtlas):
        return False
    directors = dict(atlas.sectors[0].directors)
    # Use the same physical test on a relabelled plane. A curved sheet has
    # a separate, still unavailable route.
    if atlas.surface != "plane":
        longest = max(
            math.dist(request.nodes[a], request.nodes[b])
            for cell in request.elements
            for a, b in zip(cell.nodes, cell.nodes[1:] + cell.nodes[:1])
        )
        if not is_planar_chart(request.nodes, directors, longest):
            return False
    # At a vertex use its own material direction. For a constant traction
    # the projection on interpolated directors vanishes identically iff it
    # vanishes at every vertex of the support. Sum on that support first.
    nodal: dict[int, Fraction] = {}
    projections: dict[tuple[int, int | None, int], Fraction] = {}
    for force in request.loads:
        component = ("UX", "UY", "UZ").index(force.dof)
        direction = Fraction(directors[force.node][component])
        nodal[force.node] = nodal.get(force.node, Fraction()) + Fraction(force.value) * direction
    for load in request.distributed_loads:
        if isinstance(load, Traction):
            corners = request.elements[load.element].nodes
            if load.edge is not None:
                corners = (corners[load.edge], corners[(load.edge + 1) % 4])
            for node in corners:
                support = (load.element, load.edge, node)
                projection = sum((Fraction(v) * Fraction(n) for v, n in zip(load.value, directors[node])), Fraction())
                projections[support] = projections.get(support, Fraction()) + projection
    if not any(nodal.values()) and not any(projections.values()):
        return False
    points = request.nodes
    t = request.material.t
    # Bracket the farthest chord without allocating a dense distance table.
    spans = tuple(max(axis) - min(axis) for axis in zip(*points))
    if max(spans) / t > _MAX_DOCUMENTED_SPAN_RATIO:
        return True
    if math.hypot(*spans) / t <= _MAX_DOCUMENTED_SPAN_RATIO:
        return False
    return any(math.dist(a, b) / t > _MAX_DOCUMENTED_SPAN_RATIO for a, b in combinations(points, 2))


def inspect_experimental_model(model: ExperimentalShellModel) -> ShellInspection:
    """Check structure only. A valid input does not establish a mechanical capability."""
    verified_document(model)
    choice = model.request.selection
    checks: tuple[str, ...]
    fields: tuple[str, ...]
    if choice.plate:
        checks = ("plate_domain", "edge_traces", "stored_and_solved_operands", "assembled_residual", "independent_Q12")
    else:
        checks = ("surface_domain", "director_provenance", "rigid_modes", "weak_modes", "origin", "balance", "B2a")
    if _outside_planar_coverage(model.request):
        status = Availability.THIN_ROUTE_NOT_ADMITTED
        fields = ("$.nodes", "$.materials", "$.geometry", "$.loads", "$.distributed_loads")
        message = "Planar transverse loading exceeds the documented ordinary span/thickness domain."
    else:
        status = Availability.KERNEL_NOT_IMPLEMENTED
        fields = ("$.formulation",) if choice.plate else ("$.formulation", "$.stabilization")
        message = "Mechanical kernel and mandatory numerical guards are unavailable."
    return ShellInspection(choice, status, message, fields, checks, model.semantic_sha256, model.source_sha256)


def solve_experimental_model(model: ExperimentalShellModel, *, allow_experimental: bool) -> NoReturn:
    """Execution boundary reserved for future integration. All requests currently fail before assembly."""
    if allow_experimental is not True:
        raise ExperimentalShellError(
            "CONSENT_REQUIRED", "allow_experimental", "Explicit True is required.", stage="consent"
        )
    inspection = inspect_experimental_model(model)
    raise ExperimentalShellError(
        inspection.status.value,
        ", ".join(inspection.affected_fields),
        f"{inspection.resolved_id.value}: {inspection.reason}",
        stage="preflight",
        other_causes=tuple(cause.value for cause in inspection.causes[1:]),
    )
