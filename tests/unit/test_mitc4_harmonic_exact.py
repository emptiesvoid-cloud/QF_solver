"""Algebraic guard checks without assembly or solving Ax=b."""

import numpy as np
import pytest
from scipy.sparse import csr_matrix, eye

from solveur.core.analyses import mitc4_harmonic_exact as witness
from solveur.core.errors import NumericalConvergenceError
from solveur.core.solvers import exact_residual
from solveur.core.solvers.linear import LinearSystemSolver


def cancelled_candidate(defect, *, phase=1):
    n = witness.DIMENSION
    entries = [phase * 1e16, -defect, -phase * 1e16, 1]
    matrix = csr_matrix((np.array(entries, dtype=np.complex128), ([0] * 4, range(4))), shape=(n, n))
    rhs = np.zeros(n, dtype=np.complex128)
    rhs[0] = 1
    return matrix, rhs, np.ones(n, dtype=np.complex128)


def guard(operands, checker, records):
    return LinearSystemSolver._validated_residual_metrics(
        *operands, "direct_frequency", {}, exact_residual_check=checker, guard_observer=records.append,
    )


@pytest.mark.parametrize("value,accepted", [
    (np.nextafter(witness.TOLERANCE, 0), True),
    (witness.TOLERANCE, True),
    (np.nextafter(witness.TOLERANCE, 1), False),
], ids=["below", "equal", "above"])
def test_inclusive_threshold_with_floating_cancellation(value, accepted):
    records = []
    checker = witness.SweepExactResidual()
    operands = cancelled_candidate(value)
    if accepted:
        assert guard(operands, checker, records) == (0, 0)
    else:
        with pytest.raises(NumericalConvergenceError):
            guard(operands, checker, records)
    assert records[0]["decision"] == ("ACCEPT_EXACT" if accepted else "REJECT_EXACT")
    assert records[0]["relative"] == 0
    assert records[0]["upper_bound"] > witness.TOLERANCE
    assert checker.remaining == witness.MAX_POINTS - 1


def test_imaginary_defect_with_floating_cancellation():
    records = []
    operands = cancelled_candidate(0.25j, phase=1j)
    with pytest.raises(NumericalConvergenceError):
        guard(operands, witness.SweepExactResidual(), records)
    assert records[0]["decision"] == "REJECT_EXACT"
    assert records[0]["relative"] == 0
    assert float(records[0]["precise_relative"]) == pytest.approx(0.25 / np.sqrt(1.0625))


def test_deadline_discards_partial_arithmetic(monkeypatch):
    monkeypatch.setattr(witness, "perf_counter", lambda: 0.0)
    times = iter((0.5, 1.5, 2.0))
    monkeypatch.setattr(exact_residual, "perf_counter", lambda: next(times))
    records = []
    with pytest.raises(NumericalConvergenceError):
        guard(cancelled_candidate(0.0), witness.SweepExactResidual(), records)
    assert records[0]["decision"] == "REJECT_EXACT_UNAVAILABLE"
    assert records[0]["precise_relative"] is None
    assert "deadline" in records[0]["exact_unavailable_reason"]


def test_sweep_budget_and_invalid_operands_fail_closed():
    checker = witness.SweepExactResidual()
    operands = cancelled_candidate(0.0)
    for _ in range(witness.MAX_POINTS):
        assert guard(operands, checker, []) == (0, 0)
    records = []
    with pytest.raises(NumericalConvergenceError):
        guard(operands, checker, records)
    assert records[0]["decision"] == "REJECT_EXACT_UNAVAILABLE"
    assert records[0]["precise_relative"] is None
    assert "budget" in records[0]["exact_unavailable_reason"]
    small = csr_matrix([[1]], dtype=np.complex128)
    with pytest.raises(ValueError, match="Invalid MITC4 exact residual operands"):
        witness.SweepExactResidual()(small, np.ones(1, complex), np.ones(1, complex), witness.TOLERANCE)


def test_fast_accept_and_raw_reject_do_not_use_exact_budget():
    checker = witness.SweepExactResidual()
    matrix = eye(witness.DIMENSION, dtype=np.complex128, format="csr")
    state = np.ones(witness.DIMENSION, dtype=np.complex128)
    records = []
    assert guard((matrix, state, state), checker, records) == (0, 0)
    with pytest.raises(NumericalConvergenceError):
        guard((matrix, state, 1.01 * state), checker, records)
    assert [row["decision"] for row in records] == ["ACCEPT_FAST", "REJECT_RAW"]
    assert checker.remaining == witness.MAX_POINTS
