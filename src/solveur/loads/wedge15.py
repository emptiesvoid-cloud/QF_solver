"""Strict WEDGE15 load decoding. No face or edge index passes through int first."""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

import numpy as np

from solveur.core.errors import InputValidationError
from solveur.elements.solid.wedge15_reference import FACES
from solveur.loads.entities import BodyLoad, DistributedLoad, SurfaceLoad, Vector3, Wedge15NodalTraction
from solveur.mesh.wedge15 import integer, real


def vector(values: Any) -> Vector3:
    if not isinstance(values, (tuple, list, np.ndarray)) or (
        isinstance(values, np.ndarray) and values.ndim != 1
    ) or len(values) != 3:
        raise InputValidationError("WEDGE15_LOAD: expected three global components.")
    x, y, z = (real(v, "traction or force component") for v in values)
    return x, y, z


def face_vectors(face: int, values: Any) -> tuple[Vector3, ...]:
    count = len(FACES[integer(face, "face", 5)])
    if not isinstance(values, (list, tuple, np.ndarray)) or (
        isinstance(values, np.ndarray) and values.ndim != 2
    ) or len(values) != count:
        raise InputValidationError(f"WEDGE15_LOAD: face {face} requires {count} vectors in face order.")
    return tuple(vector(row) for row in values)


def validate_load(load: DistributedLoad, count: int) -> None:
    if isinstance(load, BodyLoad):
        if load.coordinate_system != "global" or load.type != "body_force":
            raise InputValidationError("WEDGE15_LOAD: expected a global body_force.")
        vector(load.value)
        if load.elements is not None:
            targets = tuple(integer(i, "body target", count) for i in load.elements)
            if not targets or len(set(targets)) != len(targets):
                raise InputValidationError("WEDGE15_LOAD: empty or repeated target.")
    elif isinstance(load, (SurfaceLoad, Wedge15NodalTraction)):
        integer(load.element, "element", count)
        face = integer(load.face, "face", 5)
        if isinstance(load, Wedge15NodalTraction):
            face_vectors(face, load.nodal_values)
        elif load.follower is not False or load.coordinate_system != "global":
            raise InputValidationError("WEDGE15_LOAD: global, non-follower surface loads only.")
        elif load.kind == "pressure":
            real(load.value, "pressure")
        elif load.kind == "surface_traction":
            vector(load.value)
        else:
            raise InputValidationError("WEDGE15_LOAD: invalid surface load kind.")
    else:
        raise InputValidationError("WEDGE15_LOAD: only body_force, pressure and face traction are available.")


def parse_loads(items: Any, count: int) -> list[DistributedLoad]:
    result: list[DistributedLoad] = []
    for i, raw in enumerate(items or []):
        if not isinstance(raw, Mapping):
            raise InputValidationError(f"WEDGE15_LOAD: expected object at distributed_loads[{i}].")
        kind = str(raw.get("type", "")).lower()
        region = raw.get("coordinate_system", "global")
        if kind == "body_force":
            allowed = {"type", "value", "elements", "coordinate_system"}
            target = raw.get("elements", "all")
            if isinstance(target, str) and target == "all":
                ids = None
            elif isinstance(target, (list, tuple)):
                ids = tuple(integer(v, "body target", count) for v in target)
            else:
                raise InputValidationError("WEDGE15_LOAD: expected 'all' or a list of element indices.")
            load: DistributedLoad = BodyLoad(vector(raw.get("value")), ids, region)
        elif kind in {"surface_traction", "surface_traction_nodal", "pressure"}:
            element = integer(raw.get("element"), "element", count)
            face = integer(raw.get("face"), "face", 5)
            if kind == "surface_traction_nodal":
                allowed = {"type", "element", "face", "nodal_values"}
                load = Wedge15NodalTraction(element, face, face_vectors(face, raw.get("nodal_values")))
            else:
                allowed = {"type", "element", "face", "value", "coordinate_system", "follower"}
                value = raw.get("value")
                load = SurfaceLoad(element, kind, real(value, "pressure") if kind == "pressure" else vector(value),
                                   face, region, raw.get("follower", False))
        else:
            raise InputValidationError(f"WEDGE15_LOAD: unsupported distributed load {kind!r}.")
        if set(raw) - allowed:
            raise InputValidationError(f"WEDGE15_LOAD: unexpected fields in distributed_loads[{i}].")
        validate_load(load, count)
        result.append(load)
    return result
