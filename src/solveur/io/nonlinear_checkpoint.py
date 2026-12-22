"""Atomic NPZ persistence for nonlinear checkpoint schema v2."""

from __future__ import annotations

from solveur.experimental.tet10_update import validate_checkpoint_representation

import json
import os
import shutil
from pathlib import Path
from typing import Any

import numpy as np

from solveur.core.errors import InputValidationError, NumericalConvergenceError
from solveur.core.model import FiniteElementModel
from solveur.core.nonlinear.checkpoint import (
    NonlinearCheckpoint,
    NonlinearCheckpointV2,
    build_state_topology,
    _checkpoint_identity_metadata,
    _formulation_checkpoint_metadata,
    model_signature_v2,
    validate_checkpoint_accepted_state,
)
from solveur.core.nonlinear.contracts import NonlinearFailureReason
from solveur.core.nonlinear.state import (
    NonlinearState,
    canonical_state_payload,
    decode_canonical_state_payload,
)
from solveur.io.checkpoint_common import checkpoint_signature


class NpzNonlinearCheckpointStore:
    """Persist one validated accepted nonlinear state atomically.

    ``allow_pickle=False`` is retained as a hard boundary. Schema-v1 files
    have a read-only inspection path; they are never promoted to resumable v2
    checkpoints because their original physical identity is incomplete.
    """

    def signature(self, payload: dict[str, object]) -> str:
        return checkpoint_signature(payload, label="Nonlinear")

    def save(
        self,
        path: str | Path,
        checkpoint: NonlinearCheckpoint | NonlinearCheckpointV2,
        *,
        keep_step: bool = False,
    ) -> tuple[Path, ...]:
        if isinstance(checkpoint, NonlinearCheckpoint):
            checkpoint.validate()
            raise InputValidationError(
                "Schema-v1 nonlinear checkpoints cannot be written or promoted as resumable schema-v2 state; "
                "their physical identity is unproven."
            )
        if not isinstance(checkpoint, NonlinearCheckpointV2):
            raise InputValidationError("Unsupported nonlinear checkpoint object.")
        checkpoint.validate()
        validate_checkpoint_accepted_state(checkpoint.accepted_state, expected_step=checkpoint.completed_step)
        target = Path(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        metadata = _v2_metadata(checkpoint)
        metadata["checkpoint_metadata_digest"] = checkpoint_signature(
            metadata,
            label="Nonlinear checkpoint metadata",
        )
        temporary = target.with_name(f".{target.name}.tmp.npz")
        try:
            with temporary.open("wb") as stream:
                np.savez_compressed(
                    stream,
                    metadata_json=json.dumps(metadata, sort_keys=True, allow_nan=False),
                )
                stream.flush()
                _fsync_file(stream)
            temporary.replace(target)
            _sync_directory(target.parent)
        except (OSError, TypeError, ValueError) as exc:
            _remove_if_present(temporary)
            raise NumericalConvergenceError(
                "Nonlinear checkpoint save failed; the previous canonical file was preserved.",
                reason=NonlinearFailureReason.CHECKPOINT_FAILURE,
                diagnostics={"canonical_path": str(target), "temporary_path": str(temporary)},
            ) from exc
        finally:
            _remove_if_present(temporary)

        written = [target]
        if keep_step:
            step_path = target.with_name(f"{target.stem}.step{checkpoint.completed_step:08d}{target.suffix}")
            try:
                shutil.copy2(target, step_path)
            except OSError as exc:
                raise NumericalConvergenceError(
                    "Canonical checkpoint saved, but retained-step copy failed.",
                    reason=NonlinearFailureReason.CHECKPOINT_FAILURE,
                    diagnostics={
                        "canonical_saved": True,
                        "retained_step_saved": False,
                        "canonical_path": str(target),
                        "retained_path": str(step_path),
                    },
                ) from exc
            written.append(step_path)
        return tuple(written)

    def load(
        self,
        path: str | Path,
        *,
        model: FiniteElementModel | None = None,
        expected_model_signature: str | None = None,
        expected_legacy_model_signature: str | None = None,
        expected_dofs: int | None = None,
        expected_topology: dict[str, Any] | None = None,
    ) -> NonlinearCheckpointV2:
        source = Path(path)
        try:
            with np.load(source, allow_pickle=False) as data:
                metadata = json.loads(str(data["metadata_json"].item()))
                schema_version = int(metadata["schema_version"])
                if schema_version == 1:
                    legacy = _decode_v1(data, metadata)
                    legacy.validate(expected_dofs)
                    if (
                        expected_legacy_model_signature is not None
                        and legacy.model_signature != expected_legacy_model_signature
                    ):
                        raise InputValidationError(
                            "Legacy nonlinear checkpoint does not match the physical model or load path."
                        )
                    raise InputValidationError(
                        "Schema-v1 nonlinear checkpoint is readable but not safe to resume: "
                        "IDENTITY_STATUS=UNPROVEN; FAIL_CLOSED=YES. Use read_legacy_v1() for read-only inspection."
                    )
                elif schema_version == 2:
                    metadata_digest = metadata.get("checkpoint_metadata_digest")
                    migration_metadata = metadata.get("migration_metadata", {})
                    has_identity_record = isinstance(migration_metadata, dict) and any(
                        key in migration_metadata for key in ("identity_schema", "identity_status", "identity_digests")
                    )
                    if metadata_digest is None:
                        if has_identity_record:
                            raise InputValidationError(
                                "Schema-v2 checkpoint has component identities but no checkpoint metadata integrity digest."
                            )
                    else:
                        unsigned_metadata = {
                            key: value for key, value in metadata.items() if key != "checkpoint_metadata_digest"
                        }
                        expected_metadata_digest = checkpoint_signature(
                            unsigned_metadata,
                            label="Nonlinear checkpoint metadata",
                        )
                        if metadata_digest != expected_metadata_digest:
                            raise NumericalConvergenceError(
                                "Schema-v2 checkpoint metadata integrity check failed.",
                                reason=NonlinearFailureReason.STATE_CORRUPTION,
                            )
                    checkpoint = _decode_v2(metadata)
                    checkpoint.validate(expected_dofs)
                    validate_checkpoint_accepted_state(
                        checkpoint.accepted_state,
                        expected_step=checkpoint.completed_step,
                        allow_unmarked_schema_v2=True,
                    )
                    model_signature = expected_model_signature
                    topology = expected_topology
                    validate_checkpoint_representation(model, checkpoint.accepted_state)
                    if model is not None:
                        model_signature = model_signature_v2(model, checkpoint.state_topology)
                        topology = build_state_topology(model, checkpoint.accepted_state)
                        stored_identity = checkpoint.migration_metadata.get("identity_digests")
                        has_identity_record = any(
                            key in checkpoint.migration_metadata
                            for key in ("identity_schema", "identity_status", "identity_digests")
                        )
                        if has_identity_record:
                            expected_identity = _checkpoint_identity_metadata(
                                model,
                                _formulation_checkpoint_metadata(model),
                            )
                            if (
                                checkpoint.migration_metadata.get("identity_schema")
                                != "qf-nonlinear-checkpoint-identity/v1"
                                or checkpoint.migration_metadata.get("identity_status") != "VERIFIED"
                                or not isinstance(stored_identity, dict)
                                or stored_identity != expected_identity.get("identity_digests")
                            ):
                                raise InputValidationError(
                                    "Nonlinear checkpoint does not match the current model/execution component identities."
                                )
                    checkpoint.validate(
                        expected_dofs,
                        expected_model_signature=model_signature,
                        expected_topology=topology,
                    )
                else:
                    raise InputValidationError(f"Unsupported nonlinear checkpoint schema version {schema_version}.")
        except NumericalConvergenceError:
            raise
        except InputValidationError:
            raise
        except (OSError, ValueError, TypeError, KeyError, json.JSONDecodeError) as exc:
            raise InputValidationError(f"Cannot read nonlinear checkpoint {source}: invalid or corrupted NPZ.") from exc
        return checkpoint

    def read_legacy_v1(self, path: str | Path, *, expected_dofs: int | None = None) -> NonlinearCheckpoint:
        """Decode and validate a v1 record for inspection only, never restart."""

        source = Path(path)
        try:
            with np.load(source, allow_pickle=False) as data:
                metadata = json.loads(str(data["metadata_json"].item()))
                if int(metadata.get("schema_version", -1)) != 1:
                    raise InputValidationError("Requested nonlinear checkpoint is not schema v1.")
                checkpoint = _decode_v1(data, metadata)
                checkpoint.validate(expected_dofs)
                return checkpoint
        except InputValidationError:
            raise
        except (OSError, ValueError, TypeError, KeyError, json.JSONDecodeError) as exc:
            raise InputValidationError(
                f"Cannot inspect legacy nonlinear checkpoint {source}: invalid or corrupted NPZ."
            ) from exc


def _v2_metadata(checkpoint: NonlinearCheckpointV2) -> dict[str, Any]:
    state = checkpoint.accepted_state
    accepted_payload = {
        "schema_version": state.schema_version,
        "displacement": state.displacement,
        "load_factor": state.load_factor,
        "material_state": state.material_state,
        "contact_state": state.contact_state,
        "continuation_state": state.continuation_state,
        "accepted_increment_metadata": state.accepted_increment_metadata,
    }
    return {
        "schema_version": checkpoint.schema_version,
        "state_schema_version": checkpoint.state_schema_version,
        "model_signature": checkpoint.model_signature,
        "completed_step": checkpoint.completed_step,
        "state_topology": checkpoint.state_topology,
        "component_digests": checkpoint.component_digests,
        "composite_digest": checkpoint.composite_digest,
        "migration_metadata": checkpoint.migration_metadata,
        "accepted_state": canonical_state_payload(accepted_payload),
    }


def _decode_v2(metadata: dict[str, Any]) -> NonlinearCheckpointV2:
    try:
        raw_state = decode_canonical_state_payload(metadata["accepted_state"])
        if not isinstance(raw_state, dict):
            raise ValueError("accepted_state is not a mapping")
        state = NonlinearState(
            displacement=raw_state["displacement"],
            load_factor=raw_state["load_factor"],
            material_state=raw_state["material_state"],
            contact_state=raw_state["contact_state"],
            continuation_state=raw_state["continuation_state"],
            accepted_increment_metadata=raw_state["accepted_increment_metadata"],
            schema_version=int(raw_state["schema_version"]),
        )
        return NonlinearCheckpointV2(
            schema_version=int(metadata["schema_version"]),
            state_schema_version=int(metadata["state_schema_version"]),
            model_signature=str(metadata["model_signature"]),
            completed_step=int(metadata["completed_step"]),
            accepted_state=state,
            state_topology=dict(metadata["state_topology"]),
            component_digests={str(key): str(value) for key, value in metadata["component_digests"].items()},
            composite_digest=str(metadata["composite_digest"]),
            migration_metadata=dict(metadata.get("migration_metadata", {})),
        )
    except NumericalConvergenceError:
        raise
    except (KeyError, TypeError, ValueError) as exc:
        if "finite" in str(exc).lower():
            raise NumericalConvergenceError(
                "Schema-v2 checkpoint contains a non-finite accepted state.",
                reason=NonlinearFailureReason.STATE_CORRUPTION,
            ) from exc
        raise InputValidationError("Schema-v2 checkpoint metadata or typed state is invalid.") from exc


def _decode_v1(data: Any, metadata: dict[str, Any]) -> NonlinearCheckpoint:
    try:
        return NonlinearCheckpoint(
            schema_version=int(metadata["schema_version"]),
            model_signature=str(metadata["model_signature"]),
            completed_step=int(metadata["completed_step"]),
            load_factor=float(metadata["load_factor"]),
            displacement=np.asarray(data["displacement"], dtype=float),
            material_states=_restore_material_states(metadata["material_states"]),
            continuation_state=dict(metadata.get("continuation_state", {})),
        )
    except (KeyError, TypeError, ValueError) as exc:
        raise InputValidationError("Legacy schema-v1 nonlinear checkpoint is invalid.") from exc


def _restore_material_states(raw: object) -> dict[int, list[dict[str, Any]]]:
    if not isinstance(raw, dict):
        raise InputValidationError("Nonlinear checkpoint material states are invalid.")
    try:
        restored = {int(element): points for element, points in raw.items()}
    except (TypeError, ValueError) as exc:
        raise InputValidationError("Nonlinear checkpoint element identifiers are invalid.") from exc
    return {key: list(points) for key, points in restored.items()}


def _fsync_file(stream: Any) -> None:
    try:
        os.fsync(stream.fileno())
    except (OSError, AttributeError):
        # Some supported filesystems/platforms do not expose a usable fsync.
        # The atomic replace contract still holds; durability is bounded.
        return


def _sync_directory(directory: Path) -> None:
    if os.name == "nt":
        return
    descriptor: int | None = None
    try:
        descriptor = os.open(directory, os.O_RDONLY)
        os.fsync(descriptor)
    except OSError:
        return
    finally:
        if descriptor is not None:
            os.close(descriptor)


def _remove_if_present(path: Path) -> None:
    try:
        path.unlink()
    except FileNotFoundError:
        pass
    except OSError:
        pass
