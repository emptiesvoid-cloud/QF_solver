"""Plot measured data only. Fixed shared scales, no image interpolation or fitting."""

import sys
import csv
from pathlib import Path
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.colors import LinearSegmentedColormap
import numpy as np
from PIL import Image

H = Path.cwd()
ORDER = ["AC40", "AC80", "DAM40", "DAM80"]
ink, sea, sand, fog, pale = "#162f42", "#00766C", "#CC512C", "#556C7C", "#dae4e7"
colors = [ink, sea, sand]
ramp = LinearSegmentedColormap.from_list("q", ["#f2f6f7", "#c4e6dd", "#5fb7a5", "#0a7477", "#0e465f", "#192446"])
plt.rcParams.update(
    {
        "font.family": "DejaVu Sans",
        "font.size": 10.5,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.labelcolor": ink,
        "axes.titlecolor": ink,
        "text.color": ink,
        "axes.edgecolor": pale,
        "xtick.color": fog,
        "ytick.color": fog,
        "axes.titleweight": "bold",
        "axes.titlelocation": "left",
        "axes.titlepad": 10,
        "axes.grid": False,
        "axes.axisbelow": True,
        "axes.unicode_minus": True,
        "legend.frameon": False,
        "figure.dpi": 110,
    }
)


def rows(name):
    with (H / "tables" / (name + ".csv")).open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


def title(fig, t, s):
    fig.text(0.055, 0.965, t, fontsize=18, weight="bold", va="top")
    fig.text(0.055, 0.965 - 0.38 / fig.get_figheight(), s, fontsize=11, color=fog, va="top")


def export(fig, name):
    f = out / (name + ".png")
    fig.savefig(f, dpi=165, facecolor="white", bbox_inches="tight", pad_inches=0.17)
    plt.close(fig)
    with Image.open(f) as im:
        im.thumbnail((970, 930))
        im.save(out.parent / (name + "-preview.png"))


def fields(tag, d):
    with np.load(H / d / tag / "fields.npz", allow_pickle=False) as z:
        return dict(z)


def maps():
    fig, ax = plt.subplots(4, 4, figsize=(12, 10.6))
    fig.subplots_adjust(left=0.095, right=0.98, top=0.855, bottom=0.092, wspace=0.10, hspace=0.12)
    title(
        fig,
        "Le bord AC reste visible après prescription des rotations",
        "Erreur RMS par carré, en N/m. La dernière colonne montre la composante x signée de l’erreur moyenne TRACE.",
    )
    titles = ["Interpolant I", "MIXTE", "TRACE", "TRACE  ·  erreur x"]
    for i, tag in enumerate(ORDER):
        n = int(tag[-2:])
        for j, d in enumerate(["imposed01", "history", "results", "results"]):
            z = fields(tag, d)
            v = z["cell_error"][:, 0] if j == 3 else np.sqrt(z["cell_total2"] / z["area"])
            kw = (
                dict(cmap="RdBu_r", vmin=-0.2, vmax=0.2)
                if j == 3
                else dict(cmap=ramp, vmin=0, vmax=0.36 if j == 0 else 0.22)
            )
            im = ax[i, j].imshow(
                v.reshape(n, -1).T, origin="lower", extent=[0, 1, 0, 0.8], interpolation="nearest", **kw
            )
            ax[i, j].set_xticks([])
            ax[i, j].set_yticks([])
            if i == 0:
                ax[i, j].set_title(titles[j], fontsize=12, loc="center")
            if j == 0:
                ax[i, j].set_ylabel(tag, weight="bold", fontsize=12, rotation=0, labelpad=32, va="center")
            if i == 3 and j != 2:
                x, y, w, h = ax[i, j].get_position().bounds
                bar = fig.add_axes([x, 0.061, w if j != 1 else 2.10 * w, 0.011])
                c = fig.colorbar(im, cax=bar, orientation="horizontal", extend="both" if j == 3 else "max")
                c.set_ticks(
                    [-0.2, -0.1, 0, 0.1, 0.2]
                    if j == 3
                    else ([0, 0.09, 0.18, 0.27, 0.36] if j == 0 else [0, 0.05, 0.1, 0.15, 0.2, 0.22])
                )
                c.ax.tick_params(labelsize=8)
    fig.text(
        0.055,
        0.008,
        "Échelle commune à MIXTE et TRACE. Les plages extrêmes sont saturées uniquement pour la lecture de la carte. Axes x → et y ↑.",
        fontsize=9,
        color=fog,
    )
    export(fig, "cartes")


def profiles():
    fig, ax = plt.subplots(2, 2, figsize=(12, 7.8))
    fig.subplots_adjust(left=0.083, right=0.975, top=0.794, bottom=0.092, hspace=0.45, wspace=0.22)
    title(
        fig,
        "L’effet de TRACE se distingue surtout près du bord DAM",
        "Erreur RMS dans chaque bande de distance. Les deux courbes AC se superposent presque entièrement.",
    )
    data = rows("PROFILES")
    styles = [("MIXTE", ink, "-"), ("TRACE", sand, (0, (4, 2)))]
    for a, tag in zip(ax.ravel(), ORDER):
        for family, col, ls in styles:
            d = [r for r in data if r["family"] == family and r["tag"] == tag and float(r["lo_m"]) < 0.1 - 1.0e-10]
            a.stairs(
                [float(r["rms"]) for r in d],
                [0] + [1000 * float(r["hi_m"]) for r in d],
                color=col,
                linestyle=ls,
                lw=2.1,
                label=family,
                baseline=None,
            )
        a.axvline(25, lw=1, color=fog, linestyle=":")
        a.set_xlim(0, 100)
        a.set_xticks([0, 12.5, 25, 50, 75, 100], ["0", "12,5", "25", "50", "75", "100"])
        a.set_ylim(0, 0.224)
        a.grid(axis="y", color=pale, lw=0.7)
        a.set_title(tag)
        a.set_ylabel("RMS de l’erreur (N/m)")
        a.set_xlabel("Distance au bord (mm)")
    fig.legend(
        handles=[Line2D([], [], color=col, ls=ls, label=t, lw=2.3) for t, col, ls in styles]
        + [Line2D([], [], color=fog, ls=":", label="Limite commune à 25 mm")],
        ncol=3,
        loc="upper right",
        bbox_to_anchor=(0.975, 0.887),
    )
    export(fig, "profils")


def response():
    data = rows("ERROR_DECOMPOSITION")
    works = {r["tag"]: r for r in rows("INCREMENT_WORK")}
    fig, axes = plt.subplots(1, 2, figsize=(13, 5.55))
    fig.subplots_adjust(left=0.095, right=0.978, bottom=0.19, top=0.71, wspace=0.32)
    title(
        fig,
        "Deux compensations expliquent les écarts entre normes",
        "À gauche, l’équilibre s’oppose à l’erreur interpolée. À droite, les rotations du bord et les DDL restants contribuent à ΔQ.",
    )
    a, b = axes
    y = np.arange(4)[::-1]
    sel = [
        next(k for k in data if k["pair"] == "I_TRACE" and k["tag"] == tag and k["zone"] == "plate") for tag in ORDER
    ]
    for n, (k, label) in enumerate(
        [("initial", "Interpolant"), ("increment", "Adaptation"), ("final", "Résultat TRACE")]
    ):
        v = np.array([float(r[k]) for r in sel]) * 100
        a.barh(y + 0.23 * (1 - n), v, height=0.205, color=colors[n], label=label)
        for t, z in zip(y + 0.23 * (1 - n), v):
            a.text(z + 2, t, ("%.1f" % z).replace(".", ","), fontsize=8, va="center")
    a.set_xlim(0, 262)
    a.set_xlabel("Norme L² rapportée à la référence (%)")
    for n, (k, label, marker) in enumerate(
        [("direct_N", "Bord", "s"), ("response_N", "Autres DDL", "o"), ("total_N", "Somme", "D")]
    ):
        v = np.array([float(works[tag][k]) for tag in ORDER]) * 1000
        b.scatter(v, y + 0.185 * (1 - n), c=colors[n], marker=marker, s=47, label=label, zorder=3)
        if n == 2:
            for t, z in zip(y - 0.185, v):
                b.text(z * 1.14, t, ("%.3g" % z).replace(".", ","), fontsize=9, va="center", color=sand)
    b.set_xscale("log")
    b.set_xticks([0.05, 0.1, 0.5, 1, 5, 10, 50, 100], ["0,05", "0,1", "0,5", "1", "5", "10", "50", "100"])
    b.set_xlim(0.035, 125)
    b.set_xlabel("Contributions à ‖ΔQ‖ (mN, échelle logarithmique)")
    for ax in axes:
        ax.set_yticks(y, ORDER, weight="bold")
        ax.set_ylim(-0.5, 3.55)
        ax.legend(ncol=3, loc="lower center", bbox_to_anchor=(0.49, 1.005), fontsize=9, columnspacing=1.5)
        ax.grid(axis="x", color=pale)
    fig.text(
        0.055,
        0.044,
        "Les quantités s’additionnent comme des champs vectoriels. Le terme croisé est conservé dans chaque bilan quadratique.",
        fontsize=9.4,
        color=fog,
    )
    export(fig, "compensations")


def traces():
    fig, axes = plt.subplots(2, 2, figsize=(12, 7.6))
    fig.subplots_adjust(left=0.083, right=0.975, top=0.793, bottom=0.095, hspace=0.44, wspace=0.22)
    title(
        fig,
        "Les nouvelles réactions oscillent sur les bords DAM",
        "Écart de rotation initial et moment de réaction sur le côté horizontal sud. Les deux extrémités étaient déjà bloquées.",
    )
    for j, key in enumerate(["AC", "DAM"]):
        for n, col in ((40, ink), (80, sand)):
            tag = key + str(n)
            with np.load(H / "campaign" / tag / "primary.npz") as p:
                ix = np.where((p["xyz"][:, 1] == 0) & (p["xyz"][:, 0] > 0) & (p["xyz"][:, 0] < 1))[0]
                x = p["xyz"][ix, 0]
                d = p["dofs"][ix, 3]
                drift = p["offset"][d] - fields(tag, "history")["corners"][ix, 0]
                r = p["native_residual"][d]
            for i, z in enumerate([drift * 1e9, r * 1e6]):
                axes[i, j].plot(x, z, ".-", ms=3.0, lw=1.1, color=col, label=str(n) + " × " + str(n * 4 // 5))
        for i in (0, 1):
            a = axes[i, j]
            a.grid(axis="y", color=pale, lw=0.7)
            a.axhline(0, color=fog, lw=0.6)
            a.set_xlim(0, 1)
            a.set_title(key + "   ·   " + ("Rotation ajoutée" if not i else "Réaction TRACE"))
            a.set_ylabel("RX* − RX MIXTE (nrad)" if not i else "Couple en RX (µN m)")
            a.set_xlabel("Abscisse x (m)")
    fig.legend(*axes[0, 0].get_legend_handles_labels(), ncol=2, loc="upper right", bbox_to_anchor=(0.976, 0.888))
    export(fig, "traces")


def comparison():
    d = rows("GLOBAL_RESULTS")
    fig, ax = plt.subplots(1, 3, figsize=(12.7, 5.2))
    fig.subplots_adjust(left=0.074, right=0.985, top=0.704, bottom=0.17, wspace=0.26)
    title(
        fig,
        "Les huit états dépassent le seuil global de 10 %",
        "Erreur L² de cisaillement relative à la référence de chaque domaine. Les valeurs sont exprimées en pourcentage.",
    )
    for i, (k, title0) in enumerate(
        [("err_Q", "Plaque entière"), ("Q_band25", "Bande de 25 mm"), ("Q_inside25", "Intérieur à 25 mm")]
    ):
        a = ax[i]
        for j, (f, col) in enumerate([("MIXTE", ink), ("TRACE", sand)]):
            y = np.arange(4)[::-1] + 0.17 * (1 - 2 * j)
            v = [100 * float(next(r[k] for r in d if r["family"] == f and r["tag"] == t)) for t in ORDER]
            a.barh(y, v, height=0.30, color=col, label=f)
            for x, z in zip(v, y):
                a.text(x + 1.6, z, f"{x:.2f}".replace(".", ","), va="center", fontsize=8.5)
        if i == 0:
            a.axvline(10, color=sea, ls="--", lw=1.6)
        a.set_yticks(np.arange(4)[::-1], ORDER if i == 0 else [""] * 4, weight="bold")
        a.set_xlim(0, 150)
        a.set_xticks([0, 30, 60, 90, 120, 150])
        a.set_title(title0, fontsize=12)
        a.grid(axis="x", color=pale)
    fig.legend(*ax[0].get_legend_handles_labels(), ncol=2, loc="upper right", bbox_to_anchor=(0.99, 0.84))
    fig.text(
        0.055,
        0.046,
        "Le seuil de précision s’applique à la plaque entière. Les deux grilles fines échouent aussi au contrôle indépendant du résidu libre.",
        color=fog,
        fontsize=9.4,
    )
    export(fig, "comparaison")


if __name__ == "__main__":
    out = H / sys.argv[1]
    out.mkdir()
    comparison()
    profiles()
    maps()
    response()
    traces()
    print("Five data figures exported.")
