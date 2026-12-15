"""Tabulate local maxima, signed cell means and pointwise evidence at common spatial resolution."""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import numpy as np
from compare import PANEL, STATES, load, plt, table, title


def main(root, out):
    base = root / "campaign"
    plots = {}
    tiles = {}
    safety = []
    for tag in STATES:
        n = int(tag[-2:])
        path = base / ("phaseA" if n == 40 else "phaseB") / tag
        with np.load(path / "fields.npz") as f, np.load(path / "integration.npz") as g:
            plots[tag] = f["cell_error"].reshape(n, 4 * n // 5, 2)
            tiles[tag] = g["common_E"]
            tri = np.sqrt(f["total2"] / (0.5 / n**2))
            assert abs(tiles[tag].sum() / f["total2"].sum() - 1) < 1e-10
        with np.load(path / "residual.npz") as r:
            free = np.flatnonzero(~r["fixed"])
            q = load(path / "residual.json")
            m = load(path / "metrics.json")
            v = dict(
                id=tag,
                tri_max=float(tri.max()),
                triangle=int(tri.argmax()),
                denominator=q["denominator"],
                relative_total_energy=m["diagnostics"]["relative_U"],
                residual_work=m["algebra"]["work_numerator"],
                normalized_work=m["algebra"]["ratios"]["work_identity"],
            )
            for lab in ["native", "dyadic", "local_r"]:
                z = r[lab]
                i = free[np.argmax(abs(z[free]))]
                x, y = divmod(int(r["node"][i]), 4 * n // 5 + 1)
                v.update(
                    {
                        lab + "_" + name: a
                        for name, a in dict(
                            x=x / n,
                            y=y / n,
                            dof=["UX", "UY", "UZ", "RX", "RY", "RZ"][r["dof"][i]],
                            group=r["zone"][i],
                            signed=z[i],
                            ratio=abs(z[i]) / q["denominator"],
                        ).items()
                    }
                )
            safety.append(v)
    table(out / "maxima.csv", safety)
    i, j = np.indices((80, 64)).reshape(2, -1)
    dx, dy = np.minimum(i, 79 - i), np.minimum(j, 63 - j)
    inside = (dx >= 2) & (dy >= 2)
    comparisons = []
    for left, right in [("DAM40", "AC40"), ("DAM80", "AC80"), ("AC40", "AC80"), ("DAM40", "DAM80")]:
        for label, mask in {
            "all": i >= 0,
            "25mm_band": ~inside,
            "25mm_interior": inside,
            "50mm_interior": (dx >= 4) & (dy >= 4),
            "core": (dx >= 20) & (dy >= 16),
        }.items():
            a, b = tiles[left][mask], tiles[right][mask]
            comparisons.append(
                dict(
                    before=left,
                    after=right,
                    zone=label,
                    tiles=len(a),
                    improved=int((b < a).sum()),
                    unchanged=int((b == a).sum()),
                    worse=int((b > a).sum()),
                    ratio_E=b.sum() / a.sum(),
                    absolute_gain=np.maximum(a - b, 0).sum(),
                    absolute_loss=np.maximum(b - a, 0).sum(),
                )
            )
    table(out / "tile_changes.csv", comparisons)
    fig, ax = plt.subplots(2, 2, figsize=(11.6, 10.5))
    fig.subplots_adjust(left=0.085, right=0.865, bottom=0.07, top=0.835, wspace=0.22, hspace=0.28)
    title(
        fig,
        "Le signe de l’erreur moyenne",
        "Composante X par macrocellule  ·  Coordonnées globales  ·  Échelle commune centrée sur zéro",
    )
    eps = max(abs(plots[k][:, :, 0]).max() for k in PANEL)
    for k, a in zip(PANEL, ax.ravel()):
        val = plots[k][:, :, 0].T
        a.grid(False)
        im = a.imshow(
            val, origin="lower", extent=[0, 1, 0, 0.8], cmap="RdBu_r", vmin=-eps, vmax=eps, interpolation="none"
        )
        a.set(title=k, xlabel="x (m)", ylabel="y (m)")
    fig.colorbar(im, cax=fig.add_axes([0.89, 0.16, 0.017, 0.595]), label="Moyenne signée de Qₕₓ − Qₓ (N/m)")
    fig.savefig(out / "signed.png", dpi=180)
    plt.close(fig)
    # The complete reaction and free values are preserved component by component.
    (out / "decisions.json").write_text(
        json.dumps(
            {
                tag: load(base / ("phaseA" if tag.endswith("40") else "phaseB") / tag / "review.json")["decisions"]
                for tag in STATES
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
        newline="\n",
    )


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:]))
