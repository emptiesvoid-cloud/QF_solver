"""Regenerate the F36 plots and signed differences from the archived CSVs."""

import argparse
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

HERE = Path(__file__).resolve().parent
DATA = HERE / "data"
QF = "#174b82"
ASTER = "#b45d16"


def load_plots(out):
    data = np.genfromtxt(DATA / "common-loads.csv", delimiter=",", names=True, dtype=None, encoding="utf-8")
    p = data["p"]
    steps = data["step"]
    if (
        not np.array_equal(data["increment"], np.arange(57))
        or steps[0] != 0
        or steps[-1] != 3768
        or np.any(np.diff(steps) <= 0)
        or not np.array_equal(p, steps / 2512)
    ):
        raise ValueError("Expected the initial state and 56 increments on the archived F36 load grid")

    fig, axes = plt.subplots(1, 2, figsize=(9.2, 4), layout="constrained")
    fig.suptitle("F36 TET10 • mêmes charges archivées", weight="bold")
    observables = (
        ("qf_tip_mean_m", "aster_tip_mean_m", "UZ moyen en bout (m)"),
        ("energy_qf_hammer4_J", "energy_aster_hammer4_J", "Énergie sur Hammer4 (J)"),
    )
    for ax, (qf, aster, label) in zip(axes, observables, strict=True):
        ax.plot(p, data[qf], color=QF, linewidth=2.5, label="QF Solver · Hammer4")
        ax.plot(p, data[aster], "--", color=ASTER, linewidth=1.4, label="Code_Aster · FPG5")
        ax.set(xlabel="Facteur de charge p", ylabel=label)
        ax.grid(alpha=0.22)
    axes[0].legend(loc="upper left", fontsize=8)
    fig.savefig(out / "load-curves.png", dpi=165)
    plt.close(fig)

    tip_m = data["aster_tip_mean_m"] - data["qf_tip_mean_m"]
    energy_j = data["energy_aster_hammer4_J"] - data["energy_qf_hammer4_J"]
    energy_native_j = data["energy_aster_fpg5_J"] - data["energy_qf_hammer4_J"]
    with (out / "common-load-differences.csv").open("w", newline="", encoding="utf-8") as file:
        np.savetxt(
            file,
            np.column_stack((data["step"], p, tip_m, energy_j, energy_native_j)),
            delimiter=",",
            fmt=("%d", "%.17g", "%.17g", "%.17g", "%.17g"),
            comments="",
            header="qf_step,p,aster_minus_qf_tip_m,aster_minus_qf_energy_hammer4_J,aster_minus_qf_energy_native_J",
        )

    fig, axes = plt.subplots(1, 2, figsize=(9.2, 4), layout="constrained")
    fig.suptitle("F36 • écarts signés Code_Aster − QF Solver", weight="bold")
    axes[0].plot(p, tip_m * 1e6, color=QF, marker=".", markersize=3)
    axes[0].set_ylabel("Écart sur UZ moyen (µm)")
    axes[1].plot(p, energy_j * 1e3, color=QF, label="Hammer4 commun")
    axes[1].plot(p, energy_native_j * 1e3, "--", color=ASTER, label="Règles de résolution")
    axes[1].set_ylabel("Écart sur l’énergie (mJ)")
    axes[1].legend(loc="upper left", fontsize=8)
    for ax in axes:
        ax.axhline(0, color="#777777", linewidth=0.7)
        ax.set_xlabel("Facteur de charge p")
        ax.grid(alpha=0.22)
    fig.savefig(out / "common-load-differences.png", dpi=165)
    plt.close(fig)


def deformation(out):
    nodes = np.loadtxt(DATA / "terminal-nodes.csv", delimiter=",", skiprows=1)
    reference = nodes[:, 1:4]
    fig, axes = plt.subplots(2, 1, figsize=(8.4, 6.7), sharex=True, sharey=True, layout="constrained")
    rows = (
        ("QF Solver · Hammer4", QF, reference + nodes[:, 4:7]),
        ("Code_Aster · FPG5", ASTER, reference + nodes[:, 7:10]),
    )
    fig.suptitle("F36 • déformées à p = 1,5, échelle ×1", weight="bold")
    for ax, (label, color, current) in zip(axes, rows, strict=True):
        ax.scatter(reference[:, 0], reference[:, 2], s=3, c="#9ba4ac", label="État initial")
        ax.scatter(current[:, 0], current[:, 2], s=3, c=color, alpha=0.55, label=label)
        ax.set(xlabel="X (m)", ylabel="Z (m)", aspect="equal")
        ax.label_outer()
        ax.grid(alpha=0.18)
        ax.legend(loc="upper left", fontsize=8, markerscale=2.4)
    fig.savefig(out / "terminal-deformation.png", dpi=165)
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=DATA)
    out = parser.parse_args().out
    out.mkdir(parents=True, exist_ok=True)
    load_plots(out)
    deformation(out)


if __name__ == "__main__":
    main()
