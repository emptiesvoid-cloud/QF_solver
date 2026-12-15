"""Figures from sealed CSV records. No runtime solve or mechanical evaluations."""

from pathlib import Path
import csv
import sys
import numpy as np
from matplotlib import pyplot as plt
from matplotlib.ticker import FuncFormatter

home, out = map(Path, sys.argv[1:])


def table(f):
    with (home / f).open() as fp:
        return list(csv.DictReader(fp))


navy = "#16344c"
teal = "#007b78"
red = "#b44128"
gold = "#a16c0e"
grey = "#526b7d"
plt.rcParams.update(
    {
        "font.size": 10,
        "font.family": "DejaVu Sans",
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.edgecolor": "#c3d0d5",
        "axes.labelcolor": navy,
        "xtick.color": grey,
        "ytick.color": grey,
        "text.color": navy,
        "grid.color": "#e2eaed",
        "axes.axisbelow": True,
        "legend.frameon": False,
    }
)


def setup(title, subtitle, cols=1, h=4.8):
    fig, axes = plt.subplots(1, cols, figsize=(10.5, h))
    fig.subplots_adjust(left=0.095, right=0.965, top=0.75, bottom=0.17, wspace=0.31)
    fig.text(0.045, 0.908, title, fontsize=15, weight="bold")
    fig.text(0.045, 0.826, subtitle, fontsize=10, color=grey)
    for ax in np.atleast_1d(axes):
        ax.grid(axis="y", linewidth=0.75)
    return fig, axes


def finish(fig, key):
    fig.savefig(out / (key + ".png"), dpi=165, bbox_inches="tight", pad_inches=0.24, facecolor="white")
    plt.close(fig)


def seq(t, k):
    return np.array([float(i[k]) for i in t])


def french(x, _=0):
    return f"{x:g}".replace(".", ",")


row = table("history/C48_CURVE.csv")
fig, (a, b) = setup(
    "C48   /   Deux trajectoires archivées",
    "Le travail est cumulé par trapèzes. Les résidus sont lus sur les degrés de liberté libres.",
    2,
)
for label, color in [("QF", teal), ("Aster", gold)]:
    a.plot(
        seq(row, "step"), seq(row, label + "_work_J"), c=color, label=label, lw=2, ls="--" if label == "Aster" else "-"
    )
    b.semilogy(seq(row, "step")[1:], seq(row, label + "_free_N")[1:], c=color, label=label, lw=1)
a.set(xlabel="Incrément accepté", ylabel="Travail extérieur (J)")
a.legend()
b.semilogy(seq(row, "step"), seq(row, "limit_N"), c=navy, lw=1.3, label="Limite C48")
b.semilogy(seq(row, "step"), seq(row, "historical_strict_N"), c=red, lw=1.2, ls=":", label="Indicateur strict")
b.legend(loc="upper left", ncol=2, fontsize=8, facecolor="white", frameon=True)
b.set(xlabel="Incrément accepté", ylabel="Résidu (N)", ylim=(1e-10, 4e-6))
finish(fig, "paths")
tests = table("history/C48_EVIDENCE_MATRIX.csv")
fig, a = setup(
    "C48   /   Marge des 91 observations globales",
    "Chaque point représente une erreur divisée par sa propre limite. La ligne rouge marque la limite de décision.",
    h=4.4,
)
for idx, step in enumerate([0, 12, 437, 453, 463, 471]):
    subset = [r for r in tests if int(r["step"]) == step]
    x = seq(subset, "ratio")
    a.scatter(np.linspace(idx - 0.28, idx + 0.28, len(x)), x, c=teal, s=21)
    a.text(idx, x.max() + 0.042, french(round(x.max(), 4)), ha="center", color=navy, fontsize=9)
a.axhline(1, c=red, lw=1.6)
a.set_xticks(range(6), ["0", "12", "437", "453", "463", "471"])
a.set(xlabel="Incrément retenu", ylabel="Erreur / limite", ylim=(-0.045, 1.08))
a.yaxis.set_major_formatter(FuncFormatter(french))
finish(fig, "global")
fig, (a, b) = setup(
    "Cauchy   /   Séparer récupération et trajectoire",
    "Le panneau droit concerne un autre dossier à cinématique imposée. Les familles de comparaisons restent distinctes.",
    2,
)
t = table("history/STRESS_PATHS.csv")
vals = seq(t, "count")
a.bar(range(6), 100 * vals / 580608, color=[teal if v == 0 else red for v in vals], width=0.76)
for i, n in enumerate(vals):
    a.text(i, n / 580608 * 100 + 3, f"{100 * n / 580608:.2f}".replace(".", ","), ha="center", fontsize=8)
a.set_xticks(range(6), [v["step"] for v in t])
a.set(ylabel="Composantes hors limite (%)", xlabel="Incrément · QF et Aster sur leurs trajectoires", ylim=(0, 119))
f = table("history/FIXED_KINEMATICS.csv")
stats = {r["pair"]: float(r["max_ratio"]) for r in f}
labels = ["v8 / R1", "Aster / R1", "v8 / Aster", "v8 / DOLFINx", "Aster / DOLFINx"]
v0 = [stats[k] for k in ["v8_R1", "probe_R1", "v8_probe", "v8_ref", "probe_ref"]]
b.barh(range(5), v0, color=[teal] * 3 + [red] * 2)
b.set_yticks(range(5), labels, fontsize=8)
b.axvline(1, c=navy, ls="--", lw=1)
b.set(xlabel="Maximum de l’erreur / limite · champ imposé", xlim=(0, 2.85))
for j, x in enumerate(v0):
    b.text(x + 0.05, j, french(round(x, 3)), va="center", fontsize=9)
b.xaxis.set_major_formatter(FuncFormatter(french))
fig.subplots_adjust(wspace=0.45)
finish(fig, "stress")
fig, (a, b) = setup(
    "Dérivées directionnelles   /   Tous les pas prescrits",
    "Maximum sur les directions, matériaux et champs. La bande bleue relie les deux pas de décision.",
    2,
)
fd = table("summarize/DIFFERENCES.csv")
for ax, pairs in [
    (a, [("DW", "Énergie"), ("DP", "Piola I")]),
    (b, [("Denergy", "Énergie"), ("Dforce", "Effort interne")]),
]:
    ax.axvspan(1e-6, 1e-5, color="#dceef4")
    ax.axhline(1e-8, color=red, lw=1.15, ls="--")
    for (key, label), color, mark in zip(pairs, [teal, navy], ["o", "s"], strict=True):
        selected = [r for r in fd if r["quantity"] == key]
        ax.loglog(
            seq(selected, "h"), seq(selected, "max_error"), marker=mark, color=color, label=label, lw=1.6, markersize=4
        )
    ax.set(xlabel="Pas h · " + ("point matériel" if ax is a else "TET10"), ylabel="Écart normalisé")
    ax.legend(fontsize=9)
finish(fig, "steps")
fig, a = setup(
    "TET10   /   Champ quadratique imposé",
    "Rapports des normes d’écart aux normes exactes non nulles, en %. Le critère de décision emploie les échelles SI gelées.",
)
q = table("summarize/QUADRATURE.csv")
for ix, (material, rule, color) in enumerate(
    [("0", "hammer4", teal), ("0", "code_aster_5", navy), ("0.29", "hammer4", gold), ("0.29", "code_aster_5", red)]
):
    rows = [r for r in q if r["nu"] == material and r["rule"] == rule]
    a.bar(
        np.arange(5) + 0.195 * (ix - 1.5),
        100 * seq(rows, "relative"),
        width=0.18,
        color=color,
        label=("Hammer 4" if rule == "hammer4" else "FPG5") + " · ν = " + material.replace(".", ","),
    )
a.set_yscale("log")
a.set_xticks(np.arange(5), ["Énergie", "Effort", "Tangente", "Géométrique", "Matérielle"])
a.set(ylabel="Écart relatif (%)")
a.legend(loc="upper left", ncol=2, fontsize=8)
a.set_ylim(0.002, 120)
finish(fig, "quadrature")
fig, a = setup(
    "Seuil local   /   Deux sites sensibles aux arrondis",
    "Marge signée en µPa, égale à l’écart absolu moins la limite historique. Chaque paire symétrique est représentée une fois.",
)
s = table("sensitivity/ROUNDING.csv")[::2]
for j, (key, label, col) in enumerate(
    [
        ("primary_margin_Pa", "Lecture principale", teal),
        ("second_margin_Pa", "Lecture secondaire", red),
        ("extended_margin_Pa", "70 chiffres", navy),
    ]
):
    values = seq(s, key) * 1e6
    for ix, v in enumerate(values):
        y = ix + 0.17 * (j - 1)
        a.plot([0, v], [y, y], color=col, lw=1.1)
        a.scatter(v, y, s=45, c=col, label=label if ix == 0 else None)
        a.text(
            v + (0.004 if v >= 0 else -0.004),
            y,
            french(round(v, 5)),
            va="center",
            ha="right" if v < 0 else "left",
            fontsize=9,
        )
a.axvline(0, c=grey, lw=1.15)
a.set_yticks([0, 1], ["437 · YZ/ZY", "453 · XY/YX"])
a.set(xlim=(-0.233, 0.108), ylim=(-0.48, 1.48), xlabel="Marge signée (µPa)")
a.xaxis.set_major_formatter(FuncFormatter(french))
a.legend(fontsize=9, loc="upper left")
fig.subplots_adjust(left=0.15)
finish(fig, "rounding")
