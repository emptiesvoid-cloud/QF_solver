"""Render the load path, native Newton histories, and a stand-alone HTML report."""

import base64
import csv
from pathlib import Path
import sys

import markdown
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


def rows(path):
    with path.open(newline="", encoding="utf-8") as file:
        return list(csv.DictReader(file))


def figures(root):
    figures = root / "figures"
    figures.mkdir(exist_ok=True)
    global_ = rows(root / "GLOBAL_RESULTS.csv")
    history = rows(root / "NEWTON_HISTORY.csv")
    plt.rcParams.update({"font.family": "DejaVu Sans", "axes.spines.top": False, "axes.spines.right": False,
                         "axes.labelcolor": "#25384b", "xtick.color": "#25384b", "ytick.color": "#25384b"})
    blue, rust = "#17678b", "#af4a26"
    fig, axis = plt.subplots(figsize=(7.1, 4.1), layout="constrained")
    stretch = np.linspace(1.0, 1.03, 301)
    force = 2.1e9 * stretch * (stretch**2 - 1) / 2 * 0.1**2
    axis.plot(100*(stretch-1), force/1e3, color=blue, lw=2, label="Trajectoire analytique continue")
    axis.scatter([1e3*float(row["ux_face_mean_m"]) for row in global_],
                 [-float(row["reaction_x_n"])/1e3 for row in global_],
                 s=58, marker="D", color=rust, edgecolor="white", linewidth=1.1, zorder=4, label="Quatre états natifs")
    axis.set(xlabel="Déplacement axial de la face chargée (mm)", ylabel="Résultante axiale (kN)")
    axis.grid(alpha=0.16)
    axis.legend(loc="upper left", frameon=False)
    fig.savefig(figures / "load-displacement.png", dpi=170)
    plt.close(fig)

    fig, axis = plt.subplots(figsize=(7.1, 4.1), layout="constrained")
    for step, color, marker in zip(range(1, 5), (blue, rust, "#65832e", "#7d5092"), ("o", "s", "^", "D")):
        stage = [row for row in history if int(row["step"]) == step]
        axis.semilogy([int(row["iteration"]) for row in stage],
                      [float(row["residual_over_traction_resultant"]) for row in stage],
                      color=color, marker=marker, markersize=5, label=f"p = {float(stage[0]['p']):.2f}".replace(".", ","))
    axis.set(xlabel="Évaluation du résidu Newton", ylabel="Norme du résidu / résultante prescrite")
    axis.set_xticks(range(4))
    axis.grid(which="major", alpha=0.16)
    axis.legend(loc="lower left", frameon=False, ncol=2)
    fig.savefig(figures / "convergence.png", dpi=170)
    plt.close(fig)


def report_html(root):
    body = markdown.markdown((root / "REPORT.md").read_text(encoding="utf-8"), extensions=["tables"])
    for path in sorted((root / "figures").glob("*.png")):
        data = base64.b64encode(path.read_bytes()).decode("ascii")
        body = body.replace(f'src="figures/{path.name}"', f'src="data:image/png;base64,{data}"')
    shell = """<!doctype html>
<html lang="fr"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>L04-B · Vérification affine TET10</title>
<style>
body{margin:0;background:#f4f6f7;color:#17283a;font:16px/1.65 system-ui,sans-serif}
main{max-width:880px;margin:0 auto;background:white;padding:clamp(20px,5vw,62px)}
h1,h2{line-height:1.2;color:#12324a}h1{font-size:clamp(30px,5vw,52px);letter-spacing:-.04em}
h2{margin-top:2em;border-top:1px solid #dfe6ea;padding-top:.85em}
a{color:#17678b}code{color:#174458;overflow-wrap:anywhere}
img{max-width:100%;height:auto}table{border-collapse:collapse;font-variant-numeric:tabular-nums;width:100%}
th,td{border-bottom:1px solid #dfe6ea;padding:.45em;text-align:right}
th{color:#12324a;background:#edf3f5}main>p:first-of-type{border-left:4px solid #af4a26;padding-left:1em}
</style></head><body><main>
"""
    (root / "REPORT.html").write_text(shell + body + "\n</main></body></html>\n", encoding="utf-8")


if __name__ == "__main__":
    root = Path(sys.argv[1])
    figures(root)
    report_html(root)
