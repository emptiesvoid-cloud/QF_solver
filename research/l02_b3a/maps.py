"""Plot unsmoothed facet values and the signed cell pattern, SI units."""

import csv
import json
import sys
from pathlib import Path

import matplotlib as mpl
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.collections import PolyCollection
from matplotlib.colors import LogNorm, Normalize
from threadpoolctl import threadpool_info

work = Path(sys.argv[2])
out = work / "results"


def read(key):
    with (out / (key + ".csv")).open() as f:
        return list(csv.DictReader(f))


states = read("states")
elements = read("elements")
cells = read("macrocells")
ink = "#152f46"
teal = "#006c68"
mpl.rcParams.update(
    {
        "font.size": 10,
        "text.color": ink,
        "axes.labelcolor": ink,
        "axes.edgecolor": "#8a9ba8",
        "axes.titleweight": "bold",
        "axes.titlecolor": ink,
        "xtick.color": ink,
        "ytick.color": ink,
        "axes.linewidth": 0.65,
    }
)


def col(rows, name):
    return np.array([float(x[name]) for x in rows])


def fr(n, dp=2):
    return f"{n:.{dp}f}".replace(".", ",")


def frame(ax):
    ax.set(xlim=(0, 1), ylim=(0, 0.8), aspect="equal", xticks=[], yticks=[])


def paint(ax, verts, data, norm, cmap):
    art = PolyCollection(verts, array=data, norm=norm, cmap=cmap, edgecolors="none", antialiaseds=False)
    ax.add_collection(art)
    frame(ax)
    return art


def label(fig, x, y, s, fs=11, bold=False, c=ink):
    fig.text(x, y, s, fontsize=fs, va="center", color=c, weight="bold" if bold else "normal")


def atlas(N):
    fig = plt.figure(figsize=(12, 15))
    label(fig, 0.045, 0.969, f"Erreur par facette   /   N{N}    ·    {5 * 2**N} × {4 * 2**N}", 19, True)
    label(
        fig,
        0.045,
        0.941,
        "Plaque de 1 × 0,8 m   •   Origine en bas à gauche   •   Composantes dans le repère XY, en N/m",
        11,
        False,
        teal,
    )
    cols = [0.215, 0.409, 0.603, 0.797]
    for x, title in zip(cols, ["Erreur RMS", "Écart-type¹", "Moyenne de eₓ", "Moyenne de eᵧ"]):
        label(fig, x, 0.902, title, 12, True)
    rmsnorm = LogNorm(0.0001, 0.25)
    for row, st in enumerate(
        sorted([z for z in states if z["N"] == str(N)], key=lambda z: (int(z["t_mm"]), z["family"]))
    ):
        key = st["id"]
        with np.load(work / "input/campaign" / key / "primary.npz") as data:
            verts = data["xyz"][data["conn"], :2]
        E = [e for e in elements if e["id"] == key]
        d = [np.sqrt(col(E, k) / col(E, "area")) for k in ("total", "variance")] + [
            col(E, k) for k in ("ex", "ey")
        ]
        cap = np.max(np.abs(d[2:]))
        y = 0.761 - row * 0.131
        label(fig, 0.045, y + 0.088, st["family"] + "   " + st["t_mm"] + " mm", 12, True)
        label(fig, 0.045, y + 0.063, "L²   " + fr(float(st["Q_relative"]) * 100, 3) + " %", 11, False, teal)
        label(fig, 0.045, y + 0.036, "± " + f"{cap:.2e}".replace(".", ",") + " N/m", 9)
        for k, x in enumerate(cols):
            ax = fig.add_axes([x, y, 0.17, 0.117])
            if k < 2:
                im = paint(ax, verts, d[k], rmsnorm, "viridis")
            else:
                paint(ax, verts, d[k], Normalize(-cap, cap), "RdBu_r")
    cb = fig.colorbar(
        im,
        cax=fig.add_axes([0.215, 0.052, 0.33, 0.011]),
        orientation="horizontal",
        ticks=[0.0001, 0.001, 0.01, 0.1, 0.25],
    )
    cb.ax.set_xticklabels(["0,0001", "0,001", "0,01", "0,1", "0,25"])
    cb = fig.colorbar(
        mpl.cm.ScalarMappable(norm=Normalize(-1, 1), cmap="RdBu_r"),
        cax=fig.add_axes([0.62, 0.052, 0.34, 0.011]),
        orientation="horizontal",
        ticks=[-1, 0, 1],
    )
    cb.ax.set_xticklabels(["− max", "0", "+ max"])
    label(fig, 0.215, 0.08, "Échelle logarithmique commune (N/m)", 10, True)
    label(fig, 0.603, 0.08, "Échelle signée par ligne (± indiqué à gauche)", 10, True)
    label(
        fig,
        0.045,
        0.014,
        "¹ Racine de la moyenne de ‖e − moyenne(e)‖² dans la facette. Aucune interpolation entre éléments.",
        9,
    )
    fig.savefig(out / f"atlas-N{N}.png", dpi=150)
    plt.close(fig)


def parity():
    fig = plt.figure(figsize=(12, 8.4))
    label(fig, 0.045, 0.952, "MITC3 mince   /   Le signe de l’erreur suit la diagonale", 20, True)
    label(
        fig,
        0.045,
        0.903,
        "N3   /   40 × 32 cellules     •     Moyennes par carré, sans lissage     •     σ = +1 sur AC, −1 sur BD",
        11,
        False,
        teal,
    )
    cols = [0.176, 0.45, 0.724]
    for x, title in zip(cols, ["Erreur selon Y  eᵧ", "Produit  σ eᵧ", "Référence  Qₓ"]):
        label(fig, x, 0.84, title, 12, True)
    for row, key in enumerate(["MITC3-T2-N3", "MITC3-T20-N3", "MITC4-T2-N3"]):
        c = [r for r in cells if r["id"] == key]
        y = 0.593 - 0.242 * row
        label(fig, 0.045, y + 0.13, key[:5], 13, True)
        label(fig, 0.045, y + 0.093, key.split("-")[1][1:] + " mm", 12)
        for x, value in zip(cols, [col(c, "ey"), col(c, "ey") * col(c, "sign"), col(c, "ref_mean_x")]):
            ax = fig.add_axes([x, y, 0.238, 0.224])
            im = ax.imshow(
                value.reshape(40, 32).T,
                origin="lower",
                extent=(0, 1, 0, 0.8),
                interpolation="nearest",
                vmin=-0.135,
                vmax=0.135,
                cmap="RdBu_r",
            )
            frame(ax)
    cb = fig.colorbar(
        im,
        cax=fig.add_axes([0.177, 0.062, 0.77, 0.017]),
        orientation="horizontal",
        ticks=[-0.13, -0.065, 0, 0.065, 0.13],
    )
    cb.ax.set_xticklabels(["−0,130", "−0,065", "0", "0,065", "0,130"])
    label(fig, 0.046, 0.069, "N/m", 11, True)
    fig.savefig(out / "parite.png", dpi=145)
    plt.close(fig)


for N in [1, 2, 3]:
    atlas(N)
parity()
info = threadpool_info()
assert info and all(p["num_threads"] == 1 for p in info)
print(json.dumps(dict(matplotlib=mpl.__version__, blas=info)))
