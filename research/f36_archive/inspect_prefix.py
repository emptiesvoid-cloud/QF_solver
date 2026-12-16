"""Inspect the frozen F36 segment-2 prefix from saved data, without solver imports."""

from __future__ import annotations

import argparse
import base64
import csv
import hashlib
from io import BytesIO, StringIO
import json
from pathlib import Path

import numpy as np


# Frozen in the step-78 archive reports at 4db1a3fd and 580f17bc.
CHECKPOINT_62 = "a6d93c8e42f595d5f19ec24292e6a2a67c9ae85c5d4cab688e5db0e509736503"
CHECKPOINT_46 = "94be826f52008c18d4ce0602741cb4d430f08237e375018c91e02997beaf6860"
FROZEN = {
    "contract.json": "89a87ae9893fbc87269335fea0a6b301a8cfda8dd44c1fd3b5d4eb760e5f53bf",
    "attempt-ledger.json": "1de63ca4a8eb590eccd1a9db14265ef7db675ba041a9a3fb3e307e277c14ae4f",
    "capture/runner-summary.json": "d96c6761285429036318c4a336890468790ac5ecad4de911b3938b189525d8da",
    "capture/corrections.jsonl": "818dfba02d5fe95ecaec8e4f2ba671a83a807fc3d15c594e8ba25159ae572813",
    "capture/checkpoints/latest.step00000062.npz": CHECKPOINT_62,
    "capture/checkpoints/latest.npz": CHECKPOINT_62,
}


def _archive_path(root: Path, relative: str) -> Path:
    path = (root / relative).resolve()
    if not path.is_relative_to(root) or not path.is_file():
        raise ValueError(f"Missing file or path outside segment: {relative}")
    return path


def _verified_bytes(path: Path, expected_digest: str) -> bytes:
    with path.open("rb") as stream:
        raw = stream.read(1024 * 1024 + 1)
    if len(raw) > 1024 * 1024 or hashlib.sha256(raw).hexdigest() != expected_digest:
        raise ValueError(f"Size or SHA-256 mismatch: {path.name}")
    return raw


def _checkpoint(raw: bytes, step: int, factor: float) -> tuple[dict, np.ndarray]:
    with np.load(BytesIO(raw), allow_pickle=False) as archive:
        if archive.files != ["metadata_json"]:
            raise ValueError("Unexpected checkpoint members")
        metadata = json.loads(archive["metadata_json"].item())
    state = {key["value"]: value for key, value in metadata["accepted_state"]["entries"]}
    accepted = {key["value"]: value["value"] for key, value in state["accepted_increment_metadata"]["entries"]}
    displacement = state["displacement"]
    if (
        metadata["schema_version"] != 2
        or metadata["completed_step"] != step
        or metadata["state_topology"]["dof_count"] != 10731
        or accepted["__qf_checkpoint_acceptance_status"] != "ACCEPTED"
        or accepted["load_control"] != "geometric_fixed"
        or float.fromhex(state["load_factor"]["value"]) != factor
        or displacement["dtype"] != "<f8"
        or displacement["shape"] != [10731]
    ):
        raise ValueError("Checkpoint metadata differs from the frozen accepted state")
    vector = np.frombuffer(base64.b64decode(displacement["data_base64"], validate=True), dtype="<f8")
    if vector.shape != (10731,) or not np.isfinite(vector).all():
        raise ValueError("Invalid checkpoint displacement")
    return metadata, vector


def inspect_prefix(segment: Path, previous: Path | None = None) -> dict:
    """Bind the recovered checkpoint and journal to this exact historical packet."""
    root = segment.resolve(strict=True)
    raw = {key: _verified_bytes(_archive_path(root, key), sha) for key, sha in FROZEN.items()}
    contract = json.loads(raw["contract.json"])
    summary = json.loads(raw["capture/runner-summary.json"])
    ledger = json.loads(raw["attempt-ledger.json"])
    schedule = _verified_bytes(_archive_path(root, "inputs/schedule.csv"), contract["input_identity"]["schedule_sha256"])
    positions = list(csv.DictReader(StringIO(schedule.decode("utf-8-sig"))))
    if [int(record["global_step"]) for record in positions] != [46, 62, 78, 94]:
        raise ValueError("Unexpected segment schedule")
    accepted, failed = positions[1:3]
    diagnostics = summary["error"]["diagnostics"]
    nested = diagnostics.get("solver")
    failure = nested if isinstance(nested, dict) else diagnostics
    if failure.get("step") != int(failed["segment_step"]):
        raise ValueError("The archived Newton failure does not match the failed scheduled step")

    corrections = [json.loads(line) for line in raw["capture/corrections.jsonl"].splitlines()]
    stems = [f"correction-systems/correction-{number:04d}.npz" for number in range(1, 27)]
    if [record["system_file"] for record in corrections] != stems:
        raise ValueError("Unexpected correction order or count")
    for record in corrections:
        system = _archive_path(root / "capture", record["system_file"])
        if not system.is_relative_to(root):
            raise ValueError("Correction path escapes the segment")
        digest = hashlib.sha256()
        with system.open("rb") as stream:
            for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(chunk)
        if digest.hexdigest() != record["system_sha256"]:
            raise ValueError(f"Correction-system SHA-256 mismatch: {system.name}")

    metadata, state = _checkpoint(raw["capture/checkpoints/latest.step00000062.npz"], 62, float(accepted["load_factor"]))
    result = {
        "scope": "F36_STEP78_SAVED_PREFIX_ONLY",
        "historical": {"runner": summary["runner"], "archive": ledger["archive"], "newton": ledger["newton"]},
        "readback_status": "PARTIAL_VALID",
        "failure_in_readback": "FAILED",
        "accepted_state": {"step": 62, "load_factor": float(accepted["load_factor"]), "p": float(accepted["p"]),
                           "status": "ACCEPTED_DIAGNOSTICS_INCOMPLETE", "checkpoint_sha256": CHECKPOINT_62,
                           "state_digest": metadata["composite_digest"], "newton_relative_residual": None,
                           "predictor": None, "decisions": []},
        "failed_step": int(failed["global_step"]),
        "corrections_verified_by_hash": len(corrections),
        "exact_checks_executed": sum(row["exact_checks_used"] for row in corrections),
        "mechanical_balances": "NOT_RECOMPUTED",
    }
    if previous is not None:
        old_metadata, old_state = _checkpoint(_verified_bytes(previous, CHECKPOINT_46), 46, float(positions[0]["load_factor"]))
        if contract["input_identity"]["checkpoint_sha256"] != CHECKPOINT_46:
            raise ValueError("Step 46 is not the bound predecessor for this segment")
        result["comparison_to_step_46"] = {
            "checkpoint_sha256": CHECKPOINT_46,
            "model_signatures_equal": old_metadata["model_signature"] == metadata["model_signature"],
            "basis": "frozen predecessor checkpoint and common displacement ordering",
            "max_absolute_displacement_delta_m": float(np.max(np.abs(state - old_state))),
            "nonidentical_displacement_components": int(np.count_nonzero(state != old_state)),
        }
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--segment", type=Path, required=True, help="directory of recorded F36 segment-2")
    parser.add_argument("--previous", type=Path, help="optional frozen checkpoint at step 46")
    args = parser.parse_args()
    try:
        inspection = inspect_prefix(args.segment, args.previous)
    except (OSError, ValueError, KeyError, TypeError) as error:
        parser.exit(2, f"F36 archive refused: {error}\n")
    print(json.dumps(inspection, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
