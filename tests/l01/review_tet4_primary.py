"""Independent arithmetic review of one serialized L01 TET4 result; no solver import."""
from __future__ import annotations

import json
import math
from pathlib import Path
import sys


def review(model, result):
    e, nu, force, volume = 210e9, 0.3, 1000.0, 1 / 6
    lame = e * nu / ((1 + nu) * (1 - 2 * nu))
    shear = e / (2 * (1 + nu))
    exact_u = force / (volume * (lame + 2 * shear))
    rows = result["displacements"]
    if len(rows) != 4 or {r["node"] for r in rows} != {0, 1, 2, 3}:
        raise ValueError("unexpected nodal rows")
    disp = {r["node"]: [float(r["dofs"][k]) for k in ("UX", "UY", "UZ")] for r in rows}
    element = result["element_results"][0]
    stress, strain = element["stress"], element["strain"]
    if len(stress) != 6 or len(strain) != 6:
        raise ValueError("unexpected field dimensions")
    g = [[disp[j + 1][i] - disp[0][i] for j in range(3)] for i in range(3)]
    strain_from_u = [g[0][0], g[1][1], g[2][2], g[0][1] + g[1][0],
                     g[1][2] + g[2][1], g[0][2] + g[2][0]]
    expected_stress = [force / volume, lame * exact_u, lame * exact_u, 0, 0, 0]
    exact_energy = force * exact_u / 2
    field_energy = volume * math.fsum(float(stress[i]) * float(strain[i]) for i in range(6)) / 2
    work_half = force * disp[1][0] / 2
    reactions = result["audit"]["equilibrium"]["reactions"]
    reaction_map = {(r["node"], r["dof"]): float(r["value"]) for r in reactions}
    if len(reactions) != 9 or len(reaction_map) != 9:
        raise ValueError("unexpected reactions")
    transverse = volume * lame * exact_u
    expected_reactions = {(0, "UX"): -force, (0, "UY"): -transverse, (0, "UZ"): -transverse,
                          (2, "UX"): 0, (2, "UY"): transverse, (2, "UZ"): 0,
                          (3, "UX"): 0, (3, "UY"): 0, (3, "UZ"): transverse}
    if set(reaction_map) != set(expected_reactions):
        raise ValueError("reaction identity mismatch")
    forces = [[0.0, 0.0, 0.0] for _ in model["nodes"]]
    forces[1][0] = force
    for (node, dof), value in reaction_map.items():
        forces[node][("UX", "UY", "UZ").index(dof)] += value
    resultant = [math.fsum(row[i] for row in forces) for i in range(3)]
    moments = [[x[1]*f[2]-x[2]*f[1], x[2]*f[0]-x[0]*f[2], x[0]*f[1]-x[1]*f[0]]
               for x, f in zip(model["nodes"], forces)]
    moment = [math.fsum(row[i] for row in moments) for i in range(3)]
    return {"status": result["status"], "run_verdict": result.get("run_verdict"),
            "traceability": result["audit"]["qualification"]["traceability"],
            "ux_m": disp[1][0], "ux_relative_error": abs(disp[1][0] - exact_u) / exact_u,
            "maximum_stress_error_pa": max(abs(float(a) - b) for a, b in zip(stress, expected_stress)),
            "maximum_strain_compatibility_error": max(abs(float(a) - b) for a, b in zip(strain, strain_from_u)),
            "maximum_support_displacement_m": max(abs(v) for n in (0, 2, 3) for v in disp[n]),
            "maximum_reaction_error_n": max(abs(reaction_map[k] - v) for k, v in expected_reactions.items()),
            "resultant_n": resultant, "moment_nm": moment,
            "free_residual_n": result["audit"]["equilibrium"]["free_residual_norm"],
            "reconstructed_energy_j": field_energy, "external_work_half_j": work_half,
            "reference_energy_j": exact_energy}


if __name__ == "__main__":
    model_path, result_path = (Path(arg) for arg in sys.argv[1:])
    print(json.dumps(review(json.loads(model_path.read_text(encoding="utf-8")),
                            json.loads(result_path.read_text(encoding="utf-8"))), indent=2, allow_nan=False))
