"""Illustrate the archived readings. All data panels come from the sealed bench."""

from pathlib import Path
import sys
import csv
import matplotlib.pyplot as plt
from matplotlib.colors import LogNorm, LinearSegmentedColormap
from matplotlib.ticker import FuncFormatter
import numpy as np
from threadpoolctl import threadpool_info

assert all(x["num_threads"] == 1 for x in threadpool_info())
home, out = map(Path, sys.argv[1:])


def table(file):
    return list(csv.DictReader((home / "summarize" / file).read_text().splitlines()))


comp = table("MEMBRANE_COMPARISON.csv")
a = {r["reference"]: r for r in comp}
m = dict(np.load(home / "measure/facets.npz"))


def data(n):
    return m[n + ("_2" if n in ["K0", "K1"] else "_12")]


def value(n, col):
    return float(a[n][col])


navy, sea, rust, blue, slate, pale = "#142F46", "#007F78", "#BA502D", "#3166A5", "#52697C", "#DCE7EA"
plt.rcParams.update(
    {
        "font.size": 10,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.edgecolor": pale,
        "axes.labelcolor": slate,
        "xtick.color": slate,
        "ytick.color": slate,
        "axes.titlecolor": navy,
        "text.color": navy,
        "font.family": "DejaVu Sans",
        "axes.titlesize": 11,
        "axes.titleweight": "semibold",
        "axes.titlelocation": "left",
        "axes.titlepad": 11,
        "xtick.major.size": 0,
        "ytick.major.size": 0,
    }
)


def fr(x, n=2):
    return f"{x:.{n}f}".replace(".", ",").replace("-", "−")


fmt = FuncFormatter(lambda x, pos: f"{x:g}".replace(".", ",").replace("-", "−"))


def fig(h, title, caption):
    f = plt.figure(figsize=(10.8, h))
    f.text(0.067, 1 - 0.38 / h, title, fontsize=15, weight=700)
    f.text(0.067, 1 - 0.68 / h, caption, color=slate, fontsize=10)
    return f


def emit(f, n):
    f.savefig(out / (n + ".png"), dpi=150, facecolor="white", metadata={"Software": "QF Solver · L02-B4e"})
    plt.close(f)


def axis(ax, grid="y"):
    ax.set_axisbelow(True)
    ax.grid(axis=grid, color=pale, linewidth=0.7)
    ax.xaxis.set_major_formatter(fmt)
    ax.yaxis.set_major_formatter(fmt)


def stations(ax):
    ax.set_xlim(0, 1)
    ax.set_xticks(np.arange(5) / 4)
    ax.set_xlabel("Position relative sur la poutre  s/L", labelpad=7)


F = np.load(home / "gate/fields.npz")
f = fig(
    4.55,
    "Deux champs unitaires, deux répartitions différentes",
    "Normes par station dans la métrique homogène. Les cinq nœuds de chaque section sont regroupés.",
)
for i, name in enumerate(["D2", "BIS2"]):
    ax = f.add_axes([0.08 + 0.49 * i, 0.17, 0.385, 0.54])
    axis(ax)
    stations(ax)
    v = F[name].reshape(49, 5, 6)
    for j, (color, label) in enumerate([(sea, "Translation"), (blue, "Rotation × L")]):
        val = np.linalg.norm(v[:, :, j * 3 : j * 3 + 3], axis=(1, 2)) * (0.3048 if j else 1)
        ax.plot(np.arange(49) / 48, val, lw=2.2, color=color, label=label)
    ax.set_title(["D₂  ·  différence distribuée", "BIS2  ·  bissectrice du bord libre"][i])
    ax.set_ylim(bottom=0)
    ax.legend(loc="upper left", frameon=False, fontsize=9)
emit(f, "01-champs")
f = fig(
    5.3,
    "La résistance physique sur D₂ se situe près de K₁",
    "À gauche, rigidité en N/m. À droite, écart signé à K₁ en pourcentage de la baisse de 50,6174 N/m.",
)
ax = f.add_axes([0.13, 0.14, 0.29, 0.61])
axis(ax, "x")
for i, (k, color) in enumerate([("K0", rust), ("K1", sea), ("PHYS", blue)]):
    v = value(k, "DD_N_m")
    ax.barh(2 - i, v, height=0.48, color=color)
    ax.text(v + 1, 2 - i, fr(v, 3), va="center", weight=600, color=color)
ax.set_xlim(0, 81)
ax.set_xticks([0, 20, 40, 60])
ax.set_yticks([0, 1, 2], ["PHYS", "K₁", "K₀"])
ax.set_title("Forme membranaire  ·  N/m")
ax = f.add_axes([0.585, 0.14, 0.355, 0.61])
axis(ax, "x")
tags = [r["reference"] for r in comp if r["role"] == "objective"]
ax.axvline(0, color=slate, lw=1.2)
for i, n in enumerate(tags):
    v = 100 * value(n, "r")
    j = 6 - i
    ax.plot([0, v], [j, j], color=sea, lw=2.5)
    ax.scatter(v, j, s=48, color=sea if n != "PHYS" else blue, zorder=3)
    ax.text(max(v, 0) + 0.065, j, ("+" if v > 0 else "") + fr(v, 3) + " %", va="center", fontsize=9)
ax.set_xlim(-0.60, 1.56)
ax.set_ylim(-0.6, 6.6)
ax.set_yticks(range(7), [k.replace("_", " ") for k in tags[::-1]])
ax.set_title("Agrandissement autour de r = 0")
emit(f, "02-comparaison")


def heat(col, title, sub, filename, vmin, vmax, unit):
    names = ["K0", "K1", "PHYS", "NAK_SEC", "NAT_SEC"]
    f = fig(6.6, title, sub)
    cm = LinearSegmentedColormap.from_list("work", ["#eff5f5", "#9cd8cb", "#27958c", "#125971", "#152d46"])
    for i, n in enumerate(names):
        ax = f.add_axes([0.162, 0.725 - 0.123 * i, 0.765, 0.093])
        ar = data(n)[:, col].reshape(48, 4).T
        im = ax.imshow(
            ar,
            aspect="auto",
            origin="lower",
            extent=(0, 48, 0, 4),
            cmap=cm,
            norm=LogNorm(vmin, vmax),
            interpolation="nearest",
        )
        ax.set_yticks([])
        ax.set_xticks([0, 12, 24, 36, 48], ["0", "¼", "½", "¾", "1"] if i == 4 else [""] * 5)
        ax.text(-0.025, 0.5, n.replace("_", " "), transform=ax.transAxes, ha="right", va="center", weight=600)
        for x in (12, 24, 36):
            ax.axvline(x, color="white", lw=1, alpha=0.84)
        for edge in ax.spines.values():
            edge.set_visible(False)
    cb = f.colorbar(im, cax=f.add_axes([0.162, 0.115, 0.47, 0.021]), orientation="horizontal")
    cb.outline.set_visible(False)
    cb.ax.tick_params(labelsize=9)
    f.text(0.666, 0.116, unit, color=slate, fontsize=9)
    f.text(
        0.162,
        0.023,
        "Encastrement à gauche   ·   s/L augmente vers le bord libre   ·   y croît vers le haut",
        fontsize=9,
        color=slate,
    )
    emit(f, filename)


heat(
    0,
    "Où la membrane résiste-t-elle sur D₂ ?",
    "Travail par facette sur la même grille 48 × 4. Les deux reconstructions cubiques encadrent les valeurs intégrées.",
    "03-rigidite",
    1e-6,
    10,
    "N/m par facette  ·  échelle logarithmique",
)
heat(
    12,
    "Déformation membranaire du champ distribué",
    "Moyenne quadratique par facette de la norme du tenseur tangent, ramenée à l’amplitude homogène.",
    "04-deformation",
    1e-6,
    0.02,
    "m⁻¹  ·  échelle logarithmique",
)
f = fig(
    4.6,
    "La baisse de rigidité s’étend sur la portée",
    "Parts signées du total de chaque série. Les travaux B4c dépendent des champs FY et FZ historiques.",
)
ax = f.add_axes([0.11, 0.16, 0.82, 0.59])
axis(ax)
for j, (key, label, color) in enumerate(
    [
        ("loss_share", "D₂  ·  K₀ − K₁", navy),
        ("FY_cross_share", "FY  ·  B4c", sea),
        ("FZ_cross_share", "FZ  ·  B4c", rust),
    ]
):
    vals = [100 * float(r[key]) for r in table("SIGNED_COMPARISON.csv")[1:5]]
    ax.bar(np.arange(4) + (j - 1) * 0.23, vals, width=0.21, label=label, color=color)
    for i, v in enumerate(vals):
        ax.text(i + (j - 1) * 0.23, max(v, 0) + 1.5, fr(v, 1), ha="center", fontsize=9, color=color)
ax.axhline(0, color=navy, lw=0.7)
ax.set_ylim(-3, 67)
ax.set_ylabel("Part du travail total (%)")
ax.set_xticks(range(4), ["Quart 1 · pied", "Quart 2", "Quart 3", "Quart 4 · bord libre"])
ax.legend(frameon=False, ncol=3, loc="upper left")
emit(f, "05-quarts")
f = fig(
    5.25,
    "Le couplage avec la bissectrice peut changer de signe",
    "Même orientation de D₂ et de BIS2 dans toutes les lectures. Le coefficient est DM / √(DD × MM).",
)
ax = f.add_axes([0.167, 0.14, 0.74, 0.66])
axis(ax, "x")
order = ["K0", "K1", *tags]
for i, k0 in enumerate(order):
    v = value(k0, "rho_DM")
    j = len(order) - 1 - i
    color = rust if k0 == "K0" else navy if k0 == "K1" else sea if v > 0 else blue
    ax.barh(j, v, color=color, height=0.57)
    ax.text(
        v + (0.018 if v > 0 else -0.018),
        j,
        ("+" if v > 0 else "") + fr(v, 3),
        va="center",
        ha="left" if v > 0 else "right",
        color=color,
        fontsize=9,
    )
ax.axvline(0, color=navy, lw=0.85)
ax.set_xlim(-0.72, 1.10)
ax.set_yticks(range(len(order)), [k.replace("_", " ") for k in order[::-1]])
emit(f, "06-polarisation")
print("Six local panels, from the archived field and supervised results.")
