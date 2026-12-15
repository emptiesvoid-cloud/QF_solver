"""Figures from fixed measurements and archived geometry, without changing any result."""

import csv
import json
from pathlib import Path
import sys
import numpy as np
from matplotlib import pyplot as plt
from matplotlib.ticker import FuncFormatter
from matplotlib.colors import LinearSegmentedColormap, TwoSlopeNorm

home, out = map(Path, sys.argv[1:3])
source = home / "study"
navy = "#142f46"
teal = "#006f71"
amber = "#bf541f"
gray = "#526778"
pale = "#d7e3ea"
purple = "#7f6193"
plt.rcParams.update(
    {
        "font.family": "DejaVu Sans",
        "font.size": 10.5,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.edgecolor": pale,
        "axes.labelcolor": gray,
        "text.color": navy,
        "axes.titlecolor": navy,
        "xtick.color": gray,
        "ytick.color": gray,
        "axes.axisbelow": True,
        "legend.frameon": False,
    }
)
data = json.loads((source / "results.json").read_bytes())
geometry = np.load(source / "geometry.npz")
X = geometry["X"]
d = geometry["d"]
cases = ("FY", "FZ")


def rows(name, path=source):
    with (path / (name + ".csv")).open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


def fr(v, n=2):
    return f"{v:.{n}f}".replace(".", ",")


def page(title, caption, cols=1, lines=1, h=5.1):
    fig, ax = plt.subplots(lines, cols, figsize=(11, h))
    fig.subplots_adjust(left=0.095, right=0.96, bottom=0.15, top=0.75, wspace=0.31, hspace=0.62)
    fig.text(0.046, 0.925, title, fontsize=16, weight="bold", va="center")
    fig.text(0.046, 0.843, caption, fontsize=10, color=gray)
    return fig, ax


def finish(fig, key):
    fig.savefig(out / (key + ".png"), dpi=145, facecolor="white", metadata={"Software": "L02-B4c"})
    plt.close(fig)


def tidy(ax):
    ax.grid(axis="y", color=pale, linewidth=0.7)
    ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:g}".replace(".", ",")))


# Physical edge of elements 0 and 4. Show the real coordinate chart and a separate offset plot.
geo = rows("EDGE_GEOMETRY")
pair = next(row for row in geo if row["e"] == "0" and row["g"] == "4")
a, b = int(pair["a"]), int(pair["b"])
v = np.array([float(pair["n" + k]) for k in "xyz"])
fig, (ax, bx) = page(
    "Une arête physique, deux projections de facette",
    "Facettes 0 et 4 au pied. À droite, écart signé du point projeté au point physique selon la normale commune.",
    2,
)
for j, face, col in ((0, [0, 5, 6, 1], teal), (4, [5, 10, 11, 6], amber)):
    pts = X[face] * 1000
    ax.fill(pts[:, 0], pts[:, 1], facecolor=col + "19", edgecolor=col, lw=1.6)
    ax.text(*pts[:, :2].mean(0), "e" + str(j), color=col, ha="center", weight="bold")
    zs = np.array([d[j, face.index(k)] @ v for k in [a, b]]) * 1e6
    bx.plot([0, 1], zs, marker="o", color=col, lw=2.2, label="e" + str(j))
for i in [0, 1, 5, 6, 10, 11]:
    x, y = X[i, :2] * 1e3
    ax.scatter(x, y, s=23, c=navy)
    ax.text(x, y + 0.37, str(i), ha="center", weight="bold")
ax.plot(X[[a, b], 0] * 1e3, X[[a, b], 1] * 1e3, color=navy, linewidth=2.4)
ax.set(xlabel="X global (mm)", ylabel="Y global (mm)", ylim=(-15.2, -5.7))
ax.set_aspect("equal", adjustable="box")
bx.axhline(0, color=navy, lw=1.3, ls="--", label="Physique")
bx.set(xlabel="Position réduite sur l’arête", ylabel="Décalage normal (µm)", ylim=(-80, 80))
bx.legend(loc="upper center", ncols=3, fontsize=9)
tidy(bx)
finish(fig, "01-projections")

edge = rows("EDGE_COMPATIBILITY")
fig, axes = page(
    "L’écart dépend du point et de l’ordre du retour",
    "Au milieu des 332 arêtes, en nm. Déplacements B4b. Les courbes représentent des maxima par intervalle de portée.",
    2,
)
for ax, c in zip(axes, cases):
    select = [r for r in edge if r["load"] == c and r["u"] == r["K"] == "1" and float(r["s"]) == 0.5]
    for key, label, col in (("projected_gap_m", "Points distincts", amber), ("lift_gap_m", "Retour commun", teal)):
        xs = np.array([(int(geo[int(r["edge"])]["a"]) // 5 + int(geo[int(r["edge"])]["b"]) // 5) / 96 for r in select])
        vals = np.array([float(r[key]) * 1e9 for r in select])
        x = np.minimum((xs * 24).astype(int), 23)
        ax.plot((np.arange(24) + 0.5) / 24, [vals[x == i].max() for i in range(24)], color=col, label=label, lw=2.1)
    ax.set(title=c, xlabel="x / L", ylabel="Écart maximal (nm)", yscale="log", ylim=(0.01, 400))
    ax.grid(axis="y", color=pale)
    ax.legend(loc="lower right", fontsize=9)
finish(fig, "02-traces")
fig, axes = page(
    "D’où vient la baisse d’énergie membranaire ?",
    "Déplacement B4b fixé. Les trois termes signés issus des ajustements de facette donnent la variation nette.",
    2,
)
for ax, c in zip(axes, cases):
    vals = np.array(data["patches"][c + "1_facet"][:4]) * 1e6
    xx = [vals[1], vals[3], vals[2], vals[0]]
    ax.barh(range(4), xx, color=[navy, amber, purple, teal], height=0.57)
    m = max(xx)
    for i, val in enumerate(xx):
        ax.text(max(val, 0) + 0.025 * m, i, fr(val, 3), va="center", fontsize=10, weight="bold")
    ax.set_yticks(range(4), ["Rigide", "Croisé", "Reste", "Baisse nette"])
    ax.set(xlabel="Énergie K₀ − K₁ (µJ)", title=c, xlim=(-0.11 * m, 1.35 * m))
    ax.invert_yaxis()
    ax.axvline(0, color=gray, lw=0.8)
    ax.grid(axis="x", color=pale)
fig.subplots_adjust(left=0.127, right=0.96, wspace=0.4)
finish(fig, "03-membrane")

fig, axes = page(
    "Quatre combinaisons par direction",
    "Énergie de déformation en µJ. La diagonale reprend les champs de leur propre opérateur. Les autres cases sont hors équilibre.",
    2,
    h=5.3,
)
for ax, c in zip(axes, cases):
    r = [row for row in rows("CROSS_ENERGY_MATRIX") if row["load"] == c]
    v = np.array([float(y["total_J"]) * 1e6 for y in r]).reshape(2, 2)
    ax.imshow(v, cmap=LinearSegmentedColormap.from_list("blue", ["#eaf3f3", teal]), vmin=0, aspect="auto")
    for a in range(2):
        for b in range(2):
            col = "white" if v[a, b] > 0.64 * v.max() else navy
            ax.text(b, a - 0.08, fr(v[a, b], 3), ha="center", va="center", weight="bold", fontsize=15, color=col)
            label = ("B4 refusé" if a == 0 else "B4b retourné") if a == b else "Champ croisé"
            ax.text(b, a + 0.15, label, ha="center", va="center", color=col, fontsize=9)
    ax.set_xticks([0, 1], ["K₀ historique", "K₁ transporté"])
    ax.set_yticks([0, 1], ["u₀", "u₁"])
    ax.set_title(c)
finish(fig, "04-energies")

fig, axes = page(
    "Attribution signée de la hausse de compliance",
    "Forme bilinéaire u₁ᵀ (K₀ − K₁) u₀. À droite, parts des quatre quarts de portée, du pied au bord chargé.",
    2,
)
for ax, c in zip(axes, cases):
    if ax is axes[0]:
        x = np.arange(2)
        for k, btag, color, offset in ((0, "Membrane", navy, -0.18), (3, "Perçage", amber, 0.18)):
            vals = np.array([data["directions"][n]["blocks_J"][k] * 1e6 for n in cases])
            ax.bar(x + offset, vals, color=color, width=0.34, label=btag)
            for i, z in enumerate(vals):
                ax.text(i + offset, z * 1.35, fr(z, 3 if k == 0 else 5), ha="center", fontsize=9)
        ax.set_xticks(x, list(cases))
        ax.set(yscale="log", ylim=(0.003, 6000), ylabel="Contribution positive (µJ, log)")
        ax.grid(axis="y", color=pale)
        ax.legend(
            loc="upper center",
            bbox_to_anchor=(0.5, 0.99),
            fontsize=9,
            frameon=True,
            facecolor="white",
            framealpha=1.0,
            edgecolor="none",
        )
    else:
        for i, k in enumerate(cases):
            sel = [r for r in rows("COMPLIANCE_ATTRIBUTION") if r["load"] == k and r["region"].startswith("quarter")]
            vals = np.array([100 * float(r["fraction"]) for r in sel])
            x = np.arange(4) + (i - 0.5) * 0.37
            ax.bar(x, vals, width=0.36, color=(teal, amber)[i], label=k)
            for n, value in zip(x, vals):
                ax.text(n, value + 1.6 if value > 0 else value - 4, fr(value, 1), ha="center", fontsize=8)
        ax.axhline(0, color=gray, lw=0.8)
        ax.set_xticks(range(4), ["Q1", "Q2", "Q3", "Q4"])
        ax.set(ylabel="Part de ΔC (%)", ylim=(-8, 68))
        tidy(ax)
        ax.legend(loc="upper left", ncols=2)
finish(fig, "05-compliance")

fig, axes = page(
    "Les zones assouplies diffèrent entre FY et FZ",
    "Baisse membranaire K₀ − K₁ à u₁ fixé, en µJ par facette. Les valeurs négatives signalent une hausse locale.",
    1,
    2,
    h=6.0,
)
for ax, c in zip(axes, cases):
    v = (
        np.array(
            [
                float(r["membrane_loss_u1_J"]) * 1e6
                for r in rows("COMPLIANCE_ATTRIBUTION")
                if r["load"] == c and r["region"].startswith("e")
            ]
        )
        .reshape(48, 4)
        .T
    )
    im = ax.imshow(
        v,
        origin="lower",
        extent=(0, 1, 0, 4),
        aspect="auto",
        cmap=LinearSegmentedColormap.from_list("map", ["#b04b25", "#fbf8eb", "#00716e", "#112e49"]),
        norm=TwoSlopeNorm(0, vmin=min(v.min(), -0.02), vmax=v.max()),
    )
    ax.set_yticks(np.arange(4) + 0.5, list("0123"))
    ax.set_ylabel(c + "   ·   File")
    ax.set_xticks([0, 0.25, 0.5, 0.75, 1], ["Pied", "0,25", "0,50", "0,75", "Bord libre"])
    for x in [0.25, 0.5, 0.75]:
        ax.axvline(x, color=navy, ls=":", lw=0.8)
    fig.colorbar(im, ax=ax, shrink=0.97, pad=0.035, aspect=13, label="µJ")
fig.subplots_adjust(left=0.09, right=0.96, hspace=0.48, bottom=0.1)
finish(fig, "06-localisation")

fig, axes = page(
    "Perçage   |   Rotation normale, spin et écart",
    "Valeurs quadratiques moyennes pondérées par bande, en mrad, sur u₁ et K₁. La zone teintée indique le premier quart.",
    2,
)
for ax, c in zip(axes, cases):
    a = [r for r in rows("STATIONS", home / "report") if r["load"] == c]
    x = [float(r["x_m"]) / 0.3048 for r in a]
    ax.axvspan(0, 0.25, color="#e8f1f0")
    for k, color, title in (("r_rms", navy, "Rotation"), ("spin_rms", amber, "Spin"), ("drill_rms", teal, "Écart")):
        ax.plot(x, [1e3 * float(r[k]) for r in a], color=color, lw=2, label=title, ls="--" if k == "spin_rms" else "-")
    ax.set(xlabel="x / L", ylabel="Amplitude RMS (mrad)", title=c)
    ax.legend(loc="upper center", fontsize=9, ncols=3, bbox_to_anchor=(0.5, -0.19))
    tidy(ax)
fig.subplots_adjust(bottom=0.24)
finish(fig, "07-drilling")

fig, axes = page(
    "Charge répartie   |   Compliance et déplacement au milieu",
    "Grandeurs signées en µm. C/P est la moyenne de bord conjuguée à la force totale. L’observable B4 est le nœud 242.",
    2,
)
for ax, c in zip(axes, cases):
    for j, (k, col) in enumerate((("mean_um", teal), ("tip_um", navy))):
        x = np.arange(2) + (j - 0.5) * 0.39
        y = [data["states"][c + str(o)][k] for o in range(2)]
        ax.bar(x, y, color=col, width=0.37, label="C/P" if not j else "Nœud 242")
        for p, q in zip(x, y):
            ax.text(p, q + max(y) * 0.03, fr(q, 3), fontsize=8.5, ha="center")
    ax.set_xticks([0, 1], ["B4 refusé", "B4b retourné"])
    ax.set(ylabel="Déplacement (µm)", title=c, ylim=(0, 1.29 * max(y)))
    ax.legend(loc="upper left", fontsize=9)
    tidy(ax)
finish(fig, "09-directions")
print("Eight figures. No eigenmode figure without a converged eigenpair.")
