"""Check native J23 Code_Aster samples and reuse the frozen metric calculator."""
from __future__ import annotations

import argparse
import csv
import hashlib
import itertools
import json
import tempfile
from pathlib import Path

import numpy as np

from research.j23.transient_flexure_reference import compare_external_history as j23


def verify_bundle(case: Path) -> None:
    manifest = json.loads((case / "manifest.json").read_bytes())
    for name, digest in manifest["artifacts"].items():
        if hashlib.sha256((case / name).read_bytes()).hexdigest() != digest:
            raise ValueError(f"{name}: bundle digest mismatch")
    comparator = Path(j23.__file__)
    if hashlib.sha256(comparator.read_bytes()).hexdigest() != manifest["inputs_and_tools"][comparator.name]:
        raise ValueError("J23 comparator digest mismatch")


def positive_rows(times: np.ndarray, expected: np.ndarray, series: str) -> slice:
    j23._read_times({"time_s": times}, series)
    positive = slice(1, None) if times.size and times[0] == 0 else slice(None)
    # Aster native INST and J13 are binary64 and round-trip at %.17g.
    j23._check_grid(times[positive], expected, j23.QF_TIME_ATOL_S, series)
    return positive


def read_rf(path: Path, expected_times: np.ndarray, coordinates: dict[str, np.ndarray]) -> tuple[np.ndarray, np.ndarray]:
    with path.open(newline="", encoding="ascii") as stream:
        values = csv.DictReader(stream)
        if values.fieldnames != ["time_s", "aster_node", "fx_n", "fy_n", "fz_n"]:
            raise ValueError("Code_Aster RF: unexpected native CSV columns")
        frames = [(time, list(rows)) for time, rows in itertools.groupby(values, lambda row: float(row["time_s"]))]
    times = np.asarray([time for time, _ in frames])
    positive = positive_rows(times, expected_times, "Code_Aster RF frames")
    wrenches = []
    labels = set(coordinates)
    for time, rows in frames[positive]:
        seen = {}
        for row in rows:
            node = row["aster_node"]
            if node in seen or node not in labels:
                raise ValueError(f"Code_Aster RF at {time:.12g} s: duplicate or unexpected node {node}")
            vector = np.array([float(row[name] or "nan") for name in ("fx_n", "fy_n", "fz_n")])
            if not np.isfinite(vector).all():
                raise ValueError(f"Code_Aster RF at {time:.12g} s: missing or non-finite RF at {node}")
            seen[node] = vector
        missing = labels - seen.keys()
        if missing:
            raise ValueError(f"Code_Aster RF at {time:.12g} s: missing nodes {', '.join(sorted(missing))}")
        rf = np.array([seen[node] for node in coordinates])
        moment = np.cross(list(coordinates.values()), rf).sum(axis=0)
        wrenches.append(np.r_[rf.sum(axis=0), moment])
    return times[positive], np.asarray(wrenches)


def validate(case: Path, native: Path, result: Path) -> dict:
    verify_bundle(case)
    origin = json.loads((native / "native-origin.json").read_bytes())
    if hashlib.sha256((case / "manifest.json").read_bytes()).hexdigest() != origin["input_manifest_sha256"]:
        raise ValueError("native output and input manifests do not match")
    if origin["sample_origin"] not in ("PRESCRIBED_SYNTHETIC_FIELDS", "DYNA_VIBRA"):
        raise ValueError("unknown origin for Code_Aster data")
    with (case / "expected-displacement-times.csv").open(newline="", encoding="ascii") as stream:
        expected = np.asarray([float(row["expected_time_s"]) for row in csv.DictReader(stream)])
    with (case / "expected-reactions-times.csv").open(newline="", encoding="ascii") as stream:
        expected_rf = np.asarray([float(row["expected_time_s"]) for row in csv.DictReader(stream)])
    if not (len(expected) == 800 and len(expected_rf) == 100
            and np.array_equal(expected[7::8], expected_rf)):
        raise ValueError("frozen J23 grids do not have the 800 / 100 correspondence")
    with (case / "node-map.csv").open(newline="", encoding="ascii") as stream:
        coordinates = {
            row["aster_node"]: np.array([float(row[c]) for c in ("x_m", "y_m", "z_m")])
            for row in csv.DictReader(stream) if row["clamp"] == "1"
        }
    if len(coordinates) != 81:
        raise ValueError("Code_Aster RF: expected 81 clamp nodes")
    probes = j23.read_rows(native / "native-uz.csv")
    times = j23._read_times(probes, "Code_Aster UZ frames")
    positive = positive_rows(times, expected, "Code_Aster UZ frames")
    probes = {name: values[positive] for name, values in probes.items()}
    names = ("midspan_uz_m", "tip_uz_m")
    j23._require_values(probes, names, "Code_Aster UZ probes")
    rf_times, wrenches = read_rf(native / "native-rf.csv", expected, coordinates)
    if not np.array_equal(rf_times, probes["time_s"]):
        raise ValueError("Code_Aster UZ and RF must originate from the same native time stamps")

    site = case / "qf/site_assets"
    with tempfile.TemporaryDirectory() as working_dir:
        working = Path(working_dir)
        external = working / "external.csv"
        with external.open("w", newline="", encoding="ascii") as stream:
            writer = csv.writer(stream, lineterminator="\n")
            writer.writerow(("time_s", *names, *j23.FORCE_COLUMNS, *j23.MOMENT_COLUMNS))
            for time, midspan, tip, wrench in zip(probes["time_s"], probes[names[0]], probes[names[1]], wrenches):
                writer.writerow((time, midspan, tip, *wrench))
        # The frozen C3D10 plot is temporary. Publish only the neutral numerical metrics.
        metrics = j23.compare_histories(
            site / "qf_euler_bernoulli_probe_histories.csv", external, working / "metrics.json",
            working / "comparison.png", site / "qf_support_reaction_checkpoints.csv",
        )
    metrics["external_solver"] = "Code_Aster"
    metrics["abaqus_j23"] = "NOT_RUN"
    metrics["sample_origin"] = origin["sample_origin"]
    metrics["support_reactions"]["time_alignment"] = "paired native Code_Aster frames at each archived QF reaction checkpoint"
    metrics["support_reactions"]["history"] = {
        "columns": ["time_s", *j23.FORCE_COLUMNS, *j23.MOMENT_COLUMNS],
        "samples": np.column_stack((rf_times[7::8], wrenches[7::8])).tolist(),
    }
    with result.open("x", encoding="utf-8") as stream:
        json.dump(metrics, stream, indent=2, allow_nan=False)
        stream.write("\n")
    return metrics


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case", type=Path, required=True)
    parser.add_argument("--native", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        summary = validate(args.case, args.native, args.output)
    except (OSError, ValueError, KeyError) as exc:
        parser.exit(2, f"{exc}\n")
    print(f"{summary['sample_origin']}: {summary['sample_count']} UZ times, "
          f"{summary['support_reactions']['sample_count']} RF checkpoints")
