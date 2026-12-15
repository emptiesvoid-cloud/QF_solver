"""Render the predeclared contrasts on the measured fields. No product dependency."""

import csv
import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.collections import PolyCollection
from matplotlib.ticker import PercentFormatter

STATES = ["AC40", "AC80", "DAM40", "DAM80", "COL40"]
PANEL = STATES[:4]
COLORS = ["#e57423", "#98341d", "#18a29a", "#164268"]
INK = "#142e43"
plt.rcParams.update(
    {
        "font.size": 10.5,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.labelcolor": INK,
        "axes.edgecolor": "#b9c9cc",
        "ytick.color": INK,
        "xtick.color": INK,
        "text.color": INK,
        "axes.titlecolor": INK,
        "axes.titleweight": "bold",
        "axes.titlelocation": "left",
        "axes.titlepad": 10,
        "axes.grid": True,
        "grid.color": "#e6edef",
        "axes.axisbelow": True,
        "grid.linewidth": 0.75,
        "figure.facecolor": "#ffffff",
        "axes.facecolor": "#ffffff",
        "lines.linewidth": 2.1,
    }
)


def load(path):
    return json.loads(path.read_bytes())


def rows(path):
    with path.open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def table(path, items):
    names = list(dict.fromkeys(k for row in items for k in row))
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=names, lineterminator="\n")
        writer.writeheader()
        writer.writerows(items)


def compare(files, out):
    d = {k: load(p / "review.json") for k, p in files.items()}
    tab = {k: v["metrics"] for k, v in d.items()}
    table(out / "states.csv", list(tab.values()))
    diagnostics = {k: load(p / "diagnostic.json") for k, p in files.items()}
    reg = {k: load(p / "regional.json") for k, p in files.items()}
    rot = {k: load(p / "rotations.json") for k, p in files.items()}
    res = {k: load(p / "residual.json") for k, p in files.items()}

    def interval(name):
        x, y = tab["AC40"], tab["AC80"]
        return [y[name + "_lower_m"] / x[name + "_upper_m"], y[name + "_upper_m"] / x[name + "_lower_m"]]

    widths = {n: interval(n) for n in ["w50", "w80", "w90"]}
    ratios = {}
    for b in ["B2", "B4"]:
        q = b + "_interior_relative"
        c, f = [tab["AC" + k][q] / tab["DAM" + k][q] for k in ["40", "80"]]
        ratios[b] = dict(
            coarse=c,
            fine=f,
            factor=max(c / f, f / c),
            advantage=c < 1 and f < 1,
            strong=max(c / f, f / c) >= 2 or f >= 1,
        )
    contrasts = {name: [rot[k]["ratio_25mm"][name] for k in PANEL[:2]] for name in ["p", "r", "delta"]}

    def window(a, b):
        return all(a <= widths[k][0] <= widths[k][1] <= b for k in ("w50", "w80"))

    signs = dict(
        H1=window(0.35, 0.65) and all(tab[k]["A1_band_share"] > 0.5 for k in PANEL[:2]),
        H2_width=window(0.8, 1.25),
        H3_spatial={n: min(z) > 2 or max(z) < 0.5 for n, z in contrasts.items()},
        H4={k: v["strong"] for k, v in ratios.items()},
        H5=all(
            (v["checker"] > 0.5 if k.startswith("DAM") else v["checker"] < 0.5) for k, v in tab.items() if k in PANEL
        ),
    )
    changes = []
    for mesh in ("AC", "DAM"):
        a, b = [reg[mesh + x]["zones"] for x in ("40", "80")]
        for part in a:
            for z in a[part]:
                v, w = a[part][z], b[part][z]
                if not v["area"] or not w["area"]:
                    continue
                ratio = {m: w[m] / v[m] for m in ("area", "E", "rms", "relative", "maximum", "p95", "sampled_max")}
                assert abs(ratio["area"] * ratio["rms"] ** 2 / ratio["E"] - 1) < 1e-10
                if part.startswith("B"):
                    assert abs(ratio["area"] - 1) < 1e-10 and abs(w["R"] / v["R"] - 1) < 1e-10
                changes.append(dict(mesh=mesh, partition=part, zone=z, **ratio))
    table(out / "fine_over_coarse.csv", changes)
    for name in [
        "regions",
        "distance",
        "native_rings",
        "corner",
        "along",
        "rotation_zones",
        "term_zones",
        "residual_zones",
    ]:
        table(
            out / (name + ".csv"),
            [
                dict(id=k, **{x: y for x, y in r.items() if x != "id"})
                for k, p in files.items()
                for r in rows(p / (name + ".csv"))
            ],
        )
    table(
        out / "decomposition.csv",
        [
            dict(
                id=k,
                **{
                    n: v[n]
                    for n in (
                        "E",
                        "element_mean",
                        "cell_mean",
                        "between",
                        "within",
                        "parallel",
                        "perp",
                        "fd",
                        "fn",
                        "operator_identity",
                        "cond",
                    )
                },
                **{n + "_retained": v["groups"][n]["retained"] for n in "xy"},
                **{n + "_" + term: num for n, vals in v["phases"].items() for term, num in vals.items()},
                **{n + "_share": z["share"] for n, z in v["zones"].items() if n in ["AC", "BD"]},
                **{n + "_25mm": x for n, x in rot[k]["ratio_25mm"].items()},
                **{n + "_rel": res[k][n]["dyadic_relative"] for n in ("boundary", "inside", "free")},
            )
            for k, v in diagnostics.items()
        ],
    )
    comparison = dict(
        width_ratios=widths,
        interior=ratios,
        AC_contrasts=contrasts,
        signatures=signs,
        checks={k: v["decisions"] for k, v in d.items()},
        maximum_closure=max(max(v["max_closure"], v["max_regional_closure"]) for v in tab.values()),
        maximum_width_integration_difference=max(v["max_quadrature_difference_over_total"] for v in reg.values()),
    )
    (out / "comparison.json").write_text(
        json.dumps(comparison, indent=2, ensure_ascii=False, allow_nan=False) + "\n", encoding="utf8", newline="\n"
    )
    return tab


def title(fig, main, detail):
    fig.text(0.055, 0.965, main, ha="left", va="top", fontsize=17, fontweight="bold")
    fig.text(0.055, 0.914, detail, ha="left", va="top", fontsize=10.4, color="#496579")


def curves(files, out):
    fig, ax = plt.subplots(2, 2, figsize=(12, 8.5))
    fig.subplots_adjust(left=0.085, right=0.97, bottom=0.09, top=0.755, wspace=0.23, hspace=0.41)
    title(
        fig,
        "De la rive vers le centre",
        "Plaque de 2 mm  ·  Erreur de cisaillement sur des tranches disjointes  ·  Même profil exprimé en deux unités",
    )
    for k, color in zip(PANEL, COLORS):
        values = rows(files[k] / "distance.csv")
        energy = [0] + [float(v["cumulative"]) for v in values]
        rms = [float(v["rms"]) for v in values]
        for j, (scale, maximum) in enumerate([(1000, 100), (1, 4)]):
            bins = [0] + [float(v["hi_m" if j == 0 else "hi_h"]) * scale for v in values]
            style = dict(color=color, ls="--" if k.endswith("40") else "-", label=k)
            ax[0, j].plot(bins, energy, **style)
            ax[1, j].stairs(rms, bins, baseline=None, **style)
            for i in [0, 1]:
                ax[i, j].set_xlim(0, maximum)
                ax[i, j].set_xlabel(("Distance au bord (mm)", "Distance au bord / h")[j])
    for j in [0, 1]:
        ax[0, j].set_ylim(0, 1.03)
        ax[0, j].yaxis.set_major_formatter(PercentFormatter(1))
        ax[0, j].set_title("Part cumulée de l’erreur quadratique")
        ax[1, j].set_ylim(bottom=0)
        ax[1, j].set_title("Amplitude RMS de l’erreur (N/m)")
    fig.legend(
        *ax[0, 0].get_legend_handles_labels(),
        loc="upper left",
        bbox_to_anchor=(0.05, 0.888),
        ncol=4,
        frameon=False,
        handlelength=3,
    )
    fig.savefig(out / "distance.png", dpi=165)
    plt.close(fig)


def native_maps(files, out):
    fig, ax = plt.subplots(2, 2, figsize=(11.6, 10.5))
    fig.subplots_adjust(left=0.085, right=0.865, bottom=0.07, top=0.835, wspace=0.22, hspace=0.28)
    title(
        fig,
        "Amplitude de l’erreur par triangle",
        "Mêmes unités et même échelle sur les quatre plaques  ·  Valeurs RMS intégrées  ·  Aucun lissage nodal",
    )
    grids = {}
    for k in PANEL:
        with np.load(files[k] / "fields.npz") as d:
            n = int(k[-2:])
            h = 1 / n
            i, j = np.indices((n, 4 * n // 5)).reshape(2, -1)
            pts = (np.stack([i, j], axis=-1)[:, None, :] + np.array([[0, 0], [1, 0], [1, 1], [0, 1]])) * h
            idx = np.where(
                d["sigma"][:, None, None] > 0, np.array([[0, 1, 2], [0, 2, 3]]), np.array([[0, 1, 3], [1, 2, 3]])
            )
            vertices = pts[np.arange(len(i))[:, None, None], idx].reshape(-1, 3, 2)
            grids[k] = vertices, np.sqrt(2 * d["total2"] / h**2)
    top = max(v.max() for _, v in grids.values())
    for k, a in zip(PANEL, ax.ravel()):
        p, v = grids[k]
        series = PolyCollection(p, array=v, cmap="magma", clim=(0, top), antialiaseds=False, edgecolors="none")
        a.add_collection(series)
        a.set(xlim=(0, 1), ylim=(0, 0.8), aspect="equal", xlabel="x (m)", ylabel="y (m)")
        a.grid(False)
        a.set_title(k + "    ·    maximum " + f"{v.max():.4f}".replace(".", ",") + " N/m")
    fig.colorbar(series, cax=fig.add_axes([0.89, 0.16, 0.017, 0.595]), label="RMS sur le triangle (N/m)")
    fig.savefig(out / "facets.png", dpi=180)
    plt.close(fig)


def edges(files, out):
    fig, ax = plt.subplots(2, 2, figsize=(12, 8.5))
    fig.subplots_adjust(left=0.085, right=0.97, bottom=0.09, top=0.755, wspace=0.24, hspace=0.41)
    title(
        fig,
        "Quatre côtés, hors carrés de coin",
        "Bande physique de 25 mm  ·  Coordonnée croissante depuis la gauche ou le bas  ·  Même échelle d’amplitude",
    )
    for a, side, title_ in zip(ax.ravel(), ["bottom", "top", "left", "right"], ["Bas", "Haut", "Gauche", "Droite"]):
        hori = side in ("bottom", "top")
        for k, color in zip(PANEL, COLORS):
            vals = [r for r in rows(files[k] / "along.csv") if r["side"] == side and float(r["width_m"]) == 0.025]
            pts = [float(r["s0_m"]) for r in vals] + [float(vals[-1]["s1_m"])]
            a.stairs(
                [float(r["rms"]) for r in vals],
                pts,
                baseline=None,
                color=color,
                ls="--" if k.endswith("40") else "-",
                label=k,
                lw=1.8,
            )
        a.set(xlabel="x (m)" if hori else "y (m)", ylabel="RMS (N/m)", xlim=(0, 1 if hori else 0.8))
        a.set_title(title_ + "   ·   " + ("UZ et RY bloqués" if hori else "UZ et RX bloqués"))
    top = max(a.get_ylim()[1] for a in ax.ravel())
    for a in ax.ravel():
        a.set_ylim(0, top)
    fig.legend(
        *ax[0, 0].get_legend_handles_labels(),
        loc="upper left",
        bbox_to_anchor=(0.05, 0.888),
        ncol=4,
        frameon=False,
        handlelength=3,
    )
    fig.savefig(out / "sides.png", dpi=165)
    plt.close(fig)
    fig, ax = plt.subplots(4, 4, figsize=(10.5, 10.8))
    fig.subplots_adjust(left=0.112, right=0.87, bottom=0.07, top=0.84, wspace=0.17, hspace=0.30)
    title(
        fig,
        "Aux quatre coins de la plaque",
        "RMS par carré de mesure de 12,5 mm  ·  Fenêtres de 100 × 100 mm  ·  Axes physiques X et Y conservés",
    )
    arr = []
    for k in PANEL:
        with np.load(files[k] / "integration.npz") as d:
            z = np.sqrt(d["common_E"] / d["common_area"]).reshape(80, 64).T
            arr.append([z[:8, :8], z[:8, -8:], z[-8:, :8], z[-8:, -8:]])
    peak = np.max(arr)
    for i, k in enumerate(PANEL):
        for j, (x, y) in enumerate([(0, 0), (900, 0), (0, 700), (900, 700)]):
            a = ax[i, j]
            im = a.imshow(
                arr[i][j],
                extent=(x, x + 100, y, y + 100),
                origin="lower",
                vmin=0,
                vmax=peak,
                cmap="magma",
                interpolation="none",
            )
            a.grid(False)
            if i == 0:
                a.set_title(["Sud-ouest", "Sud-est", "Nord-ouest", "Nord-est"][j])
            if j == 0:
                a.set_ylabel(k, weight="bold", labelpad=8)
            a.set_xticks([x, x + 50, x + 100])
            a.set_yticks([y, y + 50, y + 100])
            a.tick_params(labelsize=8)
    fig.colorbar(im, cax=fig.add_axes([0.905, 0.16, 0.016, 0.595]), label="RMS (N/m)")
    fig.text(0.49, 0.019, "Coordonnées en millimètres", ha="center")
    fig.savefig(out / "corners.png", dpi=155)
    plt.close(fig)


def run(data, out):
    files = {k: data / ("phaseA" if k.endswith("40") else "phaseB") / k for k in STATES}
    out.mkdir(parents=True, exist_ok=False)
    compare(files, out)
    curves(files, out)
    native_maps(files, out)
    edges(files, out)


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
