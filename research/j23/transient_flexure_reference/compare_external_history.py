"""Validate J23 time coverage and compare Abaqus and QF at matched physical times."""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
from typing import Any

import matplotlib
import numpy as np

matplotlib.use("Agg")
import matplotlib.pyplot as plt


DISPLACEMENT_TIMES_S = np.arange(1, 801) * 0.0001  # TRANSIENT deck and J13 Newmark grid.
REACTION_STRIDE = 8  # Every eighth increment in the archived J13 wrenches.
REACTION_TIMES_S = DISPLACEMENT_TIMES_S[REACTION_STRIDE - 1 :: REACTION_STRIDE]
QF_TIME_ATOL_S = 1e-12  # Archived time check in prepare_abaqus_case.py.
# OdbFrame.frameValue is a C++ float. At 80 ms, half a binary32 ULP is < 4 ns.
ODB_TIME_ATOL_S = 5e-9
PROBES = ("midspan", "tip")
FORCE_COLUMNS = ("reaction_fx_n", "reaction_fy_n", "reaction_fz_n")
MOMENT_COLUMNS = ("reaction_mx_nm", "reaction_my_nm", "reaction_mz_nm")


def read_rows(path: Path) -> dict[str, np.ndarray]:
    with path.open(newline="", encoding="utf-8") as stream:
        reader = csv.DictReader(stream)
        columns = reader.fieldnames or []
        if len(set(columns)) != len(columns):
            raise ValueError(f"{path}: ambiguous duplicate column names")
        values: dict[str, list[float]] = {name: [] for name in columns}
        for row in reader:
            if None in row:
                raise ValueError(f"{path}: extra fields at time {row.get('time_s')} s, line {reader.line_num}")
            for name in columns:
                try:
                    values[name].append(float(row[name]) if (row[name] or "").strip() else np.nan)
                except ValueError as exc:
                    raise ValueError(
                        f"{path}: invalid {name} at time {row.get('time_s')} s, line {reader.line_num}"
                    ) from exc
    return {name: np.asarray(column, dtype=np.float64) for name, column in values.items()}


def _format_times(times: np.ndarray) -> str:
    return ", ".join(f"{time:.12g}" for time in times)


def _read_times(rows: dict[str, np.ndarray], series: str) -> np.ndarray:
    if "time_s" not in rows:
        raise ValueError(f"{series}: missing time_s column")
    times = rows["time_s"]
    if not np.all(np.isfinite(times)):
        lines = ", ".join(str(index + 1) for index in np.flatnonzero(~np.isfinite(times)))
        raise ValueError(f"{series}: missing or non-finite times at data rows {lines}")
    return times


def _check_grid(times: np.ndarray, expected: np.ndarray, atol: float, series: str) -> None:
    # Midpoints locate the nearest contractual instant. Match windows are disjoint.
    midpoints = (expected[:-1] + expected[1:]) / 2
    nearest = np.searchsorted(midpoints, times)
    matched = np.abs(times - expected[nearest]) <= atol
    counts = np.bincount(nearest[matched], minlength=len(expected))
    missing = expected[counts == 0]
    ambiguous = expected[counts > 1]
    nonmonotone = np.flatnonzero(np.diff(times) < 0)
    issues = []
    if missing.size:
        issues.append(f"missing times (s): {_format_times(missing)}")
    if not np.all(matched):
        issues.append(f"unexpected times (s): {_format_times(times[~matched])}")
    if ambiguous.size:
        issues.append(f"ambiguous times with multiple rows (s): {_format_times(ambiguous)}")
    if nonmonotone.size:
        pairs = ", ".join(_format_times(times[i : i + 2]) for i in nonmonotone)
        issues.append(f"non-monotone time pairs (s): {pairs}")
    if issues:
        raise ValueError(f"{series}: " + "; ".join(issues))


def _require_values(rows: dict[str, np.ndarray], columns: tuple[str, ...], series: str) -> None:
    issues = []
    times = rows["time_s"]
    for column in columns:
        if column not in rows:
            issues.append(f"missing column {column} at all {len(times)} times ({times[0]:.12g} to {times[-1]:.12g} s)")
        else:
            invalid = ~np.isfinite(rows[column])
            if np.any(invalid):
                issues.append(f"missing or non-finite {column} at times (s): {_format_times(times[invalid])}")
    if issues:
        raise ValueError(f"{series}: " + "; ".join(issues))


def compare_histories(
    qf_csv: Path,
    external_csv: Path,
    output_json: Path,
    output_plot: Path,
    qf_reactions_csv: Path,
) -> dict[str, Any]:
    qf = read_rows(qf_csv)
    external = read_rows(external_csv)
    qf_reactions = read_rows(qf_reactions_csv)
    qf_t = _read_times(qf, "QF displacements")
    ext_t = _read_times(external, "external UZ/RF frames")
    reaction_times = _read_times(qf_reactions, "QF support reactions")
    _check_grid(qf_t, np.r_[0.0, DISPLACEMENT_TIMES_S], QF_TIME_ATOL_S, "QF displacements")
    if qf_t[0] != 0.0:
        raise ValueError(f"QF displacements: initial time must be 0 s, got {qf_t[0]:.12g} s")
    common_t = qf_t[1:]
    if ext_t.size and ext_t[0] == 0.0:
        external = {name: values[1:] for name, values in external.items()}
    _check_grid(external["time_s"], DISPLACEMENT_TIMES_S, ODB_TIME_ATOL_S, "external UZ/RF frames")

    # The archive can have one exact repeat of the final checkpoint.
    if reaction_times.size >= 2 and reaction_times[-2] == reaction_times[-1] == REACTION_TIMES_S[-1]:
        if any(values[-1] != values[-2] for values in qf_reactions.values()):
            raise ValueError("QF support reactions: ambiguous terminal checkpoint at 0.08 s with differing values")
        qf_reactions = {name: values[:-1] for name, values in qf_reactions.items()}
    _check_grid(qf_reactions["time_s"], REACTION_TIMES_S, QF_TIME_ATOL_S, "QF support reactions")
    _require_values(qf, tuple(f"qf_{probe}_uz_m" for probe in PROBES), "QF displacements")
    _require_values(external, tuple(f"{probe}_uz_m" for probe in PROBES), "external UZ probes")
    _require_values(qf_reactions, tuple(f"qf_{name}" for name in FORCE_COLUMNS + MOMENT_COLUMNS), "QF support reactions")
    _require_values(external, FORCE_COLUMNS + MOMENT_COLUMNS, "external support reactions")

    metrics: dict[str, Any] = {
        "status": "DESCRIPTIVE_EXTERNAL_COMPARISON",
        "sample_count": int(len(common_t)),
        "common_time_interval_s": [float(common_t[0]), float(common_t[-1])],
        "time_alignment": "one-to-one pairing to the contractual positive physical-time grid",
        "external_time_atol_s": ODB_TIME_ATOL_S,
        "normalization": "RMS and maximum absolute displacement differences divided by the QF peak absolute displacement at the same probe over the paired interval; no pointwise division near zero.",
        "probes": {},
    }
    figure, axes = plt.subplots(2, 1, figsize=(10, 7), sharex=True, constrained_layout=True)
    for axis, probe in zip(axes, PROBES):
        qf_values = qf[f"qf_{probe}_uz_m"][1:]
        ext_values = external[f"{probe}_uz_m"]
        difference = ext_values - qf_values
        denominator = float(np.max(np.abs(qf_values)))
        if denominator == 0.0:
            raise ValueError(f"QF displacement peak is zero at {probe}; normalized error is undefined")
        qf_peak_index = int(np.argmax(np.abs(qf_values)))
        ext_peak_index = int(np.argmax(np.abs(ext_values)))
        metrics["probes"][probe] = {
            "qf_peak_abs_m": denominator,
            "qf_peak_time_s": float(common_t[qf_peak_index]),
            "external_peak_abs_m": float(np.max(np.abs(ext_values))),
            "external_peak_time_s": float(common_t[ext_peak_index]),
            "rms_abs_difference_m": float(np.sqrt(np.mean(difference**2))),
            "max_abs_difference_m": float(np.max(np.abs(difference))),
            "rms_difference_normalized_to_qf_peak": float(np.sqrt(np.mean(difference**2)) / denominator),
            "max_difference_normalized_to_qf_peak": float(np.max(np.abs(difference)) / denominator),
            "peak_time_difference_s": float(common_t[ext_peak_index] - common_t[qf_peak_index]),
        }
        axis.plot(common_t * 1e3, qf_values * 1e3, label="QF TET10")
        axis.plot(common_t * 1e3, ext_values * 1e3, linestyle="--", label="Abaqus C3D10")
        axis.set_ylabel(f"{probe.capitalize()} $U_z$ (mm)")
        axis.grid(True, alpha=0.3)
        axis.legend(loc="best")
    axes[-1].set_xlabel("Physical time (ms)")
    figure.suptitle("J23 external comparison — descriptive, same archived mesh and nodal load")
    figure.savefig(output_plot, dpi=160)
    plt.close(figure)

    reaction_metrics: dict[str, Any] = {
        "sample_count": len(REACTION_TIMES_S),
        "checkpoint_stride_s": 0.0008,
        "time_alignment": "paired Abaqus frames at each archived QF reaction checkpoint",
        "force_normalization": "maximum Euclidean norm of the archived QF support reaction vector over the paired interval",
        "moment_normalization": "maximum Euclidean norm of the archived QF support reaction moment vector over the paired interval",
        "components": {},
    }
    for label, ext_columns in (("force", FORCE_COLUMNS), ("moment", MOMENT_COLUMNS)):
        qf_vector = np.column_stack([qf_reactions[f"qf_{column}"] for column in ext_columns])
        ext_vector = np.column_stack([external[column][REACTION_STRIDE - 1 :: REACTION_STRIDE] for column in ext_columns])
        vector_difference = ext_vector - qf_vector
        qf_norm = np.linalg.norm(qf_vector, axis=1)
        error_norm = np.linalg.norm(vector_difference, axis=1)
        scale = float(np.max(qf_norm))
        if scale == 0.0:
            raise ValueError(f"QF support reaction {label} scale is zero; normalized difference is undefined")
        reaction_metrics["components"][label] = {
            "qf_peak_vector_norm": scale,
            "rms_vector_difference": float(np.sqrt(np.mean(error_norm**2))),
            "max_vector_difference": float(np.max(error_norm)),
            "rms_difference_normalized_to_qf_peak": float(np.sqrt(np.mean(error_norm**2)) / scale),
            "max_difference_normalized_to_qf_peak": float(np.max(error_norm) / scale),
        }
    metrics["support_reactions"] = reaction_metrics
    output_json.write_text(json.dumps(metrics, indent=2) + "\n", encoding="utf-8")
    return metrics


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--qf-csv", type=Path, default=Path("site_assets/qf_euler_bernoulli_probe_histories.csv"))
    parser.add_argument("--external-csv", type=Path, default=Path("abaqus_history.csv"))
    parser.add_argument("--qf-reactions-csv", type=Path, default=Path("site_assets/qf_support_reaction_checkpoints.csv"))
    parser.add_argument("--output-json", type=Path, default=Path("site_assets/qf_abaqus_comparison_metrics.json"))
    parser.add_argument("--output-plot", type=Path, default=Path("site_assets/qf_abaqus_history_comparison.png"))
    args = parser.parse_args()
    try:
        metrics = compare_histories(
            args.qf_csv, args.external_csv, args.output_json, args.output_plot, args.qf_reactions_csv,
        )
    except ValueError as exc:
        parser.exit(2, f"{exc}\n")
    print(json.dumps(metrics, indent=2))


if __name__ == "__main__":
    main()
