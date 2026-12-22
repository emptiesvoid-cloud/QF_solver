"""Experimental residual evaluation for one frozen MITC4 modal witness."""

from __future__ import annotations

import hashlib
import json

from solveur.core.analyses.bounded_modal_exact import (
    ResidualLimits,
    WitnessValidation,
    evaluate_bounded,
)
from solveur.core.errors import InputValidationError


OPTION = "experimental_exact_mitc4_modal_guard"
SCOPE = "MITC4-MODAL-030-16x4-REFINE1"
MODEL_SHA256 = "9d253f9ff5e59fc1e93914763783966ae85edced5b7c7f93b379451fd00f3ccc"
OPERATOR_SHA256 = (
    "c806e1020234cbb83e44ddebd59f20bce7d87b1353cd80b67f0768ab90724dab",
    "b315b195bfbd699366ca3a2823226aa2b08594b29fce8baef9a79e96e24bd266",
)
TOLERANCE = 1e-8
MAX_DIMENSION = 400
MAX_PAIRS = 4
MAX_TERMS = 36_000
MAX_OPERATIONS = 320_000
MAX_BITS = 1024
MAX_SECONDS = 2.0
MAX_ESTIMATED_BYTES = 24 * 1024**2

LIMITS = ResidualLimits(
    SCOPE, TOLERANCE, MAX_DIMENSION, MAX_PAIRS, MAX_TERMS, MAX_OPERATIONS,
    MAX_BITS, MAX_SECONDS, MAX_ESTIMATED_BYTES, row_work=8,
)


def witness_requested(model):
    """Validate opt-in and match all serialized input fields before assembly."""
    setting = model.analysis.parameters.get(OPTION, False)
    if type(setting) is not bool:
        raise InputValidationError(f"{OPTION} must be a boolean.")
    if not setting:
        return False
    if model.node_count != 85 or len(model.elements) != 64:
        raise InputValidationError(f"{OPTION} requires the frozen {SCOPE} model.")
    from solveur.io.model_writer import model_to_dict

    record = model_to_dict(model)
    parameters = dict(record["analysis"]["parameters"])
    del parameters[OPTION]
    record["analysis"]["parameters"] = parameters
    try:
        encoded = json.dumps(record, sort_keys=True, separators=(",", ":"), allow_nan=False)
    except (TypeError, ValueError) as exc:
        raise InputValidationError(f"{OPTION} requires the frozen {SCOPE} model.") from exc
    if hashlib.sha256(encoded.encode()).hexdigest() != MODEL_SHA256:
        raise InputValidationError(f"{OPTION} requires the frozen {SCOPE} model.")
    return True


def evaluate_exact(stiffness, mass, values, vectors, *, tolerance=TOLERANCE,
                   require_frozen_operators=False, seconds=MAX_SECONDS):
    return evaluate_bounded(
        stiffness, mass, values, vectors, limits=LIMITS, tolerance=tolerance, seconds=seconds,
        operator_digests=OPERATOR_SHA256 if require_frozen_operators else None,
    )


def validate_witness(stiffness, mass, values, vectors, *, method, iterations):
    if method != "eigh" or iterations != 1:
        return WitnessValidation("INCONCLUSIVE", "witness_runtime_route", (), limits=LIMITS)
    return evaluate_exact(stiffness, mass, values, vectors, require_frozen_operators=True)
