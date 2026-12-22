"""Render the published figures and standalone HTML from the archived replay."""
import base64
import csv
import json
import re
from pathlib import Path

import markdown
import matplotlib.pyplot as plt
import numpy as np

HERE = Path(__file__).resolve().parent
BLUE = "#2355a0"
ORANGE = "#a5471b"
INK = "#162c40"


def table_data(name):
    with (HERE / name).open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def frequencies():
    data = table_data("EIGENPAIR_COMPARISON.csv")
    f = [float(row["frequency_Hz"]) for row in data]
    reference = [float(row["analytical_frequency_Hz"]) for row in data]
    positions = [0, 1, 2]
    fig, axis = plt.subplots(figsize=(8, 3.8), layout="constrained")
    axis.scatter(f, positions, color=[BLUE, BLUE, ORANGE], s=85, zorder=3, label="QF archivé")
    axis.scatter(reference, positions, marker="x", color=INK, s=35, zorder=4, label="Oracle")
    for frequency, position in zip(f, positions):
        label = f"{frequency:,.6f}".replace(",", " ").replace(".", ",")
        axis.annotate(label, (frequency, position), xytext=(12, 0), textcoords="offset points", va="center")
    axis.set_yticks(positions, ["Mode 1 · YZ", "Mode 2 · YZ", "Mode 3 · X"])
    axis.set_xlim(1450, 3350)
    axis.set_ylim(2.55, -0.55)
    axis.set_xlabel("Fréquence propre (Hz)")
    axis.grid(axis="x", color="#dbe4ed")
    axis.legend(loc="upper right", frameon=False)
    axis.spines[["top", "right"]].set_visible(False)
    fig.savefig(HERE / "figures/frequencies.png", dpi=180)
    plt.close(fig)


def shapes():
    model = json.loads((HERE / "TET4_MODAL_THREE.json").read_bytes())
    basis = json.loads((HERE / "MODAL_BASIS.json").read_bytes())
    nodes = np.array(model["nodes"])
    free = nodes[1]
    fig = plt.figure(figsize=(10.5, 5.65))
    fig.subplots_adjust(left=0.045, right=0.93, top=0.88, bottom=0.15, wspace=0.08)
    for index, label in enumerate(("Mode simple X", "Sous-espace transverse YZ"), 1):
        axis = fig.add_subplot(1, 2, index, projection="3d")
        for a, b in ((0, 1), (0, 2), (0, 3), (1, 2), (1, 3), (2, 3)):
            axis.plot(*nodes[[a, b]].T, color="#768da0", linewidth=1.2)
        axis.scatter(*nodes[[0, 2, 3]].T, color=INK, marker="s", s=27, depthshade=False)
        axis.scatter(*free, color=ORANGE, s=33, depthshade=False)
        if index == 1:
            vector = np.array(basis["mass_normalized_vectors_free"])[:, 2]
            direction = vector / np.linalg.norm(vector)
            for sign in (-1, 1):
                axis.quiver(*free, *(sign * 0.43 * direction), color=ORANGE, linewidth=2, arrow_length_ratio=0.25)
        else:
            projector = np.array(basis["P_YZ"])
            angles = np.linspace(0, 2*np.pi, 81)
            disk_edge = np.array([np.zeros(81), np.cos(angles), np.sin(angles)])
            circle = free[:, None] + 0.42 * projector @ disk_edge
            axis.plot(*circle, color=BLUE, linewidth=2)
            rho, theta = np.meshgrid(np.linspace(0, 0.42, 5), angles)
            disk = np.stack((rho * 0, rho * np.cos(theta), rho * np.sin(theta)))
            disk = (projector @ disk.reshape(3, -1)).reshape(disk.shape) + free[:, None, None]
            axis.plot_surface(*disk, color=BLUE, alpha=0.25, shade=False)
        axis.set(xlim=(-0.1, 1.48), ylim=(-0.55, 1.1), zlim=(-0.53, 1.05),
                 xlabel="X (m)", ylabel="Y (m)", zlabel="Z (m)")
        axis.set_title(label, pad=13)
        axis.set_xticks([0, 1])
        axis.set_yticks([0, 1])
        axis.set_zticks([0, 1])
        axis.set_box_aspect((1, 1, 1))
        axis.view_init(elev=22, azim=-56)
    fig.text(0.5, 0.025, "Carrés · nœuds bloqués     • · nœud libre     Amplitudes schématiques",
             ha="center", color=INK)
    fig.savefig(HERE / "figures/subspaces.png", dpi=180)
    plt.close(fig)


def html():
    text = (HERE / "REPORT.md").read_text(encoding="utf-8")
    for img in re.findall(r"!\[[^\]]+\]\((figures/[^)]+)\)", text):
        encoded = base64.b64encode((HERE / img).read_bytes()).decode()
        text = text.replace(f"]({img})", f"](data:image/png;base64,{encoded})")
    # Include the detailed local references in the self-contained document.
    text = re.sub(r"\[([^\]]+)\]\([^):/]+\.(?:json|csv|md)\)", r"\1", text)
    text += "\n\n<hr>\n\n" + (HERE / "ANALYTICAL_REFERENCE.md").read_text(encoding="utf-8")
    text += "\n\n<hr>\n\n" + (HERE / "PROTOCOL.md").read_text(encoding="utf-8")
    body = markdown.markdown(text, extensions=["tables", "fenced_code", "sane_lists"])
    page = """<!doctype html>
<html lang="fr">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>L03-B1 · Vérification modale du témoin TET4</title>
<style>
:root{color:#162c40;background:#f0f4f8;font-family:system-ui,sans-serif;line-height:1.55}
body{max-width:68rem;margin:0 auto;background:white;padding:2rem clamp(1rem,5vw,4rem) 4rem}
h1,h2{line-height:1.2} h1{color:#163c69} h2{margin-top:2.4rem}
img{display:block;width:min(100%,52rem);margin:1.4rem auto;height:auto}
table{width:100%;border-collapse:collapse;font-variant-numeric:tabular-nums;margin:1.3rem 0}
th,td{border-bottom:1px solid #d5e0ec;padding:.45rem .55rem;text-align:left}
th{background:#edf4fc} tr:nth-child(even){background:#f8fafc}
code{overflow-wrap:anywhere} a{color:#184e99} hr{border:0;border-top:1px solid #c8d6e5;margin:2.5rem 0}
@media print{body{padding:0}table,img{break-inside:avoid}}
</style>
</head>
<body>
""" + body + "\n</body>\n</html>\n"
    (HERE / "REPORT.html").write_bytes(page.encode())


if __name__ == "__main__":
    plt.rcParams.update({"font.size": 11, "text.color": INK, "axes.labelcolor": INK})
    (HERE / "figures").mkdir(exist_ok=True)
    frequencies()
    shapes()
    html()
