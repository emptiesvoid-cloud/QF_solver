"""Compare a planar membrane patch and reconstruct its reaction wrench."""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path


LIMIT = 1e-8


def compare(model: dict, result: dict) -> dict:
    if result["status"] != "PASS":
        raise ValueError("Solver did not return PASS")
    rows = {row["node"]: row["dofs"] for row in result["displacements"]}
    target = {(1, "UX"): 0.02, (2, "UX"): 0.02, (2, "UY"): -0.005, (3, "UY"): -0.005}
    errors = {f"{node}_{dof}": abs(float(rows[node][dof]) - expected) / abs(expected)
              for (node, dof), expected in target.items()}
    expected_reactions = {(item["node"], dof) for item in model["fixed_dofs"] for dof in item["dofs"]}
    reactions = result["audit"]["equilibrium"]["reactions"]
    seen = set()
    forces = [[0.0] * 3 for _ in model["nodes"]]
    couples = [[0.0] * 3 for _ in model["nodes"]]
    forces[1][0] = forces[2][0] = 1.0
    indices = {"UX": 0, "UY": 1, "UZ": 2, "RX": 0, "RY": 1, "RZ": 2}
    for reaction in reactions:
        key = (reaction["node"], reaction["dof"])
        value = float(reaction["value"])
        if key in seen or key not in expected_reactions or not math.isfinite(value):
            raise ValueError("Invalid, duplicate or unexpected reaction")
        seen.add(key)
        (forces if key[1].startswith("U") else couples)[key[0]][indices[key[1]]] += value
    if seen != expected_reactions:
        raise ValueError("Missing reaction")
    net_force = [math.fsum(force[j] for force in forces) for j in range(3)]
    moments = [[xyz[1] * force[2] - xyz[2] * force[1] + couple[0],
                xyz[2] * force[0] - xyz[0] * force[2] + couple[1],
                xyz[0] * force[1] - xyz[1] * force[0] + couple[2]]
               for xyz, force, couple in zip(model["nodes"], forces, couples)]
    net_moment = [math.fsum(moment[j] for moment in moments) for j in range(3)]
    residual = float(result["audit"]["equilibrium"]["free_residual_norm"])
    balance = {"force": math.hypot(*net_force) / 2, "moment": math.hypot(*net_moment) / 2,
               "free_residual": residual / 2}
    if not all(math.isfinite(value) and 0 <= value <= LIMIT for value in [*errors.values(), *balance.values()]):
        raise ValueError(f"Membrane or balance limit exceeded: {errors}, {balance}")
    return {"displacement_reference_m": {f"{node}_{dof}": value for (node, dof), value in target.items()},
            "displacement_relative_errors": errors, "force_imbalance_n": net_force,
            "moment_imbalance_nm": net_moment, "balance_normalized_errors": balance, "limit": LIMIT}


def main() -> None:
    model = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    result = json.loads(Path(sys.argv[2]).read_text(encoding="utf-8"))
    print(json.dumps(compare(model, result), indent=2))


if __name__ == "__main__":
    main()
