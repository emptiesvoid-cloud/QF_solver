"""Recalculate L01 restart errors from primary JSON and a hashed checkpoint."""
from __future__ import annotations

import gzip
import importlib.util
import json
import math
from pathlib import Path
import sys

spec = importlib.util.spec_from_file_location("l01_compare_restart", Path(__file__).with_name("compare_restart.py"))
if spec is None or spec.loader is None:
    raise RuntimeError("cannot load the restart comparator")
comparator = importlib.util.module_from_spec(spec)
spec.loader.exec_module(comparator)


def review(full, resumed, checkpoint, expected_sha256):
    # Use the same structural, finite-value and checkpoint gate as the witness.
    gate = comparator.compare(full, resumed, checkpoint, expected_sha256)
    step = gate["restart_step"]
    reference = full["solver"]["time_history"]
    suffix = resumed["solver"]["time_history"]
    e, nu, rho, amplitude = 210e9, 0.3, 7800.0, 1e-4
    k = (e * (1 - nu) / ((1 + nu) * (1 - 2 * nu))) / 6
    omega, energy = math.sqrt(k / (rho / 60)), k * amplitude**2 / 2
    # Recalculate the metrics from the primary values, independently of the
    # comparator's reduction. Structural validity was established above.
    displacement = [abs(float(row["probes"]["vertex_ux"]["displacement"]) -
                        float(reference[row["step"] - 1]["probes"]["vertex_ux"]["displacement"])) / amplitude
                    for row in suffix]
    velocity = [abs(float(row["probes"]["vertex_ux"]["velocity"]) -
                    float(reference[row["step"] - 1]["probes"]["vertex_ux"]["velocity"])) / (amplitude * omega)
                for row in suffix]
    total_energy = [abs(float(row["total_energy"]) - float(reference[row["step"] - 1]["total_energy"])) / energy
                    for row in suffix]
    errors = {"displacement": max(displacement), "velocity": max(velocity), "total_energy": max(total_energy)}
    if not all(math.isfinite(value) and value <= comparator.LIMIT for value in errors.values()):
        raise ValueError(f"independent restart history mismatch: {errors}")
    return {"restart_step": step, "compared_steps": len(suffix), "checkpoint_sha256": expected_sha256,
            "normalized_errors": errors, "continuous_run_verdict": full.get("run_verdict"),
            "resumed_run_verdict": resumed.get("run_verdict")}


def _read_result(path):
    path = Path(path)
    raw = gzip.decompress(path.read_bytes()) if path.suffix == ".gz" else path.read_bytes()
    return json.loads(raw)


if __name__ == "__main__":
    if len(sys.argv) != 5:
        raise SystemExit("usage: review_restart_primary.py FULL RESUMED CHECKPOINT EXPECTED_CHECKPOINT_SHA256")
    full_path, resumed_path, checkpoint_path, expected_sha256 = sys.argv[1:]
    checkpoint = comparator.load_checkpoint(checkpoint_path, expected_sha256)
    print(json.dumps(review(_read_result(full_path), _read_result(resumed_path), checkpoint, expected_sha256),
                     indent=2, allow_nan=False))
