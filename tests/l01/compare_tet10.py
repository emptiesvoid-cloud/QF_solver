"""Analytical comparator for a one-free-DOF straight-sided TET10."""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path


E = 210.0e9
NU = 0.3
FORCE = 1000.0
LAMBDA = E * NU / ((1 + NU) * (1 - 2 * NU))
MU = E / (2 * (1 + NU))
MODULUS = LAMBDA + 2 * MU
REFERENCE_U = 10 * FORCE / MODULUS
REFERENCE_ENERGY = FORCE * REFERENCE_U / 2


def compare(data: dict) -> dict:
    if data["status"] != "PASS":
        raise ValueError("Solver did not return PASS")
    rows = {row["node"]: row["dofs"] for row in data["displacements"]}
    displacement = float(rows[1]["UX"])
    displacement_error = abs(displacement - REFERENCE_U) / REFERENCE_U
    points = data["element_results"][0]["integration_points"]
    if len(points) != 4:
        raise ValueError("Expected the four integration points of the straight-sided case")
    stress_scale = MODULUS * REFERENCE_U
    stress_error = 0.0
    energy = 0.0
    for point in points:
        x = float(point["coordinates"][0])
        strain = point["strain"]
        stress = point["stress"]
        weight = float(point["weight"])
        if not math.isfinite(x) or not math.isfinite(weight) or len(strain) != 6 or len(stress) != 6:
            raise ValueError("Invalid integration-point data")
        if not all(math.isfinite(float(value)) for value in [*strain, *stress]):
            raise ValueError("Non-finite integration-point data")
        factor = (4 * x - 1) * REFERENCE_U
        reference = (MODULUS * factor, LAMBDA * factor, LAMBDA * factor, 0, 0, 0)
        stress_error = max(stress_error, *(abs(float(a) - b) / stress_scale for a, b in zip(stress, reference)))
        energy += weight * sum(float(a) * float(b) for a, b in zip(stress, strain)) / 2
    energy_error = abs(energy - REFERENCE_ENERGY) / REFERENCE_ENERGY
    errors = {"displacement": displacement_error, "stress": stress_error, "energy": energy_error}
    if not all(math.isfinite(value) and value <= 1e-8 for value in errors.values()):
        raise ValueError(f"Analytical error exceeds limit: {errors}")
    return {"reference_displacement_m": REFERENCE_U, "displacement_m": displacement,
            "reference_energy_j": REFERENCE_ENERGY, "derived_energy_j": energy,
            "stress_normalization_pa": stress_scale, "normalized_errors": errors, "limit": 1e-8}


def main() -> None:
    data = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    print(json.dumps(compare(data), indent=2))


if __name__ == "__main__":
    main()
