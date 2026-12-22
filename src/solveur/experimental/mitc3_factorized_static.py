"""Scope checks for the experimental MITC3 factorized static WP04 series."""

from __future__ import annotations

import numpy as np

from solveur.core.errors import InputValidationError
from solveur.core.model import FiniteElementModel


OPTION = "experimental_mitc3_factorized_static_action"
_ALL_SHELL_DOFS = ("UX", "UY", "UZ", "RX", "RY", "RZ")
_EXPECTED_PARAMETERS = {
    OPTION: True,
    "backend": "scipy",
    "residual_failure_tolerance": 1.0e-7,
}
_EXPECTED_MATERIALS = {
    "skin": {
        "E": 70_000_000_000.0,
        "density": 2700.0,
        "drilling_scale": 1.0e-4,
        "nu": 0.3,
        "t": 1.0e-4,
        "type": "shell_isotropic",
    }
}
_WP04_CASES = {
    "locking-4x1": {
        "nx": 4,
        "ny": 1,
        "tip_loads": (-0.5, -0.5),
    },
    "locking-8x2": {
        "nx": 8,
        "ny": 2,
        "tip_loads": (-0.25, -0.5, -0.25),
    },
    "locking-16x4": {
        "nx": 16,
        "ny": 4,
        "tip_loads": (-0.125, -0.25, -0.25, -0.25, -0.125),
    },
}


def _expected_nodes(nx: int, ny: int) -> np.ndarray:
    return np.asarray(
        [(i / nx, j * (0.2 / ny), 0.0) for i in range(nx + 1) for j in range(ny + 1)],
        dtype=float,
    )


def _expected_elements(nx: int, ny: int) -> list[tuple[str, tuple[int, int, int], str]]:
    stride = ny + 1
    elements: list[tuple[str, tuple[int, int, int], str]] = []
    for i in range(nx):
        for j in range(ny):
            left_bottom = i * stride + j
            right_bottom = (i + 1) * stride + j
            elements.extend(
                (
                    ("MITC3", (left_bottom, right_bottom, right_bottom + 1), "skin"),
                    ("MITC3", (left_bottom, right_bottom + 1, left_bottom + 1), "skin"),
                )
            )
    return elements


def _expected_fixed_dofs(ny: int) -> list[tuple[int, tuple[str, ...]]]:
    return [(node, _ALL_SHELL_DOFS) for node in range(ny + 1)]


def _expected_tip_loads(nx: int, ny: int, weights: tuple[float, ...]) -> list[tuple[int, str, float]]:
    first_tip_node = nx * (ny + 1)
    return [(first_tip_node + j, "UZ", value) for j, value in enumerate(weights)]


def require_factorized_static_scope(model: FiniteElementModel) -> None:
    """Accept only the three frozen flat isotropic WP04 locking models."""
    if model.analysis.type != "linear_static" or model.analysis.method != "direct":
        raise InputValidationError(f"{OPTION} requires linear_static/direct.")
    if model.analysis.parameters != _EXPECTED_PARAMETERS:
        raise InputValidationError(
            f"{OPTION} requires exactly the frozen enable flag, SciPy backend, and 1e-7 residual threshold."
        )
    if model.schema_version != 1 or model.verification_profile != "quick" or model.units != {"system": "SI"}:
        raise InputValidationError(f"{OPTION} requires the frozen WP04 schema, quick profile, and SI units.")

    case = next(
        (
            (name, spec)
            for name, spec in _WP04_CASES.items()
            if model.node_count == (spec["nx"] + 1) * (spec["ny"] + 1)
            and len(model.elements) == 2 * spec["nx"] * spec["ny"]
        ),
        None,
    )
    if case is None:
        raise InputValidationError(f"{OPTION} accepts only frozen WP04 locking-4x1, locking-8x2, or locking-16x4.")
    case_name, spec = case
    nx, ny = spec["nx"], spec["ny"]

    expected_nodes = _expected_nodes(nx, ny)
    if model.nodes.shape != expected_nodes.shape or not np.array_equal(model.nodes, expected_nodes):
        raise InputValidationError(f"{OPTION} requires the exact frozen {case_name} node coordinates and ordering.")
    if [(item.type, item.nodes, item.material) for item in model.elements] != _expected_elements(nx, ny):
        raise InputValidationError(f"{OPTION} requires the exact frozen {case_name} MITC3 connectivity and ordering.")
    if model.materials != _EXPECTED_MATERIALS:
        raise InputValidationError(f"{OPTION} requires the frozen WP04 isotropic shell material.")
    if [(item.node, item.dofs) for item in model.fixed_dofs] != _expected_fixed_dofs(ny):
        raise InputValidationError(f"{OPTION} requires the exact frozen {case_name} fully fixed root nodes.")
    if [(item.node, item.dof, item.value) for item in model.loads] != _expected_tip_loads(nx, ny, spec["tip_loads"]):
        raise InputValidationError(f"{OPTION} requires the exact frozen {case_name} nodal tip loads.")
    if any(
        (
            model.distributed_loads,
            model.springs,
            model.concentrated_masses,
            model.multipoint_constraints,
            model.rbe2,
            model.rbe3,
            model.contacts,
        )
    ):
        raise InputValidationError(f"{OPTION} does not accept additional loads, constraints, or discrete entities.")
