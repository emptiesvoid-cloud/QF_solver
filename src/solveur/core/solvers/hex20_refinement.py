"""One defect correction using the HEX20 quadrature operator before CSR rounding."""

from dataclasses import replace
from decimal import Context, Decimal, localcontext

import numpy as np

from solveur.core.errors import NumericalConvergenceError
from solveur.core.solvers.linear import LinearSystemSolver, stable_l2_norm
from solveur.elements.solid.hex20 import Hex20Element
from solveur.loads import Quad8NodalTraction
from solveur.materials.factory import MaterialFactory


def supports_refinement(model, info):
    """The quadrature action covers all stiffness terms in this static route."""
    return (
        info.method in {"direct", "spsolve"}
        and info.backend == "scipy"
        and (
            any(isinstance(load, Quad8NodalTraction) for load in model.distributed_loads)
            or (
                not model.distributed_loads
                and not model.concentrated_masses
                and any(load.value != 0.0 for load in model.loads)
            )
        )
        and not (model.contacts or model.springs or model.linear_constraints())
        and all(
            el.type == "HEX20" and model.materials[el.material]["type"].lower() == "isotropic_3d"
            for el in model.elements
        )
    )


def quadrature_forces(model, plan, displacement, loads):
    """Evaluate internal force and residual at the supplied binary64 displacement.

    Keep both contractions, weights, scatter and load subtraction in the same
    precision. Only one element's integration data is resident at a time.
    """
    as_decimal = np.frompyfunc(Decimal.from_float, 1, 1)
    with localcontext(Context(prec=40)):
        internal = np.full(loads.shape, Decimal(0))
        for entry in plan.elements:
            material = MaterialFactory.create(model.materials[entry.definition.material], coordinates=entry.coordinates)
            elasticity = as_decimal(material.elasticity_matrix)
            u = as_decimal(displacement[entry.global_dofs])
            local = np.full(u.shape, Decimal(0))
            for _, weight, b_matrix, determinant in Hex20Element.integration_data(entry.coordinates):
                b = as_decimal(b_matrix)
                stress = elasticity @ (b @ u)
                local += (Decimal(weight) * Decimal(determinant)) * (b.T @ stress)
            internal[entry.global_dofs] += local
        residual = internal - as_decimal(loads)
        force, defect = internal.astype(float), residual.astype(float)
        if not (np.all(np.isfinite(force)) and np.all(np.isfinite(defect))):
            raise NumericalConvergenceError("Non-finite HEX20 quadrature force or residual.")
        return force, defect


def refine(model, plan, reduction, loads, displacement, solver, info):
    """Use the assembled matrix for a correction on every free equilibrium equation."""
    free = reduction.independent
    internal, residual = quadrature_forces(model, plan, displacement, loads)
    before = after = stable_l2_norm(residual[free])
    steps = 0
    accepted_scale = 0.0
    trials = 0
    if before:
        increment, correction = solver.solve(
            reduction.matrix, -residual[free], method=info.method,
            parameters={**model.analysis.parameters, "_exact_direct_refinement": True},
        )
        if not correction.converged:
            raise NumericalConvergenceError("HEX20 quadrature defect correction did not converge.")
        # The quadrature and assembled CSR operators can differ by roundoff.
        # Accept an improvement only when both the original CSR gate and the
        # quadrature residual support it. Never relax the residual tolerance.
        for scale in (1., .5, .25, .125, .0625):
            trials += 1
            candidate = displacement.copy()
            candidate[free] += scale * increment
            try:
                LinearSystemSolver._validated_residual_metrics(
                    reduction.matrix, reduction.rhs, candidate[free], info.method, model.analysis.parameters
                )
            except NumericalConvergenceError:
                continue
            new_internal, new_residual = quadrature_forces(model, plan, candidate, loads)
            candidate_norm = stable_l2_norm(new_residual[free])
            if not np.isfinite(candidate_norm):
                raise NumericalConvergenceError("Non-finite HEX20 quadrature residual.")
            if candidate_norm < before:
                displacement, internal, residual = candidate, new_internal, new_residual
                after = candidate_norm
                accepted_scale = scale
                steps = 1
                break

    # Retain the direct solver's residual contract on the final CSR solution.
    norm, relative = LinearSystemSolver._validated_residual_metrics(
        reduction.matrix, reduction.rhs, displacement[free], info.method, model.analysis.parameters
    )
    info = replace(
        info, residual_norm=norm, relative_residual_norm=relative, residual_history=[*info.residual_history, norm]
    )
    return (
        displacement,
        internal,
        residual,
        info,
        {
            "corrections_attempted": int(before != 0),
            "corrections_applied": steps,
            "line_search_trials": trials,
            "accepted_scale": accepted_scale,
            "free_residual_before": before,
            "free_residual_after": after,
            "residual_operator": "HEX20 Gauss virtual work, 40 decimal digits",
        },
    )
