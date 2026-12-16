"""Read-only validation of archives from the historical J33 consumer.

The implementation preserves the registered identity, checkpoint, status,
load-path, worker-result, and resource checks. Predecessor aliases are resolved
only by research.j33.restart_schema.
"""
from __future__ import annotations

import hashlib
import json
import math
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from research.j33.checker_archive import validate_checker_artifacts
from research.j33.restart_schema import build_restart_record


class ArchiveValidationError(ValueError):
    """A bound archive file is absent, unreadable, or has the wrong digest."""


def _is_within(path: Path, parent: Path) -> bool:
    try:
        path.relative_to(parent)
        return True
    except ValueError:
        return False


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _directory_size(path: Path) -> int:
    total = 0
    if not path.exists():
        return total
    for item in path.rglob("*"):
        try:
            if item.is_file():
                total += item.stat().st_size
        except OSError:
            continue
    return total


def _file_inventory(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    return [
        {"path": item.relative_to(path).as_posix(), "bytes": item.stat().st_size, "sha256": _sha256(item)}
        for item in sorted(path.rglob("*"))
        if item.is_file()
    ]


def _read_j33q_bound_json(
    root: Path, relative_path: str, expected_sha256: str, label: str
) -> tuple[dict[str, Any], Path]:
    base = root.resolve()
    try:
        path = (base / relative_path).resolve(strict=True)
    except OSError as exc:
        raise ArchiveValidationError(f"J33Q {label} is missing or unreadable") from exc
    if not _is_within(path, base) or not path.is_file():
        raise ArchiveValidationError(f"J33Q {label} path escapes the execution worktree or is not a file")
    if _sha256(path) != expected_sha256:
        raise ArchiveValidationError(f"J33Q {label} SHA-256 does not match the registered scope")
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ArchiveValidationError(f"J33Q {label} is unreadable: {type(exc).__name__}") from exc
    if not isinstance(payload, dict):
        raise ArchiveValidationError(f"J33Q {label} must contain a JSON object")
    return payload, path


def _finite_json_binary64(value: Any) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    result = float(value)
    return result if math.isfinite(result) else None


def _same_binary64_number(actual: Any, expected: Any) -> bool:
    actual_float = _finite_json_binary64(actual)
    expected_float = _finite_json_binary64(expected)
    return actual_float is not None and expected_float is not None and actual_float.hex() == expected_float.hex()


def _same_or_adjacent_binary64(actual: Any, expected: Any) -> bool:
    """Compare a legacy decimal load annotation to its explicitly derived binary64 value."""
    actual_float = _finite_json_binary64(actual)
    expected_float = _finite_json_binary64(expected)
    if actual_float is None or expected_float is None:
        return False
    return actual_float.hex() in {
        math.nextafter(expected_float, -math.inf).hex(),
        expected_float.hex(),
        math.nextafter(expected_float, math.inf).hex(),
    }


def _j33s_load_path_errors(contract: Mapping[str, Any], summary: Mapping[str, Any]) -> list[str]:
    """Validate C24 load values through their recorded binary64 operands.

    The historical contract stores a human-readable decimal p alongside a
    binary64 load factor. The summary's p is produced by the exact operation
    ``load_factor * p_per_load_factor``. Only the contract's start-p annotation
    may be one adjacent binary64 value from that product; the summary products,
    identities, scale, objective, and maximum accepted load are exact.
    New contracts should carry canonical decimal/hex load fields instead.
    """
    errors: list[str] = []
    continuation = contract.get("continuation", {})
    checkpoint = contract.get("start", {}).get("checkpoint", {})
    load = summary.get("load", {})
    if not isinstance(continuation, Mapping) or not isinstance(checkpoint, Mapping) or not isinstance(load, Mapping):
        return ["load operands are missing"]

    start_factor = _finite_json_binary64(checkpoint.get("load_factor"))
    contract_start_p = _finite_json_binary64(checkpoint.get("p"))
    declared_start_p = _finite_json_binary64(continuation.get("starting_p"))
    scale = _finite_json_binary64(continuation.get("p_per_load_factor"))
    objective = _finite_json_binary64(continuation.get("objective_p"))
    target_factor = _finite_json_binary64(continuation.get("target_load_factor"))
    final_factor = _finite_json_binary64(summary.get("final_load_factor"))
    if any(value is None for value in (start_factor, contract_start_p, declared_start_p, scale, objective, target_factor, final_factor)):
        return ["load contract or summary contains a non-finite/missing binary64 operand"]

    if not _same_binary64_number(declared_start_p, contract_start_p):
        errors.append("contract starting p differs from the checkpoint p")
    expected_start_p = float(start_factor * scale)
    # This is the only tolerated adjacent-value relation: the legacy contract's
    # decimal checkpoint p is an annotation, while its factor and scale are the
    # canonical represented operands. The exact product is checked below.
    contract_id = contract.get("contract_id")
    # The only historical decimal annotation mismatch is the exact J33S
    # checkpoint pair: JSON records 0.15078125 while the recorded binary64
    # operands multiply to 0.15078124999999998. Keep that exception specific;
    # new J33T contracts must store the exact product and receive no ULP slack.
    known_j33s_checkpoint_annotation = (
        contract_id in {"J33S-C24-SINGLE-INCREMENT-001", "J33S-C24-SINGLE-INCREMENT-002"}
        and contract_start_p.hex() == float(0.15078125).hex()
        and expected_start_p.hex() == float(0.15078124999999998).hex()
        and math.nextafter(expected_start_p, math.inf).hex() == contract_start_p.hex()
    )
    annotation_matches = (
        _same_binary64_number(contract_start_p, expected_start_p)
        or known_j33s_checkpoint_annotation
    )
    if not annotation_matches:
        errors.append("checkpoint p is not the rounded representation of its recorded factor and scale")

    if not _same_binary64_number(load.get("starting_load_factor"), start_factor):
        errors.append("summary starting load factor differs from checkpoint identity")
    if not _same_binary64_number(load.get("p_per_load_factor"), scale):
        errors.append("summary load scale differs from contract")
    if not _same_binary64_number(load.get("starting_p"), expected_start_p):
        errors.append("summary starting p is not the exact binary64 product of its recorded operands")
    if not _same_binary64_number(load.get("objective_p"), objective):
        errors.append("summary objective p differs from the frozen contract")
    if not _same_binary64_number(load.get("target_load_factor"), target_factor):
        errors.append("summary target load factor differs from the frozen contract")
    if not _same_binary64_number(float(target_factor * scale), objective):
        errors.append("contract objective p differs from target factor times load scale")

    if final_factor < start_factor or final_factor > target_factor:
        errors.append("final load factor is outside the frozen start-to-target interval")
    expected_maximum_p = float(final_factor * scale)
    maximum_accepted_p = summary.get("maximum_accepted_p")
    if not _same_binary64_number(maximum_accepted_p, expected_maximum_p):
        errors.append("maximum accepted p is not the exact binary64 product of final factor and load scale")
    if expected_maximum_p < expected_start_p or expected_maximum_p > objective:
        errors.append("computed maximum accepted p is outside the frozen start-to-objective envelope")
    # J33Q continuation declares TARGET_REACHED using this load-factor comparison.
    if summary.get("campaign_status") == "TARGET_REACHED" and final_factor < target_factor - 1.0e-12:
        errors.append("target was declared reached below the producer's terminal load factor")
    return errors


def _trial_correction_errors(
    trial_dir: Path, trial: dict[str, Any], campaign_id: str, contract_name: str, contract_sha: str
) -> list[str]:
    corrections_dir = trial_dir / "corrections"
    records = trial.get("corrections", [])
    if not isinstance(records, list):
        return [f"{trial_dir.name} correction inventory is malformed"]
    names = [f"correction-{i:02d}" for i in range(1, len(records) + 1)]
    if {p.name for p in corrections_dir.glob("correction-*")} != set(names):
        return [f"{trial_dir.name} correction inventory differs from the archive"]
    errors = []
    for name, record in zip(names, records):
        directory = corrections_dir / name
        identity = f"{campaign_id}/{trial_dir.name}/{name}"
        try:
            decision = json.loads((directory / "decision.json").read_bytes())
            if not isinstance(decision, dict) or not isinstance(record, dict):
                raise ValueError("malformed correction record")
            solve_failed = decision.get("historical_decision") == "SOLVE_FAILED"
            system_name = "system-input.npz" if solve_failed else "system.npz"
            if (
                record.get("record") != name
                or record.get("iteration_id") != identity or decision.get("iteration_id") != identity
                or decision.get("schema") != "qfsolver-j33j-correction-v1"
                or decision.get("contract_sha256") != contract_sha
                or record.get("complementary_decision") != decision.get("complementary_decision")
                or record.get("system_archive") != system_name or decision.get("system_archive") != system_name
                or record.get("system_sha256") != decision.get("system_archive_sha256")
                or _sha256(directory / system_name) != record.get("system_sha256")
            ):
                raise ValueError("correction identity or system digest mismatch")
            error = validate_checker_artifacts(
                directory, decision, {p.name for p in directory.iterdir() if p.is_file()},
                solve_failed=solve_failed, expected_archive_name=system_name, contract_name=contract_name,
                request_schema="qfsolver-j33j-check-request-v1", result_schema="qfsolver-j33j-check-result-v1",
            )
            if error:
                errors.append(f"{identity} {error}")
        except (OSError, ValueError) as exc:
            errors.append(f"{identity} invalid correction evidence ({type(exc).__name__})")
    return errors


def validate_j33q_artifacts(
    contract_root: Path, entry: Mapping[str, Any], artifact_root: Path,
) -> tuple[bool, list[str], dict[str, Any]]:
    """Check saved results using a physical archive and its historical relative paths."""
    artifact_root = artifact_root.resolve()
    historical_root = Path(entry["artifact_root"])
    errors: list[str] = []
    files = _file_inventory(artifact_root)
    size_bytes = _directory_size(artifact_root)
    summary_path = artifact_root / "summary.json"
    try:
        summary_bytes = summary_path.read_bytes()
        if hashlib.sha256(summary_bytes).hexdigest() != entry["summary_sha256"]:
            return False, ["J33Q summary SHA-256 mismatch"], {"bytes": size_bytes, "files": files}
        summary = json.loads(summary_bytes)
    except (OSError, json.JSONDecodeError) as exc:
        return False, [f"J33Q summary is missing or unreadable: {type(exc).__name__}"], {"bytes": size_bytes, "files": files}
    if not isinstance(summary, dict):
        return False, ["J33Q summary is not an object"], {"bytes": size_bytes, "files": files}
    try:
        contract, _ = _read_j33q_bound_json(
            contract_root, str(entry["contract_path"]), str(entry["contract_sha256"]), "contract"
        )
    except (KeyError, ArchiveValidationError) as exc:
        return False, [f"J33Q bound contract identity or SHA rejected: {exc}"], {"bytes": size_bytes, "files": files}
    source = summary.get("source", {})
    model = contract.get("model", {})
    source_expected = {
        "commit": entry.get("source_commit"),
        "tree": entry.get("source_tree"),
        "branch": entry.get("branch"),
        "contract_sha256": entry.get("contract_sha256"),
        "source_inventory_sha256": entry.get("source_inventory_sha256"),
        "input_manifest_sha256": entry.get("input_sha256"),
        "input_mesh_sha256": model.get("mesh_sha256"),
    }
    if summary.get("schema") != contract.get("schema"):
        errors.append("C24 campaign summary schema is missing or unsupported")
    if summary.get("contract_id") != entry.get("contract_id") or summary.get("campaign_id") != contract.get("campaign_id"):
        errors.append("C24 campaign contract or campaign identity mismatch")
    if not isinstance(source, dict) or any(source.get(key) != value for key, value in source_expected.items()):
        errors.append("J33Q campaign source identity differs from the registered contract")
    if summary.get("runner_status") != "PASS_CONTRACT_COMPLETED":
        errors.append("J33Q campaign runner did not return a controlled contract status")
    allowed_statuses = {
        "TARGET_REACHED", "STOPPED_AT_INCREMENT_CAP", "STOPPED_AT_TRIAL_CAP",
        "STOPPED_AT_REJECTED_TRIAL_CAP", "STOPPED_CUTBACKS_PER_TARGET",
        "STOPPED_ADAPTIVE_POLICY_LIMIT", "STOPPED_LINEAR_GUARD_OR_SOLVER",
        "STOPPED_COMPLEMENTARY_FAIL", "STOPPED_COMPLEMENTARY_INCONCLUSIVE",
        "STOPPED_CORRECTION_SYSTEM_BUDGET", "STOPPED_ARCHIVE_BUDGET",
        "STOPPED_NONRETRYABLE_NEWTON_FAILURE", "STOPPED_COOPERATIVE_WALL_BUDGET",
        "STOPPED_BY_CONTRACT",
    }
    if summary.get("campaign_status") not in allowed_statuses:
        errors.append("J33Q campaign stop status is missing or uncontrolled")
    if summary.get("historical_statuses") != contract.get("authorization", {}).get("historical_statuses_preserved"):
        errors.append("J33Q campaign changed historical status records")
    load = summary.get("load", {})
    objective = contract.get("continuation", {}).get("objective_p")
    start_p = contract.get("start", {}).get("checkpoint", {}).get("p")
    is_j33s = str(entry.get("contract_id", "")).startswith(("J33S-", "J33T-", "J33U-", "J33V-"))
    if is_j33s:
        load_errors = _j33s_load_path_errors(contract, summary)
        if load_errors:
            errors.append("C24 load path is incoherent: " + "; ".join(load_errors))
    else:
        maximum_accepted_p = summary.get("maximum_accepted_p")
        if (
            not isinstance(load, dict)
            or load.get("objective_p") != objective
            or load.get("starting_p") != start_p
            or not isinstance(maximum_accepted_p, (int, float))
            or isinstance(maximum_accepted_p, bool)
            or not (start_p <= maximum_accepted_p <= objective + 1.0e-12)
        ):
            errors.append("C24 load path lies outside its frozen start-to-objective envelope")
    checkpoint = contract.get("start", {}).get("checkpoint", {})
    predecessor = contract.get("start", {}).get("predecessor", {})
    restart = summary.get("restart", {})
    try:
        expected_restart = build_restart_record(
            predecessor,
            checkpoint,
            starting_load_factor=checkpoint.get("load_factor"),
            starting_accepted_step=checkpoint.get("accepted_step"),
            starting_next_increment=checkpoint.get("next_increment_factor"),
        )
    except (TypeError, ValueError) as exc:
        expected_restart = None
        errors.append(f"C24 predecessor or checkpoint identity is incomplete: {exc}")
    if expected_restart is not None and (
        not isinstance(restart, dict)
        or any(restart.get(key) != value for key, value in expected_restart.items())
    ):
        errors.append("C24 restart checkpoint identity differs from the frozen contract")
    accepted = summary.get("accepted_states")
    trials = summary.get("trial_history")
    limits = contract.get("limits", {})
    if (
        not isinstance(accepted, list)
        or not accepted
        or len(accepted) > int(limits.get("accepted_increments", 0)) + 1
        or not isinstance(trials, list)
        or len(trials) != summary.get("trial_attempt_count")
        or len(trials) > int(limits.get("trial_attempts", 0))
    ):
        errors.append("J33Q accepted-state or trial counts are malformed or exceed the contract")
        accepted = accepted if isinstance(accepted, list) else []
        trials = trials if isinstance(trials, list) else []
    for index, record in enumerate(accepted):
        if not isinstance(record, dict):
            errors.append(f"J33Q accepted checkpoint {index} record is malformed")
            continue
        try:
            archived_suffix = Path(record["path"]).relative_to(historical_root)
            if ".." in archived_suffix.parts:
                raise ValueError("Parent directory in archived checkpoint path")
            path = (artifact_root / archived_suffix).resolve()
        except (KeyError, TypeError, ValueError):
            errors.append(f"J33Q accepted checkpoint {index} is outside the recorded artifact root")
            continue
        if (
            not _is_within(path, artifact_root)
            or not path.is_file()
            or _sha256(path) != record.get("sha256")
            or path.stat().st_size != record.get("bytes")
        ):
            errors.append(f"J33Q accepted checkpoint {index} is missing or its digest/size differs")
    for index, record in enumerate(trials, start=1):
        trial_json = artifact_root / "trials" / f"trial-{index:03d}" / "trial.json"
        if not isinstance(record, dict) or record.get("trial") != index or record.get("status") not in {"ACCEPTED", "REJECTED"}:
            errors.append(f"J33Q trial {index} record is malformed")
            continue
        try:
            if json.loads(trial_json.read_text(encoding="utf-8")) != record:
                errors.append(f"J33Q trial {index} metadata differs from its archive")
            else:
                errors.extend(_trial_correction_errors(
                    trial_json.parent, record, contract["campaign_id"],
                    entry["historical_contract_name"], entry["contract_sha256"]
                ))
        except (OSError, json.JSONDecodeError):
            errors.append(f"J33Q trial {index} metadata file is missing or unreadable")
    resources = summary.get("resources", {})
    correction_count = sum(
        len(record["corrections"]) for record in trials
        if isinstance(record, dict) and isinstance(record.get("corrections"), list)
    )
    worker_count = resources.get("exact_check_workers") if isinstance(resources, dict) else None
    if type(worker_count) is not int or not 0 <= worker_count <= correction_count:
        errors.append("exact worker count is not supported by the archived corrections")
    if is_j33s:
        j33s_wall = _finite_json_binary64(resources.get("wall_seconds") if isinstance(resources, dict) else None)
        j33s_wall_limit = _finite_json_binary64(limits.get("external_wall_seconds"))
        if j33s_wall is None or j33s_wall_limit is None or j33s_wall > j33s_wall_limit:
            errors.append("C24 observed wall time is missing, invalid, or exceeds its external budget")
    if (
        not isinstance(resources, dict)
        or resources.get("correction_systems", contract.get("continuation", {}).get("maximum_correction_systems", 0) + 1)
        > contract.get("continuation", {}).get("maximum_correction_systems", 0)
        or type(worker_count) is not int or worker_count > limits.get("complementary_checks_campaign", 0)
        or resources.get("archive_bytes_observed", limits.get("archive_soft_mib", 0) * 1024 * 1024 + 1)
        > limits.get("archive_soft_mib", 0) * 1024 * 1024
        or size_bytes > limits.get("archive_soft_mib", 0) * 1024 * 1024
    ):
        errors.append("J33Q observed correction/check/archive resources exceed the frozen limit")
    metadata = {
        "relative_path": historical_root.as_posix(),
        "bytes": size_bytes,
        "files": files,
        "summary": {
            "runner_status": summary.get("runner_status"),
            "campaign_status": summary.get("campaign_status"),
            "maximum_accepted_p": summary.get("maximum_accepted_p"),
            "accepted_increment_count": summary.get("accepted_increment_count"),
            "accepted_checkpoints": [
                {"path": record["path"], "sha256": record["sha256"], "bytes": record["bytes"]}
                for record in accepted
            ] if not errors else [],
            "trial_attempt_count": summary.get("trial_attempt_count"),
            "correction_systems": resources.get("correction_systems") if isinstance(resources, dict) else None,
            "exact_check_workers": resources.get("exact_check_workers") if isinstance(resources, dict) else None,
            "elapsed_wall_seconds": resources.get("wall_seconds") if isinstance(resources, dict) else None,
        },
    }
    return not errors, errors, metadata
