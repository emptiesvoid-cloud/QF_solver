"""Render theoretical reference curves and the standalone HTML report."""
import base64
import csv
import re
import sys
from pathlib import Path

import markdown
import matplotlib.pyplot as plt
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import AXES, FORCE, HERE, read

COLORS = ("#a54721", "#19549b", "#147563")


def plot():
    basis = read(HERE / "evidence/b1/MODAL_BASIS.json")
    data = read(HERE / "FREQUENCIES.json")
    K = np.diag(basis["K_ff"])
    M = np.diag(basis["M_ff"])
    poles = np.sqrt(K / M) / (2 * np.pi)
    with (HERE / "HARMONIC_RESULTS.csv").open(newline="", encoding="utf-8") as file:
        rows = list(csv.DictReader(file))
    directory = HERE / "figures"
    directory.mkdir(exist_ok=True)
    for is_amplitude, file_name in [(True, "amplitudes.png"), (False, "phases.png")]:
        fig, ax = plt.subplots(figsize=(8, 4.4), layout="constrained")
        labels = list(AXES) if is_amplitude else ["UX", "UY et UZ", None]
        for j, (axis, k, m, f, pole, color, label) in enumerate(zip(AXES, K, M, FORCE, poles, COLORS, labels)):
            if label is None:
                continue
            for index, (low, high) in enumerate([(1350, pole - 1.25), (pole + 1.25, 3440)]):
                grid = np.linspace(low, high, 600)
                u = f / (k - (2 * np.pi * grid)**2 * m)
                y = 1e9 * abs(u) if is_amplitude else np.where(u / f > 0, 0.0, 180.0)
                ax.plot(grid, y, color=color, linestyle="--" if not is_amplitude and j == 1 else "-",
                        label=label if index == 0 else None)
            points = [row for row in rows if row["axis"] == axis]
            y_points = [1e9 * float(row["analytical_amplitude_m"]) if is_amplitude else
                        float(row["analytical_phase_relative_force_deg"]) for row in points]
            ax.scatter([float(row["frequency_hz"]) for row in points], y_points, marker="o",
                       s=62 if not is_amplitude and j == 1 else 32, facecolors="none"
                       if not is_amplitude and j == 1 else "white", edgecolors=color, zorder=5)
        for pole in sorted(set(poles)):
            ax.axvline(pole, color="#68768a", linestyle=":", linewidth=1)
        for row in data:
            ax.text(row["input_hz"], 0.93, row["case"], color="#293b50", ha="center",
                    transform=ax.get_xaxis_transform())
        ax.set_xlim(1350, 3440)
        ax.set_xlabel("Fréquence (Hz)")
        ax.set_title("Référence analytique · cercles aux quatre fréquences prescrites", loc="left")
        if is_amplitude:
            ax.set_yscale("log")
            ax.set_ylabel("Amplitude (nm)")
        else:
            ax.set_yticks([0, 90, 180])
            ax.set_ylim(-18, 213)
            ax.set_ylabel("Phase par rapport à la charge (°)")
        ax.grid(axis="y", alpha=0.25)
        ax.spines[["top", "right"]].set_visible(False)
        ax.legend(loc="center right", frameon=False)
        fig.savefig(directory / file_name, dpi=180)
        plt.close(fig)


def html():
    text = (HERE / "REPORT.md").read_text(encoding="utf-8")
    for filename in re.findall(r"!\[[^\]]+\]\((figures/[^)]+)\)", text):
        image = base64.b64encode((HERE / filename).read_bytes()).decode()
        text = text.replace(f"]({filename})", f"](data:image/png;base64,{image})")
    text = re.sub(r"\[([^\]]+)\]\((?!https?://)[^\s)]+\)", r"\1", text)
    for name in ("METHODS.md", "DERIVATION.md", "PROTOCOL.md", "ROADMAP_L03_B3.md"):
        text += "\n\n<hr>\n\n" + (HERE / name).read_text(encoding="utf-8")
    body = markdown.markdown(text, extensions=["tables", "fenced_code", "sane_lists"])
    page = """<!doctype html>
<html lang="fr"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>L03-B2 · Réponse harmonique du témoin TET4</title>
<style>
:root{color:#172e44;background:#eff4f9;font-family:system-ui,sans-serif;line-height:1.55}
body{max-width:67rem;margin:auto;background:white;padding:2rem clamp(1rem,5vw,4rem) 4rem}
h1,h2{line-height:1.25}h1{color:#163d67}h2{margin-top:2.5rem}
img{display:block;width:min(100%,52rem);margin:1.5rem auto;height:auto}
table{width:100%;border-collapse:collapse;font-variant-numeric:tabular-nums;margin:1.25rem 0}
th,td{border-bottom:1px solid #d5e0ec;padding:.45rem .55rem;text-align:left}
th{background:#e8f1fc}tr:nth-child(even){background:#f8fafc}
code{overflow-wrap:anywhere}a{color:#184e99}hr{border:0;border-top:1px solid #c8d6e5;margin:2.5rem 0}
@media print{body{padding:0}table,img{break-inside:avoid}}
</style></head><body>
""" + body + "\n</body></html>\n"
    (HERE / "REPORT.html").write_bytes(page.encode())


if __name__ == "__main__":
    plot()
    html()
