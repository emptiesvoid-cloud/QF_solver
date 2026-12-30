"""Linear harmonic frequency-response solver."""

from __future__ import annotations

import math
from time import perf_counter
from typing import Any

import numpy as np

from solveur.core.assembly.assembler import GlobalAssembler
from solveur.core.audit import SolverAudit
from solveur.core.analyses.dynamic_reduction import DynamicDofReducer
from solveur.core.analyses.dynamic_controls import rayleigh_damping_definition
from solveur.core.analyses.settings import harmonic_damping_route_errors
from solveur.core.analyses.mitc4_harmonic_exact import SweepExactResidual, witness_requested
from solveur.core.errors import InputValidationError, MeshValidationError, NumericalConvergenceError
from solveur.core.solvers.linear import (
    LinearSystemSolver,
    relative_residual_ratio,
    stable_l2_norm,
    validate_residual_failure_tolerance,
)
from solveur.core.solvers.policy import LinearSolverPolicy, linear_execution_settings
from solveur.core.model import FiniteElementModel
from solveur.core.results import HarmonicResult
from solveur.mesh.validation import MeshValidator
from solveur.post.harmonic_shell import HarmonicShellStressPostProcessor


class HarmonicResponseSolver:
    """Solve steady-state linear response for harmonic nodal loading."""

    supported_methods = ("direct_frequency", "harmonic_direct")

    def __init__(self, *, experimental_exact_mitc3_guard=False, observer=None) -> None:
        self.experimental_exact_mitc3_guard = experimental_exact_mitc3_guard
        self.observer = observer
        self.validator = MeshValidator()
        self.assembler = GlobalAssembler()
        self.linear_solver = LinearSystemSolver()

    def solve(self, model: FiniteElementModel) -> HarmonicResult:
        if model.analysis.type != "harmonic_response" or model.analysis.method not in self.supported_methods:
            raise InputValidationError(f"Unsupported harmonic method {model.analysis.method!r}.")
        damping_errors = harmonic_damping_route_errors(model.analysis.type, model.analysis.method, model.analysis.parameters)
        if damping_errors:
            raise InputValidationError(" ".join(damping_errors))
        damping_definition = rayleigh_damping_definition(model.analysis.parameters)
        exact_check = SweepExactResidual() if witness_requested(model) else None
        residual_limit = validate_residual_failure_tolerance(
            model.analysis.parameters,
            "harmonic_residual_failure_tolerance",
        )
        if self.experimental_exact_mitc3_guard and (
            model.analysis.method != "direct_frequency" or residual_limit != 1e-7
            or validate_residual_failure_tolerance(model.analysis.parameters) != 1e-7
            or any(element.type != "MITC3" for element in model.elements)
        ):
            raise InputValidationError("Experimental residual countercheck requires MITC3 direct_frequency at 1e-7.")
        report = self.validator.validate(model)
        if report.status == "FAIL":
            raise MeshValidationError("Mesh validation failed: " + "; ".join(report.errors))
        dofs = model.dof_manager()
        stiffness, mass, _, _ = self.assembler.assemble_stiffness_and_mass(model, dofs)
        damping = (
            damping_definition.alpha * mass + damping_definition.beta * stiffness
        ).tocsr()
        loads = self.assembler.assemble_loads(model, dofs)
        fixed = self.assembler.fixed_indices(model, dofs)
        reducer = DynamicDofReducer.from_system(model, dofs, mass, stiffness, fixed)
        free = reducer.free
        alpha = damping_definition.alpha
        beta = damping_definition.beta
        reduced_stiffness = reducer.stiffness
        reduced_mass = reducer.mass
        reduced_damping = (alpha * reduced_mass + beta * reduced_stiffness).tocsr()
        reduced_loads = reducer.reduce_load(loads)

        frequencies = frequency_grid(model.analysis.parameters)
        if str(model.analysis.parameters.get("backend", "auto")).lower() == "petsc":
            raise InputValidationError(
                "The optional PETSc backend is not enabled for complex harmonic response yet; use backend='scipy'."
            )
        responses: list[np.ndarray] = []
        residuals: list[float] = []
        relative_residuals: list[float] = []
        selections: list[dict[str, Any]] = []
        solve_seconds: list[float] = []
        linear_iterations: list[int] = []
        linear_relative_residuals: list[float] = []
        for frequency_index, frequency in enumerate(frequencies):
            options = {}
            if exact_check is not None:
                options["exact_residual_check"] = exact_check
            if self.experimental_exact_mitc3_guard:
                options["experimental_exact_residual"] = True
            if self.observer is not None:
                guard_seen = False

                def observe_guard(record):
                    nonlocal guard_seen
                    guard_seen = True
                    self.observer(frequency_index, float(frequency), "linear_guard", record)
                options["guard_observer"] = observe_guard
                if exact_check is not None:
                    def observe_rejection(matrix, rhs, candidate, error):
                        if not guard_seen:
                            observe_guard(dict(decision="REJECT_INVALID", reason=str(error), limit=residual_limit))
                        self.observer(frequency_index, float(frequency), "linear_rejected_operands",
                                      dict(matrix=matrix, rhs=rhs, candidate=candidate))
                    options["rejected_operands_observer"] = observe_rejection
            omega = 2.0 * math.pi * frequency
            dynamic_stiffness = reduced_stiffness + (1j * omega) * reduced_damping
            dynamic_stiffness = dynamic_stiffness - (omega**2) * reduced_mass
            selection = LinearSolverPolicy.assess(dynamic_stiffness.tocsr(), model.analysis.method, model.analysis.parameters)
            selections.append({"frequency_hz": float(frequency), **selection.to_dict(used_method="spsolve")})
            solve_started = perf_counter()
            reduced_response, linear_info = self.linear_solver.solve_complex(
                dynamic_stiffness.tocsr(),
                reduced_loads.astype(complex),
                parameters={**model.analysis.parameters, "backend": "scipy"},
                **options,
            )
            linear_iterations.append(int(linear_info.iterations))
            linear_relative_residuals.append(float(linear_info.relative_residual_norm))
            solve_seconds.append(perf_counter() - solve_started)
            if not np.all(np.isfinite(reduced_response)):
                raise NumericalConvergenceError(f"Harmonic solve produced non-finite response at {frequency:.9g} Hz.")
            response = reducer.expand_complex_state(
                reduced_response,
                loads,
                stiffness_factor=1.0 + 1j * omega * beta,
            )
            residual = stiffness @ response + 1j * omega * (damping @ response) - omega**2 * (mass @ response) - loads
            responses.append(response)
            residual_norm = stable_l2_norm(residual[free])
            reference = stable_l2_norm(loads[free])
            relative_residual = relative_residual_ratio(residual_norm, reference)
            limit = residual_limit
            if not np.isfinite(relative_residual) or relative_residual > limit:
                if self.observer is not None:
                    self.observer(frequency_index, float(frequency), "full_guard",
                                  dict(decision="REJECT", relative=relative_residual, limit=limit))
                    if exact_check is not None:
                        self.observer(frequency_index, float(frequency), "full_rejected_operands",
                                      dict(stiffness=stiffness, mass=mass, damping=damping,
                                           loads=loads, response=response, free=free, omega=omega))
                raise NumericalConvergenceError(
                    f"Harmonic residual is abnormal at {frequency:.9g} Hz: "
                    f"relative={relative_residual:.6e}, allowed={limit:.6e}."
                )
            residuals.append(residual_norm)
            relative_residuals.append(relative_residual)
            if self.observer is not None:
                self.observer(frequency_index, float(frequency), "full_guard",
                              dict(decision="ACCEPT", relative=relative_residual, limit=limit))
                self.observer(frequency_index, float(frequency), "response", (response,dofs))

        audit = SolverAudit.from_state(
            model=model,
            dofs=dofs,
            report=report,
            fixed=fixed,
            free=free,
            method=model.analysis.method,
            vectors={"harmonic_load_amplitude": loads},
            load_assembly=self.assembler.last_load_diagnostics,
            matrices={
                "stiffness": stiffness,
                "mass": mass,
                "damping": damping,
                "reduced_stiffness": reduced_stiffness,
                "reduced_mass": reduced_mass,
                "reduced_damping": reduced_damping,
            },
            solver_selection=_harmonic_selection_summary(selections),
            notes=[
                "Harmonic response audit uses assembled real K, M, C matrices and complex solves per frequency.",
                "Massless shell drilling directions are statically condensed and reconstructed.",
                "Rayleigh stiffness damping uses the exact scalar harmonic condensation factor.",
            ],
        )
        shell_stress_response = HarmonicShellStressPostProcessor().frequency_results(
            model,
            dofs,
            frequencies,
            responses,
        )
        return HarmonicResult(
            status="PASS",
            frequencies_hz=frequencies,
            responses=responses,
            dofs=dofs,
            mesh_report=report,
            node_count=model.node_count,
            element_count=len(model.elements),
            method=model.analysis.method,
            solver={
                "method": model.analysis.method,
                "frequency_count": len(frequencies),
                "linear_selection": _harmonic_selection_summary(selections),
                "linear_execution": {
                    **linear_execution_settings(
                        model.analysis.method,
                        model.analysis.parameters,
                        used_method="spsolve",
                    ),
                    "used_method": "spsolve",
                    "backend_used": "scipy",
                    "iteration_count_total": int(sum(linear_iterations)),
                    "max_linear_relative_residual_norm": max(linear_relative_residuals, default=0.0),
                    "frequency_solve_seconds": solve_seconds,
                    "total_frequency_solve_seconds": float(sum(solve_seconds)),
                    "fallback_used": False,
                },
                "rayleigh_alpha": alpha,
                "rayleigh_beta": beta,
                "damping_definition": damping_definition.to_dict(),
                "residual_norms": residuals,
                "max_residual_norm": float(max(residuals) if residuals else 0.0),
                "relative_residual_norms": relative_residuals,
                "max_relative_residual_norm": float(
                    max(relative_residuals) if relative_residuals else 0.0
                ),
                "load_assembly": dict(self.assembler.last_load_diagnostics),
                "dynamic_reduction": dict(reducer.diagnostics),
                "harmonic_condensation": {
                    "strategy": "exact_scalar_schur_complement",
                    "stiffness_factor": "1 + i*omega*rayleigh_beta",
                    "supports_stiffness_proportional_damping": True,
                },
            },
            shell_stress_response=shell_stress_response,
            audit=audit,
        )


def _harmonic_selection_summary(selections: list[dict[str, Any]]) -> dict[str, Any]:
    """Summarize complex direct-solver decisions without duplicating result fields."""
    estimates = [
        int(dict(row.get("resource_estimate", {})).get("direct_memory_estimate_bytes", 0))
        for row in selections
    ]
    return {
        "requested_method": "direct_frequency",
        "used_method": "spsolve",
        "frequency_count": len(selections),
        "recommendation": "direct",
        "rationale": "complex dynamic stiffness is solved by the direct complex sparse route",
        "max_direct_memory_estimate_bytes": max(estimates, default=0),
        "direct_budget_exceeded": any(
            bool(dict(row.get("resource_estimate", {})).get("direct_budget_exceeded", False)) for row in selections
        ),
        "samples": selections,
    }


def frequency_grid(params: dict[str, Any]) -> np.ndarray:
    """Build the frequency vector for harmonic response in Hz."""
    if "frequencies_hz" in params:
        values = np.asarray(params["frequencies_hz"], dtype=float)
    else:
        start = float(params.get("frequency_start_hz", params.get("start_hz", 0.0)))
        stop = float(params.get("frequency_stop_hz", params.get("stop_hz", start)))
        count = max(1, int(params.get("frequency_count", params.get("count", 1))))
        values = np.linspace(start, stop, count)
    if values.ndim != 1 or values.size == 0:
        raise InputValidationError("Harmonic frequencies must be a non-empty one-dimensional list.")
    if np.any(values < 0.0) or not np.all(np.isfinite(values)):
        raise InputValidationError("Harmonic frequencies must be finite and non-negative.")
    return values
