"""Bounded exact residual check for the frozen MITC4 Navier 16x16 case.

This opt-in extends only the captured Navier model.  It compares the supplied
eigenpairs at the public modal validation boundary; it does not prescribe or
replace eigensolver results.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import hashlib
import json

import numpy as np
from scipy.sparse import isspmatrix_csr

from solveur.core.analyses.bounded_modal_exact import (
    ResidualLimits,
    WitnessValidation,
    evaluate_bounded,
)
from solveur.core.errors import InputValidationError


OPTION = "experimental_exact_navier_modal_guard"
SCOPE = "NAVIER-MITC4-MODAL-030-16x16"
MODEL_SHA256 = "5daabc9a9ae745a9d20555aaf6b567bc6e0c522c176832273fd6c691fb04a450"
OPERATOR_SHA256 = (
    "fe04a534e22d21dc3c4accbe1473be3199f0faca07c7826e61d93fb92c5b9307",
    "d5a2760fc4fbe48adecc6d2591815a979440cd76e86e99b808872adc3dbd06b9",
)

# The modal solver's configured acceptance threshold remains 1e-6.  This
# experimental witness also certifies the stricter historical comparison
# threshold, and reports both values explicitly.
NATIVE_TOLERANCE = 1e-6
COMPARATIVE_TOLERANCE = 1e-7
LIMITS = ResidualLimits(
    scope=SCOPE,
    tolerance=COMPARATIVE_TOLERANCE,
    dimension=1378,
    pairs=6,
    terms=358_452,
    operations=4_400_000,
    bits=2048,
    seconds=20.0,
    estimated_bytes=320 * 1024**2,
    row_work=8,
)


@dataclass(frozen=True)
class NavierWitnessValidation(WitnessValidation):
    configured_native_tolerance: float = field(default=NATIVE_TOLERANCE, kw_only=True)

    def to_dict(self):
        result = super().to_dict()
        result["configured_native_tolerance"] = self.configured_native_tolerance
        result["certified_comparative_tolerance"] = self.limits.tolerance
        return result


def _validation(status, reason, checks=(), operation_count=0):
    return NavierWitnessValidation(
        status, reason, checks, operation_count, limits=LIMITS,
        configured_native_tolerance=NATIVE_TOLERANCE,
    )


def _model_fingerprint(model):
    from solveur.io.model_writer import model_to_dict

    record = model_to_dict(model)
    parameters = dict(record["analysis"]["parameters"])
    parameters.pop(OPTION, None)
    record["analysis"]["parameters"] = parameters
    encoded = json.dumps(record, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


def witness_requested(model):
    """Validate opt-in and match the frozen model before assembly starts."""
    setting = model.analysis.parameters.get(OPTION, False)
    if type(setting) is not bool:
        raise InputValidationError(f"{OPTION} must be a boolean.")
    if not setting:
        return False
    error = f"{OPTION} requires the frozen {SCOPE} model and runtime settings."
    parameters = model.analysis.parameters
    if (
        (model.analysis.type, model.analysis.method) != ("modal", "eigh")
        or model.node_count != 289
        or len(model.elements) != 256
        or parameters.get("modes", 6) != 6
        or parameters.get("backend", "auto") != "scipy"
        or parameters.get("modal_validation_policy", "strict") != "allow_inconclusive"
        or parameters.get("modal_eigenpair_refinement_iterations", 0) != 0
        or parameters.get("modal_residual_failure_tolerance", NATIVE_TOLERANCE) != NATIVE_TOLERANCE
    ):
        raise InputValidationError(error)
    try:
        fingerprint = _model_fingerprint(model)
    except (TypeError, ValueError) as exc:
        raise InputValidationError(error) from exc
    if fingerprint != MODEL_SHA256:
        raise InputValidationError(error)
    return True


def _canonical_csr_digest(matrix):
    """Hash the mathematical CSR entries without densifying or mutating input."""
    if not isspmatrix_csr(matrix) or matrix.dtype != np.float64:
        raise ValueError("unsupported sparse operator format")
    ordered = matrix.copy()
    ordered.sort_indices()
    if not ordered.has_canonical_format:
        raise ValueError("duplicate sparse operator entries")
    ordered.eliminate_zeros()
    digest = hashlib.sha256(b"qfsolver-canonical-csr-f64-v1\0")
    digest.update(np.asarray(ordered.shape, dtype="<u8").tobytes())
    for array, dtype in (
        (ordered.data, "<f8"),
        (ordered.indices, "<i8"),
        (ordered.indptr, "<i8"),
    ):
        digest.update(array.astype(dtype, copy=False).tobytes())
    return digest.hexdigest()


def validate_witness(stiffness, mass, values, vectors, *, method, iterations, tolerance):
    """Certify all six supplied pairs at the comparative 1e-7 threshold."""
    if method != "eigh" or iterations != 0 or tolerance != NATIVE_TOLERANCE:
        return _validation("INCONCLUSIVE", "witness_runtime_route")
    result = evaluate_bounded(
        stiffness,
        mass,
        values,
        vectors,
        limits=LIMITS,
        tolerance=COMPARATIVE_TOLERANCE,
        seconds=LIMITS.seconds,
        operator_digests=OPERATOR_SHA256,
        digest=_canonical_csr_digest,
        allow_equal_eigenvalues=True,
        strict_order_pairs=(0, 2),
    )
    return _validation(result.status, result.reason, result.checks, result.operation_count)
