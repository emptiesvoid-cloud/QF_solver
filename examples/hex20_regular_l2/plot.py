"""Make the regular HEX20 comparison from the three archived assessments."""

import argparse
import csv
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE = Path(__file__).resolve().parent
LEVELS = ("L1", "L2", "L3")
ELEMENTS = (16, 128, 432)
OBSERVABLES = {
    "tip_relative_error": "Flèche en bout",
    "energy_relative_error": "Énergie interne",
    "stress_l2_relative_error": "Contraintes (L²)",
    "reaction_l2_relative_error": "Réactions nodales (L²)",
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=HERE / "data")
    out = parser.parse_args().out
    out.mkdir(parents=True, exist_ok=True)
    records = [
        json.loads((HERE / "data" / f"regular-{level.lower()}-assessment.json").read_bytes())
        for level in LEVELS
    ]
    rows = []
    for level, count, record in zip(LEVELS, ELEMENTS, records, strict=True):
        metrics = record["metrics"]
        rows.append({
            "level": level,
            "elements": count,
            "tip_uy_m": metrics["tip_uy_m"],
            "internal_energy_J": metrics["internal_energy_J"],
            "support_moment_z_Nm": metrics["support_moment_Nm"][2],
            **{name: metrics[name] for name in OBSERVABLES},
            "stress_max_component_error_Pa": max(metrics["stress_component_max_error_Pa"]),
            "public_verdict": record["public_verdict"],
            "criteria_passed": sum(record["checks"].values()),
        })
    with (out / "regular-comparison.csv").open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)

    fig, axes = plt.subplots(2, 2, figsize=(8.6, 6), layout="constrained")
    fig.suptitle("Flexion pure HEX20 régulière • écarts à la solution analytique", weight="bold")
    for ax, (key, title) in zip(axes.flat, OBSERVABLES.items(), strict=True):
        limits = {record["limits"][key] for record in records}
        (limit,) = limits
        ax.set(title=title, ylabel="Erreur relative", ylim=(-6e-17, 8e-8))
        ax.set_yscale("symlog", linthresh=1e-16)
        ax.set_yticks([0, 1e-16, 1e-14, 1e-12, 1e-10, 1e-8])
        ax.axhline(limit, color="#a04d12", linestyle="--", label="Limite 2 × 10⁻⁸")
        ax.plot(LEVELS, [row[key] for row in rows], linestyle="None", marker="o", color="#174b82")
        ax.set_xticks(range(len(LEVELS)), [f"{level}\n{n} HEX20" for level, n in zip(LEVELS, ELEMENTS, strict=True)])
        ax.grid(axis="y", alpha=0.25)
    axes[0, 0].legend(loc="upper left", fontsize=8)
    fig.savefig(out / "regular-comparison.png", dpi=165)


if __name__ == "__main__":
    main()
