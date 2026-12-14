"""Summarize A3 captures, fixed gates and historical values without FEM calls."""

import json
import math
from pathlib import Path
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

root = Path(sys.argv[1])
out = Path(sys.argv[2])
thresholds = {
    "TET4": (0.10, 0.35, 0.05, 0.35, 1.2, 0.7),
    "TET10": (0.03, 0.15, 0.05, 0.15, 2.1, 1.4),
    "HEX8": (0.10, 0.35, 0.05, 0.35, 1.2, 0.7),
    "HEX20": (0.03, 0.15, 0.05, 0.15, 2.1, 1.4),
}
historical = {
    "TET10-2": (0.016771, 0.086922, 0.007555, 0.085713),
    "TET10-3": (0.002052, 0.023281, 0.000542, 0.023143),
    "HEX20-2": (0.004935, 0.024395, 0.000595, 0.024211),
    "HEX20-3": (0.000609, 0.005817, 0.000034, 0.005795),
    "HEX8-3": (0.017116, 0.113317, 0.012841, 0.113254),
    "TET4-3": (0.074416, 0.248065, 0.06153606862707159, 0.246878),
}
keys = ("displacement_relative_l2", "energy_error_relative", "scalar_energy_relative_error", "stress_error_relative")
rows = []
for level in (1, 2, 3):
    for family in ("TET4", "TET10", "HEX8", "HEX20"):
        name = f"{family}-{level}"
        path = root / name
        if not path.exists():
            rows.append({"case": name, "state": "NOT_EXECUTED_SERIES_OR_COMMON_STOP"})
            continue
        receipt = json.loads((path / "receipt.json").read_bytes())
        if receipt.get("state") == "NOT_EXECUTED_NATIVE_DENSE":
            rows.append({"case": name, "state": receipt["state"], "attempts": 0, "reason": receipt["reason"]})
            continue
        if receipt["supervisor"]["exit_code"] or not (path / "metrics.json").exists():
            rows.append(
                {"case": name, "state": "FAILED_OR_TIMEOUT", "attempts": 1, "supervisor": receipt["supervisor"]}
            )
            continue
        metrics = json.loads((path / "metrics.json").read_bytes())
        native = json.loads((path / "native-result.json").read_bytes())
        load = json.loads((path / "load-check.json").read_bytes())
        e = native["equilibrium"]
        q = metrics["order_12"]
        fscale = np.linalg.norm(e["external_resultant"]) + np.linalg.norm(e["reaction_resultant"])
        normforce = float(np.linalg.norm(e["force_imbalance"]) / max(fscale, 1e-30))
        normmoment = float(np.linalg.norm(e["moment_imbalance_about_origin"]) / max(fscale, 1e-30))
        energy = abs(2 * e["secant_internal_energy"] - e["external_work_at_final_load"]) / max(
            abs(2 * e["secant_internal_energy"]), abs(e["external_work_at_final_load"]), 1e-30
        )
        qload = max(load["relative_q8_q12"], load["analytic_force_error"], load["analytic_moment_error"])
        qpost = max(metrics["quadrature_relative_difference"].values())
        values = [q[k] for k in keys]
        native_scalar = abs(e["secant_internal_energy"] - q["scalar_energy_j"]) / max(
            abs(e["secant_internal_energy"]), 1e-30
        )
        gates = {
            "free_residual": e["free_relative_residual"] <= 1e-8,
            "energy_identity": energy <= 1e-6,
            "force": normforce <= 1e-8,
            "moment": normmoment <= 1e-8,
            "load_q8_q12": qload <= 1e-6,
            "post_q8_q12": qpost <= 1e-4,
            "support": native["boundary_max"] == 0,
        }
        limits = thresholds[family]
        l3 = (
            {
                k: {"value": v, "limit": limit, "passes": v <= limit}
                for k, v, limit in zip(("e_u", "e_E", "e_s", "e_sigma"), values, limits)
            }
            if level == 3
            else None
        )
        rows.append(
            {
                "case": name,
                "state": "RETURNED_NATIVE",
                "api_status": native["status"],
                "attempts": 1,
                "errors": dict(zip(("e_u", "e_E", "e_s", "e_sigma"), values)),
                "historical_values": historical[name],
                "historical_difference": [a - b for a, b in zip(values, historical[name])],
                "historical_note": "Six-digit table approximations except TET4-3 scalar energy; not original exact sidecars",
                "l3_gates": l3,
                "mechanical_gates": gates,
                "free_relative": e["free_relative_residual"],
                "energy_identity": energy,
                "force_relative": normforce,
                "moment_relative": normmoment,
                "load_quadrature": qload,
                "post_quadrature": qpost,
                "energy_q12_vs_native": native_scalar,
                "fixed_max_abs": native["boundary_max"],
                "internal_energy_J": e["secant_internal_energy"],
                "work_J": e["external_work_at_final_load"],
                "solver_execution": native["solver"].get("execution", {}),
                "times": {
                    "post": metrics["postprocess_seconds"],
                    "child_total": metrics["total_child_seconds"],
                    "job_elapsed": receipt["supervisor"]["elapsed_seconds"],
                },
                "resources": receipt["supervisor"],
            }
        )
orders = {}
for family in thresholds:
    bylevel = {
        int(row["case"].split("-")[1]): row
        for row in rows
        if row["case"].startswith(family + "-") and row["state"] == "RETURNED_NATIVE"
    }
    family_orders = {}
    for low, high in ((1, 2), (2, 3)):
        label = f"{low}->{high}"
        if low not in bylevel or high not in bylevel:
            family_orders[label] = {"state": "NOT_AVAILABLE"}
            continue
        values = {k: math.log2(bylevel[low]["errors"][k] / bylevel[high]["errors"][k]) for k in ("e_u", "e_E")}
        family_orders[label] = {
            "state": "OBSERVED",
            **values,
            "limits": {"e_u": thresholds[family][4], "e_E": thresholds[family][5]},
        }
    orders[family] = family_orders
out.joinpath("summary.json").write_text(
    json.dumps({"cases": rows, "orders": orders, "reference_solve_calls": 0}, indent=2, allow_nan=False) + "\n"
)
fig, axes = plt.subplots(1, 2, figsize=(11, 4.7), layout="constrained")
for family in ("TET4", "TET10", "HEX8", "HEX20"):
    cases = [row for row in rows if row["case"].startswith(family + "-") and row["state"] == "RETURNED_NATIVE"]
    for axis, xkey in zip(axes, ("total", "free")):
        counts = {
            "TET4": [(81, 3), (375, 81), (2187, 1029)],
            "TET10": [(375, 81), (2187, 1029), (14739, 10125)],
            "HEX8": [(81, 3), (375, 81), (2187, 1029)],
            "HEX20": [(243, 21), (1275, 405), (8019, 4557)],
        }
        xx = [counts[family][int(c["case"][-1]) - 1][0 if xkey == "total" else 1] for c in cases]
        for metric, style in (("e_u", "o-"), ("e_E", "s--")):
            axis.loglog(xx, [c["errors"][metric] for c in cases], style, label=f"{family} {metric}")
        axis.set_xlabel("DDL " + ("totaux" if xkey == "total" else "libres"))
        axis.set_ylabel("Erreur relative")
        axis.grid(True, which="both", alpha=0.2)
axes[1].legend(fontsize=7, ncol=2)
fig.suptitle("VV3D A3 — points natifs disponibles, niveaux 1 absents")
fig.savefig(out / "convergence.png", dpi=180)
