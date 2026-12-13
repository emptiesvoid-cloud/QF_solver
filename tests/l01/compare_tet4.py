"""Compare a serialized public TET4 result to the analytical L01 contract."""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path


E = 210.0e9
NU = 0.3
FORCE = 1000.0
VOLUME = 1.0 / 6.0
LAMBDA = E * NU / ((1 + NU) * (1 - 2 * NU))
MU = E / (2 * (1 + NU))
U = FORCE / (VOLUME * (LAMBDA + 2 * MU))


def compare(data: dict) -> dict:
    if data["status"] != "PASS":
        raise ValueError("Solver did not return PASS")
    rows = {row["node"]: row["dofs"] for row in data["displacements"]}
    stress = data["element_results"][0]["stress"]
    strain = data["element_results"][0]["strain"]
    energy = VOLUME * sum(a * b for a, b in zip(stress, strain)) / 2
    expected = {"ux_m": U, "sxx_pa": FORCE / VOLUME, "syy_pa": LAMBDA * U,
                "szz_pa": LAMBDA * U, "energy_j": FORCE * U / 2}
    actual = {"ux_m": rows[1]["UX"], "sxx_pa": stress[0], "syy_pa": stress[1],
              "szz_pa": stress[2], "energy_j": energy}
    errors = {key: abs(float(actual[key]) - value) / abs(value) for key, value in expected.items()}
    zero = {"uy_m": abs(rows[1]["UY"]), "uz_m": abs(rows[1]["UZ"]),
            "shear_max_pa": max(abs(value) for value in stress[3:])}
    if not all(math.isfinite(value) and value <= 1e-8 for value in errors.values()):
        raise ValueError(f"Analytical error exceeds limit: {errors}")
    if not all(math.isfinite(value) for value in zero.values()) or max(zero["uy_m"], zero["uz_m"]) > 1e-16 or zero["shear_max_pa"] > 1e-6:
        raise ValueError(f"Zero-reference error exceeds limit: {zero}")
    return {"reference": expected, "observed": actual, "relative_error": errors,
            "zero_absolute_error": zero, "relative_limit": 1e-8}


def main() -> None:
    data = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    print(json.dumps(compare(data), indent=2))


if __name__ == "__main__":
    main()
