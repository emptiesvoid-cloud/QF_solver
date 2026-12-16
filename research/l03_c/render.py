"""Scientific figures and standalone HTML for the Newmark convergence report."""
import base64
import csv
import re
import sys
from pathlib import Path
from matplotlib.ticker import NullFormatter

import markdown
import matplotlib.pyplot as plt
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import HERE, read

COLORS = ("#9f4b24", "#15599b", "#23816f", "#573c8c")
LABELS = ["20 µs", "10 µs", "5 µs", "2,5 µs"]


def table(name):
    with (HERE/name).open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def style(axis):
    axis.spines[["top", "right"]].set_visible(False)
    axis.grid(alpha=0.25)


def figures():
    summary = read(HERE / "RESULTS.json")["cases"]
    steps = np.array([c["time_step_s"]*1e6 for c in summary])
    fig, axis = plt.subplots(figsize=(8, 4.65), layout="constrained")
    fields = [("rms_u", "Déplacement et accélération RMS"), ("rms_v", "Vitesse RMS"),
              ("rms_phase", "Phase RMS (rad)"), ("relative_frequency_error", "Fréquence relative")]
    for index, (field, label) in enumerate(fields):
        axis.loglog(steps, [c[field] for c in summary], marker="o", label=label, color=COLORS[index])
    axis.loglog(steps, 0.035*(steps/steps[0])**2, "--", color="#647485", label="Pente 2")
    axis.set_xticks(sorted(steps), ["2,5", "5", "10", "20"])
    axis.xaxis.set_minor_formatter(NullFormatter())
    axis.set(xlabel="Pas Newmark (µs)", ylabel="Erreur vers la solution continue",
             title="Convergence sur les 40 instants communs")
    axis.legend(frameon=False, loc="upper left")
    style(axis)
    fig.savefig(HERE / "figures/convergence.png", dpi=180)
    plt.close(fig)

    analytic = read(HERE/"ANALYTICAL_TRAJECTORIES.json")["trajectories"]["d8"]["rows"]
    fine_times = [float(row["t"])*1e6 for row in analytic]
    data = table("COMMON_TIMES.csv")
    fig, axes = plt.subplots(3, 1, figsize=(9, 7.3), sharex=True, layout="constrained")
    for axis, key, label, factor in zip(axes, "uva", ("Déplacement (µm)", "Vitesse (m/s)", "Accélération (km/s²)"),
                                       (1e6, 1.0, 0.001), strict=True):
        key_csv = key+"_native_"+{"u":"m","v":"m_s","a":"m_s2"}[key]
        axis.plot(fine_times, [float(row["continuous"][key])*factor for row in analytic],
                  color="#192e45", linewidth=1.6, label="Continue analytique")
        for idx, grid in enumerate(("d1", "d2", "d4", "d8")):
            subset = [row for row in data if row["grid"] == grid]
            axis.plot([float(row["time_s"])*1e6 for row in subset],
                      [float(row[key_csv])*factor for row in subset], linestyle="None", marker=["o", "x", "^", "s"][idx],
                      color=COLORS[idx], markersize=3.2, label=LABELS[idx])
        axis.set_ylabel(label)
        style(axis)
    axes[0].legend(frameon=False, ncol=5, loc="lower center", bbox_to_anchor=(0.5, 1.0), fontsize=9)
    axes[-1].set_xlabel("Temps (µs)")
    fig.savefig(HERE / "figures/historiques.png", dpi=180)
    plt.close(fig)

    energy = table("ENERGY_BALANCE.csv")
    fig, (a, b) = plt.subplots(1, 2, figsize=(10, 4), layout="constrained")
    subset = [row for row in energy if row["grid"] == "d8"]
    t = [float(row["time_s"])*1e6 for row in subset]
    for color, key, label in zip(COLORS, ("kinetic_native_J", "potential_native_J", "total_native_J"),
                                  ("Cinétique", "Potentielle", "Totale")):
        a.plot(t, [float(row[key]) for row in subset], color=color, label=label)
    a.set(xlabel="Temps (µs)", ylabel="Énergie (J)", title="Échange au pas de 2,5 µs")
    a.legend(frameon=False, ncol=1)
    b.loglog(steps, [row["max_energy_drift"] for row in summary], "o-", color=COLORS[1], label="Dérive énergie")
    b.loglog(steps, [row["max_independent_residual_force_scale"] for row in summary], "s-", color=COLORS[0],
             label="Résidu / kU₀")
    b.set_xticks(sorted(steps), ["2,5", "5", "10", "20"])
    b.xaxis.set_minor_formatter(NullFormatter())
    b.set(xlabel="Pas Newmark (µs)", ylabel="Maximum normalisé", title="Mesures algébriques")
    b.legend(frameon=False)
    for axis in (a, b):
        style(axis)
    fig.savefig(HERE / "figures/energie.png", dpi=180)
    plt.close(fig)


def html():
    text = (HERE / "REPORT.md").read_text(encoding="utf-8")
    for img in re.findall(r"!\[[^\]]+\]\((figures/[^)]+)\)", text):
        encoded = base64.b64encode((HERE/img).read_bytes()).decode()
        text = text.replace(f"]({img})", f"](data:image/png;base64,{encoded})")
    text = re.sub(r"\[([^\]]+)\]\((?!https?://)[^\s)]+\)", r"\1", text)
    for name in ("DERIVATION.md", "PROTOCOL.md"):
        text += "\n\n<hr>\n\n" + (HERE/name).read_text(encoding="utf-8")
    body = markdown.markdown(text, extensions=["tables", "fenced_code", "sane_lists"])
    page = """<!doctype html>
<html lang="fr"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>L03-C · Convergence temporelle Newmark</title>
<style>
:root{color:#172e44;background:#eff4f9;font-family:system-ui,sans-serif;line-height:1.55}
body{max-width:68rem;margin:auto;background:white;padding:2rem clamp(1rem,5vw,4rem) 4rem}
h1,h2{line-height:1.25}h1{color:#163d67}h2{margin-top:2.5rem}
img{display:block;width:min(100%,58rem);margin:1.5rem auto;height:auto}
table{width:100%;border-collapse:collapse;font-variant-numeric:tabular-nums;margin:1.25rem 0}
th,td{border-bottom:1px solid #d5e0ec;padding:.45rem .55rem;text-align:left}
th{background:#e8f1fc}tr:nth-child(even){background:#f8fafc}
code{overflow-wrap:anywhere}a{color:#184e99}hr{border:0;border-top:1px solid #c8d6e5;margin:2.5rem 0}
@media print{body{padding:0}table,img{break-inside:avoid}}
</style></head><body>
""" + body + "\n</body></html>\n"
    (HERE/"REPORT.html").write_bytes(page.encode())


if __name__ == "__main__":
    figures()
    html()
