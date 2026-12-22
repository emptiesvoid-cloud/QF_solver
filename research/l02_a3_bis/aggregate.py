"""Recompute the twelve-cell table from archived outputs; never invoke FEM."""

import hashlib
import json
import math
from pathlib import Path
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

PRIOR, NEW, OUTPUT = map(Path, sys.argv[1:4])
OUTPUT.mkdir(parents=True, exist_ok=True)
FAMILIES = ("TET4", "TET10", "HEX8", "HEX20")
KEYS = ("displacement_relative_l2", "energy_error_relative", "scalar_energy_relative_error", "stress_error_relative")
ERRORS = ("e_u", "e_E", "e_s", "e_sigma")
THRESHOLDS = {
    "TET4": (0.10, 0.35, 0.05, 0.35, 1.2, 0.7),
    "TET10": (0.03, 0.15, 0.05, 0.15, 2.1, 1.4),
    "HEX8": (0.10, 0.35, 0.05, 0.35, 1.2, 0.7),
    "HEX20": (0.03, 0.15, 0.05, 0.15, 2.1, 1.4),
}
COUNTS = {
    "TET4": [(81, 3), (375, 81), (2187, 1029)],
    "TET10": [(375, 81), (2187, 1029), (14739, 10125)],
    "HEX8": [(81, 3), (375, 81), (2187, 1029)],
    "HEX20": [(243, 21), (1275, 405), (8019, 4557)],
}
NEW_CASES = {"TET4-1", "TET10-1", "HEX8-1", "HEX20-1", "TET4-2", "HEX8-2"}


def load(path):
    return json.loads(path.read_bytes())


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def row_for(family, level):
    name = f"{family}-{level}"
    folder = (NEW if name in NEW_CASES else PRIOR) / name
    origin = "A3-bis" if name in NEW_CASES else "A3"
    base = {
        "case": name,
        "origin": origin,
        "total_dofs": COUNTS[family][level - 1][0],
        "free_dofs": COUNTS[family][level - 1][1],
    }
    if not (folder / "receipt.json").exists():
        return {**base, "state": "NOT_EXECUTED_OR_INCOMPLETE", "attempts": int(folder.exists())}
    receipt = load(folder / "receipt.json")
    for name_in_receipt, expected in receipt.get("files_sha256", {}).items():
        path = folder / name_in_receipt
        if not path.is_file() or digest(path) != expected:
            raise ValueError(f"archived receipt hash mismatch: {base['case']} {name_in_receipt}")
    if not (folder / "metrics.json").exists() or not (folder / "native-result.json").exists():
        return {
            **base,
            "state": "NO_RETURNED_STATE",
            "attempts": int(receipt.get("native_started", False)),
            "supervisor": receipt.get("supervisor", {}),
        }
    native, metrics, load_check = (
        load(folder / name) for name in ("native-result.json", "metrics.json", "load-check.json")
    )
    equilibrium, q12 = native["equilibrium"], metrics["order_12"]
    fscale = float(
        np.linalg.norm(equilibrium["external_resultant"]) + np.linalg.norm(equilibrium["reaction_resultant"])
    )
    ref_length_m = 1.0
    force_numerator = float(np.linalg.norm(equilibrium["force_imbalance"]))
    moment_numerator = float(np.linalg.norm(equilibrium["moment_imbalance_about_origin"]))
    force_relative = force_numerator / max(fscale, 1e-30)
    moment_relative = moment_numerator / max(fscale * ref_length_m, 1e-30)
    internal, work = equilibrium["secant_internal_energy"], equilibrium["external_work_at_final_load"]
    work_relative = abs(2 * internal - work) / max(abs(2 * internal), abs(work), 1e-30)
    qload = max(load_check["relative_q8_q12"], load_check["analytic_force_error"], load_check["analytic_moment_error"])
    qpost = max(metrics["quadrature_relative_difference"].values())
    values = {key: q12[value] for key, value in zip(ERRORS, KEYS)}
    execution = native["solver"]["execution"]
    execution_compatible = (
        native["method"] == "direct"
        and execution.get("requested_method") == "direct"
        and execution.get("used_method") == "direct"
        and execution.get("backend") == "auto"
        and execution.get("backend_used") == "scipy"
        and execution.get("fallback_used") is False
        and execution.get("residual_failure_tolerance") == 1e-7
    )
    gates = {
        "free_residual": equilibrium["free_relative_residual"] <= 1e-8,
        "force": force_relative <= 1e-8,
        "moment": moment_relative <= 1e-8,
        "work": work_relative <= 1e-6,
        "loads": qload <= 1e-6,
        "post": qpost <= 1e-4,
        "supports": native["boundary_max"] == 0,
    }
    result = {
        **base,
        "state": "RETURNED_NATIVE",
        "api_status": native["status"],
        "attempts": 1,
        "mesh_sha256": metrics["mesh_sha256"],
        "errors": values,
        "mechanical_gates": gates,
        "free_relative": equilibrium["free_relative_residual"],
        "force_numerator_N": force_numerator,
        "force_scale_N": fscale,
        "force_relative": force_relative,
        "moment_numerator_Nm": moment_numerator,
        "moment_scale_Nm": fscale * ref_length_m,
        "reference_length_m": ref_length_m,
        "moment_relative": moment_relative,
        "work_relative": work_relative,
        "load_quadrature": qload,
        "post_quadrature": qpost,
        "internal_energy_J": internal,
        "work_J": work,
        "fixed_max_abs": native["boundary_max"],
        "execution": execution,
        "execution_compatible_with_A3": execution_compatible,
        "method": native["method"],
        "supervisor": receipt["supervisor"],
        "post_seconds": metrics["postprocess_seconds"],
        "native_seconds": native["api_seconds"],
        "receipt_sha256": digest(folder / "receipt.json"),
        "metrics_sha256": digest(folder / "metrics.json"),
        "native_sha256": digest(folder / "native-result.json"),
        "primary_sha256": digest(folder / "primary.npz"),
    }
    if level == 3:
        result["level3_precision"] = {
            key: {"value": values[key], "limit": limit, "passes": values[key] <= limit}
            for key, limit in zip(ERRORS, THRESHOLDS[family])
        }
    return result


rows = [row_for(f, level) for level in (1, 2, 3) for f in FAMILIES]
orders = {}
for family in FAMILIES:
    levels = {
        int(row["case"].split("-")[1]): row
        for row in rows
        if row["case"].startswith(family + "-") and row["state"] == "RETURNED_NATIVE"
    }
    orders[family] = {}
    for low, high in ((1, 2), (2, 3)):
        values = {}
        for key, threshold in (("e_u", THRESHOLDS[family][4]), ("e_E", THRESHOLDS[family][5])):
            a = levels.get(low, {}).get("errors", {}).get(key)
            b = levels.get(high, {}).get("errors", {}).get(key)
            value = math.log2(a / b) if a is not None and b is not None and a > 0 and b > 0 else None
            values[key] = {
                "value": value,
                "minimum": threshold,
                "passes": value >= threshold if value is not None else None,
            }
        orders[family][f"{low}->{high}"] = values
summary = {
    "schema": "l02-a3-bis-aggregate-v1",
    "fem_solve_calls": 0,
    "cases": rows,
    "orders": orders,
    "stress_scope": "stress independently reconstructed from native displacement; not native stress export",
}
(OUTPUT / "summary.json").write_text(json.dumps(summary, indent=2, allow_nan=False) + "\n", encoding="utf-8")

fig, axes = plt.subplots(1, 2, figsize=(12, 4.7), layout="constrained")
for family in FAMILIES:
    cases = [row for row in rows if row["case"].startswith(family + "-") and row["state"] == "RETURNED_NATIVE"]
    for axis, xkey in zip(axes, ("total_dofs", "free_dofs")):
        for metric, style in (("e_u", "o-"), ("e_E", "s--")):
            axis.loglog(
                [c[xkey] for c in cases], [c["errors"][metric] for c in cases], style, label=f"{family} {metric}"
            )
        axis.set_xlabel("DDL " + ("totaux" if xkey == "total_dofs" else "libres"))
        axis.set_ylabel("Erreur relative")
        axis.grid(True, which="both", alpha=0.25)
axes[1].legend(fontsize=7, ncol=2)
fig.suptitle("VV3D A3 + A3-bis — erreur de déplacement et norme d'énergie")
fig.savefig(OUTPUT / "convergence.png", dpi=180)
