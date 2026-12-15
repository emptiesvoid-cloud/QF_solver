"""Figures from recorded samples and the frozen predictions. No product import."""

from pathlib import Path
import csv
import sys
import numpy as np
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.ticker import FuncFormatter
from PIL import Image

H = Path.cwd()
T = H / "out"
DEST = H / sys.argv[1]
DEST.mkdir()
ink = "#112d40"
cold = "#087d75"
warm = "#cb5034"
blue = "#356c9b"
sand = "#e69c48"
grey = "#496479"
pale = "#dee8e8"
cm = LinearSegmentedColormap.from_list("signed", [blue, "#fcfcf6", warm])
mag = LinearSegmentedColormap.from_list("absolute", ["#f6f7ee", "#7bc5ae", "#167777", ink])
plt.rcParams.update(
    {
        "font.family": "DejaVu Sans",
        "font.size": 10,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.edgecolor": "#c6d6d8",
        "text.color": ink,
        "axes.labelcolor": ink,
        "axes.titlecolor": ink,
        "axes.titleweight": "bold",
        "axes.titlepad": 11,
        "xtick.color": grey,
        "ytick.color": grey,
        "axes.grid": False,
        "figure.dpi": 110,
        "savefig.dpi": 145,
    }
)


def read(name):
    with (T / (name + ".csv")).open() as f:
        return list(csv.DictReader(f))


def fr(x, n=2):
    return f"{x:.{n}f}".replace(".", ",")


def start(no, title, note, h=5.1):
    f = plt.figure(figsize=(11, h))
    f.text(
        0.045,
        1 - 0.34 / h,
        "QF SOLVER    /    L02-B3f                                     MITC3    •    PLAQUE 2 mm",
        size=9,
        weight="bold",
        color=cold,
    )
    f.text(0.955, 1 - 0.34 / h, f"{no:02d}   /   09", ha="right", size=9, weight="bold", color=grey)
    f.text(0.045, 1 - 0.72 / h, title, size=17, weight="bold")
    f.text(0.045, 1 - 1.0 / h, note, size=10, color=grey)
    return f


def finish(f, key):
    path = DEST / (key + ".png")
    f.savefig(path, facecolor="white")
    plt.close(f)
    with Image.open(path) as img:
        img.thumbnail((820, 540))
        img.save(DEST.parent / (key + "-preview.png"))


def bars(a):
    a.set_axisbelow(True)
    a.grid(axis="y", color=pale, linewidth=0.7)
    a.yaxis.set_major_formatter(FuncFormatter(lambda x, pos: f"{x:g}".replace(".", ",")))


def cells():
    f = start(
        1,
        "Deux orientations sur les mêmes carrés",
        "Coordonnées réduites du carré. Les nœuds de coin sont communs. Chaque triangle porte sa propre rotation interne.",
        5.15,
    )
    for i, (tag, diag, tri) in enumerate([("AC", 0, [(0, 1, 2), (0, 2, 3)]), ("BD", 1, [(0, 1, 3), (1, 2, 3)])]):
        a = f.add_axes([0.036 + i * 0.31, 0.1, 0.288, 0.60])
        a.set_aspect("equal")
        a.axis("off")
        x = np.array([[0, 0], [1, 0], [1, 1], [0, 1]], float)
        for j, t in enumerate(tri):
            p = x[list(t)]
            a.fill(*p.T, color=("#d6ebe8", "#e3edf6")[j], ec=ink, lw=1.4)
            m = p.mean(0)
            a.scatter(*m, s=63, c=cold if j == 0 else blue, zorder=3)
            a.text(m[0], m[1] + 0.077, f"T{j + 1}", ha="center", weight="bold")
            for n in [(1 / 6, 2 / 3), (2 / 3, 1 / 6), (1 / 6, 1 / 6)]:
                q = p[0] + np.array(n) @ (p[1:] - p[0])
                a.scatter(*q, s=24, fc="white", ec=warm, lw=1.4)
        a.plot(*x[[diag, diag + 2]].T, color=warm, lw=2.3)
        for pt, s in zip(x, "ABCD"):
            a.scatter(*pt, s=26, c=ink, zorder=4)
            a.text(*(pt + (pt - 0.5) * 0.15), s, ha="center", va="center", weight="bold")
        a.set(xlim=(-0.13, 1.13), ylim=(-0.13, 1.13))
        a.set_title(tag + ("   ·   σ = +1" if i == 0 else "   ·   σ = −1"), pad=2)
    a = f.add_axes([0.703, 0.15, 0.25, 0.58])
    a.axis("off")
    for y, h, t in [
        (0.96, "40 × 32   ·   h = 25 mm", "Sud  (13, 0)    /    intérieur  (13, 10)"),
        (0.72, "80 × 64   ·   h = 12,5 mm", "Sud  (27, 0)    /    intérieur  (26, 21)"),
        (0.45, "Cercles orange", "Trois liaisons à β = 1/2."),
        (
            0.21,
            "Disques pleins",
            "Centre de la bulle, β = 1.\nLes trois liaisons de torsion sont\nà son voisinage, ε = 10⁻⁴.",
        ),
    ]:
        a.text(0, y, h, weight="bold", color=cold)
        a.text(0, y - 0.06, t, va="top", fontsize=9.4, color=grey)
    finish(f, "01-cellules")


def kirchhoff():
    f = start(
        2,
        "Pourquoi le premier défaut compatible est cubique",
        "Arête horizontale de longueur h. La surface entre la dérivée exacte et la corde donne le résidu signé divisé par hθ.",
        5.12,
    )
    z = np.linspace(-0.5, 0.5, 201)
    for i, pow0 in enumerate([2, 3]):
        a = f.add_axes([0.1 + 0.48 * i, 0.18, 0.365, 0.50])
        true = pow0 * z ** (pow0 - 1)
        chord = np.linspace(true[0], true[-1], len(z))
        a.fill_between(z, true, chord, color="#f5dad0")
        a.plot(z, true, lw=3, c=cold, label="Dérivée exacte")
        a.plot(z, chord, "--", lw=2, c=warm, label="Opposé de la rotation P1")
        a.set_title(("w / (hθ) = ξ²     ·     résidu nul", "w / (hθ) = ξ³     ·     résidu −1/2")[i])
        a.set_xlabel("ξ")
        a.set_ylabel("Pente / θ")
        a.set_xlim(-0.5, 0.5)
        a.set_xticks([-0.5, -0.25, 0, 0.25, 0.5], ["−0,5", "−0,25", "0", "0,25", "0,5"])
        bars(a)
        if i:
            a.text(0, 0.52, "−1/2", weight="bold", fontsize=17, color=warm, ha="center")
    f.legend(*a.get_legend_handles_labels(), loc="lower center", ncol=2, frameon=False, bbox_to_anchor=(0.5, -0.006))
    finish(f, "02-kirchhoff")


def stages():
    f = start(
        3,
        "Du champ continu à la réponse stationnaire",
        "Composante x moyenne de γ divisée par θ, triangle ABC de la cellule intérieure AC40. Le signe est conservé.",
        5.6,
    )
    r = read("POLYNOMIAL_REPRODUCTION")
    sel = ["Gx_00", "K_20", "K_11", "K_30", "K_21", "K_12", "vx_01"]
    keys = [
        "Cisaille uniforme x",
        "Kirchhoff ξ²",
        "Kirchhoff ξη",
        "Kirchhoff ξ³",
        "Kirchhoff ξ²η",
        "Kirchhoff ξη²",
        "Rotation vₓ = θη",
    ]
    look = {v["id"]: v for v in r if v["name"] == "AC40-inner" and v["tri"] == "0"}
    d = np.array([[float(look[k][f"D{i}_x"]) * 1e4 for i in [0, 1, 2, 3, 4]] for k in sel])
    a = f.add_axes([0.222, 0.095, 0.722, 0.60])
    a.imshow(d, cmap=cm, vmin=-1, vmax=1, aspect="auto")
    a.set_xticks(range(5), ["D0 · exact", "D1 · brut", "D2 · lié", "D3 · condensé", "D4 · brut enrichi"])
    a.set_yticks(range(7), keys)
    a.tick_params(axis="x", labeltop=True, labelbottom=False, top=False, bottom=False, pad=8)
    a.tick_params(axis="y", length=0, pad=13)
    for j in range(len(sel)):
        for i in range(5):
            n = d[j, i]
            a.text(
                i,
                j,
                fr(n, 4) if abs(n) > 0.00005 else "0",
                ha="center",
                va="center",
                color="white" if abs(n) > 0.62 else ink,
                weight="bold" if i == 3 else "normal",
            )
    a.set_xticks(np.arange(0.5, 4), minor=True)
    a.set_yticks(np.arange(0.5, 6), minor=True)
    a.grid(which="minor", color="white", lw=2)
    a.tick_params(which="minor", length=0)
    f.text(
        0.222,
        0.034,
        "Les zéros sont arrondis à quatre décimales. Une moyenne nulle peut cacher un champ non nul.",
        color=grey,
        fontsize=9,
    )
    finish(f, "03-champs")


def damp():
    f = start(
        4,
        "La bulle réduit la moyenne, y compris le cisaillement physique",
        "Valeurs propres de la transmission D2 → D3 et effet sur l’erreur RMS normalisée. Rotations internes sans charge propre.",
        5.4,
    )
    tab = read("ORIENTATION_TERMS")
    tags = ["AC40-inner", "AC80-inner"]
    a = f.add_axes([0.083, 0.165, 0.35, 0.525])
    for off, name, color, label in [(-0.18, "fd", cold, "Diagonale"), (0.18, "fn", blue, "Normale")]:
        v = [float(next(z[name] for z in tab if z["name"] == t)) for t in tags]
        a.bar(np.arange(2) + off, v, 0.33, label=label, color=color)
        for i, n in enumerate(v):
            a.text(i + off, n + 0.009, fr(n, 4), ha="center", size=9)
    a.set_title("Fraction transmise")
    bars(a)
    a.set_ylim(0, 0.34)
    a.set_xticks([0, 1], ["h = 25 mm", "h = 12,5 mm"])
    a.legend(frameon=False, loc="upper left", fontsize=9)
    b = f.add_axes([0.553, 0.165, 0.405, 0.525])
    inds = ["Gx_00", "K_30", "K_21"]
    for off, t, stage, color, lab in [
        (-0.24, tags[0], 2, grey, "D2"),
        (0, tags[0], 3, cold, "D3 à 25 mm"),
        (0.24, tags[1], 3, warm, "D3 à 12,5 mm"),
    ]:
        v = [float(next(z[f"rms{stage}"] for z in tab if z["name"] == t and z["id"] == k)) * 1e4 for k in inds]
        b.bar(np.arange(3) + off, v, 0.22, label=lab, color=color)
    b.set_xticks(range(3), ["Cisaille x", "Kirchhoff ξ³", "Kirchhoff ξ²η"])
    b.set_title("Erreur RMS / θ")
    b.set_ylim(0, 1.04)
    b.legend(fontsize=9, frameon=False)
    bars(b)
    finish(f, "04-condensation")


def orders():
    f = start(
        5,
        "Les termes de Taylor se compensent",
        "Énergie quadratique des contributions à la moyenne, puis reste relatif maximal sur les seize facettes.",
        5.4,
    )
    a = f.add_axes([0.09, 0.2, 0.39, 0.49])
    r = read("HISTORICAL_SHARES")
    for shift, idx, color, tag in [(-0.17, 0, cold, "40 × 32"), (0.17, 2, blue, "80 × 64")]:
        data = [float(r[idx][k]) * 100 for k in ["eK", "e0", "cross_0K", "mean_predicted"]]
        a.bar(np.arange(4) + shift, data, 0.32, color=color, label=tag)
    bars(a)
    a.axhline(0, color=ink, lw=0.8)
    a.set_ylabel("% de l’intégrale totale B3e")
    a.set_xticks(np.arange(4), ["Cubique", "Constant", "Croisé", "Somme"])
    a.set_title("Carrés et interférence")
    a.legend(fontsize=9, frameon=False, loc="upper right")
    b = f.add_axes([0.6, 0.2, 0.355, 0.49])
    rr = read("TAYLOR_REMAINDERS")
    y = [100 * max(float(x["relative_remainder"]) for x in rr if x["shear_order"] == str(d)) for d in range(4)]
    b.set_yscale("log")
    b.plot(range(4), y, "o-", c=warm, lw=2.6, ms=7)
    b.set_ylim(0.08, 650)
    b.set_xlim(-0.35, 3.35)
    b.set_xticks(range(4), ["0", "1", "2", "3"])
    b.set_ylabel("Reste maximal, %")
    b.grid(axis="y", color=pale)
    b.set_title("Ordre du cisaillement")
    for i, n in enumerate(y):
        b.text(i, n * 1.35, fr(n, 2), ha="center", fontsize=9)
    f.text(
        0.09,
        0.058,
        "La somme inclut la petite correction de cisaillement physique d’ordre 2 et tous les produits croisés. L’ordre 3 requiert w de degré 4.",
        size=9,
        color=grey,
    )
    finish(f, "05-ordres")


def orientation(pred):
    f = start(
        6,
        "Le terme impair change de signe avec la diagonale",
        "Erreur moyenne prédite en x, en N/m. Le terme pair est le même aux deux orientations. Chaque pixel est une macrocellule.",
        5.0,
    )
    for i, (tag, key, lab) in enumerate(
        [
            ("AC40", "even_x", "Terme pair"),
            ("AC40", "odd_x", "Terme impair · AC"),
            ("DAM40", "odd_x", "Terme impair · DAM"),
        ]
    ):
        a = f.add_axes([0.05 + i * 0.316, 0.215, 0.274, 0.50])
        z = np.array([float(r[key]) for r in pred if r["tag"] == tag]).reshape(40, 32).T
        im = a.imshow(z, extent=(0, 1, 0, 0.8), origin="lower", interpolation="nearest", vmin=-0.32, vmax=0.32, cmap=cm)
        a.set_title(lab)
        a.set_xticks([0, 0.5, 1], ["0", "0,5", "1"])
        a.set_yticks([0, 0.4, 0.8], ["0", "0,4", "0,8"])
        if i == 0:
            a.set_ylabel("y en m")
    bar = f.colorbar(im, cax=f.add_axes([0.26, 0.105, 0.48, 0.026]), orientation="horizontal")
    bar.ax.xaxis.set_major_formatter(FuncFormatter(lambda x, pos: fr(x, 1)))
    finish(f, "06-orientation")


def levels():
    f = start(
        7,
        "Du pas de 25 mm au pas de 12,5 mm",
        "Amplitude RMS des erreurs moyennes par carré, en N/m. Les huit positions de dérivation sont exclues.",
        5.3,
    )
    v = read("VALIDATION")
    for i, key in enumerate(["AC", "DAM"]):
        a = f.add_axes([0.098 + i * 0.484, 0.19, 0.365, 0.5])
        x = np.arange(2)

        def pair(name, col):
            return np.array(
                [
                    float(
                        next(
                            r[col]
                            for r in v
                            if r["tag"] == key + str(n) and r["zone"] == "validation" and r["prediction"] == name
                        )
                    )
                    for n in (40, 80)
                ]
            )

        true = pair("pred", "measured_rms_Npm")
        y = pair("pred", "predicted_rms_Npm")
        a.plot(x, pair("cubic_K", "predicted_rms_Npm"), "--^", color=warm, lw=2, ms=7, label="Cubique seul")
        a.plot(x, true, "o-", color=ink, lw=2.1, ms=11, label="B3e")
        a.plot(x, y, "o", color="white", mec=cold, mew=1.6, ms=7, label="Prédiction complète")
        a.set_xlim(-0.35, 1.35)
        a.set_ylim(0.15, 0.35)
        a.set_title("AC uniforme" if i == 0 else "DAM historique")
        a.set_xticks([0, 1], ["25 mm", "12,5 mm"])
        for j, z in enumerate(true):
            a.text(j, z - 0.019, fr(z, 5), ha="center")
        bars(a)
    f.legend(*a.get_legend_handles_labels(), loc="lower center", ncol=3, frameon=False)
    finish(f, "07-raffinement")


def validation(pred):
    f = start(
        8,
        "Comparaison signée avec les moyennes B3e",
        "Toutes les composantes réservées, selon x et y. La ligne horizontale représente l’accord exact.",
        5.6,
    )
    for j, n in enumerate((40, 80)):
        a = f.add_axes([0.095 + 0.478 * j, 0.18, 0.36, 0.56])
        for kind, color in [("AC", cold), ("DAM", warm)]:
            v = [r for r in pred if r["tag"] == kind + str(n) and r["validation"] == "True"]
            x = np.array([[float(r["observed_" + k]) for k in "xy"] for r in v]).ravel()
            y = np.array([[float(r["pred_" + k]) for k in "xy"] for r in v]).ravel()
            a.scatter(x, (y - x) * 1000, color=color, alpha=0.27, s=6, linewidths=0, label=kind)
        a.axhline(0, c=ink, lw=0.9)
        a.set_xlim(-0.4, 0.4)
        a.set_ylim(-0.46, 0.46)
        a.set_title(("40 × 32", "80 × 64")[j])
        a.set_xlabel("Composante historique  •  N/m")
        a.set_ylabel("Prédiction − B3e  •  mN/m")
        a.set_xticks([-0.4, -0.2, 0, 0.2, 0.4], ["−0,4", "−0,2", "0", "0,2", "0,4"])
        bars(a)
    f.legend(*a.get_legend_handles_labels(), loc="lower center", frameon=False, ncol=2, markerscale=3)
    finish(f, "08-validation")


def rim():
    f = start(
        9,
        "La concentration AC apparaît après équilibre",
        "Densité quadratique du premier anneau divisée par celle de l’intérieur. Échelle logarithmique et référence à densité uniforme.",
        5.2,
    )
    a = f.add_axes([0.09, 0.23, 0.865, 0.49])
    table = read("EQUILIBRIUM_CONTEXT")
    for shift, key, label, col in [
        (-0.24, "I", "Interpolant", grey),
        (0, "M", "MIXTE", cold),
        (0.24, "T", "TRACE", warm),
    ]:
        v = [
            float(next(r["rim_density_ratio"] for r in table if r["state"] == key and r["tag"] == tag))
            for tag in ["AC40", "AC80", "DAM40", "DAM80"]
        ]
        a.bar(np.arange(4) + shift, np.array(v) - 0.5, 0.22, bottom=0.5, color=col, label=label)
        for i, y in enumerate(v):
            a.text(i + shift, y * 1.18, fr(y, 1) if y > 10 else fr(y, 2), ha="center", size=9)
    a.set_xticks(range(4), ["AC40", "AC80", "DAM40", "DAM80"])
    a.set_yscale("log")
    a.set_ylim(0.5, 1350)
    a.set_yticks([1, 10, 100, 1000], ["1", "10", "100", "1 000"])
    a.set_axisbelow(True)
    a.grid(axis="y", color=pale)
    a.axhline(1, lw=1, ls="--", c=ink)
    f.legend(*a.get_legend_handles_labels(), loc="lower center", ncol=3, frameon=False, bbox_to_anchor=(0.5, 0.025))
    finish(f, "09-bord")


if __name__ == "__main__":
    cells()
    kirchhoff()
    stages()
    damp()
    orders()
    pred = read("PREDICTIONS")
    orientation(pred)
    levels()
    validation(pred)
    rim()
    print("Rendered", len(list(DEST.glob("*.png"))), "figures")
