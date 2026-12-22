"""Build the J23 Code_Aster input bundle from the frozen J13 archives."""
from __future__ import annotations

import argparse
import csv
import json
import shutil
import subprocess
from pathlib import Path

import numpy as np

from research.j23.transient_flexure_reference.prepare_abaqus_case import (
    MODEL_INPUTS,
    PULSE_KNOTS_S_FACTOR,
    QF_HISTORY,
    QF_RESULT,
    build_package,
    load_model_inputs,
    sha256_file,
    validate_archived_load,
)

SOURCE = Path(__file__).resolve().parent
REPO = SOURCE.parents[2]
J23 = SOURCE.parent / "transient_flexure_reference"
IMAGE = "qf-solver/code-aster-headless@sha256:df70aa569db65f952cdfd4b1391acac4819d0afa46d0788ee756683b87fac579"
BASE_IMAGE = "simvia/code_aster@sha256:4629a21a109309bb97fbdc27d750445cc869e151e2e2ed6290f69539614e4435"
PROBES = {"MIDSPAN": 112, "TIP": 116}


def write_grid(path: Path, archived_times: list[float], stride: int) -> None:
    with path.open("w", newline="", encoding="ascii") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(("newmark_increment", "expected_time_s", "archived_time_s"))
        for index, archived in enumerate(archived_times, 1):
            increment = index * stride
            nominal = increment / 10_000
            if abs(archived - nominal) > 1e-12:
                raise ValueError(f"{path.name}: off-grid archive time at increment {increment}")
            writer.writerow((increment, f"{nominal:.4f}", f"{archived:.17g}"))


def write_mesh(path: Path, coords: np.ndarray, cells: np.ndarray, clamp: list[int], loaded: np.ndarray) -> None:
    lines = ["TITRE", "J23 J13 straight TETRA10 frozen topology", "FINSF", "COOR_3D"]
    for index, (x, y, z) in enumerate(coords, start=1):
        lines.append(f"N{index} {x:.17g} {y:.17g} {z:.17g}")
    lines.extend(("FINSF", "TETRA10"))
    for index, cell in enumerate(cells, start=1):
        lines.append(f"M{index} " + " ".join(f"N{node + 1}" for node in cell))
    groups = {"CLAMP": clamp, **{name: [node] for name, node in PROBES.items()}}
    groups.update({f"F{node + 1}": [node] for node in loaded})
    for name, nodes in groups.items():
        lines.extend(("FINSF", "GROUP_NO", name, *(f"N{node + 1}" for node in nodes)))
    lines.extend(("FINSF", "FIN", ""))
    path.write_text("\n".join(lines), encoding="ascii", newline="\n")


def prepare(archive_root: Path, output: Path, image: str = IMAGE) -> None:
    with (REPO / "docs/verification/j23-c3d10-preflight-sha256.json").open(encoding="utf-8") as stream:
        frozen = json.load(stream)["files"]
    local_sources = (J23 / "j23_tet10_transient_flexure.inp", J23 / "compare_external_history.py", QF_RESULT)
    for path in local_sources[:2]:
        if sha256_file(path) != frozen[path.name]["sha256"]:
            raise ValueError(f"source digest mismatch: {path.name}")
    archive = archive_root / "research/j23/transient_flexure_reference/data"
    arrays = load_model_inputs(archive / MODEL_INPUTS.name)
    force, audit = validate_archived_load(arrays)
    xyz, cells = arrays["coordinates"], arrays["connectivity"]
    clamp = np.flatnonzero(xyz[:, 0] == 0).tolist()
    if len(clamp) != 81 or not np.array_equal(xyz[[112, 116]], [[1, .05, .05], [2, .05, .05]]):
        raise ValueError("J13 support or probe identity mismatch")

    output.mkdir(parents=True, exist_ok=False)
    qf = output / "qf"
    package = build_package(archive, qf)
    if package["deck_sha256"] != frozen[local_sources[0].name]["sha256"]:
        raise ValueError("regenerated C3D10 digest mismatch")
    with np.load(archive / QF_HISTORY.name, allow_pickle=False) as history:
        if not (np.array_equal(history["mesh_coordinates_m"], xyz)
                and np.array_equal(history["mesh_connectivity_tet10"], cells)
                and np.array_equal(history["assembled_nodal_force_n"], arrays["archived_nodal_force"])):
            raise ValueError("J13 model and historical QF mesh/load are inconsistent")
        uz_times = history["times_s"].tolist()
    equilibrium = json.loads(QF_RESULT.read_bytes())["case_results"][0]["equilibrium"]
    checkpoints = sorted(equilibrium["checkpoint_wrenches"], key=lambda record: record["time_s"])
    if len(checkpoints) != 101 or checkpoints[-1] != checkpoints[-2] or checkpoints[-1]["time_s"] != .08:
        raise ValueError("archived reaction checkpoints lack their exact terminal repeat")
    for kind, times, stride in (
        ("displacement", uz_times, 1), ("reactions", [row["time_s"] for row in checkpoints[:-1]], 8),
    ):
        grid = output / f"expected-{kind}-times.csv"
        write_grid(grid, times, stride)
        if sha256_file(grid) != frozen[grid.name]["sha256"]:
            raise ValueError(f"grid digest mismatch: {grid.name}")

    write_mesh(output / "j13.mail", xyz, cells, clamp, np.flatnonzero(force[:, 2]))
    np.savez(output / "transfer.npz", coordinates=xyz, connectivity=cells, nodal_force_n=force)
    with (output / "node-map.csv").open("w", newline="", encoding="ascii") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(("qf_node_index", "abaqus_label", "aster_node", "x_m", "y_m", "z_m", "clamp", "probe", "peak_fz_n"))
        for index, point in enumerate(xyz):
            probe = next((name for name, node in PROBES.items() if node == index), "")
            writer.writerow((index, index + 1, f"N{index + 1}", *(f"{value:.17g}" for value in point),
                             int(index in clamp), probe, f"{force[index, 2]:.17g}"))
    with (output / "element-map.csv").open("w", newline="", encoding="ascii") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(("qf_element_index", "abaqus_element_label", "aster_element", *(f"N{n}" for n in range(1, 11))))
        for index, cell in enumerate(cells):
            writer.writerow((index, index + 1, f"M{index + 1}", *(f"N{node + 1}" for node in cell)))
    data = {
        "young_pa": 210e9, "poisson": 0.3, "density_kg_m3": 7800,
        "duration_s": 0.08, "dt_s": 0.0001, "steps": 800,
        "pulse_seconds_factor": PULSE_KNOTS_S_FACTOR, "damping": "none",
        "initial_u_v_a": "zero", "clamp_qf_indices": clamp, "probe_qf_indices": PROBES,
        "load_audit": audit, "peak_moment_origin_nm": np.cross(xyz, force).sum(axis=0).tolist(),
        "geometric_mass_kg": float(7800 * arrays["corner_volumes"].sum()),
    }
    (output / "model.json").write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    for name in ("aster_model.py", "preflight.comm", "transient.comm", "preflight.export", "transient.export"):
        shutil.copyfile(SOURCE / name, output / name)

    provenance = {
        "source_revision": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=REPO, text=True).strip(),
        "coverage_revision": "5058e7ca5233720d6a85026d12f246245cb548e7",
        "status": {"code_aster_transient": "NOT_RUN", "abaqus_j23": "NOT_RUN"},
        "image": image, "base_image": BASE_IMAGE, "platform": "linux/amd64",
        "inputs_and_tools": {
            path.name: sha256_file(path)
            for path in (*local_sources, archive / MODEL_INPUTS.name, archive / QF_HISTORY.name,
                         SOURCE / "prepare.py", SOURCE / "validate.py")
        },
        "artifacts": {
            path.relative_to(output).as_posix(): sha256_file(path)
            for path in sorted(output.rglob("*")) if path.is_file()
        },
    }
    (output / "manifest.json").write_text(json.dumps(provenance, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--image", choices=(IMAGE, BASE_IMAGE), default=IMAGE)
    args = parser.parse_args()
    prepare(args.archive_root, args.output, args.image)
