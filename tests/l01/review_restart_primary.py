"""Recalculate a continuous/resumed Newmark comparison from primary JSON."""
from __future__ import annotations

import json
import math
from pathlib import Path
import sys


def review(full, resumed):
    step = int(resumed["solver"]["restart_step"])
    if not resumed["solver"]["restart_used"] or not 0 < step < 1000:
        raise ValueError("missing intermediate restart")
    reference = {row["step"]: row for row in full["solver"]["time_history"]}
    partial = resumed["solver"]["time_history"]
    if set(reference) != set(range(1, 1001)) or [r["step"] for r in partial] != list(range(step + 1, 1001)):
        raise ValueError("incomplete time histories")
    e, nu, rho, amplitude = 210e9, 0.3, 7800.0, 1e-4
    k = (e*(1-nu)/((1+nu)*(1-2*nu))) / 6
    omega, energy = math.sqrt(k/(rho/60)), k*amplitude**2/2
    errors = {"displacement": 0.0, "velocity": 0.0, "total_energy": 0.0}
    for row in partial:
        original = reference[row["step"]]
        if abs(float(row["time"]) - float(original["time"])) > 1e-14:
            raise ValueError("restart time mismatch")
        for key, scale in (("displacement", amplitude), ("velocity", amplitude*omega)):
            errors[key] = max(errors[key], abs(float(row["probes"]["vertex_ux"][key]) -
                                              float(original["probes"]["vertex_ux"][key])) / scale)
        errors["total_energy"] = max(errors["total_energy"], abs(float(row["total_energy"]) -
                                                                 float(original["total_energy"])) / energy)
    return {"restart_step": step, "compared_steps": len(partial), "normalized_errors": errors,
            "continuous_run_verdict": full.get("run_verdict"), "resumed_run_verdict": resumed.get("run_verdict")}


if __name__ == "__main__":
    full_path, resumed_path = (Path(arg) for arg in sys.argv[1:])
    print(json.dumps(review(json.loads(full_path.read_text(encoding="utf-8")),
                            json.loads(resumed_path.read_text(encoding="utf-8"))), indent=2, allow_nan=False))
