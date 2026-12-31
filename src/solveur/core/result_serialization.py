"""Shared serialization helpers for solver result DTOs."""

from __future__ import annotations

from copy import deepcopy
from typing import Any

import numpy as np

from solveur.core.dofs import DofManager, TRANSLATION_DOFS

LEGACY_MITC4_DOFS = ("UX", "UY", "UZ", "RX", "RY", "RZ")
ROTATION_DOFS = ("RX", "RY", "RZ")
HISTORY_MAXIMA_CONVENTION: dict[str, Any] = {
    "schema": "qf-physical-component-maxima/v1",
    "definition": "maximum_absolute_component",
    "translation_dofs": ["UX", "UY", "UZ"],
    "rotation_dofs": ["RX", "RY", "RZ"],
    "translation_unit": "model_length",
    "rotation_unit": "radian",
    "time_unit": "model_time",
}


def history_maxima_convention() -> dict[str, Any]:
    return deepcopy(HISTORY_MAXIMA_CONVENTION)


def max_dof_component(dofs: DofManager, values: np.ndarray, *, rotation: bool = False) -> float:
    """Maximum absolute component of one physical quantity, never mixed units."""
    array = np.asarray(values)
    if array.ndim != 1 or array.size != dofs.ndof:
        raise ValueError("Result vector must match the DOF map.")
    names = ROTATION_DOFS if rotation else TRANSLATION_DOFS
    if any(name not in (*TRANSLATION_DOFS, *ROTATION_DOFS) for active in dofs.node_dofs.values() for name in active):
        raise ValueError("Result DOF map contains an unsupported component.")
    indices = [dofs.index(node, name) for node, active in dofs.node_dofs.items() for name in active if name in names]
    return float(np.max(np.abs(array[indices]), initial=0.0))


def max_signature_component(
    signature: tuple[tuple[int, tuple[str, ...]], ...], values: np.ndarray, *, rotation: bool = False
) -> float:
    """Use serialized signature order for reduced vectors, not sorted DOF order."""
    array = np.asarray(values)
    names = [name for _, active in signature for name in active]
    if array.ndim != 1 or array.size != len(names):
        raise ValueError("Result vector must match the serialized DOF signature.")
    if any(name not in (*TRANSLATION_DOFS, *ROTATION_DOFS) for name in names):
        raise ValueError("Result DOF signature contains an unsupported component.")
    selected = ROTATION_DOFS if rotation else TRANSLATION_DOFS
    indices = [index for index, name in enumerate(names) if name in selected]
    return float(np.max(np.abs(array[indices]), initial=0.0))


def safe_legacy_history(dofs: DofManager, rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Do not relabel an unreconstructible legacy mixed-unit aggregate."""
    has_rotation = any(name in ROTATION_DOFS for active in dofs.node_dofs.values() for name in active)
    output = []
    for original in rows:
        row = dict(original)
        if has_rotation:
            valid_convention = row.get("maxima_convention") == HISTORY_MAXIMA_CONVENTION
            for name, angular in (("max_displacement", "max_rotation"),
                                  ("max_velocity", "max_angular_velocity"),
                                  ("max_acceleration", "max_angular_acceleration"),
                                  ("max_absolute_acceleration", "max_absolute_angular_acceleration")):
                if name not in row and angular not in row:
                    continue
                def valid(value: Any) -> bool:
                    return isinstance(value, (int, float, np.integer, np.floating)) and not isinstance(value, (bool, np.bool_)) and bool(np.isfinite(value)) and bool(value >= 0)
                if not valid_convention or not valid(row.get(name)) or not valid(row.get(angular)):
                    row[name] = None
                    row[angular] = None
                    row["maxima_status"] = "UNAVAILABLE_LEGACY_MIXED_DOF"
        output.append(row)
    return output


def nodal_state(dofs: DofManager, values: np.ndarray) -> list[dict[str, Any]]:
    """Serialize one real-valued vector by node and dof name."""
    rows: list[dict[str, Any]] = []
    for node, names in sorted(dofs.node_dofs.items()):
        rows.append({"node": node, "dofs": {name: float(values[dofs.index(node, name)]) for name in names}})
    return rows


def modal_shape(dofs: DofManager, modes: np.ndarray, mode_index: int) -> list[dict[str, Any]]:
    """Serialize one modal column by node and dof name."""
    return nodal_state(dofs, modes[:, mode_index])


def complex_nodal_state(dofs: DofManager, values: np.ndarray) -> list[dict[str, Any]]:
    """Serialize one complex-valued vector by node and dof name."""
    rows: list[dict[str, Any]] = []
    for node, names in sorted(dofs.node_dofs.items()):
        dof_values: dict[str, Any] = {}
        for name in names:
            value = values[dofs.index(node, name)]
            dof_values[name] = {
                "real": float(np.real(value)),
                "imag": float(np.imag(value)),
                "amplitude": float(abs(value)),
                "phase_degrees": float(np.degrees(np.angle(value))),
            }
        rows.append({"node": node, "dofs": dof_values})
    return rows


def legacy_six_dof_vector(dofs: DofManager, values: np.ndarray, node_count: int) -> np.ndarray:
    """Return the legacy six-dof-per-node vector expected by MITC4 plotting."""
    vector: np.ndarray = np.zeros(node_count * len(LEGACY_MITC4_DOFS), dtype=float)
    for node, names in dofs.node_dofs.items():
        for local, name in enumerate(LEGACY_MITC4_DOFS):
            if name in names:
                vector[node * len(LEGACY_MITC4_DOFS) + local] = values[dofs.index(node, name)]
    return vector
