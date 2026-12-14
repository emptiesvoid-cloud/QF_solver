"""Exact registered native nodeids and a separate synthetic instrumentation check."""
import importlib
import json
import os
from pathlib import Path
import sys

import numpy as np
import pytest
from scipy.sparse import csr_matrix
from solveur.core.errors import NumericalConvergenceError
from solveur.core.solvers.linear import LinearSystemSolver

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "research/l02_a1_bis"))
capture = importlib.import_module("capture")
run_case = importlib.import_module("run_case")


def test_capture_preserves_guard(tmp_path):
    a = csr_matrix((np.array([2.0, -0.0, 3.0]), [1, 0, 0], [0, 2, 3]), shape=(2, 2))
    b = np.array([4.0, 3.0])
    x_ok = np.array([1.0, 2.0])
    x_bad = np.array([0.0, 1.0])
    guard = LinearSystemSolver._validated_residual_metrics
    original = guard(a, b, x_ok, "direct", {})
    original_events = []
    with pytest.raises(NumericalConvergenceError) as baseline:
        guard(a, b, x_bad, "direct", {}, guard_observer=original_events.append)
    observer = capture.Capture()
    with observer.observe():
        assert LinearSystemSolver._validated_residual_metrics(a, b, x_ok, "direct", {}) == original
        with pytest.raises(NumericalConvergenceError) as caught:
            LinearSystemSolver._validated_residual_metrics(a, b, x_bad, "direct", {})
    assert str(caught.value) == str(baseline.value)
    assert caught.value.diagnostics == baseline.value.diagnostics
    assert observer.record["guards"][0]["decision"] == "ACCEPT_FAST"
    assert observer.record["guards"][1:] == original_events
    assert LinearSystemSolver._validated_residual_metrics is guard
    observer.save(tmp_path, caught.value)
    operands = tmp_path / "operands.npz"
    doc = json.loads((tmp_path / "guard.json").read_bytes())
    assert doc["exception"]["diagnostics"] == baseline.value.diagnostics
    assert doc["operands_sha256"] == capture.digest(operands)
    with np.load(operands, allow_pickle=False) as arrays:
        for key, expected in (("A_data", a.data), ("A_indices", a.indices),
                              ("A_indptr", a.indptr), ("A_shape", np.array(a.shape)),
                              ("x", x_bad), ("b", b)):
            assert arrays[key].dtype == expected.dtype
            assert arrays[key].tobytes() == expected.tobytes()


def run_registered(case):
    if os.environ.get("L02_CASE") != case:
        pytest.skip("L02-A1 bis native case requires its registered supervisor")
    run_case.run(case)


def test_b0():
    run_registered("B0")


def test_d0():
    run_registered("D0")


def test_b3():
    run_registered("B3")


def test_d3():
    run_registered("D3")
