"""Discrete spring and concentrated-mass mechanics."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from solveur.core.dofs import DOF_ORDER, TRANSLATION_DOFS
from solveur.core.errors import InputValidationError
from solveur.elements.discrete_validation import passive_matrix

ROTATION_DOFS = DOF_ORDER[3:]


def _finite_numeric_array(value: object, shape: tuple[int, ...], message: str) -> np.ndarray:
    """Validate numeric entries before coercion, preserving supported array inputs."""
    try:
        raw = np.asarray(value, dtype=object)
        if raw.shape != shape or any(
            isinstance(item, (bool, np.bool_, str, bytes, complex, np.complexfloating)) for item in raw.flat
        ):
            raise InputValidationError(message)
        values = np.asarray(raw, dtype=float)
    except (TypeError, ValueError, OverflowError) as exc:
        raise InputValidationError(message) from exc
    if not np.all(np.isfinite(values)):
        raise InputValidationError(message)
    return values


@dataclass(frozen=True)
class SpringDefinition:
    """Linear generalized spring connected to ground or a second node."""

    node_a: int
    dofs: tuple[str, ...]
    stiffness: tuple[tuple[float, ...], ...]
    node_b: int | None = None
    coordinate_system: str = "global"
    orientation: tuple[tuple[float, float, float], ...] | None = None

    def active_dofs(self) -> tuple[str, ...]:
        # Validate before selecting DDL, not only when the matrix is assembled.
        self.rotation_matrix()
        if str(self.coordinate_system).lower() == "global":
            return self.dofs
        active: list[str] = []
        if any(name in TRANSLATION_DOFS for name in self.dofs):
            active.extend(TRANSLATION_DOFS)
        if any(name in ROTATION_DOFS for name in self.dofs):
            active.extend(ROTATION_DOFS)
        return tuple(active)

    def nodal_stiffness(self) -> np.ndarray:
        """Return the 6x6 spring matrix expressed in global nodal axes."""
        local = np.asarray(self.stiffness, dtype=float)
        expected = (len(self.dofs), len(self.dofs))
        if local.shape != expected:
            raise InputValidationError(f"Spring stiffness matrix must have shape {expected}.")
        local = passive_matrix(local, "Spring stiffness matrix")
        basis: np.ndarray = np.zeros((6, len(self.dofs)), dtype=float)
        rotation = self.rotation_matrix()
        for column, name in enumerate(self.dofs):
            component = DOF_ORDER.index(name)
            if str(self.coordinate_system).lower() == "global":
                basis[component, column] = 1.0
            elif component < 3:
                basis[:3, column] = rotation[:, component]
            else:
                basis[3:, column] = rotation[:, component - 3]
        return _symmetrize(basis @ local @ basis.T)

    def rotation_matrix(self) -> np.ndarray:
        system = str(self.coordinate_system).lower()
        if system not in {"global", "local"}:
            raise InputValidationError("Spring coordinate_system must be 'global' or 'local'.")
        if system == "global":
            if self.orientation is not None:
                raise InputValidationError("Spring orientation is only valid for a local spring.")
            return np.eye(3)
        if self.orientation is None:
            raise InputValidationError("A local spring requires a 3x3 orientation matrix.")
        rotation = _finite_numeric_array(self.orientation, (3, 3), "Spring orientation must be a finite 3x3 matrix.")
        if not np.allclose(rotation.T @ rotation, np.eye(3), rtol=0.0, atol=1.0e-10):
            raise InputValidationError("Spring orientation must be orthonormal.")
        if np.linalg.det(rotation) <= 0.0:
            raise InputValidationError("Spring orientation must be right-handed.")
        return rotation


@dataclass(frozen=True)
class ConcentratedMass:
    """Rigid nodal mass with optional center-of-mass offset and inertia."""

    node: int
    mass: float
    center_of_mass: tuple[float, float, float] = (0.0, 0.0, 0.0)
    inertia: tuple[tuple[float, float, float], ...] | None = None

    def _validated_center(self) -> np.ndarray:
        return _finite_numeric_array(
            self.center_of_mass, (3,), "Concentrated-mass center_of_mass must contain three finite values."
        )

    def active_dofs(self) -> tuple[str, ...]:
        center = self._validated_center()
        rotational = self.inertia is not None or np.any(center != 0.0)
        return DOF_ORDER if rotational else TRANSLATION_DOFS

    def matrix(self) -> np.ndarray:
        """Return translational or 6x6 spatial inertia at the attachment node."""
        if self.mass <= 0.0 or not np.isfinite(self.mass):
            raise InputValidationError("Concentrated mass must be finite and strictly positive.")
        center = self._validated_center()
        if self.active_dofs() == TRANSLATION_DOFS:
            return self.mass * np.eye(3)
        inertia = np.zeros((3, 3), dtype=float) if self.inertia is None else np.asarray(self.inertia, dtype=float)
        if inertia.shape != (3, 3):
            raise InputValidationError("Concentrated-mass inertia must be a symmetric 3x3 matrix.")
        inertia = passive_matrix(inertia, "Concentrated-mass inertia", inertia=True)
        skew = np.array(
            [
                [0.0, -center[2], center[1]],
                [center[2], 0.0, -center[0]],
                [-center[1], center[0], 0.0],
            ]
        )
        matrix: np.ndarray = np.zeros((6, 6), dtype=float)
        matrix[:3, :3] = self.mass * np.eye(3)
        matrix[:3, 3:] = -self.mass * skew
        matrix[3:, :3] = self.mass * skew
        matrix[3:, 3:] = inertia + self.mass * skew.T @ skew
        if np.any((skew != 0.0) & (matrix[:3, 3:] == 0.0)) or np.any(matrix[np.diag(matrix) == 0.0]):
            raise InputValidationError("Concentrated-mass offset exceeds the floating-point range.")
        return _symmetrize(matrix)


@dataclass(frozen=True)
class RotatingDisk:
    """Centered rigid axisymmetric disk used by the experimental rotor route."""

    node: int
    mass: float
    diametral_inertia: float
    polar_inertia: float
    axis_global: tuple[float, float, float]

    def __post_init__(self) -> None:
        if isinstance(self.node, bool) or not isinstance(self.node, (int, np.integer)) or self.node < 0:
            raise InputValidationError("Rotating disk node must be a non-negative integer.")
        for name in ("mass", "diametral_inertia", "polar_inertia"):
            value = float(getattr(self, name))
            if not np.isfinite(value) or value <= 0.0:
                raise InputValidationError(f"Rotating disk {name} must be finite and strictly positive.")
            object.__setattr__(self, name, value)
        if self.polar_inertia > 2.0 * self.diametral_inertia:
            raise InputValidationError("Rotating disk polar_inertia must be no greater than 2*diametral_inertia.")
        axis = np.asarray(self.axis_global, dtype=float)
        if axis.shape != (3,) or not np.all(np.isfinite(axis)):
            raise InputValidationError("Rotating disk axis_global must contain three finite values.")
        scale = float(np.max(np.abs(axis)))
        if not np.isfinite(scale) or scale <= 0.0:
            raise InputValidationError("Rotating disk axis_global must be non-zero.")
        scaled_axis = axis / scale
        unit_axis = scaled_axis / np.linalg.norm(scaled_axis)
        object.__setattr__(self, "axis_global", tuple(float(value) for value in unit_axis))

    def active_dofs(self) -> tuple[str, ...]:
        return DOF_ORDER

    def matrix(self) -> np.ndarray:
        """Return the disk's six-DOF mass matrix in global coordinates."""
        axis = np.asarray(self.axis_global, dtype=float)
        inertia = self.diametral_inertia * (np.eye(3) - np.outer(axis, axis))
        inertia += self.polar_inertia * np.outer(axis, axis)
        matrix: np.ndarray = np.zeros((6, 6), dtype=float)
        matrix[:3, :3] = self.mass * np.eye(3)
        matrix[3:, 3:] = inertia
        return matrix

    def gyroscopic_matrix(self) -> np.ndarray:
        """Return the unit-speed rotational gyroscopic block (Omega excluded)."""
        x, y, z = self.axis_global
        cross = np.array([[0.0, -z, y], [z, 0.0, -x], [-y, x, 0.0]], dtype=float)
        matrix: np.ndarray = np.zeros((6, 6), dtype=float)
        matrix[3:, 3:] = -self.polar_inertia * cross
        return matrix


def _symmetrize(matrix: np.ndarray) -> np.ndarray:
    if not np.all(np.isfinite(matrix)):
        raise InputValidationError("Discrete operator exceeds the floating-point range.")
    return np.where(matrix == matrix.T, matrix, 0.5 * matrix + 0.5 * matrix.T)
