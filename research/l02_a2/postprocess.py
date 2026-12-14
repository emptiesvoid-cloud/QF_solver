"""Read and summarize completed L02-A2 artifacts. No assembly or solves."""

from decimal import Decimal as D, localcontext
from hashlib import sha256
import json
from pathlib import Path
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

root = Path(sys.argv[1])
output = Path(sys.argv[2])
summary = []
with localcontext() as context:
    context.prec = 100
    for mesh in ("0", "1", "2", "3"):
        for family in ("full", "sri", "l1"):
            case = root / f"{family}-{mesh}"
            receipt = json.loads((case / "receipt.json").read_bytes())
            for name in ("result.json", "state.npz", "model.json"):
                assert receipt["files_sha256"][name] == sha256((case / name).read_bytes()).hexdigest()
            d = json.loads((case / "result.json").read_bytes())
            model = json.loads((case / "model.json").read_bytes())
            assert receipt["supervisor"]["exit_code"] == 0 and not receipt["supervisor"]["stop_reason"]
            assert receipt["supervisor"]["active_processes_after"] == 0
            assert d["global_solves"] == 1 and d["updates"] <= 8
            assert d["mesh"] == model["mesh"] and d["family"] == family
            with np.load(case / "state.npz", allow_pickle=False) as data:
                hi, lo, free = data["displacement_hi"], data["displacement_lo"], data["free"]
            u = [D(x) for x in d["displacement_decimal"]]
            assert len(u) == len(model["coordinates_exact"]) * 3 and len(free) == d["free_dofs"]
            readout = sum(
                (D(weight.split("/")[0]) / D(weight.split("/")[1]) if "/" in weight else D(weight)) * u[3 * node + 2]
                for node, weight in model["tip_node_weights"]
            )
            assert abs(readout - D(d["weighted_uz_m"])) < D("1e-70")
            word_error = max(abs(v - D.from_float(float(h)) - D.from_float(float(low))) for v, h, low in zip(u, hi, lo))
            balances = {}
            for name, pair in d["balances"].items():
                numerator, scale = map(D, pair)
                scaled = numerator / scale if scale else (D(0) if numerator == 0 else D("Infinity"))
                historical_denominator = max(D(1), scale)
                balances[name] = {
                    "numerator": str(numerator),
                    "physical_denominator": str(scale),
                    "physical_ratio": str(scaled),
                    "historical_denominator": str(historical_denominator),
                    "historical_ratio": str(numerator / historical_denominator),
                    "physical_pass": scaled <= D("1e-10"),
                    "historical_pass": numerator / historical_denominator <= D("1e-10"),
                }
            # Nominal certified interval is scaled by 1e-5, with exact endpoints from A1.
            from fractions import Fraction

            lower = (
                D(Fraction("39668036121770942941526160240439197/81129638414606681695789005144064").numerator)
                / D(Fraction("39668036121770942941526160240439197/81129638414606681695789005144064").denominator)
                * D("1e-5")
            )
            upperf = Fraction(
                "331275693871094010811811673401478299863850100656179516490567/670840697640778999272055336284979200000000000000000000000"
            )
            upper = D(upperf.numerator) / D(upperf.denominator) * D("1e-5")
            value = -readout
            error_max = max(abs(value / lower - 1), abs(value / upper - 1))
            error_min = max(D(0), 1 - value / lower, value / upper - 1)
            fields = d["fields"]
            energy = D(fields["energy_J"]["deviatoric"]) + D(fields["energy_J"]["volumetric"])
            closure = abs(2 * energy - D(d["full_work_Nm"])) / abs(D(d["full_work_Nm"]))
            assert closure < D("1e-40")
            summary.append(
                {
                    "case": f"{family}-{mesh}",
                    "mesh": d["mesh"],
                    "family": family,
                    "status": d["status"],
                    "weighted_mm": str(readout * 1000),
                    "reference_error_min": str(error_min),
                    "reference_error_max": str(error_max),
                    "within_2_percent": error_max <= D(".02"),
                    "compliance_Nm": d["compliance_Nm"],
                    "history": d["history"],
                    "updates": d["updates"],
                    "native_ratio": d["native_csr_ratio"],
                    "rounded_ratio": d["rounded_binary64_ratio"],
                    "balances": balances,
                    "energy_closure_relative": str(closure),
                    "energy_J": fields["energy_J"],
                    "max_rotation_rad": fields["max_rotation_vector"],
                    "max_gradient": fields["max_gradient_frobenius"],
                    "green_ratio": fields["ratio_max_quadratic_to_max_linear"],
                    "l1_stationarity": fields["l1_stationarity_N"],
                    "condition2_64": d["matrix_condition2_64"],
                    "min_eigenvalue_64": d["matrix_eigenvalue_min_64"],
                    "times": d["times_seconds"],
                    "job": receipt["supervisor"],
                    "two_word_roundoff_max": str(word_error),
                }
            )
(output / "summary.json").write_text(json.dumps({"cases": summary, "global_solves": 0}, indent=2) + "\n")
fig, axes = plt.subplots(1, 2, figsize=(11, 4.8), layout="constrained")
labels = ["M0\n2×1×1", "M1\n4×2×2", "M2\n8×4×4", "H\n16×2×2"]
for family, label in [("full", "HEX8 complet"), ("sri", "SRI divergence moyenne"), ("l1", "L1 par paires")]:
    rows = [s for s in summary if s["family"] == family]
    values = [abs(float(s["weighted_mm"])) for s in rows]
    errors = [100 * float(s["reference_error_max"]) for s in rows]
    for ax, vals in zip(axes, (values, errors)):
        ax.plot(range(3), vals[:3], marker="o", label=label)
        ax.scatter([3], [vals[3]], marker="D", s=30)
axes[0].axhspan(4.88946295, 4.93821700, alpha=0.16, color="black", label="Intervalle continu nominal")
axes[0].set_ylabel("Module de la flèche pondérée (mm)")
axes[1].set_yscale("log")
axes[1].axhline(2, color="black", linestyle="--", label="Seuil 2 %")
axes[1].set_ylabel("Erreur maximale sur l’intervalle (%)")
for ax in axes:
    ax.set_xticks(range(4), labels)
    ax.grid(alpha=0.25)
    ax.axvline(2.5, color="grey", linestyle=":", linewidth=0.8)
    ax.legend(fontsize=8)
fig.suptitle("L02-A2 — M0/M1/M2 et comparaison H distincte")
fig.savefig(output / "comparaison.png", dpi=180)
