"""Experimental admission, including a bounded HCT3 native route."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from fractions import Fraction
from itertools import combinations
import math
from typing import Literal

from .catalog import DOMAIN_REVISION, ExperimentalShellError, Selection, ShellIdentity
from .input_geometry import is_planar_chart
from .model import DirectorAtlas, ExperimentalShellModel, ShellRequest, Traction
from .model_io import verified_document


class Availability(str, Enum):
    # Kept for callers that recognized the historical development status.
    KERNEL_NOT_IMPLEMENTED = "KERNEL_NOT_IMPLEMENTED"
    HCT_NATIVE_CANDIDATE = "HCT_NATIVE_CANDIDATE"
    HCT_DOMAIN_NOT_ADMITTED = "HCT_DOMAIN_NOT_ADMITTED"
    Q12_UNAVAILABLE = "Q12_UNAVAILABLE"
    INDEPENDENT_ATTESTATION_REQUIRED = "INDEPENDENT_ATTESTATION_REQUIRED"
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
    available: bool = False
    domain_verified: Literal[False] = False
    qualification: Literal["NONE"] = "NONE"

    @property
    def causes(self) -> tuple[Availability, ...]:
        """Thin-route exclusion and the independent attestation are separate."""
        if self.status is Availability.THIN_ROUTE_NOT_ADMITTED:
            return (self.status, Availability.INDEPENDENT_ATTESTATION_REQUIRED)
        return (self.status,)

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
    """Check the input and route only, without assembly, solve or qualification."""
    verified_document(model)
    choice = model.request.selection
    checks: tuple[str, ...]
    fields: tuple[str, ...]
    if choice.plate:
        checks = ("plate_domain", "edge_traces", "stored_and_solved_operands", "assembled_residual", "independent_Q12")
    else:
        checks = ("surface_domain", "director_provenance", "rigid_modes", "weak_modes", "origin", "balance", "B2a")
    if choice.plate:
        from .hct3 import dofs, geometry, resources

        try:
            if model.request.loads:
                raise ValueError("Nodal loads are outside the documented plate laws")
            plate = geometry.certify(model)
            dofs.check_free_order(plate, model.request.hct3_free_order)
            dofs.constraints(model.request, plate, dofs.addresses(model.request))
        except (ValueError, KeyError) as exc:
            status = Availability.HCT_DOMAIN_NOT_ADMITTED
            fields = ("$.geometry", "$.elements", "$.materials", "$.loads", "$.trace_constraints")
            message = str(exc)
        else:
            try:
                resources.sealed_q12_bytes()
            except (OSError, ValueError) as exc:
                status = Availability.Q12_UNAVAILABLE
                fields = ("$.formulation",)
                message = f"The sealed independent Q12 resource is unavailable or invalid: {exc}"
            else:
                status = Availability.HCT_NATIVE_CANDIDATE
                fields = ()
                message = "Bounded HCT3 route is wired; numerical guards run only on the actual native transaction."
    elif _outside_planar_coverage(model.request):
        status = Availability.THIN_ROUTE_NOT_ADMITTED
        fields = ("$.nodes", "$.materials", "$.geometry", "$.loads", "$.distributed_loads")
        message = "Planar transverse loading exceeds the documented ordinary span/thickness domain."
    else:
        status = Availability.INDEPENDENT_ATTESTATION_REQUIRED
        fields = ("$.formulation", "$.stabilization", "$.geometry")
        message = "Native kernel exists; an independently trusted, request-bound source authority is required."
    return ShellInspection(choice, status, message, fields, checks, model.semantic_sha256, model.source_sha256,
                           available=status is Availability.HCT_NATIVE_CANDIDATE)


def solve_experimental_model(model: ExperimentalShellModel, *, allow_experimental: bool, campaign_registry=None, attestation_id=None):
    """Execute a bounded native transaction with the required independent authority."""
    if allow_experimental is not True:
        raise ExperimentalShellError(
            "CONSENT_REQUIRED", "allow_experimental", "Explicit True is required.", stage="consent"
        )
    inspection = inspect_experimental_model(model)
    if inspection.status is Availability.INDEPENDENT_ATTESTATION_REQUIRED and campaign_registry is not None:
        from .campaign_authority import load_campaign_authority
        from .results import NativeRun, execute_native

        authority = load_campaign_authority(model, campaign_registry, attestation_id)
        run = execute_native(model, allow_experimental=True, authority=authority, original=model.source_bytes)
        if type(run) is not NativeRun:
            raise ExperimentalShellError("NATIVE_RESULT_TYPE", "$.result", "Unexpected native result.", stage="guard")
        run.verify()
        if run.decision != "PASS":
            failure = ExperimentalShellError("NUMERICAL_GUARD_REFUSED", "$.result", f"Native guards returned {run.decision}.", stage="guard")
            failure.native_run = run
            raise failure
        return run
    if inspection.status is Availability.HCT_NATIVE_CANDIDATE:
        if campaign_registry is not None or attestation_id is not None:
            raise ExperimentalShellError("AUTHORITY_NOT_APPLICABLE", "$.authority", "Campaign authority is MITC4D only.", stage="preflight")
        from .hct3.resources import sealed_q12_bytes
        from .results import NativeRun, execute_native

        run = execute_native(model, allow_experimental=True, q12=sealed_q12_bytes(), original=model.source_bytes)
        if type(run) is not NativeRun:
            raise ExperimentalShellError("NATIVE_RESULT_TYPE", "$.result", "Unexpected native result.", stage="guard")
        run.verify()
        if run.decision != "PASS":
            failure = ExperimentalShellError(
                "NUMERICAL_GUARD_REFUSED", "$.result", f"Native guards returned {run.decision}.", stage="guard"
            )
            # Preserve the committed adverse evidence for diagnosis; it is not acceptance.
            failure.native_run = run
            raise failure
        return run
    raise ExperimentalShellError(
        inspection.status.value,
        ", ".join(inspection.affected_fields),
        f"{inspection.resolved_id.value}: {inspection.reason}",
        stage="preflight",
        other_causes=tuple(cause.value for cause in inspection.causes[1:]),
    )
