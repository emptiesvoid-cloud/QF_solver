"""Checks for strict acceptance and bounded HEX20 refinement."""
from types import SimpleNamespace

import numpy as np
import pytest
from scipy import sparse as sp

from solveur.core.errors import NumericalConvergenceError
from solveur.core.solvers import hex20_refinement as refinement
from solveur.core.solvers import exact_real_residual
from solveur.core.solvers.linear import LinearSolveInfo, LinearSystemSolver

PARAMETERS = {"residual_failure_tolerance": 1e-8}


def test_residual_below_contractual_limit():
    _, relative = LinearSystemSolver._validated_residual_metrics(
        sp.eye(2, format="csr"), np.ones(2), np.full(2, 1 + 5e-9), "direct", PARAMETERS
    )
    assert 0 < relative <= 1e-8


def test_residual_above_contractual_limit_is_rejected():
    with pytest.raises(NumericalConvergenceError):
        LinearSystemSolver._validated_residual_metrics(
            sp.eye(2, format="csr"), np.ones(2), np.full(2, 1 + 2e-8), "direct", PARAMETERS
        )


def test_unavailable_exact_evaluation_does_not_pass(monkeypatch):
    def unavailable(*args):
        raise TimeoutError("bounded exact evaluation unavailable")
    monkeypatch.setattr(exact_real_residual, "real_residual_metrics", unavailable)
    matrix = sp.csr_matrix([[1e16, 1., -1e16], [0., 1., 0.], [0., 0., 1.]])
    with pytest.raises(NumericalConvergenceError):
        LinearSystemSolver._validated_residual_metrics(matrix, np.ones(3), np.ones(3), "direct", PARAMETERS)


def setup_refinement(monkeypatch, action, increment=.1):
    calls = []
    def solve(matrix, rhs, **kwargs):
        calls.append(kwargs)
        return np.array([increment]), LinearSolveInfo("direct", 1, 0., True)
    monkeypatch.setattr(refinement, "quadrature_forces", action)
    model = SimpleNamespace(analysis=SimpleNamespace(parameters=PARAMETERS.copy()))
    reduction = SimpleNamespace(independent=np.array([0]), matrix=sp.eye(1, format="csr"), rhs=np.ones(1))
    result = refinement.refine(model, object(), reduction, np.ones(1), np.ones(1),
                               SimpleNamespace(solve=solve), LinearSolveInfo("direct", 1, 0., True))
    return result, calls, model


def test_no_improvement_does_not_accept_step(monkeypatch):
    def action(model, plan, u, loads):
        return np.ones(1), np.array([1. + abs(float(u[0]) - 1.)])
    (u, _, _, _, stats), calls, model = setup_refinement(monkeypatch, action, increment=1e-10)
    np.testing.assert_array_equal(u, np.ones(1))
    assert stats["corrections_applied"] == 0 and stats["line_search_trials"] == 5
    assert calls[0]["parameters"]["_exact_direct_refinement"] is True
    assert model.analysis.parameters == PARAMETERS


def test_quadrature_improvement_cannot_override_csr_gate(monkeypatch):
    def action(model, plan, u, loads):
        return np.ones(1), np.array([max(0., 1. - 10. * (float(u[0]) - 1.))])
    (u, _, _, _, stats), _, _ = setup_refinement(monkeypatch, action)
    np.testing.assert_array_equal(u, np.ones(1))
    assert stats["corrections_applied"] == 0 and stats["line_search_trials"] == 5


def test_nonfinite_quadrature_is_rejected(monkeypatch):
    def action(model, plan, u, loads):
        return np.ones(1), np.array([1. if u[0] == 1. else float("nan")])
    with pytest.raises(NumericalConvergenceError, match="Non-finite"):
        setup_refinement(monkeypatch, action, increment=1e-10)


def test_failed_auxiliary_solve_is_not_accepted(monkeypatch):
    monkeypatch.setattr(refinement, "quadrature_forces", lambda *args: (np.ones(1), np.ones(1)))
    model = SimpleNamespace(analysis=SimpleNamespace(parameters=PARAMETERS.copy()))
    reduction = SimpleNamespace(independent=np.array([0]), matrix=sp.eye(1, format="csr"), rhs=np.ones(1))
    solver = SimpleNamespace(solve=lambda *args, **kwargs: (np.zeros(1), LinearSolveInfo("direct", 1, 1., False)))
    with pytest.raises(NumericalConvergenceError, match="did not converge"):
        refinement.refine(model, object(), reduction, np.ones(1), np.ones(1),
                          solver, LinearSolveInfo("direct", 1, 0., True))
