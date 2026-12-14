"""Validate the L01 Newmark checkpoint and compare complete/restarted histories."""
from __future__ import annotations

import hashlib
import io
import json
import math
from pathlib import Path
import re

STEPS = 1000
DT = 2e-5
TIME_LIMIT = 1e-14
LIMIT = 1e-8
E, NU, RHO, AMPLITUDE = 210e9, 0.3, 7800.0, 1e-4
STIFFNESS = E * (1 - NU) / ((1 + NU) * (1 - 2 * NU)) / 6
OMEGA = math.sqrt(STIFFNESS / (RHO / 60))
ENERGY = STIFFNESS * AMPLITUDE**2 / 2
SCALES = {"displacement": AMPLITUDE, "velocity": AMPLITUDE * OMEGA,
          "acceleration": AMPLITUDE * OMEGA**2, "total_energy": ENERGY}


def _number(value, name):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be a finite number")
    try:
        value = float(value)
    except (OverflowError, ValueError) as exc:
        raise ValueError(f"{name} must be a finite number") from exc
    if not math.isfinite(value):
        raise ValueError(f"{name} must be a finite number")
    return value


def _finite_tree(value, name):
    """Reject nonfinite numeric fields even when a later reduction would hide them."""
    if isinstance(value, float) and not math.isfinite(value):
        raise ValueError(f"{name} contains a nonfinite value")
    if isinstance(value, dict):
        for key, child in value.items():
            _finite_tree(child, f"{name}.{key}")
    elif isinstance(value, list):
        for index, child in enumerate(value):
            _finite_tree(child, f"{name}[{index}]")


def load_checkpoint(path, expected_sha256):
    """Read exactly the hashed NPZ bytes; the caller records the pre-resume hash."""
    import numpy as np

    if not isinstance(expected_sha256, str) or not re.fullmatch(r"[0-9a-f]{64}", expected_sha256):
        raise ValueError("expected checkpoint SHA-256 is required")
    raw = Path(path).read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    if digest != expected_sha256:
        raise ValueError("checkpoint SHA-256 differs from the pre-resume identity")
    try:
        with np.load(io.BytesIO(raw), allow_pickle=False) as archive:
            if set(archive.files) != {"metadata_json", "displacement", "velocity", "acceleration"}:
                raise ValueError("checkpoint fields differ from the contract")
            metadata = json.loads(str(archive["metadata_json"].item()))
            vectors = {name: archive[name].tolist() for name in ("displacement", "velocity", "acceleration")}
    except (OSError, KeyError, TypeError, json.JSONDecodeError) as exc:
        raise ValueError(f"invalid checkpoint: {exc}") from exc
    return {"sha256": digest, "metadata": metadata, **vectors}


def _rows(result, label, expected_start):
    if not isinstance(result, dict) or result.get("status") != "PASS":
        raise ValueError(f"{label} status is not PASS")
    if (result.get("analysis"), result.get("method"), result.get("node_count"),
            result.get("element_count"), result.get("ndof")) != ("transient_dynamic", "newmark", 4, 1, 12):
        raise ValueError(f"{label} model/result dimensions differ")
    solver = result.get("solver")
    if not isinstance(solver, dict) or solver.get("method") != "newmark" or solver.get("step_count") != STEPS:
        raise ValueError(f"{label} solver dimensions differ")
    if (_number(solver.get("time_step"), f"{label}.time_step") != DT
            or _number(solver.get("newmark_beta"), f"{label}.beta") != 0.25
            or _number(solver.get("newmark_gamma"), f"{label}.gamma") != 0.5):
        raise ValueError(f"{label} integrator differs from the contract")
    final = {}
    for field in ("displacements", "velocities", "accelerations"):
        rows = result.get(field)
        if not isinstance(rows, list) or len(rows) != 4:
            raise ValueError(f"{label}.{field} has invalid dimensions")
        seen = set()
        for row in rows:
            if not isinstance(row, dict) or type(row.get("node")) is not int:
                raise ValueError(f"{label}.{field} has an invalid node")
            node, dofs = row["node"], row.get("dofs")
            if node in seen or node not in range(4) or not isinstance(dofs, dict) or set(dofs) != {"UX", "UY", "UZ"}:
                raise ValueError(f"{label}.{field} has duplicate nodes or invalid DOFs")
            seen.add(node)
            for name, value in dofs.items():
                checked = _number(value, f"{label}.{field}[{node}].{name}")
                if node == 1 and name == "UX":
                    final[field] = checked
        if seen != set(range(4)):
            raise ValueError(f"{label}.{field} is missing nodes")
    rows = solver.get("time_history")
    if not isinstance(rows, list) or len(rows) != STEPS - expected_start + 1:
        raise ValueError(f"{label} history length differs")
    for expected_step, row in enumerate(rows, expected_start):
        if not isinstance(row, dict) or type(row.get("step")) is not int or row["step"] != expected_step:
            raise ValueError(f"{label} history steps are missing, duplicated or out of order")
        _finite_tree(row, f"{label}.history[{expected_step}]")
        if abs(_number(row.get("time"), f"{label}.time") - expected_step * DT) > TIME_LIMIT:
            raise ValueError(f"{label} history time differs from the step")
        probes = row.get("probes")
        probe = probes.get("vertex_ux") if isinstance(probes, dict) else None
        if not isinstance(probe, dict):
            raise ValueError(f"{label} history probe is missing")
        for key in ("displacement", "velocity", "acceleration"):
            _number(probe.get(key), f"{label}.probe.{key}")
        _number(row.get("total_energy"), f"{label}.total_energy")
    for field, component in (("displacements", "displacement"), ("velocities", "velocity"),
                             ("accelerations", "acceleration")):
        value = _number(rows[-1]["probes"]["vertex_ux"][component], f"{label}.last.{component}")
        if abs(final[field] - value) / SCALES[component] > LIMIT:
            raise ValueError(f"{label} final {field} disagrees with its history")
    return rows, solver


def compare(full, resumed, checkpoint, expected_sha256):
    """Return normalized errors only after validating both complete histories."""
    if not isinstance(checkpoint, dict) or checkpoint.get("sha256") != expected_sha256:
        raise ValueError("checkpoint identity mismatch")
    if not isinstance(expected_sha256, str) or not re.fullmatch(r"[0-9a-f]{64}", expected_sha256):
        raise ValueError("invalid checkpoint identity")
    metadata = checkpoint.get("metadata")
    if not isinstance(metadata, dict) or type(metadata.get("schema_version")) is not int or metadata["schema_version"] != 1:
        raise ValueError("checkpoint metadata is invalid")
    signature = metadata.get("model_signature")
    if not isinstance(signature, str) or not re.fullmatch(r"qf-newmark-resume/v2:[0-9a-f]{64}", signature):
        raise ValueError("checkpoint model signature is invalid")
    step = metadata.get("completed_step")
    if type(step) is not int or not 0 < step < STEPS:
        raise ValueError("checkpoint step is not intermediate")
    if (abs(_number(metadata.get("time"), "checkpoint.time") - step * DT) > TIME_LIMIT
            or _number(metadata.get("time_step"), "checkpoint.time_step") != DT
            or _number(metadata.get("beta"), "checkpoint.beta") != 0.25
            or _number(metadata.get("gamma"), "checkpoint.gamma") != 0.5):
        raise ValueError("checkpoint time integration metadata differs")
    _number(metadata.get("initial_energy"), "checkpoint.initial_energy")
    for name in ("displacement", "velocity", "acceleration"):
        vector = checkpoint.get(name)
        if not isinstance(vector, list) or len(vector) != 12:
            raise ValueError(f"checkpoint {name} has invalid dimensions")
        for index, value in enumerate(vector):
            _number(value, f"checkpoint.{name}[{index}]")
    full_rows, full_solver = _rows(full, "continuous", 1)
    resumed_rows, resumed_solver = _rows(resumed, "resumed", step + 1)
    if (full_solver.get("restart_used") is not False or full_solver.get("restart_step") != 0
            or full_solver.get("history_is_partial") is not False):
        raise ValueError("continuous history is not a continuous run")
    if (resumed_solver.get("restart_used") is not True or resumed_solver.get("restart_step") != step
            or resumed_solver.get("history_is_partial") is not True):
        raise ValueError("resumed history does not identify this checkpoint step")
    checkpoint_errors = {}
    for key in ("displacement", "velocity", "acceleration"):
        checkpoint_errors[key] = abs(checkpoint[key][3] - full_rows[step - 1]["probes"]["vertex_ux"][key]) / SCALES[key]
    if not all(math.isfinite(value) and value <= LIMIT for value in checkpoint_errors.values()):
        raise ValueError(f"checkpoint state differs from continuous history: {checkpoint_errors}")
    errors = {"displacement": 0.0, "velocity": 0.0, "total_energy": 0.0}
    for row in resumed_rows:
        reference = full_rows[row["step"] - 1]
        for key in ("displacement", "velocity"):
            difference = abs(row["probes"]["vertex_ux"][key] - reference["probes"]["vertex_ux"][key]) / SCALES[key]
            errors[key] = max(errors[key], difference)
        difference = abs(row["total_energy"] - reference["total_energy"]) / SCALES["total_energy"]
        errors["total_energy"] = max(errors["total_energy"], difference)
    if not all(math.isfinite(value) and value <= LIMIT for value in errors.values()):
        raise ValueError(f"restart history mismatch: {errors}")
    return {"restart_step": step, "compared_steps": len(resumed_rows), "checkpoint_sha256": expected_sha256,
            "checkpoint_model_signature": signature, "checkpoint_state_errors": checkpoint_errors,
            "normalized_errors": errors, "limit": LIMIT,
            "continuous_run_verdict": full.get("run_verdict"), "resumed_run_verdict": resumed.get("run_verdict")}
