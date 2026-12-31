"""Numeric and metadata admission at the large-model I/O boundaries."""

from __future__ import annotations

import json
from typing import Any

import numpy as np

from solveur.core.errors import InputValidationError
from solveur.io.json_reader import _reject_duplicate_keys

# The large v1 file has no records for these entities. In particular, a
# static analysis is not permission to discard inertia or a constraint.
UNREPRESENTED = (
    "distributed_loads",
    "springs",
    "concentrated_masses",
    "multipoint_constraints",
    "rbe2",
    "rbe3",
    "contacts",
    "connectors",
)


def check_extensions(keys: Any) -> None:
    for name in UNREPRESENTED:
        if name in keys:
            raise InputValidationError(f"Unsupported mechanical record {name} in large model.")


def input_error(model: Any, **observations: Any) -> str:
    """Catch mutations after construction, including loads before assembly."""
    try:
        check_extensions(vars(model))
        for key in (
            "nodes",
            "load_values",
            "tet4",
            "material_ids",
            "fixed_nodes",
            "fixed_components",
            "load_nodes",
            "load_components",
        ):
            numeric_array(key.replace("components", "dofs"), getattr(model, key))
        finite_metadata(model.materials, "materials")
        finite_metadata(model.analysis, "analysis")
        for key, value in observations.items():
            finite_metadata(value, key)
    except (ValueError, TypeError, OverflowError) as exc:
        return str(exc)
    return ""


INDEX_TYPES = {
    "tet4": np.int64,
    "material_ids": np.int64,
    "fixed_nodes": np.int64,
    "fixed_dofs": np.int8,
    "load_nodes": np.int64,
    "load_dofs": np.int8,
}


def numeric_array(name: str, values: Any) -> np.ndarray:
    """Check original kind and bounds *before* int8/int64 narrowing."""
    raw = np.asarray(values)
    if raw.dtype.kind not in "iuf":
        raise InputValidationError(f"{name} must be a real numeric array.")
    dtype = INDEX_TYPES.get(name)
    if dtype is None:
        data = np.asarray(raw, dtype=float)
        if not np.isfinite(data).all():
            raise InputValidationError(f"{name} must contain finite values.")
        return data
    if raw.size:
        if raw.dtype.kind == "f" and (not np.isfinite(raw).all() or np.any(raw != np.trunc(raw))):
            raise InputValidationError(f"{name} must contain finite integer indices.")
        limits = np.iinfo(dtype)
        if int(raw.min()) < limits.min or int(raw.max()) > limits.max:
            raise InputValidationError(f"{name} indices outside {np.dtype(dtype)} range.")
    return np.asarray(raw, dtype=dtype)


# Numeric names whose consumers convert text using float(). Labels and
# material identifiers (including a material named "NaN") remain textual.
_NUMERIC_FIELDS = {
    "E",
    "nu",
    "density",
    "rho",
    "E1",
    "E2",
    "E3",
    "nu12",
    "nu13",
    "nu23",
    "G12",
    "G13",
    "G23",
    "rtol",
    "atol",
    "tolerance",
    "relative_tolerance",
    "absolute_tolerance",
}


def finite_metadata(value: Any, path: str) -> None:
    if isinstance(value, dict):
        for key, child in value.items():
            if not isinstance(key, str):
                raise InputValidationError(f"{path} requires string keys.")
            finite_metadata(child, f"{path}.{key}")
    elif isinstance(value, (tuple, list)):
        for i, child in enumerate(value):
            finite_metadata(child, f"{path}[{i}]")
    elif isinstance(value, str) and path.rsplit(".", 1)[-1] in _NUMERIC_FIELDS:
        try:
            scalar = float(value)
        except ValueError:
            return  # Non-numeric syntax belongs to the field-specific validator.
        if not np.isfinite(scalar):
            raise InputValidationError(f"{path} must be finite.")
    elif isinstance(value, (np.ndarray, float, complex, np.floating, np.complexfloating)):
        if not np.isfinite(value).all():
            raise InputValidationError(f"{path} must be finite.")


def validate_metadata(data: dict[str, Any]) -> None:
    if not isinstance(data, dict):
        raise InputValidationError("Large-model metadata must be an object.")
    check_extensions(data)
    finite_metadata(data, "metadata")
    names = data.get("material_names")
    materials = data.get("materials")
    if (
        not isinstance(names, (list, tuple))
        or not isinstance(materials, dict)
        or not all(isinstance(n, str) and n and isinstance(materials.get(n), dict) for n in names)
        or len(set(names)) != len(names)
    ):
        raise InputValidationError("Missing or ambiguous material_names or materials.")
    if type(data.get("schema_version", 1)) is not int or data.get("schema_version", 1) != 1:
        raise InputValidationError("Only large-model schema_version 1 is supported.")
    units = data.get("units", {"system": "SI"})
    if not isinstance(units, dict) or not units or not all(isinstance(u, str) and u.strip() for u in units.values()):
        raise InputValidationError("Invalid large-model units.")
    if data.get("verification_profile", "engineering") not in ("quick", "engineering", "strict", "qualification"):
        raise InputValidationError("Invalid verification_profile.")
    analysis = data.get("analysis", {"type": "linear_static"})
    if (
        not isinstance(analysis, dict)
        or analysis.get("type") != "linear_static"
        or not isinstance(analysis.get("parameters", {}), dict)
    ):
        raise InputValidationError("Expected a linear_static analysis with object parameters.")


def decode_metadata(raw: str | bytes) -> dict[str, Any]:
    data = json.loads(raw, object_pairs_hook=_reject_duplicate_keys)
    validate_metadata(data)
    return data
