"""Illustrations from the recorded results. The constructed difference is never called an eigenvector."""

from pathlib import Path
import csv
import sys
import numpy as np
from threadpoolctl import threadpool_info
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap, PowerNorm
from matplotlib.ticker import FuncFormatter


h, out = map(Path, sys.argv[1:3])
assert all(z["num_threads"] == 1 for z in threadpool_info())
blue = "#17344E"
teal = "#00766F"
rust = "#B4471A"
gray = "#4B6579"
colors = [teal, rust]
light = "#DCE6E9"
plt.rcParams.update(
    {
        "font.size": 11,
        "font.family": "DejaVu Sans",
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.edgecolor": light,
        "axes.labelcolor": gray,
        "text.color": blue,
        "ytick.color": gray,
        "xtick.color": gray,
        "legend.frameon": False,
        "axes.labelpad": 7,
    }
)
a = h / "analysis"
loc = h / "figures-localize"
d = h / "figures-doublet"


def rows(f):
    with f.with_suffix(".csv").open() as stream:
        return list(csv.DictReader(stream))


def fr(x, n=2):
    return f"{x:.{n}f}".replace(".", ",")


def start(title, subtitle, height=5.1):
    f = plt.figure(figsize=(11.5, height))
    f.text(0.045, 0.941, title, weight="bold", fontsize=17, va="top")
    f.text(0.045, 0.842, subtitle, color=gray, fontsize=10.4, va="top")
    return f


def axes(f, rect):
    ax = f.add_axes(rect)
    ax.set_axisbelow(True)
    ax.grid(axis="y", color=light, lw=0.7)
    ax.yaxis.set_major_formatter(FuncFormatter(lambda x, pos: f"{x:g}".replace(".", ",")))
    return ax


def finish(f, key):
    f.savefig(out / (key + ".png"), dpi=140, facecolor="white", metadata={"Title": key})
    plt.close(f)


m = rows(a / "SPECTRAL_RESULTS")
fig = start(
    "Douze directions convergées par opérateur",
    "Métrique historique (u, Lθ). Les résidus sont évalués sur la rigidité directe, après la recherche inverse.",
)
ax = axes(fig, [0.097, 0.16, 0.37, 0.53])
bx = axes(fig, [0.594, 0.16, 0.375, 0.53])
for o in (0, 1):
    sel = [v for v in m if int(v["operator"]) == o]
    x = np.arange(1, 13) + (o - 0.5) * 0.24
    for target, k in ((ax, "lambda_Npm"), (bx, "relative")):
        target.scatter(
            x, [float(v[k]) for v in sel], s=37, marker=("o", "D")[o], color=colors[o], label=("K₀", "K₁")[o], zorder=4
        )
        target.set_xticks(range(1, 13))
        target.set_xlabel("Rang dans la sélection")
ax.set_ylim(0, 23)
ax.set_ylabel("Valeur propre (N/m)")
ax.legend(loc="lower right", ncols=2)
bx.set_yscale("log")
bx.set_ylim(1e-10, 4e-6)
bx.set_ylabel("Résidu relatif")
bx.axhline(1e-6, ls="--", color=blue)
bx.text(6.5, 1.35e-6, "Limite de recevabilité", ha="center", fontsize=10)
finish(fig, "01-spectre")

fig = start(
    "Le doublet se concentre au bord libre",
    "Part de l’énergie des deux premières directions sur les 48 bandes et les quatre files. Échelle commune en %.",
    6.15,
)
raw = rows(a / "LOCALIZATION")

cmap = LinearSegmentedColormap.from_list("ocean", ["#f2f7f8", "#8bc6c2", "#00756f", "#15334e"])
for j in range(4):
    o, k = divmod(j, 2)
    strip = fig.add_axes([0.165, 0.597 - j * 0.153, 0.71, 0.12])
    sel = [v for v in raw if int(v["operator"]) == o and int(v["j"]) == k + 1]
    vals = np.array([sum(float(v[b]) for b in ("drilling", "bending", "shear", "membrane")) for v in sel])
    vals = (100 * vals / vals.sum()).reshape(48, 4).T
    im = strip.imshow(
        vals,
        aspect="auto",
        cmap=cmap,
        norm=PowerNorm(0.28, vmin=0, vmax=50),
        origin="lower",
        extent=[0, 1, 0, 4],
        interpolation="nearest",
    )
    strip.set_yticks([])
    strip.set_ylabel(("K₀", "K₁")[o] + f"  ·  {k + 1}", rotation=0, ha="right", va="center", labelpad=9)
    strip.text(1.015, 0.5, fr(vals[:, -1].sum(), 1) + " %", transform=strip.transAxes, va="center", weight="bold")
    strip.set_xticks([0, 0.25, 0.5, 0.75, 1], ["Pied", "0,25", "0,50", "0,75", "Bord libre"] if j == 3 else [""] * 5)
    strip.tick_params(length=0)
fig.text(0.916, 0.744, "Fin¹", ha="center", fontsize=10)
fig.colorbar(im, cax=fig.add_axes([0.18, 0.042, 0.38, 0.022]), orientation="horizontal", ticks=[0, 0.1, 1, 10, 50])
fig.text(0.62, 0.042, "¹ Part de la dernière bande entière.", fontsize=9.6, color=gray)
finish(fig, "02-doublet")

fig = start(
    "L’union des espaces capte une déformation supplémentaire",
    "Part signée de la hausse totale de compliance. Chaque ligne représente un calcul distinct dans un petit espace.",
    5.25,
)
s = rows(loc / "SIGNED_SPLIT")
b = rows(d / "DOUBLET")
ax = axes(fig, [0.33, 0.142, 0.625, 0.56])
ax.grid(False)
ax.grid(axis="x", color=light)
for j, c in enumerate(("FY", "FZ")):
    p, t = [v for v in s if v["load"] == c]
    v0, v1 = [float(v["C" + c]) for v in b if v["direction"] == "difference2"]
    vals = (
        np.array(
            [float(t["own_ratio"]), (v1 - v0) / float(p["delta"]), float(p["union_ratio"]), float(t["union_ratio"])]
        )
        * 100
    )
    y = np.arange(4)[::-1] + 0.105 - j * 0.21
    ax.barh(y, vals, height=0.17, color=colors[j], label=c)
    for x, z in zip(vals, y):
        ax.text(x + 1.05, z, fr(x, 3 if x < 1 else 2) + " %", va="center", fontsize=9.5)
ax.axvline(50, color=gray, ls="--")
ax.text(50, 3.32, "Seuil A1", ha="center", va="bottom", fontsize=9.5)
ax.set(
    yticks=[3, 2, 1, 0],
    yticklabels=[
        "12 modes de chaque système",
        "Différence principale D₂",
        "Union des doublets · rang 4",
        "Union complète · rang 24",
    ],
    xlim=(0, 77),
    ylim=(-0.4, 3.65),
    xlabel="Part de ΔC (%)",
)
ax.legend(loc="upper left", ncols=2, bbox_to_anchor=(0.19, 1.03))
finish(fig, "03-participation")

fig = start(
    "Deux formes propres voisines, une différence distribuée",
    "Amplitude par section en norme quadratique moyenne pour des vecteurs de norme unitaire. Origine au pied.",
    5.3,
)
station = rows(d / "DOUBLET_STATIONS")
for j, (key, label) in enumerate(
    (("rms_scaled_rotation", "Rotations mises à l’échelle Lθ"), ("rms_translation", "Translations"))
):
    ax = axes(fig, [0.094 + j * 0.485, 0.225, 0.39, 0.455])
    for i, tag in enumerate(("K01", "K11", "difference2")):
        rr = [v for v in station if v["direction"] == tag]
        ax.plot(
            [float(v["s"]) for v in rr],
            [float(v[key]) for v in rr],
            color=(teal, rust, blue)[i],
            linewidth=(3.1, 1.8, 2.1)[i],
            ls=("-", "--", "-")[i],
            label=("K₀ · mode 1", "K₁ · mode 1", "D₂ construite")[i],
        )
    ax.set(
        title=label,
        xlim=(0, 1.01),
        xlabel="x / L",
        ylim=(0, None),
        xticks=[0, 0.25, 0.5, 0.75, 1],
        xticklabels=["0", "0,25", "0,50", "0,75", "1"],
    )
    if j == 0:
        fig.legend(
            *ax.get_legend_handles_labels(), loc="lower center", bbox_to_anchor=(0.5, 0.015), ncols=3, fontsize=10
        )
finish(fig, "04-direction")

fig = start(
    "La différence D₂ perd surtout de la rigidité membranaire",
    "Même champ physique pour les deux cartes. Décomposition du quotient de Rayleigh dans la métrique historique.",
)
ax = axes(fig, [0.095, 0.177, 0.86, 0.54])
for o, v in enumerate([v for v in b if v["direction"] == "difference2"]):
    x = np.arange(4) + (o - 0.5) * 0.355
    y = [float(v["quotient"]) * float(v[k]) for k in ("membrane", "bending", "shear", "drilling")]
    ax.bar(x, y, width=0.326, color=colors[o], label=("K₀ historique", "K₁ transporté")[o])
    for xi, yi in zip(x, y):
        ax.text(xi, yi + 1.3, fr(yi, 3), ha="center", fontsize=10)
ax.set(
    xticks=range(4),
    xticklabels=["Membrane", "Flexion", "Cisaillement", "Perçage"],
    ylabel="Contribution (N/m)",
    ylim=(0, 74),
)
ax.legend(ncols=2, loc="upper right")
finish(fig, "05-membrane")

fig = start(
    "Le travail dans l’union varie le long de la poutre",
    "Attribution bilinéaire signée par bande en % de ΔCᵥ. Chaque charge est normalisée par sa propre variation.",
)
ax = axes(fig, [0.096, 0.158, 0.85, 0.56])
for j, c in enumerate(("FY", "FZ")):
    sel = [
        v
        for v in rows(loc / "SUBSPACE_BLOCKS")
        if v["load"] == c and v["space"] == "all" and v["region"].startswith("band")
    ]
    ax.plot(
        (np.arange(48) + 0.5) / 48,
        [float(v["over_V"]) * 100 for v in sel],
        color=colors[j],
        lw=2.2,
        ls=("-", "--")[j],
        label=c,
    )
ax.axhline(0, color=blue, lw=0.8)
ax.set_ylabel("Part de la bande (%)")
ax.set(
    xlim=(0, 1),
    xticks=[0, 0.25, 0.5, 0.75, 1],
    xticklabels=["Pied", "0,25", "0,50", "0,75", "Bord libre"],
    xlabel="x / L",
)
ax.legend(loc="upper left", ncols=2)
finish(fig, "06-travail")
print("Six illustrations from the recorded directions and four archived states.")
