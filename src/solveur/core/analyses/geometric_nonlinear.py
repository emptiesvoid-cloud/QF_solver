"""Public geometrically nonlinear TET4 static solver."""

from __future__ import annotations

from collections.abc import Callable
from copy import deepcopy
from hashlib import sha256
from pathlib import Path
from time import perf_counter
from zipfile import BadZipFile

import numpy as np

from solveur.contact.solver import assemble_penalty_contact
from solveur.core.dofs import DofManager
from solveur.core.errors import InputValidationError, MeshValidationError
from solveur.core.analyses.geometric_nonlinear_controls import GeometricNonlinearControls
from solveur.core.nonlinear.checkpoint import NonlinearCheckpointSession, NonlinearCheckpointStore
from solveur.core.nonlinear.compensated_transition import (
    EXTENSION_OPTION as EXPERIMENTAL_FIXED_PATH_EXTENSION,
    SCHEMA as COMPENSATED_TRANSITION_SCHEMA,
    restore_transition,
    validate_request,
)
from solveur.core.assembly.geometric import (
    TotalLagrangianHighOrderAssembly,
    build_total_lagrangian_assembly,
)
from solveur.core.nonlinear.iteration import (
    CompositeNonlinearAssembly,
    FloorAwareEvidence,
    NonlinearAssemblyProtocol,
    _line_search_assembly,
    solve_adaptive_full_newton,
    solve_full_newton,
)
from solveur.core.nonlinear.controls import AdaptiveLoadControls
from solveur.core.nonlinear.robustness import (
    NEWTON_EXACT_OPTION,
    NEWTON_EXACT_PROFILE_OPTION,
    NEWTON_EXACT_PROFILE_F36,
    NonlinearRobustnessOptions,
)
from solveur.core.nonlinear.state import NonlinearState
from solveur.core.nonlinear.secant import secant_trial
from solveur.experimental.tet10_update import DisplacementPair, LOW, OPTION
from solveur.core.nonlinear.telemetry import NonlinearTelemetryObserver
from solveur.core.model import FiniteElementModel
from solveur.core.results import SolveResult
from solveur.elements.solid.tet4_total_lagrangian_batch import TotalLagrangianTet4Assembly
from solveur.elements.solid.hex8_total_lagrangian_batch import TotalLagrangianHex8Assembly
from solveur.mesh.validation import MeshValidator

EXPERIMENTAL_PAUSE_AFTER_ACCEPTED_INCREMENTS = "experimental_pause_after_accepted_increments"
EXPERIMENTAL_SECANT_PREDICTOR = "experimental_secant_predictor"

_LEGACY_EXTENSION_FIELDS = {"start_factor", "target_factor", "steps", "checkpoint_sha256"}
_CONTINUED_EXTENSION_FIELDS = {
    "start_step",
    "start_factor",
    "target_factor",
    "steps",
    "step_stride",
    "checkpoint_sha256",
    "predecessor_checkpoint_path",
    "predecessor_checkpoint_sha256",
    "previous_model_signature",
    "previous_extension",
}


def _is_sha256(value: object) -> bool:
    return (
        isinstance(value, str)
        and len(value) == 64
        and all(character in "0123456789abcdef" for character in value)
    )


def _extension_factors(parameters, original_steps):
    request = parameters.get(EXPERIMENTAL_FIXED_PATH_EXTENSION)
    if not isinstance(request, dict) or parameters.get(NEWTON_EXACT_OPTION) is not True:
        raise InputValidationError("Fixed-path extension requires an identified checkpoint on exact-residual Newton.")
    if request.get("schema") == COMPENSATED_TRANSITION_SCHEMA:
        return validate_request(parameters, request, original_steps)
    fields = set(request)
    if fields == _LEGACY_EXTENSION_FIELDS:
        if (
            type(request["start_factor"]) not in (float, int)
            or request["start_factor"] != 1.0
            or type(request["steps"]) is not int
            or not 1 <= request["steps"] <= 6
            or type(request["target_factor"]) not in (float, int)
            or request["target_factor"] != (original_steps + request["steps"]) / original_steps
        ):
            raise InputValidationError("Terminal extension requires its original start and 1–6 fixed increments.")
        target_steps = list(range(original_steps + 1, original_steps + request["steps"] + 1))
    elif fields == _CONTINUED_EXTENSION_FIELDS:
        predecessor = request["previous_extension"]
        start_step = request["start_step"]
        stride = request["step_stride"]
        steps = request["steps"]
        if (
            type(start_step) is not int
            or start_step != original_steps + 6
            or type(stride) is not int
            or stride != 2
            or type(steps) is not int
            or steps != 6
            or type(request["start_factor"]) not in (float, int)
            or type(request["target_factor"]) not in (float, int)
            or request["start_factor"] != start_step / original_steps
            or request["target_factor"] != (start_step + stride * steps) / original_steps
            or not isinstance(predecessor, dict)
            or set(predecessor) != _LEGACY_EXTENSION_FIELDS
            or type(predecessor["start_factor"]) not in (float, int)
            or predecessor["start_factor"] != 1.0
            or type(predecessor["steps"]) is not int
            or predecessor["steps"] != 6
            or type(predecessor["target_factor"]) not in (float, int)
            or predecessor["target_factor"] != (original_steps + 6) / original_steps
            or not _is_sha256(predecessor["checkpoint_sha256"])
            or not isinstance(request["previous_model_signature"], str)
            or len(request["previous_model_signature"]) != 64
            or any(c not in "0123456789abcdef" for c in request["previous_model_signature"])
            or not isinstance(request["predecessor_checkpoint_path"], str)
            or not isinstance(request["predecessor_checkpoint_sha256"], str)
            or len(request["predecessor_checkpoint_sha256"]) != 64
        ):
            raise InputValidationError("Continued extension must identify the accepted 198/192 state and its 2/192 steps.")
        target_steps = [start_step + stride * step for step in range(1, steps + 1)]
    else:
        raise InputValidationError("Fixed-path extension request has an unsupported schema.")
    for field in ("checkpoint_sha256", "predecessor_checkpoint_sha256"):
        value = request.get(field)
        if field in request and not _is_sha256(value):
            raise InputValidationError(f"Fixed-path extension {field} must be a lowercase SHA-256 digest.")
    previous_digest = request.get("previous_extension", {}).get("checkpoint_sha256")
    if "previous_extension" in request and not _is_sha256(previous_digest):
        raise InputValidationError("Previous extension checkpoint digest must be a lowercase SHA-256 value.")
    if (
        not isinstance(parameters.get("restart_from"), str)
        or not isinstance(parameters.get("checkpoint_path"), str)
        or parameters.get("checkpoint_interval") != 1
        or parameters.get("checkpoint_keep_steps") is not True
    ):
        raise InputValidationError("Fixed-path extension requires restart_from and per-step checkpoint capture.")
    source = Path(parameters["restart_from"])
    output = Path(parameters["checkpoint_path"])
    if output.resolve() == source.resolve() or source.resolve().parent == output.resolve().parent:
        raise InputValidationError("Fixed-path extension checkpoint output must use a separate directory.")
    return target_steps


def _restore_extension(model, checkpoint_store, checkpoint_settings, initial, original_steps, fixed):
    source = Path(checkpoint_settings.restart_from)
    request = model.analysis.parameters[EXPERIMENTAL_FIXED_PATH_EXTENSION]
    expected = request["checkpoint_sha256"]

    def verify_source():
        try:
            actual = sha256(source.read_bytes()).hexdigest()
        except OSError as error:
            raise InputValidationError("Fixed-path extension checkpoint is unavailable.") from error
        if actual != expected:
            raise InputValidationError("Fixed-path extension checkpoint digest mismatch.")

    verify_source()
    previous_model = deepcopy(model)
    continued = set(request) == _CONTINUED_EXTENSION_FIELDS
    if continued:
        previous_model.analysis.parameters[EXPERIMENTAL_FIXED_PATH_EXTENSION] = dict(request["previous_extension"])
        previous_model.analysis.parameters.pop(EXPERIMENTAL_SECANT_PREDICTOR, None)
        prior_steps = original_steps + request["previous_extension"]["steps"]
        expected_step = request["start_step"]
        expected_signature = request["previous_model_signature"]
    else:
        previous_model.analysis.parameters.pop(EXPERIMENTAL_FIXED_PATH_EXTENSION)
        prior_steps = original_steps
        expected_step = original_steps
        expected_signature = None
    previous_session = NonlinearCheckpointSession.create(previous_model, prior_steps, checkpoint_store)
    try:
        state = previous_session.restore_state(
            initial,
            load_factors=[step / original_steps for step in range(1, prior_steps + 1)],
        )
    except BadZipFile as error:
        raise InputValidationError("Fixed-path extension checkpoint is corrupted.") from error
    verify_source()
    if (
        previous_session.restart_step != expected_step
        or state.load_factor != expected_step / original_steps
        or (expected_signature is not None and previous_session.persisted_signature != expected_signature)
    ):
        raise InputValidationError("Fixed-path extension checkpoint is not the identified accepted source state.")

    predecessor_state = None
    if continued:
        predecessor = Path(request["predecessor_checkpoint_path"])
        try:
            predecessor_digest = sha256(predecessor.read_bytes()).hexdigest()
        except OSError as error:
            raise InputValidationError("Secant predecessor checkpoint is unavailable.") from error
        if predecessor_digest != request["predecessor_checkpoint_sha256"]:
            raise InputValidationError("Secant predecessor checkpoint digest mismatch.")
        predecessor_checkpoint = checkpoint_store.load(
            predecessor, model=previous_model, expected_dofs=int(initial.displacement.size)
        )
        try:
            predecessor_digest_after_load = sha256(predecessor.read_bytes()).hexdigest()
        except OSError as error:
            raise InputValidationError("Secant predecessor checkpoint became unavailable during validation.") from error
        if predecessor_digest_after_load != request["predecessor_checkpoint_sha256"]:
            raise InputValidationError("Secant predecessor checkpoint changed during validation.")
        if (
            predecessor_checkpoint.completed_step != expected_step - 1
            or predecessor_checkpoint.load_factor != (expected_step - 1) / original_steps
            or predecessor_checkpoint.model_signature != previous_session.persisted_signature
        ):
            raise InputValidationError("Secant predecessor does not belong to the accepted checkpoint path.")
        predecessor_state = predecessor_checkpoint.accepted_state
        fixed_values = np.asarray(fixed, dtype=np.int64)
        if (
            not np.array_equal(state.displacement[fixed_values], initial.displacement[fixed_values])
            or not np.array_equal(predecessor_state.displacement[fixed_values], initial.displacement[fixed_values])
            or state.material_state
            or predecessor_state.material_state
            or state.contact_state
            or predecessor_state.contact_state
        ):
            raise InputValidationError("Secant checkpoints contain unsupported material, contact, or fixed-DOF state.")
    return state, predecessor_state


class GeometricNonlinearStaticSolver:
    """Solve a bounded TET4 Saint-Venant-Kirchhoff dead-load problem."""

    def __init__(self, checkpoint_store: NonlinearCheckpointStore | None = None) -> None:
        self.checkpoint_store = checkpoint_store

    def solve(self, model: FiniteElementModel) -> SolveResult:
        self._validate_scope(model)
        parameters = model.analysis.parameters
        if parameters.get(NEWTON_EXACT_OPTION, False) is not False or NEWTON_EXACT_PROFILE_OPTION in parameters:
            if (
                parameters.get(NEWTON_EXACT_OPTION) is not True
                or any(element.type != "TET10" for element in model.elements)
                or model.contacts
                or parameters.get("adaptive_load_steps", False)
                or model.analysis.method != "newton_raphson"
                or str(parameters.get("backend", "auto")).lower() not in {"auto", "scipy"}
                or parameters.get("prefer_petsc", False)
                or parameters.get("experimental_direct_refinement_steps", 0) != 0
            ):
                raise InputValidationError(f"{NEWTON_EXACT_OPTION} requires fixed-step TET10 geometric Newton, without contact and with SciPy.")
            try:
                NonlinearRobustnessOptions.from_parameters(parameters)
                if (
                    parameters.get(NEWTON_EXACT_PROFILE_OPTION) == NEWTON_EXACT_PROFILE_F36
                    and parameters.get("tet10_nonlinear_quadrature", "hammer4") != "hammer4"
                ):
                    raise InputValidationError("The f36_hammer4 exact profile requires Hammer4 quadrature.")
            except ValueError as error:
                raise InputValidationError(str(error)) from error
        compensated = parameters.get(OPTION, False)
        if type(compensated) is not bool or compensated and (
            any(element.type != "TET10" for element in model.elements)
            or model.contacts
            or parameters.get("adaptive_load_steps", False)
            or model.analysis.method != "newton_raphson"
        ):
            raise InputValidationError(f"{OPTION} requires stateless fixed-step TET10 Newton.")
        report = MeshValidator().validate(model)
        if report.status == "FAIL":
            raise MeshValidationError("; ".join(report.errors))
        controls = GeometricNonlinearControls(load_increments=int(parameters.get("load_increments", 10)))
        extension = EXPERIMENTAL_FIXED_PATH_EXTENSION in parameters
        extension_steps = _extension_factors(parameters, controls.load_increments) if extension else None
        secant_option_present = EXPERIMENTAL_SECANT_PREDICTOR in parameters
        secant_enabled = parameters.get(EXPERIMENTAL_SECANT_PREDICTOR, False)
        if secant_option_present and type(secant_enabled) is not bool:
            raise InputValidationError(f"{EXPERIMENTAL_SECANT_PREDICTOR} must be an explicit boolean.")
        extension_request = parameters[EXPERIMENTAL_FIXED_PATH_EXTENSION] if extension else {}
        compensated_transition = extension_request.get("schema") == COMPENSATED_TRANSITION_SCHEMA
        continued_extension = compensated_transition or set(extension_request) == _CONTINUED_EXTENSION_FIELDS
        if secant_enabled and (
            not continued_extension
            or parameters.get(NEWTON_EXACT_OPTION) is not True
            or any(element.type != "TET10" for element in model.elements)
            or model.contacts
            or parameters.get("adaptive_load_steps", False)
        ):
            raise InputValidationError(
                f"{EXPERIMENTAL_SECANT_PREDICTOR} requires the identified stateless, fixed-step TET10 extension."
            )
        planned_segment_steps = parameters.get(EXPERIMENTAL_PAUSE_AFTER_ACCEPTED_INCREMENTS)
        if EXPERIMENTAL_PAUSE_AFTER_ACCEPTED_INCREMENTS in parameters:
            if (
                type(planned_segment_steps) is not int
                or planned_segment_steps < 1
                or parameters.get(NEWTON_EXACT_OPTION) is not True
                or any(element.type != "TET10" for element in model.elements)
                or parameters.get("adaptive_load_steps", False)
            ):
                raise InputValidationError(
                    f"{EXPERIMENTAL_PAUSE_AFTER_ACCEPTED_INCREMENTS} requires a positive integer "
                    "on the experimental fixed-step TET10 exact-residual route."
                )
        tolerance = float(parameters.get("tolerance", 1.0e-9))
        max_iterations = int(parameters.get("max_iterations", 30))
        if not 0.0 < tolerance < 1.0:
            raise InputValidationError("geometric nonlinear tolerance must be in (0, 1).")
        if max_iterations < 2:
            raise InputValidationError("geometric nonlinear max_iterations must be at least 2.")
        dofs = model.dof_manager()
        connectivity = np.asarray([element.nodes for element in model.elements], dtype=int)
        geometric_assembly = build_total_lagrangian_assembly(model)
        contact_assembly = _PenaltyContactAssembly(model, dofs) if model.contacts else None
        assembly: NonlinearAssemblyProtocol = (
            CompositeNonlinearAssembly((geometric_assembly, contact_assembly))
            if contact_assembly is not None
            else geometric_assembly
        )
        external: np.ndarray = np.zeros(assembly.ndof, dtype=float)
        for load in model.loads:
            external[dofs.index(load.node, load.dof)] += load.value
        fixed = np.unique(
            [dofs.index(condition.node, name) for condition in model.fixed_dofs for name in condition.dofs]
        )
        adaptive_controls = (
            AdaptiveLoadControls.from_parameters(
                parameters,
                load_steps=controls.load_increments,
                max_iterations=max_iterations,
            )
            if bool(parameters.get("adaptive_load_steps", False))
            else None
        )
        checkpoint_session = NonlinearCheckpointSession.create(
            model,
            extension_steps[-1] if extension_steps else controls.load_increments,
            self.checkpoint_store,
        )
        initial = NonlinearState(
            displacement=np.zeros(dofs.ndof, dtype=float),
            continuation_state={"accepted_step": 0} if adaptive_controls is not None else {},
        )
        if compensated:
            initial.continuation_state = {LOW: np.zeros(dofs.ndof)}
        if compensated_transition:
            restored, secant_previous = restore_transition(
                model, checkpoint_session, initial, controls.load_increments, fixed
            )
            checkpoint_session.restart_step = extension_request["start_step"]
        elif extension_steps:
            restored, secant_previous = _restore_extension(
                model, self.checkpoint_store, checkpoint_session.settings, initial, controls.load_increments, fixed
            )
            checkpoint_session.restart_step = (
                parameters[EXPERIMENTAL_FIXED_PATH_EXTENSION]["start_step"]
                if continued_extension
                else controls.load_increments
            )
        else:
            secant_previous = None
            restored = checkpoint_session.restore_state(
                initial,
                load_factors=(
                    [step / controls.load_increments for step in range(1, controls.load_increments + 1)]
                    if adaptive_controls is None
                    else None
                ),
                allow_variable_step_count=adaptive_controls is not None,
            )
        if compensated:
            for state in (restored, secant_previous):
                if state is None:
                    continue
                try:
                    pair = DisplacementPair.from_state(state)
                except ValueError as error:
                    raise InputValidationError(str(error)) from error
                if np.any(pair.high[fixed]) or np.any(pair.low[fixed]):
                    raise InputValidationError("Restored displacement violates the fixed DOFs.")
        elif LOW in restored.continuation_state:
            raise InputValidationError("Restored checkpoint requires compensated Newton.")
        if planned_segment_steps is not None and not extension:
            if (
                checkpoint_session.settings.path is None
                or checkpoint_session.settings.interval != 1
                or not checkpoint_session.settings.keep_steps
            ):
                raise InputValidationError(
                    f"{EXPERIMENTAL_PAUSE_AFTER_ACCEPTED_INCREMENTS} requires checkpoint_path, "
                    "checkpoint_interval=1 and checkpoint_keep_steps=true."
                )
            remaining_steps = controls.load_increments - checkpoint_session.restart_step
            if planned_segment_steps > remaining_steps:
                raise InputValidationError(
                    f"{EXPERIMENTAL_PAUSE_AFTER_ACCEPTED_INCREMENTS} exceeds the remaining fixed load path."
                )

        global_start_step = checkpoint_session.restart_step
        if extension_steps:
            target_steps = extension_steps
        else:
            end_step = controls.load_increments if planned_segment_steps is None else global_start_step + planned_segment_steps
            target_steps = range(global_start_step + 1, end_step + 1)
        selected_target_factors = [step / controls.load_increments for step in target_steps]
        global_end_step = extension_steps[-1] if extension_steps else global_start_step + len(selected_target_factors)
        full_path_end_step = (
            extension_request["campaign_target_step"] if compensated_transition else controls.load_increments
        )
        planned_pause = (
            (not extension or compensated_transition)
            and planned_segment_steps is not None
            and global_end_step < full_path_end_step
        )

        secant_history = (
            {"previous": secant_previous.detached_copy(), "accepted": restored.detached_copy()}
            if secant_enabled and secant_previous is not None
            else None
        )
        secant_records: list[dict[str, float | int]] = []

        def initialize_secant_trial(accepted_state: NonlinearState, local_step: int, target_factor: float):
            if secant_history is None:
                return accepted_state
            expected = secant_history["accepted"]
            matching_continuation = (
                np.array_equal(accepted_state.continuation_state[LOW], expected.continuation_state[LOW])
                if compensated
                else accepted_state.continuation_state == expected.continuation_state
            )
            if (
                accepted_state.load_factor != expected.load_factor
                or not np.array_equal(accepted_state.displacement, expected.displacement)
                or accepted_state.material_state != expected.material_state
                or accepted_state.contact_state != expected.contact_state
                or not matching_continuation
            ):
                raise InputValidationError("Secant accepted-state identity changed during the fixed path.")
            started = perf_counter()
            trial, ratio = secant_trial(
                secant_history["previous"], accepted_state, target_factor, fixed
            )
            secant_records.append(
                {
                    "step": local_step,
                    "target_factor": target_factor,
                    "ratio": ratio,
                    "prediction_seconds": perf_counter() - started,
                    "trial_displacement_norm": float(np.linalg.norm(trial.displacement)),
                }
            )
            return trial

        def save_fixed(local_step: int, state: NonlinearState) -> None:
            global_step = extension_steps[local_step - 1] if extension_steps else checkpoint_session.restart_step + local_step
            accepted_metadata = dict(state.accepted_increment_metadata)
            accepted_metadata.update(
                {
                    "step": global_step,
                    "load_control": "geometric_fixed",
                }
            )
            state.accepted_increment_metadata = accepted_metadata
            checkpoint_session.save_state(
                global_step,
                state,
                final=global_step == checkpoint_session.total_steps,
                migration_metadata={
                    "continuation_kind": "geometric_fixed_path_extension" if extension else "geometric_fixed_load_control",
                },
            )
            if secant_history is not None:
                secant_history["previous"] = secant_history["accepted"]
                secant_history["accepted"] = state.detached_copy()

        def save_adaptive(step: int, state: NonlinearState) -> None:
            checkpoint_session.save_state(
                step,
                state,
                final=state.load_factor >= 1.0 - 1.0e-12,
                migration_metadata={"continuation_kind": "geometric_adaptive_load_control"},
            )

        robustness_options = NonlinearRobustnessOptions.from_parameters(parameters)
        displacement, diagnostics = _newton_dead_load(
            assembly,
            external,
            fixed,
            increments=controls.load_increments,
            tolerance=tolerance,
            max_iterations=max_iterations,
            determinant_assembly=geometric_assembly,
            adaptive_controls=adaptive_controls,
            robustness_options=robustness_options,
            initial_state=restored,
            target_load_factors=selected_target_factors if adaptive_controls is None else None,
            accepted_state_callback=save_adaptive if adaptive_controls is not None else save_fixed,
            trial_state_initializer=initialize_secant_trial if secant_enabled else None,
        )
        if secant_enabled:
            diagnostics[EXPERIMENTAL_SECANT_PREDICTOR] = {
                "enabled": True,
                "initial_state_source": "two_verified_accepted_checkpoints",
                "predictions": secant_records,
                "total_prediction_seconds": float(sum(item["prediction_seconds"] for item in secant_records)),
            }
        states = geometric_assembly.element_states(displacement)
        element_results = [
            {
                "index": index,
                "type": f"{model.elements[index].type}_TOTAL_LAGRANGIAN",
                "det_f": float(states["det_f"][index]),
                "green_lagrange_strain": states["green_lagrange_strain"][index].tolist(),
                "second_piola_stress": states["second_piola_stress"][index].tolist(),
                "cauchy_stress": states["cauchy_stress"][index].tolist(),
                "strain_energy_density": float(states["strain_energy_density"][index]),
            }
            for index in range(connectivity.shape[0])
        ]
        diagnostics.update(
            {
                "load_increments": controls.load_increments,
                "adaptive_load_steps": adaptive_controls is not None,
                "restart_step": checkpoint_session.restart_step,
                "history_is_partial": checkpoint_session.restart_step > 0 or planned_pause,
                "checkpoint_path": checkpoint_session.settings.path,
                "checkpoint_files": checkpoint_session.files,
                "strain_energy": geometric_assembly.strain_energy(displacement),
                "minimum_det_f": float(np.min(states["det_f"])),
                "scope": (
                    {
                        "TET4": "tet4-total-lagrangian-structural-v2",
                        "TET10": "tet10-total-lagrangian-structural-research",
                        "HEX8": "hex8-total-lagrangian-structural-v1",
                        "HEX20": "hex20-total-lagrangian-structural-research",
                    }[next(iter({element.type for element in model.elements}))]
                ),
                "maturity": "research",
            }
        )
        if planned_segment_steps is not None or extension:
            diagnostics.update(
                {
                    "planned_segment_steps": len(extension_steps) if extension_steps else planned_segment_steps,
                    "segment_start_step": global_start_step,
                    "segment_end_step": global_end_step,
                    "segment_start_load_factor": restored.load_factor,
                    "segment_end_load_factor": global_end_step / controls.load_increments,
                    "target_load_factor": 1.0,
                    "segment_converged": True,
                    "converged": not planned_pause,
                    "continuation_status": "PAUSED" if planned_pause else "CONVERGED",
                }
            )
        if extension_steps:
            diagnostics["target_load_factor"] = (
                full_path_end_step / controls.load_increments
                if compensated_transition else selected_target_factors[-1]
            )
            if compensated_transition:
                diagnostics["segment_target_load_factor"] = selected_target_factors[-1]
            diagnostics["fixed_path_extension"] = dict(extension_request)
        assembly_diagnostics = getattr(geometric_assembly, "assembly_diagnostics", None)
        if callable(assembly_diagnostics):
            diagnostics["sparse_assembly"] = assembly_diagnostics()
        if contact_assembly is not None:
            diagnostics["contact"] = dict(contact_assembly.last_details)
        if compensated:
            diagnostics[LOW] = displacement.low.tolist()
            displacement = displacement.high
        return SolveResult(
            status="PAUSED" if planned_pause else "success",
            displacements=displacement,
            dofs=dofs,
            mesh_report=report,
            node_count=model.node_count,
            element_count=len(model.elements),
            analysis="geometric_nonlinear_static",
            method="newton_raphson",
            message=(
                f"Planned pause after accepted increment {global_end_step}/{full_path_end_step}; "
                f"load factor {global_end_step / controls.load_increments:.17g}."
                if planned_pause
                else "Total-Lagrangian dead-load equilibrium converged."
            ),
            solver=diagnostics,
            element_results=element_results,
        )

    @staticmethod
    def _validate_scope(model: FiniteElementModel) -> None:
        if model.springs:
            raise InputValidationError("geometric_nonlinear_static does not support discrete springs.")
        families = {element.type for element in model.elements}
        if not families or not families <= {"TET4", "TET10", "HEX8", "HEX20"}:
            raise InputValidationError("geometric_nonlinear_static supports TET4, TET10, HEX8 and HEX20.")
        if len(families) != 1:
            raise InputValidationError("geometric_nonlinear_static currently requires one homogeneous element family.")
        material_names = {element.material for element in model.elements}
        if len(material_names) != 1:
            raise InputValidationError("geometric_nonlinear_static currently requires one homogeneous material.")
        material = model.materials[next(iter(material_names))]
        if str(material.get("type", "")) != "isotropic_3d":
            raise InputValidationError("geometric_nonlinear_static requires material type 'isotropic_3d'.")
        if model.distributed_loads:
            raise InputValidationError("geometric_nonlinear_static currently accepts nodal dead loads only.")
        if model.contacts:
            if str(model.analysis.parameters.get("contact_mode", "")).lower() != "penalty":
                raise InputValidationError(
                    "geometric_nonlinear_static contact requires explicit contact_mode='penalty'."
                )
            if any(contact.friction_coefficient > 0.0 for contact in model.contacts):
                raise InputValidationError("geometric_nonlinear_static currently supports frictionless contact only.")


class _PenaltyContactAssembly:
    """Adapt the existing sparse penalty contribution to the geometric driver."""

    def __init__(self, model: FiniteElementModel, dofs: DofManager) -> None:
        self.model = model
        self.dofs = dofs
        self.ndof = dofs.ndof
        self.last_details: dict[str, object] = {}

    def assemble(self, displacement: np.ndarray, *, tangent_required: bool = True) -> tuple[np.ndarray, object | None]:
        internal, tangent, details = assemble_penalty_contact(
            self.model,
            self.dofs,
            displacement,
            penalty=float(self.model.analysis.parameters.get("contact_penalty", 1.0e6)),
        )
        self.last_details = details
        return internal, tangent if tangent_required else None

    def diagnostics_snapshot(self) -> dict[str, object]:
        """Expose the latest penalty state for passive Newton line-search audit."""

        if not self.last_details:
            return {}
        active = self.last_details.get("active_contacts", [])
        gaps = self.last_details.get("gaps", [])
        weights = self.last_details.get("penalty_integration_weights", [])
        effective = self.last_details.get("effective_penalties", [])
        active_values = [int(value) for value in active] if isinstance(active, list) else []
        gap_values = [float(value) for value in gaps] if isinstance(gaps, list) else []
        weight_values = [float(value) for value in weights] if isinstance(weights, list) else []
        effective_values = [float(value) for value in effective] if isinstance(effective, list) else []
        finite_gaps = [value for value in gap_values if np.isfinite(value)]
        negative_gaps = [value for value in finite_gaps if value < 0.0]
        return {
            "search_mode": self.last_details.get("search_mode"),
            "finite_sliding": self.last_details.get("finite_sliding", False),
            "penalty": self.last_details.get("penalty"),
            "penalty_integration": self.last_details.get("penalty_integration"),
            "slave_node_count": self.last_details.get("slave_node_count", len(gap_values)),
            "gap_count": len(gap_values),
            "negative_gap_count": len(negative_gaps),
            "minimum_gap": min(finite_gaps) if finite_gaps else None,
            "maximum_gap": max(finite_gaps) if finite_gaps else None,
            "maximum_penetration": self.last_details.get("maximum_penetration", 0.0),
            "contact_force_norm": self.last_details.get("contact_force_norm", 0.0),
            "tangent_nnz": self.last_details.get("tangent_nnz", 0),
            "active_count": len(active_values),
            "active_contacts_preview": active_values[:16],
            "active_contacts_truncated": len(active_values) > 16,
            "weight_sum": float(sum(weight_values)),
            "effective_penalty_min": min(effective_values) if effective_values else None,
            "effective_penalty_max": max(effective_values) if effective_values else None,
            "effective_penalty_sum": float(sum(effective_values)),
        }

    def line_search_activation_factors(self, displacement: np.ndarray, direction: np.ndarray) -> tuple[float, ...]:
        """Predict fixed-search gap-zero events along a Newton correction."""

        if str(self.model.analysis.parameters.get("contact_search_mode", "initial")).lower() != "initial":
            return ()
        penalty = float(self.model.analysis.parameters.get("contact_penalty", 1.0e6))
        _, _, base = assemble_penalty_contact(self.model, self.dofs, displacement, penalty=penalty)
        _, _, endpoint = assemble_penalty_contact(self.model, self.dofs, displacement + direction, penalty=penalty)
        base_gaps = base.get("gaps", [])
        endpoint_gaps = endpoint.get("gaps", [])
        if not isinstance(base_gaps, list) or not isinstance(endpoint_gaps, list):
            return ()
        if len(base_gaps) != len(endpoint_gaps):
            return ()
        factors: list[float] = []
        for start, finish in zip(base_gaps, endpoint_gaps, strict=True):
            start_gap = float(start)
            finish_gap = float(finish)
            if start_gap >= 0.0 and finish_gap < 0.0:
                factor = start_gap / (start_gap - finish_gap)
                if np.isfinite(factor) and 0.0 < factor < 1.0:
                    factors.append(factor)
        return tuple(factors)


def _newton_dead_load(
    assembly: NonlinearAssemblyProtocol,
    external: np.ndarray,
    fixed: np.ndarray,
    *,
    increments: int,
    tolerance: float,
    max_iterations: int,
    determinant_assembly: TotalLagrangianTet4Assembly
    | TotalLagrangianHex8Assembly
    | TotalLagrangianHighOrderAssembly
    | None = None,
    adaptive_controls: AdaptiveLoadControls | None = None,
    robustness_options: NonlinearRobustnessOptions | None = None,
    initial_state: NonlinearState | None = None,
    target_load_factors: list[float] | None = None,
    accepted_state_callback: Callable[[int, NonlinearState], None] | None = None,
    trial_state_initializer: Callable[[NonlinearState, int, float], NonlinearState] | None = None,
    telemetry_observer: NonlinearTelemetryObserver | None = None,
    floor_aware_evidence: FloorAwareEvidence | None = None,
) -> tuple[np.ndarray | DisplacementPair, dict[str, object]]:
    if fixed.size == 0:
        raise MeshValidationError("geometric_nonlinear_static requires constrained dofs.")
    if adaptive_controls is None:
        displacement, diagnostics = solve_full_newton(
            assembly,
            external,
            fixed,
            increments=increments,
            tolerance=tolerance,
            max_iterations=max_iterations,
            robustness_options=robustness_options,
            initial_state=initial_state,
            target_load_factors=target_load_factors,
            accepted_state_callback=accepted_state_callback,
            trial_state_initializer=trial_state_initializer,
            telemetry_observer=telemetry_observer,
            floor_aware_evidence=floor_aware_evidence,
        )
    else:
        displacement, diagnostics = solve_adaptive_full_newton(
            assembly,
            external,
            fixed,
            increments=increments,
            tolerance=tolerance,
            max_iterations=max_iterations,
            controls=adaptive_controls,
            robustness_options=robustness_options,
            initial_state=initial_state,
            accepted_state_callback=accepted_state_callback,
            floor_aware_evidence=floor_aware_evidence,
        )
    determinant_source: object = determinant_assembly or assembly
    deformation_determinants = getattr(determinant_source, "deformation_determinants", None)
    increment_items = diagnostics.get("increments")
    if callable(deformation_determinants) and isinstance(increment_items, list):
        minimum_det_f = float(np.min(deformation_determinants(displacement)))
        for item in increment_items:
            if isinstance(item, dict):
                item["minimum_det_f"] = minimum_det_f
    return displacement, diagnostics


def _line_search(
    assembly: TotalLagrangianTet4Assembly | TotalLagrangianHex8Assembly | TotalLagrangianHighOrderAssembly,
    displacement: np.ndarray,
    free: np.ndarray,
    correction: np.ndarray,
    target: np.ndarray,
    residual_norm: float,
) -> np.ndarray:
    """Compatibility wrapper for the shared Newton line-search contract."""
    return _line_search_assembly(assembly, displacement, free, correction, target, residual_norm)
