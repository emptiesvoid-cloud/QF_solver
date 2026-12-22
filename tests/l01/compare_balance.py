"""Reconstruct static force and moment balances from serialized reaction entries."""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path


FORCE_SCALE = 1000.0
MOMENT_SCALE = 1000.0  # N m, using the 1 m characteristic model length.
LIMIT = 1e-8


def compare(model: dict, result: dict) -> dict:
    nodes = model["nodes"]
    loads = model["loads"]
    if loads != [{"node": 1, "dof": "UX", "value": 1000.0}]:
        raise ValueError("Unexpected force contract")
    entries = result["audit"]["equilibrium"]["reactions"]
    components = {"UX": 0, "UY": 1, "UZ": 2}
    expected = {(entry["node"], dof) for entry in model["fixed_dofs"] for dof in entry["dofs"]}
    found = set()
    forces = [[0.0, 0.0, 0.0] for _ in nodes]
    forces[1][0] = FORCE_SCALE
    reaction_values = {}
    for entry in entries:
        key = (entry["node"], entry["dof"])
        if key in found or key not in expected or not math.isfinite(float(entry["value"])):
            raise ValueError("Invalid, duplicate or unexpected reaction")
        found.add(key)
        reaction_values[key] = float(entry["value"])
        forces[key[0]][components[key[1]]] += float(entry["value"])
    if found != expected:
        raise ValueError("Missing reaction")
    resultant = [math.fsum(force[j] for force in forces) for j in range(3)]
    moments = [[xyz[1] * force[2] - xyz[2] * force[1],
                xyz[2] * force[0] - xyz[0] * force[2],
                xyz[0] * force[1] - xyz[1] * force[0]] for xyz, force in zip(nodes, forces)]
    moment = [math.fsum(row[j] for row in moments) for j in range(3)]
    residual = float(result["audit"]["equilibrium"]["free_residual_norm"])
    ratios = {"force": math.hypot(*resultant) / FORCE_SCALE,
              "moment": math.hypot(*moment) / MOMENT_SCALE,
              "free_residual": residual / FORCE_SCALE}
    reaction_error = None
    if len(model["elements"]) == 1 and model["elements"][0]["type"] == "TET4":
        if (nodes != [[0, 0, 0], [1, 0, 0], [0, 1, 0], [0, 0, 1]]
                or model["materials"] != {"solid": {"type": "isotropic_3d", "E": 210e9, "nu": 0.3}}):
            raise ValueError("Unexpected TET4 reaction reference contract")
        transverse = FORCE_SCALE * 0.3 / (1 - 0.3)
        reference = {(0, "UX"): -FORCE_SCALE, (0, "UY"): -transverse, (0, "UZ"): -transverse,
                     (2, "UX"): 0.0, (2, "UY"): transverse, (2, "UZ"): 0.0,
                     (3, "UX"): 0.0, (3, "UY"): 0.0, (3, "UZ"): transverse}
        if set(reaction_values) != set(reference):
            raise ValueError("Unexpected TET4 support contract")
        reaction_error = max(abs(reaction_values[key] - value) for key, value in reference.items())
        ratios["individual_reaction"] = reaction_error / FORCE_SCALE
    if not all(math.isfinite(value) and 0 <= value <= LIMIT for value in ratios.values()):
        raise ValueError(f"Static equilibrium limit exceeded: {ratios}")
    return {"force_imbalance_n": resultant, "moment_imbalance_nm": moment,
            "free_residual_n": residual, "maximum_individual_reaction_error_n": reaction_error,
            "normalized_errors": ratios, "limit": LIMIT}


def main() -> None:
    model = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    result = json.loads(Path(sys.argv[2]).read_text(encoding="utf-8"))
    print(json.dumps(compare(model, result), indent=2))


if __name__ == "__main__":
    main()
