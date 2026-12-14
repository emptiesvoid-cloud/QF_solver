"""Synthetic restart acceptance-boundary tests; no solver import or FEM."""
import hashlib
import importlib.util
import json
from pathlib import Path

import pytest


def load(name):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(name + ".py"))
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


comparator = load("compare_restart")
reviewer = load("review_restart_primary")
DIGEST = "a" * 64


def consistent():
    step = 8
    def row(index):
        return {"step": index, "time": index * comparator.DT,
                "probes": {"vertex_ux": {"displacement": comparator.AMPLITUDE,
                                         "velocity": 0.0, "acceleration": 0.0}},
                "total_energy": comparator.ENERGY}
    def nodal(value):
        return [{"node": n, "dofs": {"UX": value if n == 1 else 0.0, "UY": 0.0, "UZ": 0.0}}
                for n in range(4)]
    def result(restarted):
        return {"status": "PASS", "analysis": "transient_dynamic", "method": "newmark", "node_count": 4,
                "element_count": 1, "ndof": 12, "displacements": nodal(comparator.AMPLITUDE),
                "velocities": nodal(0.0), "accelerations": nodal(0.0),
                "solver": {"method": "newmark", "time_step": comparator.DT, "step_count": comparator.STEPS,
                           "newmark_beta": 0.25, "newmark_gamma": 0.5,
                           "restart_used": restarted, "restart_step": step if restarted else 0,
                           "history_is_partial": restarted,
                           "time_history": [row(i) for i in range(step + 1 if restarted else 1, comparator.STEPS + 1)]}}
    displacement = [0.0] * 12
    displacement[3] = comparator.AMPLITUDE
    checkpoint = {"sha256": DIGEST, "metadata": {"schema_version": 1, "completed_step": step,
                  "model_signature": "qf-newmark-resume/v2:" + "b" * 64, "time": step * comparator.DT,
                  "time_step": comparator.DT, "beta": 0.25, "gamma": 0.5, "initial_energy": comparator.ENERGY},
                  "displacement": displacement, "velocity": [0.0] * 12, "acceleration": [0.0] * 12}
    return result(False), result(True), checkpoint


def check_both(full, resumed, checkpoint):
    return (comparator.compare(full, resumed, checkpoint, DIGEST),
            reviewer.review(full, resumed, checkpoint, DIGEST))


def test_restart_accepts_coherent_and_rejects_one_percent():
    full, resumed, checkpoint = consistent()
    assert all(result["compared_steps"] == 992 for result in check_both(full, resumed, checkpoint))
    resumed["solver"]["time_history"][0]["probes"]["vertex_ux"]["displacement"] *= 1.01
    for check in (comparator.compare, reviewer.review):
        with pytest.raises(ValueError, match="mismatch"):
            check(full, resumed, checkpoint, DIGEST)


@pytest.mark.parametrize("side", ["continuous", "resumed"])
@pytest.mark.parametrize("field", ["displacement", "velocity", "acceleration", "total_energy", "time"])
@pytest.mark.parametrize("value", [float("nan"), float("inf"), -float("inf")], ids=["nan", "inf", "negative_inf"])
def test_restart_rejects_nonfinite_primary_fields(side, field, value):
    full, resumed, checkpoint = consistent()
    row = (full if side == "continuous" else resumed)["solver"]["time_history"][0]
    if field in {"displacement", "velocity", "acceleration"}:
        row["probes"]["vertex_ux"][field] = value
    else:
        row[field] = value
    for check in (comparator.compare, reviewer.review):
        with pytest.raises(ValueError, match="nonfinite|finite"):
            check(full, resumed, checkpoint, DIGEST)


@pytest.mark.parametrize("side", ["continuous", "resumed"])
def test_restart_rejects_shifted_times(side):
    full, resumed, checkpoint = consistent()
    for row in (full if side == "continuous" else resumed)["solver"]["time_history"]:
        row["time"] += 1.0
    for check in (comparator.compare, reviewer.review):
        with pytest.raises(ValueError, match="time"):
            check(full, resumed, checkpoint, DIGEST)


@pytest.mark.parametrize("side", ["continuous", "resumed"])
@pytest.mark.parametrize("mutation", ["missing", "duplicate", "out_of_order"])
def test_restart_rejects_missing_duplicate_or_reordered_steps(side, mutation):
    full, resumed, checkpoint = consistent()
    rows = (full if side == "continuous" else resumed)["solver"]["time_history"]
    if mutation == "missing":
        rows.pop(1)
    elif mutation == "duplicate":
        rows[1]["step"] = rows[0]["step"]
    else:
        rows[0], rows[1] = rows[1], rows[0]
    for check in (comparator.compare, reviewer.review):
        with pytest.raises(ValueError, match="history"):
            check(full, resumed, checkpoint, DIGEST)


@pytest.mark.parametrize("mutation", ["hash", "signature", "step", "short_vector", "nan_vector", "state"])
def test_restart_rejects_wrong_checkpoint(mutation):
    full, resumed, checkpoint = consistent()
    if mutation == "hash":
        checkpoint["sha256"] = "c" * 64
    elif mutation == "signature":
        checkpoint["metadata"]["model_signature"] = "legacy"
    elif mutation == "step":
        checkpoint["metadata"]["completed_step"] += 1
    elif mutation == "short_vector":
        checkpoint["velocity"].pop()
    elif mutation == "nan_vector":
        checkpoint["acceleration"][0] = float("nan")
    else:
        checkpoint["displacement"][3] *= 1.01
    for check in (comparator.compare, reviewer.review):
        with pytest.raises(ValueError):
            check(full, resumed, checkpoint, DIGEST)


@pytest.mark.parametrize("mutation", ["missing_probe", "short_nodal", "duplicate_node", "wrong_dof", "wrong_suffix", "wrong_final"])
def test_restart_rejects_invalid_fields_or_suffix(mutation):
    full, resumed, checkpoint = consistent()
    if mutation == "missing_probe":
        del resumed["solver"]["time_history"][0]["probes"]["vertex_ux"]
    elif mutation == "short_nodal":
        full["velocities"].pop()
    elif mutation == "duplicate_node":
        resumed["displacements"][0]["node"] = 1
    elif mutation == "wrong_dof":
        resumed["accelerations"][0]["dofs"]["RX"] = 0.0
    elif mutation == "wrong_suffix":
        resumed["solver"]["restart_step"] = 7
    else:
        resumed["displacements"][1]["dofs"]["UX"] *= 1.01
    for check in (comparator.compare, reviewer.review):
        with pytest.raises(ValueError):
            check(full, resumed, checkpoint, DIGEST)


def test_checkpoint_reader_rejects_changed_bytes(tmp_path):
    evidence = Path(__file__).parents[2] / "docs/l01/evidence/remeasured-wheel-20261214"
    summary = json.loads((evidence / "summary.json").read_text(encoding="utf-8"))
    original = evidence / "tet4_restart/state.npz"
    expected = summary["cases"]["tet4_restart"]["files_sha256"]["state.npz"]
    assert comparator.load_checkpoint(original, expected)["sha256"] == expected
    changed = tmp_path / "changed.npz"
    changed.write_bytes(original.read_bytes() + b"corruption")
    assert hashlib.sha256(changed.read_bytes()).hexdigest() != expected
    with pytest.raises(ValueError, match="SHA-256"):
        comparator.load_checkpoint(changed, expected)
