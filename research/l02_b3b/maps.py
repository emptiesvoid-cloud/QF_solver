"""Unsmoothed maps. Shared physical scales and explicit common support."""

import matplotlib.pyplot as plt
import numpy as np
from diagnostic import CORNERS, conn
from matplotlib.collections import PolyCollection
from matplotlib.colors import LogNorm, Normalize

INK = "#183249"
TEAL = "#006764"
NAMES = {"DAM": "Damier B1", "COL": "Colonnes", "AC": "AC uniforme"}


def canvas(title, note, heads, labels):
    fig = plt.figure(figsize=(13, 2.52 * len(labels) + 2.25))
    height = fig.get_figheight()

    def t(x, y, txt, size=11, bold=False, color=INK):
        fig.text(
            x / 13, 1 - y / height, txt, fontsize=size, va="center", color=color, weight="bold" if bold else "normal"
        )

    t(0.45, 0.34, title, 18, True)
    t(0.45, 0.69, note, 11, False, TEAL)
    for i, head in enumerate(heads):
        t(1.63 + i * 2.85, 1.14, head, 11, True)
    axes = []
    for j, (label, sub) in enumerate(labels):
        top = 1.35 + j * 2.52
        t(0.23, top + 0.87, label, 10, True)
        t(0.23, top + 1.15, sub, 10, False, TEAL)
        row = []
        for i in range(4):
            ax = fig.add_axes([(1.63 + i * 2.85) / 13, 1 - (top + 2.10) / height, 2.625 / 13, 2.10 / height])
            ax.set(xticks=[], yticks=[], xlim=(0, 1), ylim=(0, 0.8), aspect="equal")
            for spine in ax.spines.values():
                spine.set_color("#78909e")
            row.append(ax)
        axes.append(row)
    return fig, axes


def paint(ax, v, y, norm, cmap):
    art = PolyCollection(v, array=y, edgecolors="none", antialiaseds=False, norm=norm, cmap=cmap)
    ax.add_collection(art)
    return art


def scale(fig, im, offset, title):
    h = fig.get_figheight()
    cax = fig.add_axes([offset / 13, 0.49 / h, 4.82 / 13, 0.11 / h])
    cb = fig.colorbar(im, cax=cax, orientation="horizontal")
    cb.ax.tick_params(labelsize=9)
    fig.text(offset / 13, 0.72 / h, title, fontsize=10, color=INK)


def plot(out, summary):
    keys = [st["id"] for st in summary]
    values = {k: dict(np.load(out / k / "fields.npz")) for k in keys}
    coords = np.indices((41, 33)).reshape(2, -1).T * 0.025
    cells = coords[CORNERS]
    labels = [(NAMES[st["id"]], f"{100 * st['err_Q']:.3f} %".replace(".", ",")) for st in summary]
    fig, axes = canvas(
        "Cisaillement MITC3   /   Erreur brute par triangle",
        "2 mm   •   40 × 32 carrés   •   Origine en bas à gauche   •   L² relatif à gauche, champs en N/m",
        ["RMS de l’erreur", "Écart-type interne", "Erreur moyenne X", "Erreur moyenne Y"],
        labels,
    )
    cap = max(abs(z["mean_error"]).max() for z in values.values())
    rms = [np.sqrt(z[k] / (0.025**2 / 2)) for z in values.values() for k in ("total2", "variance2")]
    scale1 = LogNorm(min(g.min() for g in rms), max(g.max() for g in rms))
    for j, key in enumerate(keys):
        verts = coords[conn(key)]
        z = values[key]
        for i in [0, 1]:
            im = paint(axes[j][i], verts, rms[j * 2 + i], scale1, "viridis")
            sign = paint(axes[j][2 + i], verts, z["mean_error"][:, i], Normalize(-cap, cap), "RdBu_r")
    scale(fig, im, 1.65, "Normes en N/m   ·   échelle logarithmique commune")
    scale(fig, sign, 7.36, "Moyennes signées en N/m   ·   échelle commune")
    fig.savefig(out / "facettes.png", dpi=155)
    plt.close(fig)
    fig, axes = canvas(
        "Orientation des diagonales et compensation des erreurs",
        "Moyennes par carré   •   σ vaut +1 sur AC et −1 sur BD   •   Aucun lissage entre carrés",
        ["Erreur Y", "σ × erreur Y", "Erreur X", "σ × erreur X"],
        labels,
    )
    for j, key in enumerate(keys):
        z = values[key]
        for i, k in enumerate([1, 0]):
            y = z["cell_error"][:, k]
            for a, w in enumerate([1, z["sigma"]]):
                im = paint(axes[j][2 * i + a], cells, y * w, Normalize(-cap, cap), "RdBu_r")
    scale(fig, im, 4.4, "Erreur signée en N/m   ·   même échelle sur toutes les cartes")
    fig.savefig(out / "phases.png", dpi=155)
    plt.close(fig)
    if len(keys) < 2:
        return
    effect = [dict(np.load(out / (key + "-contrast.npz"))) for key in keys[1:]]
    fig, axes = canvas(
        "Variation de l’erreur quadratique par rapport au damier",
        "Bleu = réduction, rouge = hausse   •   Les deux premières colonnes s’additionnent pour donner la troisième",
        ["Connectivité à u fixé", "Réponse à l’équilibre", "Variation totale", "Interaction seule"],
        labels[1:],
    )
    cols = ["direct", "response", "net", "interaction"]
    vmax = max(abs(z[k]).max() for z in effect for k in cols)
    for j, z in enumerate(effect):
        for i, k in enumerate(cols):
            im = paint(axes[j][i], cells, z[k], Normalize(-vmax, vmax), "RdBu_r")
    scale(fig, im, 3.8, "Contribution locale à la variation du carré de l’erreur relative")
    fig.savefig(out / "effets.png", dpi=155)
    plt.close(fig)
