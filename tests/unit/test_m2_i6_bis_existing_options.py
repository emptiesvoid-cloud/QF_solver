"""Existing opt-in routes are traced only to a pre-assembly boundary."""
from pathlib import Path

import pytest
import qf_solver as qf


class ReachedValidation(Exception):
    pass


def test_eas_exact_acceptance_selects_existing_adapter_before_assembly(monkeypatch):
    from solveur.core.solvers.static import LinearStaticSolver
    from solveur.experimental.eas_residual import experimental_acceptance

    root = Path(__file__).resolve().parents[2]
    model = qf.load_model(root / "examples/hex8_eas_inspect.json")
    model.analysis.parameters["experimental_eas_exact_residual_acceptance"] = True
    events = []
    monkeypatch.setattr(experimental_acceptance, "ExperimentalExactLinearSolver", lambda: events.append("adapter") or object())
    solver = LinearStaticSolver()
    monkeypatch.setattr(solver.validator, "validate", lambda *a: (_ for _ in ()).throw(ReachedValidation()))
    monkeypatch.setattr(solver.assembler, "assemble_stiffness", lambda *a, **k: pytest.fail("assembly entered"))
    with pytest.raises(ReachedValidation):
        solver.solve(model)
    assert events == ["adapter"]
    model.analysis.parameters["experimental_eas_exact_residual_diagnostic"] = True
    with pytest.raises(ValueError, match="Select only one"):
        solver.solve(model)


def test_newton_exact_profiles_remain_explicit_and_bounded():
    from solveur.core.nonlinear.robustness import NonlinearRobustnessOptions

    key = "experimental_newton_exact_residual"
    profile = "experimental_newton_exact_residual_profile"
    budget = "experimental_newton_exact_residual_max_checks"
    assert NonlinearRobustnessOptions.from_parameters({}) is None
    options = NonlinearRobustnessOptions.from_parameters({key: True, profile: "f36_hammer4", budget: 48})
    assert options.exact_residual and options.exact_residual_profile == "f36_hammer4"
    for bad in ({key: 1}, {profile: "f36_hammer4"}, {key: True, budget: 49}, {key: True, profile: "unknown"}):
        with pytest.raises(ValueError):
            NonlinearRobustnessOptions.from_parameters(bad)
