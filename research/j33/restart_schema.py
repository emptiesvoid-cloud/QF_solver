"""Shared validation for C24 predecessor identities across historical schemas."""
from __future__ import annotations

import math
import re
from collections.abc import Mapping
from typing import Any

_SHA256_RE = re.compile(r"[0-9a-f]{64}\Z")
_ALIAS_GROUPS = (
    ("inventory_path", ("inventory_path", "source_inventory_path"), "path"),
    (
        "inventory_sha256",
        ("inventory_sha256", "source_inventory_sha256"),
        "sha256",
    ),
    (
        "validation_report_path",
        ("validation_report_path", "validation_path", "validation_receipt_path"),
        "path",
    ),
    (
        "validation_sha256",
        ("validation_sha256", "validation_report_sha256", "validation_receipt_sha256"),
        "sha256",
    ),
)


def normalize_predecessor_schema(predecessor: Mapping[str, Any]) -> dict[str, Any]:
    """Return a copy with J33Q canonical keys; require complete, nonconflicting identities."""
    if not isinstance(predecessor, Mapping):
        raise ValueError("C24 predecessor identity must be an object")

    normalized = dict(predecessor)
    for canonical, aliases, value_kind in _ALIAS_GROUPS:
        present = [(field, predecessor[field]) for field in aliases if field in predecessor]
        if not present:
            raise ValueError(f"C24 predecessor is missing {canonical}")
        value = present[0][1]
        if any(alias_value != value for _field, alias_value in present[1:]):
            raise ValueError(f"C24 predecessor {canonical} aliases disagree")
        if value_kind == "sha256":
            if not isinstance(value, str) or _SHA256_RE.fullmatch(value) is None:
                raise ValueError(f"C24 predecessor {canonical} must be a lowercase SHA-256")
        elif not isinstance(value, str) or not value.strip():
            raise ValueError(f"C24 predecessor {canonical} must be a nonempty path")
        normalized[canonical] = value
    return normalized


def build_restart_record(
    predecessor: Mapping[str, Any],
    checkpoint: Mapping[str, Any],
    *,
    starting_load_factor: float,
    starting_accepted_step: int,
    starting_next_increment: float,
) -> dict[str, Any]:
    """Build the restart record written by C24 campaign summaries."""
    normalized = normalize_predecessor_schema(predecessor)
    if not isinstance(checkpoint, Mapping):
        raise ValueError("C24 restart checkpoint identity must be an object")
    for key in ("sha256", "state_digest"):
        value = checkpoint.get(key)
        if not isinstance(value, str) or _SHA256_RE.fullmatch(value) is None:
            raise ValueError(f"C24 restart checkpoint {key} must be a lowercase SHA-256")
    campaign_id = predecessor.get("campaign_id")
    if not isinstance(campaign_id, str) or not campaign_id.strip():
        raise ValueError("C24 predecessor campaign_id is missing")
    for key in ("summary_sha256", "contract_sha256"):
        value = predecessor.get(key)
        if not isinstance(value, str) or _SHA256_RE.fullmatch(value) is None:
            raise ValueError(f"C24 predecessor {key} must be a lowercase SHA-256")
    if isinstance(starting_accepted_step, bool) or not isinstance(starting_accepted_step, int):
        raise ValueError("C24 restart accepted step must be an integer")
    if starting_accepted_step < 0:
        raise ValueError("C24 restart accepted step cannot be negative")
    for label, value in (
        ("load factor", starting_load_factor),
        ("next increment", starting_next_increment),
    ):
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
            raise ValueError(f"C24 restart {label} must be finite")
    if starting_load_factor < 0 or starting_next_increment <= 0:
        raise ValueError("C24 restart load factor must be nonnegative and next increment positive")

    return {
        "source_campaign": campaign_id,
        "source_checkpoint_sha256": checkpoint["sha256"],
        "source_state_digest": checkpoint["state_digest"],
        "source_summary_sha256": predecessor["summary_sha256"],
        "source_contract_sha256": predecessor["contract_sha256"],
        "source_inventory_sha256": normalized["inventory_sha256"],
        "source_validation_sha256": normalized["validation_sha256"],
        "starting_load_factor": float(starting_load_factor),
        "starting_accepted_step": starting_accepted_step,
        "starting_next_increment": float(starting_next_increment),
    }


def validate_restart_record(
    predecessor: Mapping[str, Any],
    checkpoint: Mapping[str, Any],
    restart: Mapping[str, Any],
    *,
    starting_load_factor: float,
    starting_accepted_step: int,
    starting_next_increment: float,
) -> None:
    """Raise when an archived restart record is absent, malformed, or stale."""
    if not isinstance(restart, Mapping):
        raise ValueError("C24 campaign restart record must be an object")
    expected = build_restart_record(
        predecessor,
        checkpoint,
        starting_load_factor=starting_load_factor,
        starting_accepted_step=starting_accepted_step,
        starting_next_increment=starting_next_increment,
    )
    mismatches = [key for key, value in expected.items() if restart.get(key) != value]
    if mismatches:
        raise ValueError("C24 campaign restart identity differs at " + ", ".join(mismatches))
