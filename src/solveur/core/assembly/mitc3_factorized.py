"""Factorized MITC3 internal-force action for the bounded static prototype."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np

from solveur.core.errors import NumericalConvergenceError


@dataclass(frozen=True)
class FactorizedMitc3ElementAction:
    """One element's rigid-complement action and assembled DDL map."""

    global_dofs: np.ndarray
    q_r: np.ndarray
    complement_stiffness: np.ndarray
    reconstructed_stiffness: np.ndarray

    def apply(self, local_displacement: np.ndarray) -> np.ndarray:
        value = np.asarray(local_displacement, dtype=float)
        if value.shape != (18,):
            raise ValueError("MITC3 factorized element action expects 18 displacement coordinates.")
        deformation = value[6:] - self.q_r @ value[:6]
        complement_force = self.complement_stiffness @ deformation
        result = np.empty(18, dtype=float)
        result[:6] = -(self.q_r.T @ complement_force)
        result[6:] = complement_force
        if not np.all(np.isfinite(result)):
            raise ValueError("MITC3 factorized element action produced a non-finite result.")
        return result


class FactorizedMitc3StaticOperator:
    """Sum MITC3 element actions while retaining their factorized form."""

    def __init__(self, ndof: int, elements: list[FactorizedMitc3ElementAction]) -> None:
        self.ndof = int(ndof)
        self.elements = tuple(elements)
        if any(np.asarray(element.global_dofs).shape != (18,) for element in self.elements):
            raise ValueError("Every factorized MITC3 element must map exactly 18 global DDLs.")
        self.apply_count = 0
        self.apply_reasons: dict[str, int] = {}

    def apply(self, displacement: np.ndarray, *, reason: str) -> np.ndarray:
        value = np.asarray(displacement, dtype=float)
        if value.shape != (self.ndof,):
            raise ValueError("Factorized MITC3 operator received an incompatible displacement vector.")
        result = np.zeros(self.ndof, dtype=float)
        for element in self.elements:
            dofs = np.asarray(element.global_dofs, dtype=int)
            result[dofs] += element.apply(value[dofs])
        if not np.all(np.isfinite(result)):
            raise ValueError("Factorized MITC3 operator produced a non-finite result.")
        self.apply_count += 1
        self.apply_reasons[reason] = self.apply_reasons.get(reason, 0) + 1
        return result

    @property
    def element_stiffness_overrides(self) -> dict[int, np.ndarray]:
        return {
            index: element.reconstructed_stiffness
            for index, element in enumerate(self.elements)
        }

    def diagnostics(self) -> dict[str, Any]:
        return {
            "formulation": "MITC3 rigid-complement factorized action",
            "element_count": len(self.elements),
            "local_rigid_coordinates": 6,
            "local_complement_coordinates": 12,
            "apply_count": self.apply_count,
            "apply_reasons": dict(sorted(self.apply_reasons.items())),
            "reaction_and_audit_source": "same factorized element action",
        }


def correct_factorized_static_displacement(
    operator: FactorizedMitc3StaticOperator,
    displacement: np.ndarray,
    loads: np.ndarray,
    reduction: Any,
    factorization: Any,
    *,
    tolerance: float,
    reason: str,
    maximum_corrections: int = 6,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, dict[str, Any]]:
    """Correct a displacement with one reused sparse LU and the same action.

    Convergence is measured on the constrained free residual of the
    factorized action, not the reconstructed sparse matrix product.
    """
    if maximum_corrections < 0:
        raise ValueError("maximum_corrections must be non-negative.")
    value = np.asarray(displacement, dtype=float).copy()
    load_vector = np.asarray(loads, dtype=float)
    projected_load = np.asarray(reduction.transform.T @ load_vector, dtype=float).ravel()
    history: list[dict[str, float]] = []

    def residual_state(candidate: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray, float]:
        internal = operator.apply(candidate, reason=reason)
        residual = internal - load_vector
        projected_residual = np.asarray(reduction.transform.T @ residual, dtype=float).ravel()
        projected_internal = np.asarray(reduction.transform.T @ internal, dtype=float).ravel()
        denominator = max(
            float(np.linalg.norm(projected_load)),
            float(np.linalg.norm(projected_internal)),
            1.0,
        )
        relative = float(np.linalg.norm(projected_residual) / denominator)
        return internal, residual, projected_residual, relative

    internal, residual, projected_residual, relative = residual_state(value)
    history.append({"iteration": 0.0, "relative_residual": relative})
    for iteration in range(1, maximum_corrections + 1):
        if relative <= tolerance:
            break
        previous = relative
        correction_rhs = -projected_residual
        correction, info = factorization.solve(correction_rhs)
        value += np.asarray(reduction.transform @ correction, dtype=float).ravel()
        internal, residual, projected_residual, relative = residual_state(value)
        history.append(
            {
                "iteration": float(iteration),
                "relative_residual": relative,
                "correction_relative_linear_residual": float(info.relative_residual_norm),
            }
        )
        if not relative < previous:
            raise NumericalConvergenceError("Factorized MITC3 residual correction did not decrease the free residual.")
    if relative > tolerance:
        raise NumericalConvergenceError(
            "Factorized MITC3 free residual remains above residual_failure_tolerance after "
            f"{maximum_corrections} corrections: {relative:.6e}."
        )
    summary = {
        "method": "reused sparse LU of the assembled factorized candidate",
        "target_relative_residual": tolerance,
        "final_relative_residual": relative,
        "final_free_residual_norm": float(np.linalg.norm(projected_residual)),
        "correction_count": len(history) - 1,
        "factorization_count": factorization.factorization_count,
        "solve_count": factorization.solve_count,
        "residual_history": history,
        "factorization_seconds": factorization.factorization_seconds,
        "correction_solve_seconds": factorization.solve_seconds_total,
    }
    return value, internal, residual, summary
