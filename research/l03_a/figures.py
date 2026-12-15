"""Report graphics, using only the verified tabulations."""

from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).parent))
from common import C, np, check, rows
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import MaxNLocator

check()
D = C / "figures"
D.mkdir(exist_ok=True)
navy = "#153653"
teal = "#007765"
red = "#b94222"
blue = "#3661bb"
amber = "#ca891c"
grey = "#476178"
green = "#96d9c9"
plt.rcParams.update(
    {
        "figure.dpi": 125,
        "savefig.dpi": 135,
        "figure.facecolor": "white",
        "axes.spines.right": False,
        "axes.spines.top": False,
        "axes.spines.left": False,
        "axes.spines.bottom": False,
        "axes.axisbelow": True,
        "font.size": 10.2,
        "axes.titleweight": "bold",
        "text.color": navy,
        "axes.labelcolor": grey,
        "xtick.color": grey,
        "ytick.color": grey,
        "axes.titlecolor": navy,
        "axes.grid": True,
        "grid.color": "#dce6eb",
        "grid.linewidth": 0.65,
        "lines.linewidth": 1.55,
        "xtick.major.size": 0,
        "ytick.major.size": 0,
        "axes.formatter.use_mathtext": True,
        "axes.formatter.useoffset": False,
        "axes.formatter.limits": (-3, 4),
        "legend.frameon": False,
        "legend.fontsize": 10,
        "axes.titlepad": 10,
    }
)


def read(name):
    return rows(C / (name + ".csv"))


def col(d, k):
    return np.asarray([float(q[k]) for q in d])


disp = read("J23_DISPLACEMENTS")
loads = read("J23_REACTION_WRENCHES")
ener = read("J23_ENERGY_AND_BALANCE")
l01 = read("L01_HISTORY")


def axis(ax, title, unit, t=80):
    ax.set_title(title, loc="left", fontsize=11.2)
    ax.set_xlim(0, t)
    ax.set_xticks(np.arange(0, t + 1, t / 4))
    ax.set_ylabel(unit)
    ax.yaxis.set_major_locator(MaxNLocator(nbins=5))
    ax.margins(y=0.12)
    ax.axhline(0, color="#89a2b3", lw=0.8, zorder=1)


def fig(rows, n, dh=2.65):
    f, a = plt.subplots(rows, n, figsize=(11.9, rows * dh + 0.55), squeeze=False)
    return f, a


def finish(f, ax, name, legend=None):
    if legend:
        f.legend(*legend, ncol=4, loc="upper center", bbox_to_anchor=(0.5, 1.005), columnspacing=2, handlelength=3)
    for a in ax[-1, :]:
        a.set_xlabel("Temps (ms)")
    f.tight_layout(h_pad=1.6, w_pad=1.7, rect=(0, 0, 1, 1 - (0.46 if legend else 0.07) / f.get_figheight()))
    f.savefig(D / (name + ".png"), bbox_inches="tight", pad_inches=0.13)
    plt.close(f)


def triple(ax, d, k, factor):
    t = col(d, "time_s") * 1000
    ax.plot(t, col(d, "current_" + k) * factor, color=teal, lw=2.6, label="QF courant")
    ax.plot(t, col(d, "qf_" + k) * factor, color=navy, ls=(0, (4, 4)), lw=1.45, label="QF historique")
    ax.plot(
        t,
        col(d, "aster_" + k) * factor,
        color=red,
        lw=0,
        marker="o",
        mfc="white",
        mew=1,
        ms=4,
        markevery=max(len(t) // 25, 1),
        label="Code_Aster 18.1.0",
    )


f, ax = fig(3, 2, 2.4)
for j, (key, label) in enumerate([("midspan_uz_m", "Mi-portée"), ("tip_uz_m", "Extrémité")]):
    a = ax[0, j]
    axis(a, label + " · UZ", "µm")
    triple(a, disp, key, 1e6)
    for i, ref, scale, unit, name, color in [
        (1, "aster", 1e12, "pm", "Code_Aster", red),
        (2, "qf", 1e15, "fm", "QF historique", blue),
    ]:
        a = ax[i, j]
        axis(a, label + " · courant − " + name, unit)
        a.plot(col(disp, "time_s") * 1000, scale * col(disp, "current_minus_" + ref + "_" + key), color=color, lw=1.1)
finish(f, ax, "deplacements", ax[0, 0].get_legend_handles_labels())
for diff in (False, True):
    f, ax = fig(2, 3, 2.45)
    for j, key in enumerate(["fx_n", "fy_n", "fz_n", "mx_nm", "my_nm", "mz_nm"]):
        a = ax[j // 3, j % 3]
        unit = ("n" if diff else "") + ("N" if j < 3 else "N·m")
        axis(a, ("Écart signé · " if diff else "Appui · ") + key[0].upper() + key[1], unit)
        if diff:
            for field, name, color in [("aster", "Courant − Code_Aster", red), ("qf", "Courant − QF historique", blue)]:
                a.plot(
                    col(loads, "time_s") * 1000,
                    col(loads, "current_minus_" + field + "_" + key) * 1e9,
                    color=color,
                    label=name,
                    lw=1.3,
                )
        else:
            triple(a, loads, key, 1)
    finish(f, ax, "ecarts_torseurs" if diff else "torseurs", ax[0, 0].get_legend_handles_labels())
f, ax = fig(2, 2, 2.55)
t = col(ener, "time_s") * 1000
for k, name, color in [("kinetic_J", "Cinétique", blue), ("strain_J", "Déformation", teal), ("total_J", "Somme", navy)]:
    ax[0, 0].plot(t, col(ener, k) * 1000, color=color, label=name, lw=1.4)
axis(ax[0, 0], "Énergies calculées par QF", "mJ")
for a, key, title, unit, scale, color in [
    (ax[0, 1], "simpson_gap_J", "Énergie − travail de Simpson", "nJ", 1e9, red),
    (ax[1, 0], "discrete_gap_J", "Énergie − travail des forces moyennes", "pJ", 1e12, teal),
    (ax[1, 1], "native_r_N", "Norme du résidu libre par pas", "nN", 1e9, blue),
]:
    axis(a, title, unit)
    a.plot(t, col(ener, key) * scale, color=color, lw=1.12, label="QF courant")
    if key == "native_r_N":
        a.plot(t, col(ener, "old_r_N") * 1e9, color=red, lw=0.8, alpha=0.72, label="QF historique")
        a.legend(loc="upper left", fontsize=8, ncol=2)
        a.set_ylim(0, 164)
finish(f, ax, "energie", ax[0, 0].get_legend_handles_labels())
f, ax = fig(2, 2, 2.4)
for a, key, title, unit, scale, color in [
    (ax[0, 0], "balance_F_N", "‖F + R − Ma‖₂ · résultante", "nN", 1e9, blue),
    (ax[0, 1], "balance_M_Nm", "‖F + R − Ma‖₂ · moment en O", "nN·m", 1e9, teal),
    (ax[1, 0], "ratio_guard", "Rapport de garde de chaque pas", "× 10⁻⁹", 1e9, navy),
    (ax[1, 1], "effective_relative", "Résidu effectif / norme du second membre", "× 10⁻¹³", 1e13, red),
]:
    axis(a, title, unit)
    a.plot(t, col(ener, key) * scale, color=color, lw=1.07)
finish(f, ax, "bilans")
f, ax = fig(2, 2, 2.8)
a = ax[0, 0]
t = col(l01, "t_s") * 1000
axis(a, "Efforts opposés sur UX libre", "MN", 20)
for key, color, label in [("Ma_N", blue, "Ma"), ("Ku_N", red, "Ku")]:
    a.plot(t, col(l01, key) / 1e6, color=color, label=label, lw=0.92)
a.legend(loc="upper right", ncol=2)
a.set_ylim(-5, 7.5)
a.set_xlabel("Temps (ms)")
a = ax[0, 1]
axis(a, "Résidu signé des états représentés", "nN", 20)
a.plot(t, col(l01, "exact_N") * 1e9, color=teal, lw=0.83)
a.set_xlabel("Temps (ms)")


def bars(a, title, labels, values, colors, threshold=False):
    a.set_title(title, loc="left", fontsize=11.2)
    a.grid(axis="y", visible=False)
    y = np.arange(len(labels))
    a.set_yticks(y, labels, fontsize=9.4)
    a.barh(y, values, color=colors, height=0.55)
    a.set_xlabel("Contribution signée (nN)")
    a.axvline(0, color=navy, lw=0.8)
    if threshold:
        a.axvline(10, color=red, lw=1.3, ls="--")
    a.set_xlim((-1, 17) if threshold else (-12.5, 14.7))
    a.invert_yaxis()
    for j, z in enumerate(values):
        a.text(
            z + (0.34 if z >= 0 else -0.34),
            j,
            f"{z:+.3f}".replace(".", ","),
            ha="left" if z >= 0 else "right",
            va="center",
            fontsize=9,
        )


def last(keys):
    return [float(l01[-1][k]) * 1e9 for k in keys]


bars(
    ax[1, 0],
    "Pas 1 000 · évaluation et seuil à 10 nN",
    ["Natif", "Somme seule", "FMA + somme", "Rationnel", "Natif − exact"],
    last(["r64_N", "fsum_N", "compensated_N", "exact_N", "evaluation_N"]),
    [navy, grey, teal, teal, amber],
    True,
)
bars(
    ax[1, 1],
    "Origine du résidu de l’état stocké",
    ["Système effectif", "Coefficient", "Second membre", "Accélération"],
    last(["effective_exact_N", "matrix_round_N", "rhs_round_N", "a_recovery_N"]),
    [blue, teal, teal, teal],
)
f.tight_layout(h_pad=2.1, w_pad=1.8)
f.savefig(D / "l01.png", bbox_inches="tight", pad_inches=0.14)
plt.close(f)
print([p.name for p in D.glob("*.png")])
