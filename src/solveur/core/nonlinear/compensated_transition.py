"""Verify an explicit pair of accepted checkpoints for a new TET10 segment."""

from __future__ import annotations

from copy import deepcopy
from hashlib import sha256
from pathlib import Path

import numpy as np

from solveur.core.errors import InputValidationError
from solveur.core.nonlinear.checkpoint import NonlinearCheckpointSession, model_signature_v2
from solveur.core.nonlinear.state import NonlinearState
from solveur.experimental.tet10_update import DisplacementPair, LOW, OPTION


EXTENSION_OPTION = "experimental_fixed_path_extension"
SCHEMA = "qf-tet10-compensated-transition/v1"
_FIELDS = {
    "schema", "predecessor_step", "start_step", "target_step", "campaign_target_step",
    "checkpoint_sha256", "predecessor_checkpoint_sha256", "predecessor_checkpoint_path",
    "source_model", "predecessor_model", "allow_binary64_promotion",
}


def _is_digest(value):
    return isinstance(value, str) and len(value) == 64 and all(char in "0123456789abcdef" for char in value)


def validate_request(parameters, request, denominator):
    """Validate a one-increment segment on the declared absolute load grid."""
    if set(request) != _FIELDS:
        raise InputValidationError("Invalid compensated TET10 transition fields.")
    if (
        parameters.get(OPTION) is not True
        or parameters.get("experimental_secant_predictor") is not True
        or type(parameters.get("load_increments")) is not int
        or denominator < 1
        or type(request["allow_binary64_promotion"]) is not bool
    ):
        raise InputValidationError("Compensated transition requires explicit high/low, secant and an integer load grid.")
    steps = [request[key] for key in ("predecessor_step", "start_step", "target_step", "campaign_target_step")]
    if not all(type(step) is int for step in steps) or not 0 <= steps[0] < steps[1] < steps[2] <= steps[3]:
        raise InputValidationError("Invalid compensated TET10 transition step sequence.")
    try:
        previous, start, target, final = (step / denominator for step in steps)
    except OverflowError as error:
        raise InputValidationError("Compensated TET10 load factor is not representable.") from error
    if not 0 <= previous < start < target <= final or (steps[2] < steps[3] and target == final):
        raise InputValidationError("Compensated TET10 load factors must be distinct.")
    for key in ("source_model", "predecessor_model"):
        source = request[key]
        if (
            not isinstance(source, dict) or set(source) != {"path", "sha256"}
            or not isinstance(source["path"], str) or not source["path"].strip()
            or not _is_digest(source["sha256"])
        ):
            raise InputValidationError("Invalid TET10 transition model reference.")
    if (
        not _is_digest(request["checkpoint_sha256"])
        or not _is_digest(request["predecessor_checkpoint_sha256"])
        or not isinstance(request["predecessor_checkpoint_path"], str)
        or not request["predecessor_checkpoint_path"].strip()
        or type(parameters.get("experimental_pause_after_accepted_increments")) is not int
        or parameters["experimental_pause_after_accepted_increments"] != 1
    ):
        raise InputValidationError("Compensated transition requires two identified checkpoints and a one-increment stop.")
    return [request["target_step"]]


def _reference_signature(model):
    reference = deepcopy(model)
    parameters = reference.analysis.parameters
    for key in (
        EXTENSION_OPTION, OPTION, "experimental_pause_after_accepted_increments",
        "experimental_secant_predictor", "experimental_newton_exact_residual_max_checks",
    ):
        parameters.pop(key, None)
    return model_signature_v2(reference)


def _verify_file(path, digest):
    if sha256(path.read_bytes()).hexdigest() != digest:
        raise InputValidationError("TET10 transition file digest mismatch.")


def restore_transition(
    model, session: NonlinearCheckpointSession, initial: NonlinearState, denominator: int, fixed: np.ndarray,
) -> tuple[NonlinearState, NonlinearState]:
    """Restore both checkpoints against their original models and the new load path."""
    from solveur.io.json_reader import JsonModelReader

    settings = session.settings
    store = session.store
    if (
        store is None or settings.path is None or settings.restart_from is None
        or settings.interval != 1 or not settings.keep_steps
    ):
        raise InputValidationError("Compensated transition requires separate restart and retained checkpoint output.")
    request = model.analysis.parameters[EXTENSION_OPTION]
    reference = _reference_signature(model)
    output = Path(settings.path).resolve().parent
    sources = (
        (request["start_step"], settings.restart_from, request["checkpoint_sha256"], request["source_model"]),
        (request["predecessor_step"], request["predecessor_checkpoint_path"],
         request["predecessor_checkpoint_sha256"], request["predecessor_model"]),
    )
    states = []
    for step, file, digest, source_model in sources:
        checkpoint_path = Path(file)
        model_path = Path(source_model["path"])
        try:
            if output in {checkpoint_path.resolve().parent, model_path.resolve().parent}:
                raise InputValidationError("TET10 transition checkpoint output must use a separate directory.")
            _verify_file(checkpoint_path, digest)
            _verify_file(model_path, source_model["sha256"])
            source = JsonModelReader().read(model_path)
            if _reference_signature(source) != reference:
                raise InputValidationError("TET10 transition physical model, loading or solver settings changed.")
            checkpoint = store.load(checkpoint_path, model=source, expected_dofs=initial.displacement.size)
            _verify_file(checkpoint_path, digest)
            _verify_file(model_path, source_model["sha256"])
        except OSError as error:
            raise InputValidationError("Cannot read a TET10 transition model or checkpoint.") from error
        state = checkpoint.accepted_state.detached_copy()
        if (
            checkpoint.completed_step != step
            or state.load_factor != step / denominator
            or checkpoint.migration_metadata.get("identity_status") != "VERIFIED"
            or state.accepted_increment_metadata.get("__qf_checkpoint_acceptance_status") != "ACCEPTED"
        ):
            raise InputValidationError("TET10 transition requires an identified accepted checkpoint at the declared load.")
        if request["allow_binary64_promotion"] and not state.continuation_state:
            state.continuation_state = {LOW: np.zeros_like(state.displacement)}
        try:
            pair = DisplacementPair.from_state(state)
        except ValueError as error:
            raise InputValidationError(str(error)) from error
        if np.any(pair.high[fixed]) or np.any(pair.low[fixed]):
            raise InputValidationError("TET10 transition checkpoint violates fixed DOFs.")
        states.append(state)
    return states[0], states[1]
