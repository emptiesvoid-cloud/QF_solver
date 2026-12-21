"""Common contracts for future kernels, integration and recovery. No implementations or dispatch."""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
import hashlib
import math
import re
from typing import Iterable, Literal, Protocol

from .catalog import DOMAIN_REVISION, Selection
from .model import Address, ExperimentalShellModel, Vector
from .model_io import _canonical, verified_document

Decision = Literal["PASS", "FAIL", "INCONCLUSIVE", "NOT_RUN"]
SiteKind = Literal["ELEMENT_CENTER", "ELEMENT_CORNER", "INTEGRATION_POINT", "EDGE_TRACE", "PHYSICAL_POINT"]


@dataclass(frozen=True, slots=True)
class Scope:
    """The semantic digest binds the complete input, including geometry, loads, constraints and order."""

    selection: Selection
    semantic_sha256: str
    kernel_revision: str
    storage_revision: str
    recovery_revision: str
    domain_revision: str = DOMAIN_REVISION

    def __post_init__(self) -> None:
        if not re.fullmatch("[0-9a-f]{64}", self.semantic_sha256):
            raise ValueError("Invalid request digest.")
        if not all((self.kernel_revision, self.storage_revision, self.recovery_revision, self.domain_revision)):
            raise ValueError("Every revision must be explicit.")


@dataclass(frozen=True, slots=True)
class DirectorBinding:
    """Compare actual inputs with an independently authenticated source record.

    Deriving a digest from an input is not evidence that the source is trusted.
    The caller must obtain the expected binding from the approved producer.
    """

    source: str
    source_record_sha256: str
    mesh_sha256: str
    atlas_sha256: str

    @classmethod
    def observed(cls, model: ExperimentalShellModel, source_record: bytes) -> DirectorBinding:
        doc = verified_document(model)
        if model.request.selection.plate or not isinstance(source_record, bytes) or not source_record:
            raise ValueError("A shell atlas and explicit nonempty source evidence are required.")
        mesh = {key: doc[key] for key in ("units", "nodes", "elements")}
        atlas = doc["geometry"]
        return cls(
            atlas["sectors"][0]["source"],
            hashlib.sha256(source_record).hexdigest(),
            hashlib.sha256(_canonical(mesh)).hexdigest(),
            hashlib.sha256(_canonical(atlas)).hexdigest(),
        )

    def require_model(self, model: ExperimentalShellModel, source_record: bytes) -> None:
        if self != self.observed(model, source_record):
            raise ValueError("Director source, mesh or oriented atlas mismatch.")


@dataclass(frozen=True, slots=True)
class OperandRef:
    """A content-addressed dense buffer or composite record. The reference never substitutes for the data.

    A sparse record binds shape, base, index types, indptr, indices and values.
    A decimal record binds its actual context and digits. No conversion to float is implied.
    """

    role: str
    sha256: str
    shape: tuple[int, ...]
    representation: str
    unit: str
    frame: str

    def __post_init__(self) -> None:
        if not re.fullmatch("[0-9a-f]{64}", self.sha256) or any(type(n) is not int or n < 0 for n in self.shape):
            raise ValueError("Invalid operand digest or shape.")
        if not all((self.role, self.representation, self.unit, self.frame)):
            raise ValueError("Missing operand metadata.")


class OperandStore(Protocol):
    """I4 owns storage and verification of streamed, sealed operands."""

    def read(self, ref: OperandRef) -> Iterable[bytes]: ...


@dataclass(frozen=True, slots=True)
class Site:
    parent: int
    kind: SiteKind
    index: int
    natural: tuple[float, ...]
    position: Vector
    frame: OperandRef
    sector: str | None = None
    face: str | None = None
    weight_reference: float | None = None
    weight_physical: float | None = None


@dataclass(frozen=True, slots=True)
class CellMap:
    parent: int
    indices: tuple[int, ...]
    signs: tuple[int, ...]
    reference_coordinates: OperandRef
    sites: tuple[Site, ...]


@dataclass(frozen=True, slots=True)
class KinematicPlan:
    scope: Scope
    addresses: tuple[Address, ...]
    scales: tuple[float, ...]
    cells: tuple[CellMap, ...]

    def __post_init__(self) -> None:
        n = len(self.addresses)
        if not n or len(set(self.addresses)) != n or len(self.scales) != n:
            raise ValueError("Expected distinct addresses with one scale per address.")
        if any(not math.isfinite(x) or x <= 0 for x in self.scales):
            raise ValueError("Invalid degree-of-freedom scale.")
        selection = self.scope.selection
        tokens = selection.nodal_dofs + (("m",) if selection.plate else ())
        if any(a.dof not in tokens for a in self.addresses):
            raise ValueError("Address does not belong to this selection.")
        width = selection.element_dofs
        if not self.cells:
            raise ValueError("Empty plan.")
        for i, cell in enumerate(self.cells):
            if cell.parent != i or len(cell.indices) != width or len(set(cell.indices)) != width:
                raise ValueError("Invalid parent, repeated address or local width.")
            if any(type(j) is not int or not 0 <= j < n for j in cell.indices):
                raise ValueError("Local map refers to an unknown address.")
            if len(cell.signs) != width or any(type(s) is not int or s not in (-1, 1) for s in cell.signs):
                raise ValueError("Every local column requires a sign.")
            if any(site.parent != i for site in cell.sites):
                raise ValueError("Wrong site parent.")

    def require_model(self, model: ExperimentalShellModel) -> None:
        """Check support, column order and dual signs. Do not construct or scatter operators."""
        verified_document(model)
        if (
            self.scope.domain_revision != DOMAIN_REVISION
            or self.scope.selection != model.request.selection
            or self.scope.semantic_sha256 != model.semantic_sha256
            or len(self.cells) != len(model.request.elements)
        ):
            raise ValueError("Plan belongs to a different request or domain.")
        selected = self.scope.selection
        referenced: set[int] = set()
        for cell, mapping in zip(model.request.elements, self.cells):
            referenced.update(mapping.indices)
            local = tuple(self.addresses[j] for j in mapping.indices)
            if selected.plate:
                v = cell.nodes
                edges = tuple(zip(v, v[1:] + v[:1]))
                expected = tuple(
                    Address(d, node=i) for group in (("UX", "UY", "RZ"), ("w", "px", "py")) for i in v for d in group
                )
                expected += tuple(Address("m", edge=(min(i, j), max(i, j))) for i, j in edges)
                expected += tuple(Address(d, node=i) for i in v for d in ("gx", "gy"))
                signs = (1,) * 18 + tuple(1 if i < j else -1 for i, j in edges) + (1,) * 6
            else:
                expected = tuple(Address(d, node=i) for i in cell.nodes for d in selected.nodal_dofs)
                signs = (1,) * 24
            if local != expected or mapping.signs != signs:
                raise ValueError(f"Unexpected columns or signs on element {mapping.parent}.")
        if len(referenced) != len(self.addresses):
            raise ValueError("Unreferenced global degree of freedom.")


@dataclass(frozen=True, slots=True)
class Contribution:
    scope: Scope
    parent: int
    mechanism: str
    sequence: int
    operator: OperandRef
    stiffness: OperandRef


@dataclass(frozen=True, slots=True)
class NodalSupport:
    """One global resultant per loaded vertex, with every source row retained."""

    node: int
    rows: tuple[int, ...]

    def __post_init__(self) -> None:
        if type(self.node) is not int or self.node < 0 or not self.rows:
            raise ValueError("A nodal support requires a vertex and source rows.")
        if any(type(r) is not int or r < 0 for r in self.rows) or self.rows != tuple(sorted(set(self.rows))):
            raise ValueError("Expected distinct source rows in input order.")


@dataclass(frozen=True, slots=True)
class GeneralizedLoad:
    scope: Scope
    parent: int | None
    channel: Literal["primary", "independent"]
    support: str | NodalSupport
    values: OperandRef

    def __post_init__(self) -> None:
        if isinstance(self.support, NodalSupport):
            if self.parent is not None or self.scope.selection.plate or self.channel != "primary":
                raise ValueError("A shell nodal force has no incident element owner.")
            if (self.values.shape, self.values.unit, self.values.frame) != ((3,), "N", "global"):
                raise ValueError("Expected a global three-component force in N.")
        elif type(self.parent) is not int or self.parent < 0 or not isinstance(self.support, str) or not self.support:
            raise ValueError("An element load requires a parent and an explicit support.")


def require_nodal_coverage(model: ExperimentalShellModel, scope: Scope, loads: Iterable[GeneralizedLoad]) -> None:
    """Check the primary shell load stream before any future scatter."""
    verified_document(model)
    if (
        scope.domain_revision != DOMAIN_REVISION
        or scope.selection != model.request.selection
        or scope.semantic_sha256 != model.semantic_sha256
        or scope.selection.plate
    ):
        raise ValueError("Expected the current shell request.")
    expected: dict[int, list[int]] = {}
    for index, force in enumerate(model.request.loads):
        expected.setdefault(force.node, []).append(index)
    for load in loads:
        if load.scope != scope or load.channel != "primary":
            raise ValueError("Mixed load provenance.")
        if isinstance(load.support, NodalSupport):
            if tuple(expected.pop(load.support.node, ())) != load.support.rows:
                raise ValueError("Duplicate, misplaced or incomplete nodal force.")
        elif load.parent is None or load.parent >= len(model.request.elements):
            raise ValueError("Unknown load parent.")
    if expected:
        raise ValueError("Missing nodal force.")


@dataclass(frozen=True, slots=True)
class ConstraintSet:
    scope: Scope
    equations: OperandRef
    prescribed: OperandRef
    lifting: OperandRef
    free_basis: OperandRef
    permutation: OperandRef
    dual: OperandRef
    natural_boundaries: tuple[OperandRef, ...]


@dataclass(frozen=True, slots=True)
class Reaction:
    scope: Scope
    address: Address
    value: OperandRef
    origin: Vector


@dataclass(frozen=True, slots=True)
class SystemTrace:
    scope: Scope
    raw: OperandRef
    stored: OperandRef
    load: OperandRef
    constraints: ConstraintSet
    reduced: OperandRef
    reduced_load: OperandRef
    scaling: OperandRef
    engine_matrix: OperandRef
    engine_rhs: OperandRef
    engine_options: OperandRef
    factor_checks: tuple[OperandRef, ...]
    raw_solution: OperandRef
    lifted_solution: OperandRef

    def __post_init__(self) -> None:
        if self.scope != self.constraints.scope:
            raise ValueError("The constraints refer to another system.")


@dataclass(frozen=True, slots=True)
class CheckEvidence:
    scope: Scope
    check: str
    operands: tuple[OperandRef, ...]
    decision: Decision
    lower: Fraction | None
    upper: Fraction | None
    limit: Fraction | None
    peak: Address | None
    warnings: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class NativeField:
    scope: Scope
    name: str
    site: Site
    value: OperandRef | None
    unavailable_reason: str | None
    diagnostic: bool

    def __post_init__(self) -> None:
        if (self.value is None) != bool(self.unavailable_reason):
            raise ValueError("An unavailable value needs a reason. A measured zero is a value.")


@dataclass(frozen=True, slots=True)
class ShellResult:
    system: SystemTrace
    checks: tuple[CheckEvidence, ...]
    reactions: tuple[Reaction, ...]
    fields: tuple[NativeField, ...]
    warnings: tuple[str, ...]

    def __post_init__(self) -> None:
        for group in (self.checks, self.reactions, self.fields):
            if any(item.scope != self.system.scope for item in group):
                raise ValueError("Mixed result provenance.")


class KernelPort(Protocol):
    def plan(self, model: ExperimentalShellModel) -> KinematicPlan: ...
    def contributions(self, model: ExperimentalShellModel, plan: KinematicPlan) -> Iterable[Contribution]: ...
    def loads(self, model: ExperimentalShellModel, plan: KinematicPlan) -> Iterable[GeneralizedLoad]: ...
    def constraints(self, model: ExperimentalShellModel, plan: KinematicPlan) -> ConstraintSet: ...


class IndependentActionPort(Protocol):
    """No stiffness, primary load or assembled residual is supplied to the Q12 evaluator."""

    def evaluate(
        self,
        model: ExperimentalShellModel,
        plan: KinematicPlan,
        lifted_solution: OperandRef,
        independent_load: OperandRef,
        rule: OperandRef,
    ) -> CheckEvidence: ...


class RecoveryPort(Protocol):
    def sample(
        self, model: ExperimentalShellModel, plan: KinematicPlan, lifted_solution: OperandRef, sites: tuple[Site, ...]
    ) -> Iterable[NativeField]: ...
