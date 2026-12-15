"""Figures from archived arrays only. Empty slots are never assigned numerical values."""

import json
from pathlib import Path
import sys
import numpy as np
from matplotlib import pyplot as plt
from threadpoolctl import threadpool_info

home, out = map(Path, sys.argv[1:3])


def read(f):
    return json.loads(f.read_bytes())


def fr(v, n=3):
    return f"{v:.{n}f}".replace(".", ",")


navy = "#15304b"
blue = "#006e82"
amber = "#c05b20"
muted = "#516679"
light = "#d7e3e7"
plt.rcParams.update(
    {
        "font.family": "DejaVu Sans",
        "font.size": 10.5,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.edgecolor": light,
        "axes.labelcolor": muted,
        "xtick.color": muted,
        "ytick.color": muted,
        "text.color": navy,
        "legend.frameon": False,
        "axes.axisbelow": True,
    }
)


def page(title, subtitle, rows=1, cols=1, h=4.3):
    fig, ax = plt.subplots(rows, cols, figsize=(10, h))
    fig.subplots_adjust(left=0.105, right=0.96, bottom=0.18, top=0.75, wspace=0.32, hspace=0.6)
    fig.text(0.05, 0.924, title, fontsize=16, weight="bold", va="center")
    fig.text(0.05, 0.837, subtitle, fontsize=10, color=muted)
    return fig, ax


def save(fig, key):
    fig.savefig(out / (key + ".png"), dpi=165, facecolor="white", metadata={"Software": "L02-B4b"})
    plt.close(fig)


def legend(ax):
    ax.legend(loc="upper left", ncols=2, fontsize=9)


assert all(p["num_threads"] == 1 for p in threadpool_info())
w = read(home / "historical/witnesses.json")["records"]["M1"]
x = np.array(w["x"])
xy = np.array(w["xy"]) * 1e3
z = (x - np.mean(x, 0)) @ np.array(w["frame"])[2] * 1e3
fig, (ax, bx) = page(
    "M1   |   Du sommet physique au plan de calcul",
    "Élément 0, connectivité 0–3–4–1. À droite, la hauteur est mesurée suivant la normale locale.",
    cols=2,
    h=4.7,
)
j = [0, 1, 2, 3, 0]
ax.fill(*xy[j].T, color="#e1f1f0")
ax.plot(*xy[j].T, color=blue, lw=2, marker="o")
for i, (a, b) in enumerate(xy):
    ax.text(a * 0.80, b * 0.80, "ABCD"[i] + "′", ha="center", va="center", weight="bold")
ax.axis("equal")
ax.set(xlabel="Axe local 1 (mm)", ylabel="Axe local 2 (mm)")
bx.axhline(0, color=blue, lw=1.5)
for i, v in enumerate(z):
    bx.annotate("", xy=(i, 0), xytext=(i, v), arrowprops=dict(arrowstyle="->", color=amber, lw=1.7))
    bx.scatter(i, v, c=amber, s=55)
    bx.text(i, 1.14 * v, fr(v, 4), ha="center", va="center", fontsize=9)
bx.set_xticks(range(4), list("ABCD"))
bx.set(xlim=(-0.48, 3.48), ylim=(-0.31, 0.31), ylabel="Hauteur signée (mm)", xlabel="Sommet physique")
bx.grid(axis="y", color=light)
save(fig, "01-projection")

b = dict(np.load(home / "elementary-fixture/M1.npz"))
for field, title, label, name in (
    ("ratio", "Mouvements physiques   |   Action normalisée", "Rapport d’action", "02-rigid"),
    ("energy", "Mouvements physiques   |   Énergie parasite", "Valeur absolue de ½ uᵀKu (J)", "03-energy"),
):
    fig, ax = page(
        title, "M1, origine au barycentre. Translations d’une longueur d’arête maximale et rotations unitaires."
    )
    for i, (tag, color, txt) in enumerate((("N", amber, "B2a"), ("C", blue, "B4b"))):
        y = np.abs(b[tag + "_total_" + field][0, 0, :6])
        ax.scatter(np.arange(6) + (2 * i - 1) * 0.075, y, color=color, label=txt, marker="o" if not i else "D", s=58)
    if field == "ratio":
        ax.axhline(1e-10, color=muted, linestyle="--", lw=1)
        ax.text(5.35, 1.65e-10, "Limite 10⁻¹⁰", ha="right", fontsize=9, color=muted)
    ax.set_xticks(range(6), ["TX", "TY", "TZ", "RX", "RY", "RZ"])
    ax.set_yscale("log")
    ax.set_xlim(-0.48, 5.48)
    ax.set_ylabel(label)
    ax.grid(which="major", axis="y", color=light)
    legend(ax)
    save(fig, name)

cases = read(home / "prepare/models.json")
done = {
    k: read(home / ("verify-" + k) / "result.json") for k in cases if (home / ("verify-" + k) / "result.json").exists()
}
fig, ax = page(
    "Non-régression   |   Part du seuil utilisée",
    "Maximum des erreurs divisées par leur seuil respectif. Les deux observations du toit sont évaluées séparément.",
    h=4.6,
)
labels = ["NR1   Patch régulier", "NR2   Patch distordu", "NR3   2 mm", "NR4   200 mm", "NR5   E1", "NR6   Toit"]
fig.subplots_adjust(left=0.23, right=0.94)
for i in range(6):
    k = "NR" + str(i + 1)
    if k not in done:
        ax.text(2, i, "Non exécuté", va="center", color=muted, fontsize=9)
        continue
    limits = dict(center=0.01, w=0.01, work=0.02, M=0.05, Q=0.10)
    fraction = max(v / (1e-8 if i < 2 else limits.get(s, 0.01)) for s, v in done[k]["accuracy"].items()) * 100
    ax.barh(i, fraction, color=blue, height=0.55)
    ax.text(
        fraction + 1.5,
        i,
        (fr(fraction, 1) if fraction > 0.1 else f"{fraction:.2e}".replace(".", ",")) + " %",
        va="center",
        fontsize=9,
    )
ax.axvline(100, color=amber, linestyle="--")
ax.set_yticks(range(6), labels)
ax.invert_yaxis()
ax.set_xlim(0, 105)
ax.set_xlabel("Part du seuil de précision (%)")
ax.grid(axis="x", color=light)
save(fig, "04-regression")

hist = read(home / "B4a/data/history.json")
yes = all(k in done for k in ("FY", "FZ"))
fig, ax = page(
    "Poutre M2   |   Défaut de moment extérieur",
    "B4, deux refus publics. "
    + (
        "B4b, états retournés (losanges). Les deux audits natifs signalent WARNING."
        if yes
        else "B4b, phase C non exécutée. Les valeurs après transport restent inconnues."
    ),
)
for i, k in enumerate(("FY", "FZ")):
    val = hist["MITC4-M2-" + k]["native_ratio"]
    ax.scatter(i - 0.09, val, s=65, color=amber)
    ax.text(i - 0.09, val * 2, fr(val, 6), ha="center", color=amber, fontsize=9)
    if k in done:
        ax.scatter(i + 0.09, done[k]["balance"]["moment"], s=65, color=blue, marker="D")
        y = done[k]["balance"]["moment"]
        ax.text(i + 0.09, y / 6, f"{y:.3e}".replace(".", ","), ha="center", color=blue, fontsize=9)
    else:
        ax.text(i + 0.09, 1e-4, "B4b\nnon exécuté", ha="center", color=muted, fontsize=9)
ax.set(yscale="log", ylim=(1e-12, 10), xlim=(-0.5, 1.5), ylabel="Norme du défaut / PL")
ax.set_xticks(range(2), ["FY", "FZ"])
ax.axhline(1e-8, color=navy, ls="--", lw=1)
ax.text(1.46, 1.55e-8, "Limite 10⁻⁸", ha="right", fontsize=9)
ax.grid(axis="y", color=light)
save(fig, "05-moments")

fig, axes = page(
    "Poutre M2   |   Déplacement signé au nœud 242",
    "Orange, refus B4. Trait vertical, bande S3–S4 à cette échelle. "
    + ("Losange, état retourné B4b." if yes else "Aucun déplacement B4b calculé."),
    cols=2,
)
for i, (ax, k) in enumerate(zip(axes, ("FY", "FZ"))):
    p = dict(np.load(home / "prepare" / k / "primary.npz"))
    v = p["u"][p["dofs"][242, i + 1]] * 1e6
    lo, hi = np.array(cases[k]["band_m"]) * 1e6
    ax.axvspan(lo, hi, alpha=0.27, color=blue)
    ax.axvline((lo + hi) / 2, color=blue, lw=1.4)
    ax.scatter(v, 0.60, c=amber, s=55)
    ax.text(v, 0.70, fr(v) + " µm", color=amber, ha="left", weight="bold")
    if k in done:
        ax.scatter(done[k]["observations"][0], 0.36, marker="D", s=55, color=blue)
        ax.text(
            done[k]["observations"][0],
            0.45,
            fr(done[k]["observations"][0]) + " µm",
            ha="right",
            color=blue,
            weight="bold",
        )
    ax.text(
        0.05,
        0.12,
        fr(lo, 6) + " – " + fr(hi, 6) + " µm",
        transform=ax.transAxes,
        fontsize=9,
        color=blue,
        bbox=dict(facecolor="white", edgecolor="none", alpha=0.85),
    )
    ax.set(ylim=(0, 1), xlabel=k + " (µm)")
    ax.set_yticks([])
    ax.margins(x=0.18)
    ax.grid(axis="x", color=light)
save(fig, "06-tips")

p = dict(np.load(home / "states/NR6/primary.npz"))
x = p["xyz"].reshape(41, 41, 3)
u = p["u"][p["dofs"]].reshape(41, 41, 6)
r = p["reactions"][p["dofs"]].reshape(41, 41, 6)
fig, (ax, bx) = page(
    "Scordelis–Lo   |   Déformée et réactions",
    "NR6, état retourné. Coupe à mi-portée avec déplacements amplifiés 10 fois et réactions verticales aux diaphragmes.",
    cols=2,
    h=4.8,
)
fig.subplots_adjust(left=0.09, right=0.96, wspace=0.38)
for m, col, lab in ((0, muted, "Initiale"), (10, blue, "Déformée ×10")):
    curve = x[20] + m * u[20, :, :3]
    ax.plot(curve[:, 1], curve[:, 2], color=col, label=lab, lw=2, ls="--" if not m else "-")
ax.set(xlabel="y (m)", ylabel="z (m)")
ax.set_aspect("equal", adjustable="datalim")
ax.legend(loc="lower center", ncols=2, fontsize=9)
for i, col, ls in ((0, amber, "-"), (40, blue, "--")):
    bx.plot(x[i, :, 1], r[i, :, 2] * 1e-3, label="x = " + str(i * 5 // 4) + " m", ls=ls, color=col, lw=2)
bx.set(xlabel="y initial (m)", ylabel="Réaction verticale par nœud (kN)")
bx.legend(loc="upper center", ncols=2, fontsize=9)
for a in (ax, bx):
    a.grid(color=light)
save(fig, "07-roof")


fig, axes = page(
    "Poutre M2   |   Ligne moyenne et réactions au pied",
    "États retournés. Composantes globales des déplacements et forces d’appui. Le tableau REACTIONS inclut les couples.",
    rows=2,
    cols=2,
    h=7.6,
)
fig.subplots_adjust(left=0.11, right=0.96, top=0.755, bottom=0.09, wspace=0.34, hspace=0.46)
for j, k in enumerate(("FY", "FZ")):
    p = dict(np.load(home / "states" / k / "primary.npz"))
    x = p["xyz"]
    u = p["u"][p["dofs"]]
    r = p["reactions"][p["dofs"]]
    ax, bx = axes[j]
    ax.axhline(0, color=light)
    for i, color, label in ((1, blue, "UY"), (2, amber, "UZ")):
        ax.plot(x[2::5, 0] * 1e3, u[2::5, i] * 1e6, label=label, color=color, linewidth=2.2)
    ax.set(xlabel="Abscisse initiale x (mm)", ylabel=k + "   ·   Déplacement (µm)")
    for i, color, label in ((0, navy, "X"), (1, blue, "Y"), (2, amber, "Z")):
        bx.bar(np.arange(5) + (i - 1) * 0.245, r[:5, i], width=0.24, color=color, label=label)
    bx.set_xticks(np.arange(5), list(range(5)))
    bx.set(xlabel="Nœud encastré", ylabel=k + "   ·   Force (N)", ylim=(-42, 42))
    for plot in (ax, bx):
        plot.grid(axis="y", color=light)
        plot.legend(loc="upper left", ncols=3, fontsize=9)
save(fig, "08-beam")

fig, axes = page(
    "Poutre M2   |   Où se répartit l’énergie de déformation",
    "À gauche, part intégrée par contribution. À droite, cumul de l’énergie de perçage depuis l’encastrement.",
    cols=2,
    h=5.1,
)
fig.subplots_adjust(left=0.09, right=0.95, bottom=0.21, top=0.73, wspace=0.34)
ax, bx = axes
for j, k in enumerate(("FY", "FZ")):
    p = dict(np.load(home / "states" / k / "primary.npz"))
    e = np.load(home / ("verify-" + k) / "local.npz")["energy"]
    xc = p["xyz"][p["conn"], 0].mean(1)
    groups = np.rint(xc / 0.00635 - 0.5).astype(int)
    drill = np.bincount(groups, weights=e[:, 3])
    assert len(drill) == 48
    color = (blue, amber)[j]
    ax.bar(np.arange(4) + (j - 0.5) * 0.37, 100 * e.sum(0) / e.sum(), width=0.36, color=color, label=k)
    bx.plot(np.linspace(0, 304.8, 49), np.r_[0, 100 * drill.cumsum() / drill.sum()], label=k, color=color, lw=2.2)
ax.set_xticks(range(4), ["Membrane", "Flexion", "Cisaillement", "Perçage"], rotation=18, ha="right", fontsize=9)
ax.set(ylabel="Part de l’énergie totale (%)", ylim=(0, 60))
bx.set(xlabel="Abscisse x (mm)", ylabel="Part du perçage cumulé (%)", ylim=(0, 104))
for plot in axes:
    plot.grid(axis="y", color=light)
    plot.legend(loc="upper left", ncols=2)
save(fig, "09-energy")
