import csv
import os
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

from research.j23.transient_flexure_reference import compare_external_history as comparator
from research.j23.transient_flexure_reference.compare_external_history import compare_histories, read_rows
from research.j23.transient_flexure_reference.extract_abaqus_history import _reaction_wrench
from research.j23.transient_flexure_reference.prepare_abaqus_case import (
    MODEL_INPUTS,
    QF_HISTORY,
    build_package,
    load_model_inputs,
    render_abaqus_input,
    validate_archived_load,
)


@pytest.fixture
def archive_root() -> Path:
    root = os.environ.get("QF_RESEARCH_ARCHIVE_ROOT")
    if not root:
        pytest.skip("optional QF research archive is not configured")
    return Path(root)


def test_archived_tet10_mesh_and_load_match(archive_root: Path) -> None:
    arrays = load_model_inputs(archive_root / "research/j23/transient_flexure_reference/data" / MODEL_INPUTS.name)
    recomputed, audit = validate_archived_load(arrays)

    assert arrays["coordinates"].shape == (1377, 3)
    assert arrays["connectivity"].shape == (768, 10)
    assert audit["face_triangle_count"] == 32
    assert audit["face_area_m2"] == pytest.approx(0.01, abs=1e-12)
    assert audit["recomputed_resultant_n"] == pytest.approx([0.0, 0.0, 100.0], abs=1e-12)
    assert np.max(np.abs(recomputed - arrays["archived_nodal_force"])) < 1e-13
    assert np.linalg.norm(audit["moment_about_loaded_face_centroid_nm"]) < 1e-12


def test_generated_deck_model_and_time_contract(tmp_path: Path, archive_root: Path) -> None:
    arrays = load_model_inputs(archive_root / "research/j23/transient_flexure_reference/data" / MODEL_INPUTS.name)
    load, _audit = validate_archived_load(arrays)
    deck = render_abaqus_input(arrays, load)

    assert deck.count("*ELEMENT, TYPE=C3D10") == 1
    assert deck.count("*NODE\n") == 1
    assert "*MATERIAL, NAME=ELASTIC_SOLID\n*DENSITY\n7800." in deck
    assert "210000000000., 0.3" in deck
    assert "*DYNAMIC, DIRECT, ALPHA=0.0, BETA=0.25, GAMMA=0.5\n0.0001, 0.080000000000000002, 0.0001, 0.0001" in deck
    assert "*BOUNDARY\nFIXED_NODES, 1, 3, 0.0" in deck
    assert "*OUTPUT, FIELD, NUMBER INTERVAL=800, TIME MARKS=YES" in deck
    assert "0, 0\n0.01, 1\n0.02, 0\n0.080000000000000002, 0" in deck
    cload_section = deck.split("*CLOAD, AMPLITUDE=TIP_PULSE\n", 1)[1].split("*OUTPUT, FIELD", 1)[0]
    load_lines = [line for line in cload_section.splitlines() if line.strip()]
    assert load_lines
    assert all(line.startswith("BEAM-1.") and ", 3, " in line for line in load_lines)
    assert sum(float(line.rsplit(",", 1)[1]) for line in load_lines) == pytest.approx(100.0, abs=1e-12)
    assert len(deck.splitlines()) < 10000
    assert (archive_root / "research/j23/transient_flexure_reference/data" / QF_HISTORY.name).is_file()


def test_qf_reference_export_is_physical_time_aligned(tmp_path: Path, archive_root: Path) -> None:
    package = tmp_path / "generated"
    result = build_package(archive_root / "research/j23/transient_flexure_reference/data", package)
    csv_path = package / "site_assets" / "qf_euler_bernoulli_probe_histories.csv"
    plot_path = package / "site_assets" / "qf_euler_bernoulli_histories.png"
    with csv_path.open(encoding="utf-8") as stream:
        rows = stream.readlines()

    assert len(rows) == 802  # header, initial state, and 800 archived increments
    assert rows[1].startswith("0,")
    assert rows[-1].startswith("0.080000000000000002,")
    assert result["load_audit"]["archive_load_max_abs_difference_n"] < 1e-13
    assert result["qf_equilibrium"]["checkpoint_count"] == 101
    assert result["qf_equilibrium"]["unique_checkpoint_count"] == 100
    assert result["qf_equilibrium"]["duplicate_terminal_checkpoint_identical"] is True
    assert result["qf_eb_metrics"]["status"] == "DESCRIPTIVE_ARCHIVED_QF_VS_EULER_BERNOULLI"
    assert result["qf_eb_metrics"]["probes"]["tip"]["max_difference_normalized_to_eb_peak"] == pytest.approx(0.10488028029920096)
    assert plot_path.is_file()
    assert (package / "j23_tet10_transient_flexure.inp").is_file()


@pytest.mark.parametrize("binary32_with_initial_zero", [False, True])
def test_external_history_comparison_accepts_synthetic_identical_curves(
    tmp_path: Path, archive_root: Path, binary32_with_initial_zero: bool,
) -> None:
    package = tmp_path / "generated"
    build_package(archive_root / "research/j23/transient_flexure_reference/data", package)
    qf_csv = package / "site_assets" / "qf_euler_bernoulli_probe_histories.csv"
    with qf_csv.open(newline="", encoding="utf-8") as stream:
        rows = list(csv.DictReader(stream))
    external_csv = tmp_path / "synthetic_external_history.csv"
    qf_reactions = read_rows(package / "site_assets" / "qf_support_reaction_checkpoints.csv")
    reaction_columns = (
        "qf_reaction_fx_n", "qf_reaction_fy_n", "qf_reaction_fz_n",
        "qf_reaction_mx_nm", "qf_reaction_my_nm", "qf_reaction_mz_nm",
    )
    external_columns = (
        "reaction_fx_n", "reaction_fy_n", "reaction_fz_n",
        "reaction_mx_nm", "reaction_my_nm", "reaction_mz_nm",
    )
    external_times = np.asarray([float(row["time_s"]) for row in rows])
    with external_csv.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream)
        writer.writerow(("time_s", "midspan_uz_m", "tip_uz_m") + external_columns)
        for index in range(0 if binary32_with_initial_zero else 1, len(rows)):
            reaction_values = [
                np.interp(external_times[index], qf_reactions["time_s"], qf_reactions[column])
                for column in reaction_columns
            ]
            time = external_times[index]
            row = rows[index]
            if binary32_with_initial_zero:
                time = float(np.float32(time))
            writer.writerow((time, row["qf_midspan_uz_m"], row["qf_tip_uz_m"], *reaction_values))

    metrics = compare_histories(
        qf_csv,
        external_csv,
        tmp_path / "synthetic_metrics.json",
        tmp_path / "synthetic_comparison.png",
        package / "site_assets" / "qf_support_reaction_checkpoints.csv",
    )

    assert metrics["status"] == "DESCRIPTIVE_EXTERNAL_COMPARISON"
    assert metrics["sample_count"] == 800
    assert metrics["common_time_interval_s"] == [0.0001, 0.08]
    assert metrics["probes"]["tip"]["max_difference_normalized_to_qf_peak"] == pytest.approx(0.0, abs=1e-14)
    assert metrics["support_reactions"]["sample_count"] == 100
    assert metrics["support_reactions"]["components"]["force"]["max_difference_normalized_to_qf_peak"] == pytest.approx(0.0, abs=1e-14)
    assert (tmp_path / "synthetic_comparison.png").is_file()


@pytest.mark.parametrize(("fault", "message"), [
    ("truncated", r"external UZ/RF frames: missing times \(s\): 0\.06, .*0\.08"),
    ("shifted", r"external UZ/RF frames: missing times \(s\): 0\.0001, .*unexpected times \(s\): 0\.00011"),
    ("interior", r"external UZ/RF frames: missing times \(s\): 0\.0096$"),
    ("duplicate", r"missing times \(s\): 0\.0096; ambiguous times with multiple rows \(s\): 0\.0095"),
    ("additional", r"external UZ/RF frames: unexpected times \(s\): 0\.0801$"),
    ("unordered", r"external UZ/RF frames: non-monotone time pairs \(s\): 0\.0096, 0\.0095"),
    ("missing_uz", r"external UZ probes: missing or non-finite midspan_uz_m at times \(s\): 0\.0096"),
    ("missing_rf", r"external support reactions: missing or non-finite reaction_fz_n at times \(s\): 0\.0096"),
    ("missing_qf_rf", r"QF support reactions: missing times \(s\): 0\.0096$"),
    ("conflicting_terminal", r"QF support reactions: ambiguous terminal checkpoint at 0\.08 s with differing values"),
])
def test_external_history_rejects_bad_coverage_before_comparison(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, fault: str, message: str,
) -> None:
    def write_csv(name, header, rows):
        path = tmp_path / name
        with path.open("w", newline="", encoding="utf-8") as stream:
            writer = csv.writer(stream)
            writer.writerow(header)
            writer.writerows(rows)
        return path

    reaction_columns = ("reaction_fx_n", "reaction_fy_n", "reaction_fz_n",
                        "reaction_mx_nm", "reaction_my_nm", "reaction_mz_nm")
    times = [increment / 10000 for increment in range(1, 801)]
    reference = write_csv("qf.csv", ("time_s", "qf_midspan_uz_m", "qf_tip_uz_m"),
                          [(0, 0, 0)] + [(time, time, 2 * time) for time in times])
    external = [[time, time, 2 * time, 1, 2, 3, 4, 5, 6] for time in times]
    reactions = [[checkpoint / 1250, 1, 2, 3, 4, 5, 6] for checkpoint in range(1, 101)]
    if fault == "truncated":
        del external[599:]
    elif fault == "shifted":
        for row in external:
            row[0] += 0.00001
    elif fault == "interior":
        del external[95]
    elif fault == "duplicate":
        external[95][0] = external[94][0] + 1e-9  # Two distinct timestamps in one match window.
    elif fault == "additional":
        external.append([0.0801, *external[-1][1:]])
    elif fault == "unordered":
        external[94], external[95] = external[95], external[94]
    elif fault == "missing_uz":
        external[95][1] = None
    elif fault == "missing_rf":
        external[95][5] = None
    elif fault == "missing_qf_rf":
        del reactions[11]
    elif fault == "conflicting_terminal":
        reactions.append([*reactions[-1][:-1], 0])
    observed = write_csv("external.csv", ("time_s", "midspan_uz_m", "tip_uz_m", *reaction_columns), external)
    archived_rf = write_csv("rf.csv", ("time_s", *(f"qf_{name}" for name in reaction_columns)), reactions)
    metrics_path, plot_path = tmp_path / "metrics.json", tmp_path / "comparison.png"

    def unexpected_comparison(*_args, **_kwargs):
        pytest.fail("mechanical comparison started on incomplete data")

    monkeypatch.setattr(comparator.plt, "subplots", unexpected_comparison)
    monkeypatch.setattr(comparator.np, "interp", unexpected_comparison)
    with pytest.raises(ValueError, match=message):
        compare_histories(reference, observed, metrics_path, plot_path, archived_rf)
    assert not metrics_path.exists()
    assert not plot_path.exists()


def test_odb_reactions_distinguish_nodes_at_the_same_time() -> None:
    coordinates = {2: (0, 1, 0), 3: (0, 0, 1)}
    fixed_labels = set(coordinates)
    first = SimpleNamespace(nodeLabel=2, data=(1, 2, 3))
    second = SimpleNamespace(nodeLabel=3, data=(4, 5, 6))
    series = "TRANSIENT frame 8 at 0.0008 s RF"
    assert _reaction_wrench([first, second], fixed_labels, coordinates, series) == (5, 7, 9, -2, 4, -1)
    with pytest.raises(RuntimeError, match=r"0\.0008 s RF: RF nodes missing \[3\]"):
        _reaction_wrench([first], fixed_labels, coordinates, series)
    with pytest.raises(RuntimeError, match=r"duplicate \[2\]"):
        _reaction_wrench([first, second, first], fixed_labels, coordinates, series)
    with pytest.raises(RuntimeError, match=r"0\.0008 s RF: missing or invalid components for node 3"):
        _reaction_wrench([first, SimpleNamespace(nodeLabel=3, data=(4, 5))], fixed_labels, coordinates, series)


def test_odb_time_tolerance_covers_float32_and_cannot_merge_neighbors() -> None:
    times_s = np.arange(1, 801) / 10000
    rounding_error_s = np.max(np.abs(times_s - times_s.astype(np.float32)))
    assert rounding_error_s < comparator.ODB_TIME_ATOL_S < np.min(np.diff(times_s)) / 2
