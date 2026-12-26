"""Synthetic Newton tests for the explicit F36 exact-residual profile."""

import os
from itertools import count
import subprocess
import sys
import textwrap
from time import sleep
from types import SimpleNamespace
from pathlib import Path

import numpy as np
import pytest
from scipy.sparse import csr_matrix

from solveur.core.analyses.geometric_nonlinear import GeometricNonlinearStaticSolver
from solveur.core.analyses.settings import AnalysisSettings
from solveur.core.solvers import exact_real_residual
from solveur.core.errors import InputValidationError, NumericalConvergenceError
from solveur.core.nonlinear.linear_solver import NonlinearLinearSolverAdapter
from solveur.core.nonlinear.robustness import (
    NEWTON_EXACT_MAX_CHECKS_OPTION,
    NEWTON_EXACT_OPTION,
    NEWTON_EXACT_PROFILE_F36,
    NEWTON_EXACT_PROFILE_OPTION,
    NonlinearRobustnessOptions,
)
from solveur.core.router import AnalysisRouter
from solveur.core.solvers import linear
from solveur.core.nonlinear.state import NonlinearState
from solveur.experimental import newton_residual as exact
from solveur.experimental import newton_exact_csr as exact_kernel
from solveur.experimental.eas_residual import bounded_exact_supervisor


def _expire_primary_check(monkeypatch):
    # The production exact check now certifies this cancellation. Expire
    # only its clock to exercise the real bound rejection and Newton child.
    ticks = count(0., exact_real_residual.MAX_SECONDS + 1.)
    monkeypatch.setattr(exact_real_residual, "perf_counter", ticks.__next__)


def _bound_system():
    return csr_matrix([[1e9, -1e9], [0.0, 1.0]]), np.array([0.0, 1.0])


def _f36_options(**kwargs):
    return NonlinearRobustnessOptions(
        exact_residual=True,
        exact_residual_profile=NEWTON_EXACT_PROFILE_F36,
        **kwargs,
    )


def _slow_child(pipe, *args):
    sleep(3)


def _interrupted_child(pipe, *args):
    os._exit(7)


def test_f36_profile_is_explicit_and_product_envelope_is_unchanged():
    assert NonlinearRobustnessOptions.from_parameters({}) is None
    default = NonlinearRobustnessOptions.from_parameters({NEWTON_EXACT_OPTION: True})
    assert default is not None
    assert default.exact_residual_profile == "product"
    assert default.exact_residual_max_checks == 8
    assert exact_kernel.MAX_DIMENSION == 4096
    assert exact_kernel.MAX_TERMS == 300_000
    assert exact_kernel.Limits().seconds == 8.0

    f36 = NonlinearRobustnessOptions.from_parameters(
        {
            NEWTON_EXACT_OPTION: True,
            NEWTON_EXACT_PROFILE_OPTION: NEWTON_EXACT_PROFILE_F36,
            NEWTON_EXACT_MAX_CHECKS_OPTION: 48,
        }
    )
    assert f36 is not None and f36.exact_residual_profile == NEWTON_EXACT_PROFILE_F36
    assert f36.exact_residual_max_checks == 48
    assert f36.to_dict()["exact_residual_profile"] == NEWTON_EXACT_PROFILE_F36

    for bad in (None, True, "F36", "product-f36"):
        with pytest.raises(ValueError, match="profile"):
            NonlinearRobustnessOptions.from_parameters(
                {NEWTON_EXACT_OPTION: True, NEWTON_EXACT_PROFILE_OPTION: bad}
            )
    with pytest.raises(ValueError, match="requires"):
        NonlinearRobustnessOptions.from_parameters({NEWTON_EXACT_PROFILE_OPTION: NEWTON_EXACT_PROFILE_F36})


def test_f36_profile_refuses_other_public_routes():
    model = SimpleNamespace(
        analysis=AnalysisSettings.from_raw(
            {
                "type": "linear_static",
                "parameters": {
                    NEWTON_EXACT_OPTION: True,
                    NEWTON_EXACT_PROFILE_OPTION: NEWTON_EXACT_PROFILE_F36,
                },
            }
        )
    )
    with pytest.raises(InputValidationError, match="requires geometric_nonlinear_static"):
        AnalysisRouter().solve(model)


@pytest.mark.parametrize(
    ("element", "quadrature", "message"),
    [("TET4", "hammer4", "fixed-step TET10"), ("TET10", "degree4", "requires Hammer4")],
)
def test_f36_profile_keeps_fixed_step_tet10_scope(monkeypatch, element, quadrature, message):
    monkeypatch.setattr(GeometricNonlinearStaticSolver, "_validate_scope", lambda *_: None)
    model = SimpleNamespace(
        analysis=SimpleNamespace(
            method="newton_raphson",
            parameters={
                NEWTON_EXACT_OPTION: True,
                NEWTON_EXACT_PROFILE_OPTION: NEWTON_EXACT_PROFILE_F36,
                "tet10_nonlinear_quadrature": quadrature,
            },
        ),
        elements=[SimpleNamespace(type=element)],
        contacts=[],
    )
    with pytest.raises(InputValidationError, match=message):
        GeometricNonlinearStaticSolver().solve(model)


def test_f36_solver_profile_does_not_change_historical_threshold():
    solver = exact.ExactNewtonLinearSolver(profile=NEWTON_EXACT_PROFILE_F36)
    with pytest.raises(ValueError, match="1e-7"):
        solver.solve(
            csr_matrix(np.eye(2)),
            np.ones(2),
            method="direct",
            parameters={"backend": "scipy", "residual_failure_tolerance": 1e-6},
        )


def test_f36_guard_acceptance_skips_exact_check(monkeypatch):
    def unexpected(*args, **kwargs):
        pytest.fail("Exact child must not start after historical acceptance")

    monkeypatch.setattr(exact, "verify_candidate", unexpected)
    options = _f36_options()
    correction, diagnostics = NonlinearLinearSolverAdapter(options).solve(
        csr_matrix(np.eye(2)), np.array([1.0, 2.0])
    )
    np.testing.assert_allclose(correction, [1.0, 2.0])
    report = diagnostics[NEWTON_EXACT_OPTION]
    assert report["historical_decision"] == "ACCEPTED"
    assert report["exact"] == {"status": "NOT_RUN"}
    assert report["correction_authorized"] is True
    assert report["profile"] == NEWTON_EXACT_PROFILE_F36


def test_f36_bound_rejection_exact_pass_uses_spawned_checker(monkeypatch):
    _expire_primary_check(monkeypatch)
    adapter = NonlinearLinearSolverAdapter(_f36_options())
    matrix, rhs = _bound_system()
    correction, diagnostics = adapter.solve(matrix, rhs)
    np.testing.assert_allclose(matrix @ correction, rhs)
    report = diagnostics[NEWTON_EXACT_OPTION]
    assert report["historical_decision"] == "REJECTED_BOUND"
    assert report["historical_diagnostics"]["residual_failure_tolerance"] == 1e-7
    assert report["exact"]["status"] == "PASS"
    assert report["exact"]["profile"] == NEWTON_EXACT_PROFILE_F36
    assert report["correction_authorized"] is True
    assert adapter._exact_solver.checks_used == 1


def test_f36_exact_pass_can_apply_the_synthetic_newton_correction(monkeypatch):
    _expire_primary_check(monkeypatch)
    from solveur.core.nonlinear.iteration import solve_full_newton

    matrix, rhs = _bound_system()

    class Assembly:
        ndof = 2

        def assemble(self, displacement, *, tangent_required=True):
            return matrix @ displacement, matrix if tangent_required else None

    state = NonlinearState(np.zeros(2))
    original_digest = state.digest
    displacement, diagnostics = solve_full_newton(
        Assembly(),
        rhs,
        np.array([], dtype=int),
        increments=1,
        tolerance=1e-8,
        max_iterations=3,
        initial_state=state,
        robustness_options=_f36_options(),
    )
    np.testing.assert_allclose(displacement, [1.0, 1.0])
    assert diagnostics["converged"] is True
    assert state.digest == original_digest


def test_f36_exact_fail_refuses_correction_and_preserves_accepted_state(monkeypatch):
    matrix = csr_matrix(
        [[2.0**53, 1.0, -(2.0**53)], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]]
    )
    rhs = np.array([0.0, 1.0, 1.0])
    monkeypatch.setattr(linear, "spsolve", lambda *_: np.ones(3))

    class Assembly:
        ndof = 3

        def assemble(self, displacement, *, tangent_required=True):
            return matrix @ displacement, matrix if tangent_required else None

    state = NonlinearState(np.zeros(3), material_state={"accepted": [1]})
    digest = state.digest
    accepted = []
    with pytest.raises(NumericalConvergenceError) as failure:
        from solveur.core.nonlinear.iteration import solve_full_newton

        solve_full_newton(
            Assembly(),
            rhs,
            np.array([], dtype=int),
            increments=1,
            tolerance=1e-8,
            max_iterations=2,
            initial_state=state,
            robustness_options=_f36_options(),
            accepted_state_callback=lambda step, snapshot: accepted.append(step),
        )

    report = failure.value.diagnostics[NEWTON_EXACT_OPTION]
    assert report["historical_decision"] == "REJECTED_BOUND"
    assert report["exact"]["status"] == "FAIL"
    assert report["correction_authorized"] is False
    assert accepted == []
    assert state.digest == digest
    np.testing.assert_array_equal(state.displacement, np.zeros(3))


@pytest.mark.parametrize(
    "reason",
    ["TIMEOUT", "CHILD_EXIT_NONZERO", "INVALID_EXACT_RESULT", "PSUTIL_UNAVAILABLE", "MONITOR_ERROR"],
)
def test_f36_inconclusive_result_never_updates_newton_state(monkeypatch, reason):
    _expire_primary_check(monkeypatch)
    from solveur.core.nonlinear.iteration import solve_full_newton

    matrix, rhs = _bound_system()

    class Assembly:
        ndof = 2

        def assemble(self, displacement, *, tangent_required=True):
            return matrix @ displacement, matrix if tangent_required else None

    monkeypatch.setattr(
        exact,
        "verify_candidate",
        lambda *args, **kwargs: {"status": "INCONCLUSIVE", "reason": reason},
    )
    state = NonlinearState(np.zeros(2), material_state={"accepted": "stable"})
    digest = state.digest
    accepted_steps = []
    with pytest.raises(NumericalConvergenceError) as failure:
        solve_full_newton(
            Assembly(),
            rhs,
            np.array([], dtype=int),
            increments=1,
            tolerance=1e-8,
            max_iterations=2,
            initial_state=state,
            robustness_options=_f36_options(),
            accepted_state_callback=lambda step, snapshot: accepted_steps.append(step),
        )
    report = failure.value.diagnostics[NEWTON_EXACT_OPTION]
    assert report["historical_decision"] == "REJECTED_BOUND"
    assert report["exact"] == {"status": "INCONCLUSIVE", "reason": reason}
    assert report["correction_authorized"] is False
    assert accepted_steps == []
    assert state.digest == digest


def test_f36_raw_guard_rejection_is_ineligible_and_skips_exact(monkeypatch):
    monkeypatch.setattr(linear, "spsolve", lambda *_: np.zeros(2))
    monkeypatch.setattr(
        exact,
        "verify_candidate",
        lambda *args, **kwargs: pytest.fail("Raw rejection must not call exact check"),
    )
    with pytest.raises(NumericalConvergenceError) as failure:
        NonlinearLinearSolverAdapter(_f36_options()).solve(
            csr_matrix(np.eye(2)), np.array([1.0, 0.0])
        )
    report = failure.value.diagnostics[NEWTON_EXACT_OPTION]
    assert report["historical_decision"] == "REJECTED"
    assert report["exact"]["status"] == "NOT_RUN"
    assert report["exact"]["reason"] == "INELIGIBLE_GUARD_REJECTION"
    assert report["correction_authorized"] is False


def test_f36_budget_is_shared_and_exhaustion_preserves_prior_acceptance(monkeypatch):
    _expire_primary_check(monkeypatch)
    matrix, rhs = _bound_system()
    calls = []

    def exact_pass(*args, **kwargs):
        calls.append(kwargs.get("profile"))
        return {"status": "PASS", "identity": "synthetic"}

    monkeypatch.setattr(exact, "verify_candidate", exact_pass)
    adapter = NonlinearLinearSolverAdapter(_f36_options(exact_residual_max_checks=1))
    adapter.solve(matrix, rhs)
    with pytest.raises(NumericalConvergenceError) as failure:
        adapter.solve(matrix, rhs)
    assert calls == [NEWTON_EXACT_PROFILE_F36]
    report = failure.value.diagnostics[NEWTON_EXACT_OPTION]
    assert report["historical_decision"] == "REJECTED_BOUND"
    assert report["profile"] == NEWTON_EXACT_PROFILE_F36
    assert report["exact"]["status"] == "INCONCLUSIVE"
    assert report["exact"]["reason"] == "CHECK_BUDGET_EXHAUSTED"
    assert report["correction_authorized"] is False
    assert adapter._exact_solver.checks_used == 1


def test_f36_timeout_and_interrupted_child_are_inconclusive(monkeypatch):
    matrix, rhs = _bound_system()
    monkeypatch.setattr(exact, "F36_TIMEOUT", 0.1)
    monkeypatch.setattr(exact, "_worker", _slow_child)
    timed_out = exact.verify_candidate(matrix, rhs, np.ones(2), profile=NEWTON_EXACT_PROFILE_F36)
    assert timed_out["status"] == "INCONCLUSIVE" and timed_out["reason"] == "TIMEOUT"

    monkeypatch.setattr(exact, "F36_TIMEOUT", 5.0)
    monkeypatch.setattr(exact, "_worker", _interrupted_child)
    interrupted = exact.verify_candidate(matrix, rhs, np.ones(2), profile=NEWTON_EXACT_PROFILE_F36)
    assert interrupted["status"] == "INCONCLUSIVE"
    assert interrupted["reason"] == "CHILD_EXIT_NONZERO"


def test_f36_altered_reply_and_monitor_failure_are_inconclusive(monkeypatch):
    matrix, rhs = _bound_system()

    def altered(*args, **kwargs):
        return (
            {
                "identity": "wrong",
                "normalization": exact.NORMALIZATION,
                "profile": NEWTON_EXACT_PROFILE_F36,
                "status": "PASS",
                "threshold_hex": exact.THRESHOLD.hex(),
                "dimension": 2,
                "stored_terms": matrix.nnz,
                "relative_squared_hex": ["0x0", "0x1"],
            },
            {"reason": "CHILD_EXIT", "child_exitcode": 0},
        )

    monkeypatch.setattr(exact, "_spawn_monitored", altered)
    altered_reply = exact.verify_candidate(matrix, rhs, np.ones(2), profile=NEWTON_EXACT_PROFILE_F36)
    assert altered_reply["status"] == "INCONCLUSIVE"
    assert altered_reply["reason"] == "RESPONSE_IDENTITY_OR_NORMALIZATION"

    monkeypatch.setattr(
        exact,
        "_spawn_monitored",
        lambda *args, **kwargs: (None, {"reason": "MONITOR_ERROR", "child_exitcode": None}),
    )
    monitor_failure = exact.verify_candidate(matrix, rhs, np.ones(2), profile=NEWTON_EXACT_PROFILE_F36)
    assert monitor_failure["status"] == "INCONCLUSIVE"
    assert monitor_failure["reason"] == "MONITOR_ERROR"


def test_f36_profile_fails_closed_when_psutil_is_unavailable(monkeypatch):
    matrix, rhs = _bound_system()
    monkeypatch.setattr(bounded_exact_supervisor, "psutil", None)
    result = exact.verify_candidate(matrix, rhs, np.ones(2), profile=NEWTON_EXACT_PROFILE_F36)
    assert result["status"] == "INCONCLUSIVE"
    assert result["reason"] == "PSUTIL_UNAVAILABLE"


def test_f36_profile_imports_and_fails_closed_without_psutil_package():
    script = textwrap.dedent(
        """
        import importlib.abc
        import sys

        class BlockPsutil(importlib.abc.MetaPathFinder):
            def find_spec(self, fullname, path=None, target=None):
                if fullname == "psutil":
                    raise ModuleNotFoundError("psutil blocked by test")
                return None

        sys.modules.pop("psutil", None)
        sys.meta_path.insert(0, BlockPsutil())

        import numpy as np
        from scipy.sparse import csr_matrix
        from solveur.experimental.newton_residual import F36_PROFILE, verify_candidate

        matrix = csr_matrix([[1.0]])
        result = verify_candidate(matrix, np.zeros(1), np.ones(1), profile=F36_PROFILE)
        assert result["status"] == "INCONCLUSIVE", result
        assert result["reason"] == "PSUTIL_UNAVAILABLE", result
        """
    )
    repo_root = Path(__file__).resolve().parents[2]
    env = os.environ.copy()
    source_path = str(repo_root / "src")
    env["PYTHONPATH"] = source_path + os.pathsep + env.get("PYTHONPATH", "")
    result = subprocess.run(
        [sys.executable, "-c", script],
        cwd=repo_root,
        env=env,
        capture_output=True,
        text=True,
        timeout=15,
        check=False,
    )
    assert result.returncode == 0, f"stdout={result.stdout}\nstderr={result.stderr}"


def test_f36_caps_are_named_and_do_not_change_product_checker():
    limits = exact_kernel.F36ExperimentalLimits()
    assert (limits.dimension, limits.terms, limits.row_terms, limits.seconds) == (12_000, 1_000_000, 512, 30.0)
    tiny = (np.array([1.0]), np.array([0], dtype=np.int32), np.array([0, 1], dtype=np.int32),
            np.array([1.0]), np.array([1.0]))
    invalid = exact_kernel.check_f36_experimental_residual(
        *tiny, limits=exact_kernel.F36ExperimentalLimits(dimension=12_001)
    )
    assert invalid == {"status": "INCONCLUSIVE", "reason": "INVALID_LIMITS"}

    product_matrix = csr_matrix((4097, 4097), dtype=float)
    product = exact.verify_candidate(
        product_matrix, np.zeros(4097), np.zeros(4097), profile="product"
    )
    assert product == {"status": "INCONCLUSIVE", "reason": "INPUT_LIMIT_OR_TYPE"}


def test_f36_row_terms_hard_cap_refuses_before_spawn(monkeypatch):
    monkeypatch.setattr(
        exact,
        "_spawn_monitored",
        lambda *args, **kwargs: pytest.fail("Out-of-envelope rows must be rejected before spawn"),
    )
    matrix = csr_matrix(
        (np.ones(513), np.zeros(513, dtype=np.int32), np.array([0, 513], dtype=np.int32)),
        shape=(1, 1),
    )
    result = exact.verify_candidate(
        matrix, np.zeros(1), np.ones(1), profile=NEWTON_EXACT_PROFILE_F36
    )
    assert result == {"status": "INCONCLUSIVE", "reason": "ROW_TERMS_LIMIT"}


def test_f36_one_million_term_synthetic_stress_returns_exact_fail():
    n = 12_000
    terms = 1_000_000
    counts = np.full(n, terms // n, dtype=np.int32)
    counts[: terms % n] += 1
    indptr = np.empty(n + 1, dtype=np.int32)
    indptr[0] = 0
    np.cumsum(counts, out=indptr[1:])
    matrix = csr_matrix(
        (np.ones(terms), np.zeros(terms, dtype=np.int32), indptr), shape=(n, n)
    )
    assert matrix.nnz == terms and not matrix.has_canonical_format
    assert np.max(np.diff(matrix.indptr)) <= 512

    result = exact.verify_candidate(
        matrix,
        np.zeros(n),
        np.ones(n),
        profile=NEWTON_EXACT_PROFILE_F36,
    )
    assert result["status"] == "FAIL"
    assert result["profile"] == NEWTON_EXACT_PROFILE_F36
    assert result["monitor"]["reason"] == "CHILD_EXIT"
