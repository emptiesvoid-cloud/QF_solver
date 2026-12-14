"""Independent scalar references for the prepared TET4 modal and Newmark cases."""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path


E = 210.0e9
NU = 0.3
RHO = 7800.0
LAMBDA = E * NU / ((1 + NU) * (1 - 2 * NU))
MU = E / (2 * (1 + NU))
STIFFNESS = (LAMBDA + 2 * MU) / 6
MASS = RHO / 60
OMEGA = math.sqrt(STIFFNESS / MASS)
U0 = 1e-4
DT = 2e-5
STEPS = 40
LIMIT = 1e-8


def _accept(errors: dict[str, float]) -> None:
    if not all(math.isfinite(value) and 0 <= value <= LIMIT for value in errors.values()):
        raise ValueError(f"Analytical dynamic error exceeds limit: {errors}")


def compare_modal(data: dict) -> dict:
    if data["status"] != "PASS" or len(data["modes"]) != 1:
        raise ValueError("Modal status or mode count differs from the contract")
    mode = data["modes"][0]
    shape = {entry["node"]: entry["dofs"] for entry in mode["shape"]}
    q = float(shape[1]["UX"])
    eigenvalue = float(mode["eigenvalue"])
    frequency = float(mode["frequency_hz"])
    reference_hz = OMEGA / (2 * math.pi)
    errors = {"frequency": abs(frequency - reference_hz) / reference_hz,
              "eigenvalue": abs(eigenvalue - OMEGA**2) / OMEGA**2,
              "mass_normalization": abs(MASS * q * q - 1),
              "scalar_residual": abs((STIFFNESS - eigenvalue * MASS) * q) / (STIFFNESS * abs(q)) if q else math.inf}
    _accept(errors)
    return {"frequency_hz": frequency, "reference_frequency_hz": reference_hz,
            "mass_kg": MASS, "stiffness_n_per_m": STIFFNESS, "normalized_errors": errors, "limit": LIMIT}


def compare_transient(data: dict) -> dict:
    if data["status"] != "PASS":
        raise ValueError("Transient status differs from the contract")
    history = data["solver"]["time_history"]
    if len(history) != STEPS:
        raise ValueError("Transient history length differs from the contract")
    theta = 2 * math.atan(OMEGA * DT / 2)
    energy0 = STIFFNESS * U0**2 / 2
    displacement_error = velocity_error = energy_error = 0.0
    for step, row in enumerate(history, start=1):
        if row["step"] != step or abs(float(row["time"]) - step * DT) > 1e-14:
            raise ValueError("Invalid transient step or time")
        probe = row["probes"]["vertex_ux"]
        if not all(math.isfinite(float(value)) for value in (
            row["time"], probe["displacement"], probe["velocity"], row["total_energy"]
        )):
            raise ValueError("Non-finite transient data")
        displacement_error = max(displacement_error, abs(float(probe["displacement"]) - U0 * math.cos(step * theta)) / U0)
        velocity_error = max(velocity_error, abs(float(probe["velocity"]) + U0 * OMEGA * math.sin(step * theta)) / (U0 * OMEGA))
        energy_error = max(energy_error, abs(float(row["total_energy"]) - energy0) / energy0)
    errors = {"signed_displacement_history": displacement_error, "signed_velocity_history": velocity_error,
              "total_energy": energy_error}
    _accept(errors)
    return {"initial_energy_j": energy0, "mass_kg": MASS, "stiffness_n_per_m": STIFFNESS,
            "time_step_s": DT, "steps": STEPS, "normalized_errors": errors, "limit": LIMIT}


def main() -> None:
    data = json.loads(Path(sys.argv[2]).read_text(encoding="utf-8"))
    functions = {"modal": compare_modal, "transient": compare_transient}
    print(json.dumps(functions[sys.argv[1]](data), indent=2))


if __name__ == "__main__":
    main()
