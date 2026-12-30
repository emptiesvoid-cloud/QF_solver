"""Bind V&V comparisons to their declared scope and an optional external review pin."""

from __future__ import annotations

import hashlib
import json
import re
from typing import Any

from solveur.core.errors import InputValidationError
from solveur.core.evidence_status import INCOMPLETE, STATUS_FIELDS
from solveur.verification.vnv_types import VnvConvergenceSpec, VnvNormalizedResult, VnvStudy


def convergence_ids(spec: VnvConvergenceSpec) -> list[str]:
    keys = [f"CONV-{spec.quantity}-finest"]
    if spec.require_monotonic:
        keys.append(f"CONV-{spec.quantity}-monotonic")
    if spec.minimum_order is not None:
        keys.append(f"CONV-{spec.quantity}-order")
    return keys


def required_ids(study: VnvStudy) -> list[str]:
    """Build the full inventory from the study before looking at any result."""
    keys = ["REFERENCE"]
    for index, level in enumerate(study.levels):
        tag = level.identifier
        keys.extend(f"SOURCE-{tag}-{role}" for role in ("qf", "reference"))
        keys.extend(f"VIS-{tag}-{name}" for name in ("scale", "field", "view"))
        keys.extend(f"CMP-{tag}-{item.identifier}" for item in study.quantities)
        if study.deformation_requirement == "all" or (
            study.deformation_requirement == "finest" and index == len(study.levels) - 1
        ):
            keys.extend(
                f"ART-{tag}-{role}-deformation_{extension}"
                for role in ("qf", "reference")
                for extension in ("png", "vtu")
            )
    for spec in study.convergence:
        keys.extend(convergence_ids(spec))
    if len(set(keys)) != len(keys):
        raise InputValidationError("Ambiguous V&V check identifiers in the study.")
    return keys


def source_check(level: str, h: float, role: str, result: VnvNormalizedResult) -> dict[str, Any]:
    """Honor explicit upstream refusals. Unmarked legacy files supply only data."""
    if result.mesh.get("characteristic_size", h) != h:
        raise InputValidationError(f"Mesh size does not match study level {level!r} for {role}.")
    declared = {key: result.diagnostics[key] for key in STATUS_FIELDS if key in result.diagnostics}
    states = []
    for value in declared.values():
        if not isinstance(value, str):
            raise InputValidationError("Invalid source status in V&V diagnostics.")
        states.append(value.upper())
    if result.diagnostics.get("errors") or any(s in {"FAIL", "FAILED", "ERROR", "REJECTED"} for s in states):
        outcome = "FAIL"
    elif any(s in INCOMPLETE or s not in {"PASS", "COMPLETED", "SUCCESS", "WARNING"} for s in states):
        outcome = "INCONCLUSIVE"
    elif "WARNING" in states or result.diagnostics.get("warnings"):
        outcome = "WARNING"
    else:
        outcome = "PASS"
    return {
        "id": f"SOURCE-{level}-{role}",
        "status": outcome,
        "value": declared,
        "detail": "Source diagnostics and level consistency only. No execution attestation.",
    }


def bind_oracle(
    study: VnvStudy, references: dict[str, str], expected_sha256: str | None
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Check a reviewer-provided protocol/reference pin without self-certifying it."""
    if expected_sha256 is not None and (
        not isinstance(expected_sha256, str) or not re.fullmatch(r"[a-f0-9]{64}", expected_sha256)
    ):
        raise InputValidationError("Expected a lowercase SHA-256 oracle digest.")
    payload = {
        "protocol": "qf-vnv-reference-v1",
        "study_sha256": study.source_sha256,
        "reference_sha256": references,
    }
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("ascii")
    digest = hashlib.sha256(encoded).hexdigest()
    if expected_sha256 is not None:
        if digest != expected_sha256:
            status, scope = "FAIL", "digest_mismatch"
        elif study.reference.get("verification") == "unverified":
            status, scope = "INCONCLUSIVE", "reference_marked_unverified"
        else:
            status, scope = "PASS", "matched_external_digest"
    elif study.require_oracle:
        status, scope = "INCONCLUSIVE", "review_digest_missing"
    else:
        status, scope = "PASS", "declared_data_only"
    binding = {
        **payload,
        "sha256": digest,
        "expected_sha256": expected_sha256,
        "scope": scope,
        "status": status,
    }
    check = {
        "id": "REFERENCE",
        "status": status,
        "value": digest,
        "expected": expected_sha256,
        "detail": f"{scope}. Digest identity alone does not establish physical validity or independence.",
    }
    return binding, check
