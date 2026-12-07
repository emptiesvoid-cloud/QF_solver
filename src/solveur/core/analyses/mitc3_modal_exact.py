"""Experimental exact residual check for the frozen MITC3 modal witness."""

import hashlib

from solveur.compatibility.mitc3_public_scope import model_sha256
from solveur.core.analyses.bounded_modal_exact import (
    ResidualLimits,
    WitnessValidation,
    evaluate_bounded,
)
from solveur.core.errors import InputValidationError


OPTION = "experimental_exact_mitc3_modal_guard"
SCOPE = "MITC3-MODAL-030-24x6"
MODEL_SHA256 = "72975a281f8fbbb8e84c96c5482db31f5f70ea1173490cdaab2289bb192ff074"
OPERATOR_SHA256 = (
    "cc8319c495a8e55b7e83c7b6f1473c311c93537278542824f3234fc4ca6102b0",
    "d39d296f8b825613f9c17909f2df4127991d86a560f53d7c33545a026a385dcd",
)
TOLERANCE = 1e-7
LIMITS = ResidualLimits(
    scope=SCOPE, tolerance=TOLERANCE, dimension=840, pairs=7, terms=140_000,
    operations=2_100_000, bits=1024, seconds=5.0, estimated_bytes=80 * 1024**2,
)


def witness_requested(model):
    setting = model.analysis.parameters.get(OPTION, False)
    if type(setting) is not bool:
        raise InputValidationError(f"{OPTION} must be a boolean.")
    if not setting:
        return False
    error = f"{OPTION} requires the frozen {SCOPE} model."
    if ((model.analysis.type, model.analysis.method) != ("modal", "eigh")
            or model.node_count != 175 or len(model.elements) != 288):
        raise InputValidationError(error)
    try:
        fingerprint = model_sha256(model)
    except (TypeError, ValueError) as exc:
        raise InputValidationError(error) from exc
    if fingerprint != MODEL_SHA256:
        raise InputValidationError(error)
    return True


def _csr_digest(matrix):
    # Bind the stored term order, including duplicate entries and explicit zeros.
    # The validated dimensions and CSR structure determine the buffer boundaries.
    digest = hashlib.sha256()
    for array, dtype in ((matrix.data, "<f8"), (matrix.indices, "<i8"), (matrix.indptr, "<i8")):
        digest.update(array.astype(dtype, copy=False).tobytes())
    return digest.hexdigest()


def validate_witness(stiffness, mass, values, vectors, *, method, iterations, tolerance):
    if method != "eigh" or iterations != 0 or tolerance != TOLERANCE:
        return WitnessValidation("INCONCLUSIVE", "witness_runtime_route", (), limits=LIMITS)
    return evaluate_bounded(
        stiffness, mass, values, vectors, limits=LIMITS, tolerance=tolerance, seconds=LIMITS.seconds,
        operator_digests=OPERATOR_SHA256, digest=_csr_digest,
    )
