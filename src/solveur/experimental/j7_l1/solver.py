"""Native bounded static solve for the explicit paired HEX8-L1 witness."""

from dataclasses import dataclass
from decimal import Context, Decimal, localcontext
import json

import numpy as np
from scipy.linalg import lu_factor, lu_solve

from solveur.core.audit import SolverAudit
from solveur.core.audit_checks import AuditCheck
from solveur.core.errors import MeshValidationError, NumericalConvergenceError
from solveur.core.qualification import qualification_metadata
from solveur.core.result_serialization import nodal_state
from solveur.core.results import SolveResult
from solveur.core.telemetry.events import EventStatus, EventType
from solveur.core.telemetry.observer import emit_route_event_best_effort
from .assembly import System, assemble, exact
from .pair import norm, zeros
from .recovery import evaluate
from .scope import FAMILY, MODEL_SHA256


@dataclass(frozen=True, kw_only=True)
class PairedResult(SolveResult):
    """The main displacement array holds the high word for legacy visualization."""

    displacements_low: np.ndarray

    def to_dict(self):
        data = super().to_dict()
        data["displacements_low"] = nodal_state(self.dofs, self.displacements_low)
        return data


def _solve_reduced(system: System):
    """One direct factorization. The first update from zero counts towards the cap."""
    A = system.reduced
    b = exact(system.force[system.free])
    factors = lu_factor(np.asarray(A, float))
    v = zeros(len(b))
    history = []
    for step in range(9):
        r = b - A @ v
        size = norm(r)
        history.append(size)
        if size <= Decimal("1e-22"):
            return v, history
        if step and size >= history[-2]:
            break
        if step < 8:
            v += exact(lu_solve(factors, np.asarray(r, float)))
    raise NumericalConvergenceError(
        "L1 bounded refinement stagnated or exhausted eight updates.",
        diagnostics={"history_N": list(map(str, history))},
    )


def _decimal_text(value):
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, np.generic):
        return value.item()
    raise TypeError(type(value).__name__)


def solve_paired(model, validator, assembler, telemetry):
    """Assemble from the loaded model and return a native, two-word static result."""
    report = validator.validate(model)
    if report.status == "FAIL":
        raise MeshValidationError("Mesh validation failed: " + "; ".join(report.errors))
    dofs = model.dof_manager()
    emit_route_event_best_effort(telemetry, EventType.MESH_READY, status=EventStatus.COMPLETED)
    with localcontext(Context(prec=70)):
        emit_route_event_best_effort(telemetry, EventType.ASSEMBLY_START, status=EventStatus.STARTED)
        system = assemble(model, assembler, dofs)
        emit_route_event_best_effort(telemetry, EventType.ASSEMBLY_END, status=EventStatus.COMPLETED)
        emit_route_event_best_effort(telemetry, EventType.LINEAR_SOLVE_START, status=EventStatus.STARTED)
        free_values, history = _solve_reduced(system)
        emit_route_event_best_effort(telemetry, EventType.LINEAR_SOLVE_END, status=EventStatus.COMPLETED)
        values = zeros(dofs.ndof)
        values[system.free] = free_values
        hi = np.asarray(values, float)
        lo = np.asarray(values - exact(hi), float)
        # Re-evaluate the *returned* words, not the last internal iterate.
        metrics = evaluate(system, hi, lo)
    valid = metrics["recovery_pass"] and metrics["recovered"]["passed"] == metrics["condensed"]["passed"] == 4
    status = "PASS" if valid else "FAIL"
    serialized = json.loads(json.dumps(metrics, default=_decimal_text, allow_nan=False))
    solver = {
        "backend": "scipy",
        "method": "direct",
        "formulation": FAMILY,
        "loaded_model_sha256": MODEL_SHA256,
        "integration": "8 Gauss points per brick, mean divergence, zeta xz only",
        "link": "sum(V h^2 (q-kappa))=0 per disjoint pair",
        "local_free": 11,
        "amplitudes_per_pair": 12,
        "algorithm": "LU64 from zero, at most eight updates including the initial solution",
        "precision_digits": 70,
        "history_N": list(map(str, history)),
        "representation": "displacements + displacements_low (binary64 per word)",
        "stability": system.stability,
        "j7": serialized,
    }
    audit = SolverAudit(
        analysis="linear_static",
        method="direct",
        node_count=model.node_count,
        element_count=len(model.elements),
        ndof=dofs.ndof,
        mesh_status=report.status,
        element_types={FAMILY: len(model.elements)},
        material_names=list(model.materials),
        boundary={"fixed_dofs": system.fixed.tolist()},
        equilibrium=serialized["recovered"],
        solver_selection={"method": "direct", "backend": "scipy", "formulation": FAMILY},
        qualification=qualification_metadata(model),
        checks=[
            AuditCheck(
                "L1 positive reduction",
                "PASS",
                system.stability["certified_rank"],
                432,
                "Exact dyadic witness and rational rounding bound on the assembled matrix.",
            ),
            AuditCheck(
                "L1 recovered action and J7",
                status,
                serialized["recovery_maxima"],
                {
                    "J7": "1e-10",
                    "action_N": "1e-38",
                    "stationarity_N": "1e-38",
                    "work_J": "1e-38",
                    "link_inv_m": "1e-35",
                },
                "Both displacement words used for the condensed and recovered balances.",
            ),
        ],
        notes=["Only the frozen paired witness is implemented. No qualification of stresses or reactions."],
    )
    emit_route_event_best_effort(telemetry, EventType.ANALYSIS_END, status=EventStatus.COMPLETED)
    return PairedResult(
        status=status,
        displacements=hi,
        displacements_low=lo,
        dofs=dofs,
        mesh_report=report,
        node_count=model.node_count,
        element_count=len(model.elements),
        solver=solver,
        audit=audit,
    )
