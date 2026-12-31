"""Dispatch models to the requested analysis solver."""

from __future__ import annotations

from solveur.core.analyses.settings import AnalysisSettings
from solveur.core.analyses.dynamic import NewmarkDynamicSolver
from solveur.core.analyses.harmonic import HarmonicResponseSolver
from solveur.core.analyses.modal import ModalAnalysisSolver
from solveur.core.analyses.mitc3_modal_exact import OPTION as MITC3_MODAL_EXACT_OPTION
from solveur.core.analyses.mitc4_modal_exact import OPTION as MITC4_MODAL_EXACT_OPTION
from solveur.core.model import FiniteElementModel
from solveur.core.errors import InputValidationError
from solveur.elements.discrete import RotatingDisk
from solveur.core.nonlinear.solver import NonlinearStaticSolver
from solveur.core.solvers.static import LinearStaticSolver
from solveur.compatibility import preflight_model
from solveur.compatibility.preflight import CompatibilityError
from solveur.core.errors import MeshValidationError
from solveur.mesh.validation import MeshValidator
from solveur.core.telemetry.events import EventStatus, EventType
from solveur.core.telemetry.observer import (
    TelemetryEmitter,
    TelemetryHandle,
    emit_analysis_failed_best_effort,
    emit_route_event_best_effort,
)


PHASE1_INSTRUMENTED_ROUTES = frozenset({"linear_static", "modal"})


class AnalysisRouter:
    """Route one model to the solver matching its analysis settings."""

    def solve(
        self,
        model: FiniteElementModel,
        *,
        telemetry: TelemetryEmitter | None = None,
        source_sha: str | None = None,
    ) -> object:
        """Solve a model and preserve the original exception after failure telemetry."""
        from solveur.experimental.shells.model import reject_experimental_model

        reject_experimental_model(model)

        if not isinstance(model.analysis, AnalysisSettings):
            model.analysis = AnalysisSettings.from_raw(model.analysis)
        actual_route = model.analysis.type
        route_telemetry = (
            telemetry.bind_route(actual_route, actual_route)
            if telemetry is not None and actual_route in PHASE1_INSTRUMENTED_ROUTES
            else None
        )
        if route_telemetry is not None:
            start_metrics: dict[str, object] = {
                "nodes": model.node_count,
                "elements": len(model.elements),
            }
            if actual_route == "modal":
                start_metrics["requested_modes"] = model.analysis.parameters.get("modes", 6)
            emit_route_event_best_effort(
                route_telemetry,
                EventType.ANALYSIS_START,
                status=EventStatus.STARTED,
                metrics=start_metrics,
            )
        try:
            return self._solve(model, telemetry=route_telemetry, source_sha=source_sha)
        except BaseException as error:
            emit_analysis_failed_best_effort(route_telemetry, error)
            raise

    def _solve(
        self,
        model: FiniteElementModel,
        *,
        telemetry: TelemetryHandle | None = None,
        source_sha: str | None = None,
    ) -> object:
        if not isinstance(model.analysis, AnalysisSettings):
            model.analysis = AnalysisSettings.from_raw(model.analysis)
        model.analysis.validate()
        exact_mitc3 = model.analysis.parameters.get("experimental_exact_mitc3_guard", False)
        if type(exact_mitc3) is not bool:
            raise InputValidationError("experimental_exact_mitc3_guard must be a boolean.")
        if exact_mitc3 and (model.analysis.type, model.analysis.method) != ("harmonic_response", "direct_frequency"):
            raise InputValidationError("experimental_exact_mitc3_guard requires harmonic_response/direct_frequency.")
        if model.analysis.type != "modal":
            for modal_option in (MITC3_MODAL_EXACT_OPTION, MITC4_MODAL_EXACT_OPTION):
                if modal_option in model.analysis.parameters:
                    raise InputValidationError(f"{modal_option} requires modal/eigh.")
        from solveur.experimental.tet10_update import OPTION
        if OPTION in model.analysis.parameters and model.analysis.type != "geometric_nonlinear_static":
            raise InputValidationError(f"{OPTION} requires geometric nonlinear statics.")
        pause_option = "experimental_pause_after_accepted_increments"
        if pause_option in model.analysis.parameters and model.analysis.type != "geometric_nonlinear_static":
            raise InputValidationError(f"{pause_option} requires geometric_nonlinear_static.")
        extension_option = "experimental_fixed_path_extension"
        if extension_option in model.analysis.parameters and model.analysis.type != "geometric_nonlinear_static":
            raise InputValidationError(f"{extension_option} requires geometric_nonlinear_static.")
        secant_option = "experimental_secant_predictor"
        secant_enabled = model.analysis.parameters.get(secant_option, False)
        if type(secant_enabled) is not bool:
            raise InputValidationError(f"{secant_option} must be an explicit boolean.")
        if secant_enabled and model.analysis.type != "geometric_nonlinear_static":
            raise InputValidationError(f"{secant_option} requires geometric_nonlinear_static.")
        exact_residual_enabled = model.analysis.parameters.get("experimental_newton_exact_residual", False)
        exact_budget_present = "experimental_newton_exact_residual_max_checks" in model.analysis.parameters
        exact_profile_present = "experimental_newton_exact_residual_profile" in model.analysis.parameters
        if (exact_residual_enabled is not False or exact_budget_present or exact_profile_present) and model.analysis.type != "geometric_nonlinear_static":
            option = (
                "experimental_newton_exact_residual"
                if exact_residual_enabled is not False
                else "experimental_newton_exact_residual_max_checks"
                if exact_budget_present
                else "experimental_newton_exact_residual_profile"
            )
            raise InputValidationError(f"{option} requires geometric_nonlinear_static.")
        source_sha_route = (model.analysis.type, model.analysis.method) in {
            ("harmonic_response", "modal_superposition"),
            ("transient_dynamic", "modal_newmark"),
        }
        if source_sha is not None and not source_sha_route:
            raise InputValidationError(
                "source_sha is accepted only for harmonic_response/modal_superposition "
                "and transient_dynamic/modal_newmark."
            )
        if "uniform_base_acceleration" in model.analysis.parameters and (
            (model.analysis.type, model.analysis.method)
            not in {
                ("harmonic_response", "modal_superposition"),
                ("transient_dynamic", "modal_newmark"),
            }
        ):
            raise InputValidationError(
                "uniform_base_acceleration is supported only by harmonic_response/modal_superposition "
                "and transient_dynamic/modal_newmark."
            )
        has_rotating_disk = any(isinstance(item, RotatingDisk) for item in model.concentrated_masses)
        if model.analysis.type not in {"rotating_modal", "campbell"} and has_rotating_disk:
            raise InputValidationError(
                "RotatingDisk entities are only valid for analysis='rotating_modal' or 'campbell'."
            )
        if model.analysis.type not in {"rotating_modal", "campbell"} and "rotation" in model.analysis.parameters:
            raise InputValidationError("analysis.parameters.rotation is only valid for rotating_modal or campbell.")
        compatibility = preflight_model(model)
        try:
            compatibility.raise_for_error()
        except CompatibilityError as exc:
            if exc.result.reason != "MESH_GEOMETRY_INVALID":
                raise
            legacy_report = MeshValidator().validate(model)
            if legacy_report.errors:
                raise MeshValidationError("Mesh validation failed: " + "; ".join(legacy_report.errors)) from exc
            raise MeshValidationError(exc.result.message) from exc
        if model.analysis.type == "linear_static":
            return LinearStaticSolver().solve(model, telemetry=telemetry)
        if model.analysis.type == "modal":
            return ModalAnalysisSolver().solve(model, telemetry=telemetry)
        if model.analysis.type == "rotating_modal":
            from solveur.core.analyses.rotating_modal import RotatingModalSolver

            return RotatingModalSolver().solve(model)
        if model.analysis.type == "campbell":
            from solveur.core.analyses.campbell import CampbellSolver

            return CampbellSolver().solve(model)
        if model.analysis.type == "nonlinear_static":
            from solveur.core.model import uses_neo

            if uses_neo(model.materials):
                from solveur.core.analyses.neo_hookean import solve_neo

                return solve_neo(model)

            from solveur.io.nonlinear_checkpoint import NpzNonlinearCheckpointStore

            return NonlinearStaticSolver(checkpoint_store=NpzNonlinearCheckpointStore()).solve(model)
        if model.analysis.type == "geometric_nonlinear_static":
            from solveur.core.analyses.geometric_nonlinear import GeometricNonlinearStaticSolver
            from solveur.io.nonlinear_checkpoint import NpzNonlinearCheckpointStore

            return GeometricNonlinearStaticSolver(checkpoint_store=NpzNonlinearCheckpointStore()).solve(model)
        if model.analysis.type == "linear_buckling":
            from solveur.core.analyses.buckling import LinearBucklingSolver

            return LinearBucklingSolver().solve(model)
        if model.analysis.type == "transient_dynamic":
            if model.analysis.method == "modal_newmark":
                from solveur.core.analyses.modal_newmark import ModalNewmarkTransientSolver

                return ModalNewmarkTransientSolver().solve(model, source_sha=source_sha)
            from solveur.io.dynamic_checkpoint import NpzDynamicCheckpointStore

            return NewmarkDynamicSolver(checkpoint_store=NpzDynamicCheckpointStore()).solve(model)
        if model.analysis.type == "harmonic_response":
            if model.analysis.method == "modal_superposition":
                from solveur.core.analyses.reduced_harmonic import ReducedHarmonicResponseSolver

                return ReducedHarmonicResponseSolver().solve(model, source_sha=source_sha)
            if exact_mitc3:
                return HarmonicResponseSolver(experimental_exact_mitc3_guard=True).solve(model)
            return HarmonicResponseSolver().solve(model)
        raise ValueError(f"Unsupported analysis type {model.analysis.type!r}.")
