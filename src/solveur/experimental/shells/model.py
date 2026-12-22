"""Immutable SI inputs. No historical model, mutable atlas or solver settings are retained."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal

from .catalog import ExperimentalShellError, Selection, ShellIdentity

Vector = tuple[float, float, float]
Edge = tuple[int, int]


@dataclass(frozen=True, slots=True)
class Section:
    name: str
    E: float
    nu: float
    t: float


@dataclass(frozen=True, slots=True)
class Cell:
    nodes: tuple[int, ...]
    sector: str | None


@dataclass(frozen=True, slots=True)
class PlateFrame:
    origin: Vector
    axes: tuple[Vector, Vector, Vector]


@dataclass(frozen=True, slots=True)
class Sector:
    name: str
    source: str
    directors: tuple[tuple[int, Vector], ...]


@dataclass(frozen=True, slots=True)
class DirectorAtlas:
    surface: Literal["plane", "smooth", "warped"]
    sectors: tuple[Sector, ...]


@dataclass(frozen=True, slots=True)
class Restraint:
    node: int
    dofs: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class NodalForce:
    node: int
    dof: str
    value: float


@dataclass(frozen=True, slots=True)
class Traction:
    element: int
    edge: int | None
    value: Vector


@dataclass(frozen=True, slots=True)
class PlateAction:
    kind: Literal["hct_sinusoidal_pressure", "hct_quadratic_patch", "hct_cubic_patch"]
    amplitude: float
    spans: tuple[float, float]


@dataclass(frozen=True, slots=True)
class Address:
    """An edge is canonical. Its positive normal is fixed by increasing vertex indices."""

    dof: str
    node: int | None = None
    edge: Edge | None = None

    def __post_init__(self) -> None:
        if (self.node is None) == (self.edge is None):
            raise ValueError("A degree of freedom needs exactly one node or edge.")
        if self.edge is not None:
            if (
                self.dof != "m"
                or type(self.edge) is not tuple
                or len(self.edge) != 2
                or any(type(i) is not int for i in self.edge)
                or not 0 <= self.edge[0] < self.edge[1]
            ):
                raise ValueError("Only a canonical edge can carry m.")
        elif type(self.node) is not int or self.node < 0 or self.dof == "m":
            raise ValueError("Invalid nodal address.")


@dataclass(frozen=True, slots=True)
class TraceEquation:
    terms: tuple[tuple[Address, float], ...]
    value: float


@dataclass(frozen=True, slots=True)
class ShellRequest:
    """All variable parts of a single direct, linear static, SI request."""

    selection: Selection
    nodes: tuple[Vector, ...]
    elements: tuple[Cell, ...]
    material: Section
    geometry: PlateFrame | DirectorAtlas
    fixed_dofs: tuple[Restraint, ...]
    loads: tuple[NodalForce, ...]
    distributed_loads: tuple[Traction | PlateAction, ...]
    trace_constraints: tuple[TraceEquation, ...]
    # An explicit HCT3 ordering strategy is part of the sealed request.
    # None preserves the historical default and its existing semantic digest.
    hct3_free_order: Literal["geometric_reverse_v1"] | None = None


@dataclass(frozen=True, slots=True)
class ExperimentalShellModel:
    """Use the experimental factories. Integrity is rechecked at every public boundary."""

    request: ShellRequest
    semantic_sha256: str
    source_sha256: str | None
    # Exact file bytes, never a reconstructed representation. Memory-origin
    # models have neither source bytes nor a source-file digest.
    source_bytes: bytes | None = field(default=None, repr=False, compare=False)

    @property
    def resolved_id(self) -> ShellIdentity:
        return self.request.selection.resolved_id

    @property
    def formulation(self) -> str:
        return self.request.selection.formulation

    @property
    def stabilization(self) -> str | None:
        return self.request.selection.stabilization

    def to_dict(self) -> dict:
        """Return an independent JSON-compatible copy, never an execution grant."""
        from .model_io import verified_document

        return verified_document(self)


def reject_experimental_model(model: object) -> None:
    """Keep the legacy readers, routing, policy and six-DOF writers outside this envelope."""
    if isinstance(model, ExperimentalShellModel):
        raise ExperimentalShellError("WRONG_INTERFACE", "$", "Use the explicit experimental shell API.")
