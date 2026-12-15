"""Common tangent frames for real-valued nodal shell recovery."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np

from solveur.core.model import FiniteElementModel
from solveur.post.shell_results import average_contributions

SHELL_TYPES = frozenset({"MITC3", "MITC4"})
FRAME_TOLERANCE = 1.0e-10
ENGINEERING_FIELDS = ("membrane_strain", "curvature")
SHEAR_FIELD = "shear_strain"
FACE_SCALARS = ("shell_top_von_mises", "shell_bottom_von_mises")


@dataclass(frozen=True)
class ShellRecoveryGeometry:
    """Parent element information retained until nodal averaging."""

    index: int
    family: str
    material: str
    frame: np.ndarray | None
    coordinates: np.ndarray
    requires_aligned_material_axes: bool

    @classmethod
    def from_element(cls, model: FiniteElementModel, result: dict[str, Any]) -> ShellRecoveryGeometry:
        index = int(result["element"])
        element = model.elements[index]
        material = model.materials[element.material]
        return cls(
            index,
            element.type,
            element.material,
            _valid_frame(result.get("local_frame")),
            model.nodes[list(element.nodes)],
            str(material.get("type")).lower() == "shell_laminate" and material.get("reference_direction") is None,
        )


def _valid_frame(raw: object) -> np.ndarray | None:
    try:
        frame = np.asarray(raw, dtype=float)
    except (TypeError, ValueError):
        return None
    if frame.shape != (3, 3) or not np.isfinite(frame).all():
        return None
    if np.max(np.abs(frame @ frame.T - np.eye(3))) > FRAME_TOLERANCE or np.linalg.det(frame) <= 0.0:
        return None
    return frame


def _tangent_frame(normal: np.ndarray) -> np.ndarray:
    direction = normal / np.linalg.norm(normal)
    alignment = np.abs(direction)
    axis = int(np.flatnonzero(alignment <= alignment.min() + FRAME_TOLERANCE)[0])
    tangent = np.eye(3)[axis] - direction[axis] * direction
    tangent /= np.linalg.norm(tangent)
    return np.array([tangent, np.cross(direction, tangent), direction])


def _common_frame(elements: list[ShellRecoveryGeometry], origin: np.ndarray) -> tuple[str, np.ndarray | None]:
    if len({element.family for element in elements}) != 1:
        return "incompatible_families", None
    if len({element.material for element in elements}) != 1:
        return "incompatible_sections", None
    frames = [element.frame for element in elements if element.frame is not None]
    if len(frames) != len(elements):
        return "missing_or_invalid_frame", None
    normals = np.array([frame[2] for frame in frames])
    normal = min(normals, key=tuple)
    if np.any(normals @ normal < 0.0):
        return "opposed_normals", None
    if np.any(np.linalg.norm(normals - normal, axis=1) > FRAME_TOLERANCE):
        return "non_coplanar", None
    for element in elements:
        relative = element.coordinates - origin
        length = np.max(np.linalg.norm(relative, axis=1))
        if length == 0.0 or np.max(np.abs(relative @ normal)) > FRAME_TOLERANCE * length:
            return "non_coplanar", None
    if elements[0].requires_aligned_material_axes:
        first_axis = min((frame[0] for frame in frames), key=tuple)
        if any(np.linalg.norm(frame[0] - first_axis) > FRAME_TOLERANCE for frame in frames):
            return "incompatible_material_axes", None
    return "defined", _tangent_frame(normal)


def _engineering_in_frame(values: list[float], tangent_rotation: np.ndarray) -> list[float]:
    xx, yy, xy = values
    local_tensor = np.array([[xx, xy / 2.0], [xy / 2.0, yy]])
    tensor = tangent_rotation @ local_tensor @ tangent_rotation.T
    return [float(tensor[0, 0]), float(tensor[1, 1]), float(2.0 * tensor[0, 1])]


def average_shell_contributions(
    node: int,
    coords: np.ndarray,
    shell: list[tuple[ShellRecoveryGeometry, dict[str, Any]]],
    other: list[dict[str, object]],
) -> dict[str, object]:
    """Average compatible center values and report undefined shell means."""
    elements = [element for element, _ in shell]
    status, target = ("mixed_shell_and_non_shell", None) if other else _common_frame(elements, coords)
    row = (
        average_contributions(node, other)
        if other
        else {"node": node, "source": "element_nodal_average", "contributing_element_count": len(shell)}
    )
    recovery: dict[str, object] = {
        "status": status,
        "method": "arithmetic_mean_of_element_center_results",
        "contributing_element_count": len(shell),
    }
    row["shell_recovery"] = recovery
    if target is None:
        recovery["element_indices"] = sorted(element.index for element in elements)
        return row

    transformed = []
    for element, contribution in shell:
        assert element.frame is not None
        rotation = target[:2] @ element.frame[:2].T
        values = {key: _engineering_in_frame(contribution[key], rotation) for key in ENGINEERING_FIELDS}
        values[SHEAR_FIELD] = (rotation @ np.asarray(contribution[SHEAR_FIELD], dtype=float)).tolist()
        values.update({key: contribution[key] for key in FACE_SCALARS if key in contribution})
        transformed.append(values)
    row.update(average_contributions(node, transformed))
    recovery.update(
        frame="common_cartesian_tangent",
        axes=target.tolist(),
        shear_convention={
            "membrane_strain": "engineering",
            "curvature": "engineering_twist",
            SHEAR_FIELD: "tangent_vector",
        },
        face_scalar_method="arithmetic_mean_of_face_von_mises",
    )
    return row
