"""Shared analysis restrictions for solid constitutive laws."""
from __future__ import annotations

from typing import TYPE_CHECKING

from solveur.core.errors import InputValidationError

if TYPE_CHECKING:
    from solveur.core.model import FiniteElementModel


FINITE_SOLID_KINEMATICS = {
    "total_lagrangian": "isotropic_3d",
    "total_lagrangian_j2": "von_mises_elastoplastic_3d",
    "corotational_j2": "von_mises_elastoplastic_3d",
}
NONLINEAR_SOLID_LAWS = frozenset({"nonlinear_isotropic_3d", "von_mises_elastoplastic_3d"})
NONLINEAR_GUIDANCE = (
    "This solid law requires nonlinear_static with compatible kinematics. "
    "A linear stiffness and nonlinear stress recovery cannot be combined."
)


def require_linear_solid_response(model: FiniteElementModel) -> None:
    """Guard direct linear solver, matrix and recovery callers that bypass preflight."""
    nonlinear = {
        name for name, data in model.materials.items()
        if isinstance(data, dict) and str(data.get("type", "")).strip().lower() in NONLINEAR_SOLID_LAWS
    }
    if nonlinear:
        for index, element in enumerate(model.elements):
            if element.material in nonlinear:
                raise InputValidationError(f"Element {index} ({element.type}): {NONLINEAR_GUIDANCE}")
    kinematics = str(model.analysis.parameters.get("kinematics", "small_strain")).lower()
    if kinematics in FINITE_SOLID_KINEMATICS:
        if any(e.type in {"TET4", "TET10", "HEX8", "HEX20"} for e in model.elements):
            raise InputValidationError(f"{kinematics} requires nonlinear_static for consistent solid recovery.")
