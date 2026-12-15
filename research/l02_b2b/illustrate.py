"""Publication view of the four sealed states, without a new solve or a new metric."""

from pathlib import Path
import sys
import numpy as np
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import Normalize
from mpl_toolkits.mplot3d.art3d import Poly3DCollection


def illustrate(root, output):
    import json
    from hashlib import file_digest

    states = []
    for row in json.loads((root / "summary/results.json").read_text())["cells"]:
        folder = root / row["id"]
        assert row["state"] == "RETURNED"
        with (folder / "primary.npz").open("rb") as f:
            assert (
                file_digest(f, "sha256").hexdigest()
                == json.loads((folder / "receipt.json").read_text())["files"]["primary.npz"]
            )
        with np.load(folder / "primary.npz") as p:
            states.append((row, p["xyz"], p["u"][p["dofs"][:, :3]], p["conn"]))
    navy = "#142e46"
    plt.rcParams.update(
        {
            "font.family": "DejaVu Sans",
            "text.color": navy,
            "axes.labelcolor": navy,
            "xtick.color": "#395368",
            "ytick.color": "#395368",
        }
    )
    fig = plt.figure(figsize=(12, 9.2), facecolor="white")
    fig.text(0.055, 0.949, "Scordelis–Lo   /   Déformées du toit entier", fontsize=20, weight="bold")
    fig.text(
        0.055,
        0.909,
        "Translations amplifiées × 8 sur les trois axes   ·   Contour initial en tirets   ·   Coordonnées en mètres",
        fontsize=11,
    )
    cmap = plt.get_cmap("viridis")
    norm = Normalize(-310, 50)
    for k, (row, x, u, faces) in enumerate(states):
        n = row["n"]
        left = 0.025 + (k % 2) * 0.49
        bottom = 0.501 - (k // 2) * 0.375
        ax = fig.add_axes([left, bottom, 0.46, 0.353], projection="3d", proj_type="ortho")
        fig.text(left + 0.033, bottom + 0.342, f"{row['family']}    {n} × {n}", fontsize=13.5, weight="bold")
        label = f"A−   {row['minus_mm']:.3f} mm".replace(".", ",").replace("-", "−")
        fig.text(left + 0.254, bottom + 0.342, label, fontsize=11)
        poly = Poly3DCollection(
            (x + 8 * u)[faces],
            facecolors=cmap(norm(1000 * u[faces, 2].mean(axis=1))),
            edgecolors=(0.03, 0.15, 0.22, 0.35),
            linewidths=0.22,
        )
        ax.add_collection3d(poly)
        grid = x.reshape(n + 1, n + 1, 3)
        for seg in (grid[0], grid[-1], grid[:, 0], grid[:, -1]):
            ax.plot(*seg.T, ls="--", lw=1, c=navy, zorder=8)
        ax.set(
            xlim=(0, 50),
            ylim=(-19, 19),
            zlim=(14, 28),
            xlabel="x",
            ylabel="y",
            zlabel="z",
            xticks=[0, 10, 20, 30, 40, 50],
            yticks=[-15, 0, 15],
            zticks=[15, 20, 25],
        )
        ax.view_init(elev=27, azim=-59)
        ax.set_box_aspect((50, 38, 14), zoom=1.07)
        ax.tick_params(pad=0, labelsize=9)
        for axis in (ax.xaxis, ax.yaxis, ax.zaxis):
            axis.pane.fill = False
    cax = fig.add_axes([0.21, 0.076, 0.58, 0.019])
    cb = fig.colorbar(
        plt.cm.ScalarMappable(norm=norm, cmap=cmap), cax=cax, orientation="horizontal", ticks=np.arange(-300, 51, 50)
    )
    cb.set_label("UZ moyen des sommets par facette (mm), sans amplification", labelpad=5)
    cb.outline.set_visible(False)
    fig.savefig(output, dpi=165)
    plt.close(fig)


if __name__ == "__main__":
    illustrate(Path(sys.argv[1]), Path(sys.argv[2]))
