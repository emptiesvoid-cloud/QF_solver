"""Typed model entities for distributed mechanical loads."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field
from math import isfinite
from numbers import Integral, Real
from typing import Any, TypeAlias, Iterable, SupportsFloat, cast

Vector3 = tuple[float, float, float]


@dataclass(frozen=True)
class GravityLoad:
    """Acceleration field applied through material density."""

    acceleration: Vector3
    elements: tuple[int, ...] | None = None
    type: str = "gravity"


@dataclass(frozen=True)
class BodyLoad:
    """Constant force per unit volume in global or element-local axes."""

    value: Vector3
    elements: tuple[int, ...] | None = None
    coordinate_system: str = "global"
    type: str = "body_force"


@dataclass(frozen=True)
class SurfaceLoad:
    """Pressure or traction integrated on one element face or shell surface."""

    element: int
    kind: str
    value: float | Vector3
    face: int | None = None
    coordinate_system: str = "global"
    follower: bool = False

    @property
    def type(self) -> str:
        return self.kind


def quad8_nodal_vectors(values: object) -> tuple[Vector3, ...]:
    """Validate eight real, finite vectors in canonical QUAD8 order."""
    message = "nodal_values must contain eight vectors of three finite real components"
    if not isinstance(values, Sequence) or isinstance(values, (str, bytes)) or len(values) != 8:
        raise ValueError(message)
    result = []
    for row in values:
        if not isinstance(row, Sequence) or isinstance(row, (str, bytes)) or len(row) != 3:
            raise ValueError(message)
        if any(isinstance(v, bool) or not isinstance(v, Real) for v in row):
            raise ValueError(message)
        try:
            x, y, z = (float(v) for v in row)
        except OverflowError as exc:
            raise ValueError(message) from exc
        if not all(map(isfinite, (x, y, z))):
            raise ValueError(message)
        result.append((x, y, z))
    return tuple(result)


@dataclass(frozen=True)
class Quad8NodalTraction:
    """Prescribed global traction per unit reference area on a HEX20 face."""

    element: int
    face: int
    nodal_values: tuple[Vector3, ...]
    type: str = field(default="surface_traction_nodal", init=False)

    def __post_init__(self) -> None:
        element = _element_index(self.element)
        if element < 0:
            raise ValueError("element must be nonnegative")
        if isinstance(self.face, bool) or not isinstance(self.face, Integral) or not 0 <= self.face <= 5:
            raise ValueError("face must be an integer from 0 to 5")
        object.__setattr__(self, "element", element)
        object.__setattr__(self, "face", int(self.face))
        object.__setattr__(self, "nodal_values", quad8_nodal_vectors(self.nodal_values))


@dataclass(frozen=True)
class EdgeLoad:
    """Constant line traction on one MITC3 or MITC4 edge."""

    element: int
    edge: int
    value: Vector3
    coordinate_system: str = "global"
    type: str = "edge_traction"


@dataclass(frozen=True)
class LineLoad:
    """Constant force per unit length on one BEAM2 element."""

    element: int
    value: Vector3
    coordinate_system: str = "global"
    type: str = "line_load"


@dataclass(frozen=True)
class Wedge15NodalTraction:
    """Global vectors in the outward TRI6 or QUAD8 loop of one WEDGE15 face."""

    element: int
    face: int
    nodal_values: tuple[Vector3, ...]
    type: str = field(default="surface_traction_nodal", init=False)

    def __post_init__(self) -> None:
        from solveur.loads.wedge15 import face_vectors
        from solveur.mesh.wedge15 import integer

        object.__setattr__(self, "element", integer(self.element, "element"))
        object.__setattr__(self, "face", integer(self.face, "face", 5))
        object.__setattr__(self, "nodal_values", face_vectors(self.face, self.nodal_values))


DistributedLoad: TypeAlias = (
    GravityLoad | BodyLoad | SurfaceLoad | Quad8NodalTraction | Wedge15NodalTraction | EdgeLoad | LineLoad
)


def parse_distributed_loads(values: list[dict[str, Any]] | None) -> list[DistributedLoad]:
    """Build typed loads after JSON or API shape validation."""
    parsed: list[DistributedLoad] = []
    for index, item in enumerate(values or []):
        try:
            if not isinstance(item, dict):
                raise TypeError("definition must be an object")
            load_type = str(item["type"]).lower()
            if load_type == "gravity":
                parsed.append(GravityLoad(_vector(item["acceleration"]), _targets(item.get("elements"))))
            elif load_type == "body_force":
                parsed.append(
                    BodyLoad(
                        _vector(item["value"]),
                        _targets(item.get("elements")),
                        str(item.get("coordinate_system", "global")).lower(),
                    )
                )
            elif load_type in {"pressure", "surface_traction"}:
                if "nodal_values" in item:
                    raise ValueError("nodal_values requires surface_traction_nodal")
                value: float | Vector3
                value = float(item["value"]) if load_type == "pressure" else _vector(item["value"])
                parsed.append(
                    SurfaceLoad(
                        element=_element_index(item["element"]),
                        kind=load_type,
                        value=value,
                        face=_target_index(item["face"], "face") if item.get("face") is not None else None,
                        coordinate_system=str(item.get("coordinate_system", "global")).lower(),
                        follower=bool(item.get("follower", False)),
                    )
                )
            elif load_type == "surface_traction_nodal":
                if set(item) - {"type", "element", "face", "nodal_values"}:
                    raise ValueError("surface_traction_nodal accepts only element, face and nodal_values")
                parsed.append(Quad8NodalTraction(item["element"], item["face"], item["nodal_values"]))
            elif load_type == "edge_traction":
                parsed.append(
                    EdgeLoad(
                        element=_element_index(item["element"]),
                        edge=_target_index(item["edge"], "edge"),
                        value=_vector(item["value"]),
                        coordinate_system=str(item.get("coordinate_system", "global")).lower(),
                    )
                )
            elif load_type == "line_load":
                parsed.append(
                    LineLoad(
                        element=_element_index(item["element"]),
                        value=_vector(item["value"]),
                        coordinate_system=str(item.get("coordinate_system", "global")).lower(),
                    )
                )
            else:
                raise ValueError(f"unsupported type {load_type!r}")
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError(f"Invalid distributed load {index}: {exc}.") from exc
    return parsed


def _vector(value: Iterable[SupportsFloat | str]) -> Vector3:
    return cast(Vector3, tuple(float(component) for component in value))


def _targets(value: Iterable[object] | None) -> tuple[int, ...] | None:
    if value is None or value == "all":
        return None
    return tuple(_element_index(index) for index in value)


def _target_index(value: object, label: str) -> int:
    if isinstance(value, bool) or not isinstance(value, Integral):
        raise TypeError(f"{label} index must be an integer")
    return int(value)


def _element_index(value: object) -> int:
    """Preserve target identity; do not truncate or coerce model indices."""
    return _target_index(value, "element")
