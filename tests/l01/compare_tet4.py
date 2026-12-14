"""Compare a serialized public TET4 result with the analytical contract."""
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
RELATIVE_LIMIT = 1e-8
DISPLACEMENT_ZERO_LIMIT = 1e-16
STRAIN_ZERO_LIMIT = 1e-16
STRESS_ZERO_LIMIT = 1e-6


def compare(data: dict) -> dict:
    if data["status"] != "PASS":
        raise ValueError("Solver did not return PASS")
    if (data.get("node_count"), data.get("element_count"), data.get("ndof")) != (4, 1, 12):
        raise ValueError("Unexpected model dimensions")
    rows = {}
    for row in data["displacements"]:
        node = row["node"]
        if type(node) is not int or node not in range(4) or node in rows:
            raise ValueError("Invalid or duplicate node")
        dofs = row["dofs"]
        if set(dofs) != {"UX", "UY", "UZ"} or not all(math.isfinite(float(v)) for v in dofs.values()):
            raise ValueError("Invalid displacement DOFs")
        rows[node] = {key: float(value) for key, value in dofs.items()}
    if set(rows) != set(range(4)):
        raise ValueError("Missing node")
    elements = data["element_results"]
    if len(elements) != 1 or elements[0].get("element") != 0 or elements[0].get("type") != "TET4":
        raise ValueError("Unexpected element results")
    stress, strain = (elements[0][name] for name in ("stress", "strain"))
    if any(not isinstance(v, list) or len(v) != 6 or not all(math.isfinite(float(x)) for x in v) for v in (stress, strain)):
        raise ValueError("Invalid field dimensions or nonfinite values")
    stress, strain = [float(x) for x in stress], [float(x) for x in strain]
    # Unit tetrahedron: gradients are [-1,-1,-1], [1,0,0], [0,1,0], [0,0,1].
    gradient = [[rows[j + 1][dof] - rows[0][dof] for j in range(3)] for dof in ("UX", "UY", "UZ")]
    compatible = [gradient[0][0], gradient[1][1], gradient[2][2],
                  gradient[0][1] + gradient[1][0], gradient[1][2] + gradient[2][1],
                  gradient[0][2] + gradient[2][0]]
    reference = {"ux_m": U, "sxx_pa": FORCE / VOLUME, "syy_pa": LAMBDA * U,
                 "szz_pa": LAMBDA * U, "strain_xx": U,
                 "reconstructed_energy_j": FORCE * U / 2, "external_work_half_j": FORCE * U / 2}
    actual = {"ux_m": rows[1]["UX"], "sxx_pa": stress[0], "syy_pa": stress[1],
              "szz_pa": stress[2], "strain_xx": strain[0],
              "reconstructed_energy_j": VOLUME * math.fsum(stress[i] * strain[i] for i in range(6)) / 2,
              "external_work_half_j": FORCE * rows[1]["UX"] / 2}
    errors = {key: abs(actual[key] - value) / abs(value) for key, value in reference.items()}
    if not all(math.isfinite(value) and value <= RELATIVE_LIMIT for value in errors.values()):
        raise ValueError(f"Analytical error exceeds limit: {errors}")
    zero = {"support_displacement_m": max(abs(v) for n in (0, 2, 3) for v in rows[n].values()),
            "free_transverse_displacement_m": max(abs(rows[1][d]) for d in ("UY", "UZ")),
            "strain": max(abs(v) for v in strain[1:]),
            "stress_pa": max(abs(v) for v in stress[3:]),
            "strain_compatibility": max(abs(strain[i] - compatible[i]) for i in range(6))}
    if (max(zero["support_displacement_m"], zero["free_transverse_displacement_m"]) > DISPLACEMENT_ZERO_LIMIT
            or zero["strain"] > STRAIN_ZERO_LIMIT or zero["stress_pa"] > STRESS_ZERO_LIMIT
            or zero["strain_compatibility"] > STRAIN_ZERO_LIMIT):
        raise ValueError(f"Zero-reference or compatibility error exceeds limit: {zero}")
    return {"reference": reference, "observed": actual, "relative_error": errors,
            "zero_absolute_error": zero, "relative_limit": RELATIVE_LIMIT,
            "absolute_limits": {"displacement_m": DISPLACEMENT_ZERO_LIMIT, "strain": STRAIN_ZERO_LIMIT,
                                "strain_compatibility": STRAIN_ZERO_LIMIT, "stress_pa": STRESS_ZERO_LIMIT}}


def main() -> None:
    print(json.dumps(compare(json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))), indent=2))


if __name__ == "__main__":
    main()
