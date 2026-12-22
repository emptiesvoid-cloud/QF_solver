"""Render a readable X-Z section from the archived J10 HEX8 geometry states.

This is a plotting-only postprocessor. It does not assemble or solve a FEM model.
The plotted z coordinate is visually enlarged by a fixed, disclosed factor.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from io import BytesIO
from pathlib import Path

import matplotlib
import numpy as np
from matplotlib.ticker import FuncFormatter

matplotlib.use("Agg")
from matplotlib import pyplot as plt

RESULT_SHA256 = "639c4254b201d29902ba676036b6cf930bb0d54727074038573bd84e5cb3575b"
STATE_SHA256 = "4ff54522deaa2d23d50a63f1f6380494615a0fc2d3435c9b4d40a043d6c38e8e"

Z_DISPLAY_SCALE = 200.0
MID_Y_M = 0.5


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _section_faces(connectivity: np.ndarray, coordinates: np.ndarray) -> list[np.ndarray]:
    faces: dict[tuple[int, ...], np.ndarray] = {}
    for cell in connectivity:
        nodes = cell[np.isclose(coordinates[cell, 1], MID_Y_M, rtol=0.0, atol=1.0e-12)]
        if nodes.size != 4:
            continue
        center = coordinates[nodes][:, (0, 2)].mean(axis=0)
        points = coordinates[nodes][:, (0, 2)]
        order = np.argsort(np.arctan2(points[:, 1] - center[1], points[:, 0] - center[0]))
        ordered = nodes[order]
        faces[tuple(sorted(int(node) for node in ordered))] = ordered
    return list(faces.values())


def create_figure(result_path: Path, state_path: Path, output_dir: Path) -> dict[str, object]:
    if output_dir.exists():
        raise FileExistsError(output_dir)

    result_bytes = result_path.read_bytes()
    result_hash = hashlib.sha256(result_bytes).hexdigest()
    if result_hash != RESULT_SHA256:
        raise ValueError("The result JSON does not match the authenticated J10 archive.")
    result = json.loads(result_bytes)
    state_bytes = state_path.read_bytes()
    state_hash = hashlib.sha256(state_bytes).hexdigest()
    if state_hash != STATE_SHA256 or state_hash != result["state_npz"]["sha256"]:
        raise ValueError("The state NPZ does not match the authenticated J10 archive.")

    with np.load(BytesIO(state_bytes), allow_pickle=False) as state:
        connectivity = np.asarray(state["connectivity_hex8"], dtype=np.int64)
        geometries = [np.asarray(state[f"coordinates_alpha_{i}"], dtype=np.float64) for i in range(4)]

    if connectivity.shape != (16, 8) or any(points.shape != (45, 3) for points in geometries):
        raise ValueError("Unexpected HEX8 geometry state shape; expected 16 HEX8 cells and 45 nodes.")
    alphas = [float(level["alpha"]) for level in result["levels"]]
    if len(alphas) != 4:
        raise ValueError("The archived diagnostic must contain exactly four geometry levels.")

    reference = geometries[0]
    faces = _section_faces(connectivity, reference)
    if not faces:
        raise ValueError("No HEX8 faces were found on the y=0.5 m section.")

    colors = ("#2166ac", "#1b9e77", "#d95f02", "#7570b3")
    fig, axes = plt.subplots(2, 2, figsize=(14, 8), sharex=True, sharey=True)
    axes_flat = axes.ravel()
    for index, (ax, points, alpha) in enumerate(zip(axes_flat, geometries, alphas, strict=True)):
        for face in faces:
            polygon = np.concatenate((face, face[:1]))
            base_xz = reference[polygon][:, (0, 2)]
            current_xz = points[polygon][:, (0, 2)]
            if index:
                ax.plot(
                    base_xz[:, 0],
                    base_xz[:, 1] * Z_DISPLAY_SCALE,
                    color="#aaaaaa",
                    linewidth=0.7,
                    linestyle="--",
                    zorder=1,
                )
            ax.plot(
                current_xz[:, 0],
                current_xz[:, 1] * Z_DISPLAY_SCALE,
                color=colors[index],
                linewidth=1.15,
                zorder=2,
            )

        moved = np.flatnonzero(np.abs(points[:, 2] - reference[:, 2]) > 1.0e-12)
        if moved.size:
            ax.scatter(
                points[moved, 0],
                points[moved, 2] * Z_DISPLAY_SCALE,
                color="#c51b29",
                s=19,
                zorder=4,
                label="nœuds intérieurs déplacés",
            )

        z_display = points[:, 2] * Z_DISPLAY_SCALE
        z_center = float(np.mean(z_display))
        ax.annotate(
            "",
            xy=(19.55, z_center - 2.2),
            xytext=(19.55, z_center + 0.6),
            arrowprops={"arrowstyle": "-|>", "color": "#111111", "lw": 1.3},
            zorder=5,
        )
        ax.text(18.75, z_center + 1.15, "résultante −1 N en z", fontsize=8, ha="center")
        ax.axvline(0.0, color="#111111", linewidth=2.0, zorder=3)
        ax.set_title(f"α = {alpha:.2f}" + (" — référence" if index == 0 else ""))
        ax.set_xlim(-0.25, 20.1)
        ax.set_ylim(float(np.min(reference[:, 2]) * Z_DISPLAY_SCALE - 1.0), float(np.max(reference[:, 2]) * Z_DISPLAY_SCALE + 1.0))
        ax.grid(True, color="#dddddd", linewidth=0.55)
        ax.set_aspect("equal", adjustable="box")
        ax.yaxis.set_major_formatter(FuncFormatter(lambda value, _position: f"{value / Z_DISPLAY_SCALE:.3f}"))
        if index:
            ax.plot([], [], color="#aaaaaa", linestyle="--", label="géométrie α=0")
        if moved.size:
            ax.legend(loc="upper right", fontsize=7, framealpha=0.9)

    for ax in axes_flat[2:]:
        ax.set_xlabel("x [m]")
    for ax in axes_flat[::2]:
        ax.set_ylabel("z physique [m] (affichage ×200)")
    fig.suptitle(
        "HEX8-SRI J7 — coupe x–z à y=0,5 m\n"
        "géométrie du maillage, sans déformée mécanique; appui x=0 et résultante appliquée à x=20 m",
        y=0.99,
    )
    fig.tight_layout(rect=(0.02, 0.03, 0.99, 0.91))
    output_path = output_dir / "site_hex8_j7_geometry_section.png"
    manifest_path = output_dir / "geometry_section_postprocess.json"
    try:
        output_dir.mkdir()
        fig.savefig(output_path, dpi=180, bbox_inches="tight")
    finally:
        plt.close(fig)

    manifest = {
        "schema": "qf-j10-geometry-section-postprocess-v1",
        "classification": "PLOTTING_ONLY_NO_FEM",
        "input_state_npz": state_path.name,
        "input_state_npz_sha256": state_hash,
        "input_result_sha256": result_hash,
        "postprocessor": "research/j10_hex8/plot_distortion_section.py",
        "postprocessor_sha256": _sha256(Path(__file__).resolve()),
        "output_figure": output_path.name,
        "output_figure_sha256": _sha256(output_path),
        "section_y_m": MID_Y_M,
        "vertical_display_scale": Z_DISPLAY_SCALE,
        "interpretation": "Geometry-only x-z section. The z-axis display is enlarged 200x; tick labels remain physical metres. The arrows show only the applied resultant, not elementwise pressure.",
    }
    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--result", required=True, type=Path)
    parser.add_argument("--state", required=True, type=Path)
    parser.add_argument("--output-dir", required=True, type=Path)
    args = parser.parse_args()
    result = create_figure(args.result, args.state, args.output_dir)
    print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
