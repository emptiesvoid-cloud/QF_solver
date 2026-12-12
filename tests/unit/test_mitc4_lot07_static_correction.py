"""Algebraic regressions for the thin-plate correction, without assembly."""

from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest
from scipy.sparse import eye

from solveur.compatibility import preflight_model
from solveur.core.errors import NumericalConvergenceError
from solveur.core.solvers import mitc4_static_lot07 as witness
from solveur.core.solvers.linear import LinearSystemSolver
from solveur.io.json_reader import JsonModelReader
from solveur.verification.traceability import model_traceability_summary


@pytest.mark.parametrize("defect, ineffective", [(4e-8, False), (1e-9, False), (4e-8, True)])
def test_one_correction_uses_free_infinity_norm(monkeypatch, defect, ineffective):
    matrix = eye(100, format="csr")
    rhs = np.ones(100)
    initial = rhs.copy()
    initial[0] += defect
    solver = LinearSystemSolver()
    _, info = solver.solve(matrix, rhs, method="direct")
    norm, ratio = solver._validated_residual_metrics(matrix, rhs, initial, "direct", {})
    info = replace(info, residual_norm=norm, relative_residual_norm=ratio, residual_history=[norm])
    assert info.relative_residual_norm < 1e-7
    reduction = SimpleNamespace(matrix=matrix, rhs=rhs, expand=lambda x: x.copy())
    solve = solver.solve
    calls = []

    def correction(*args, **kwargs):
        calls.append(args[1])
        if ineffective:
            return np.zeros_like(rhs), info
        return solve(*args, **kwargs)

    monkeypatch.setattr(solver, "solve", correction)
    if ineffective:
        with pytest.raises(NumericalConvergenceError, match="after one correction") as caught:
            witness._correct(matrix, rhs, reduction, initial, info, solver, {})
        assert len(calls) == caught.value.diagnostics[witness.DIAGNOSTIC]["corrections"] == 1
        assert caught.value.diagnostics[witness.DIAGNOSTIC]["final"]["exact"] > witness.LIMIT
    else:
        result, final_info, summary = witness._correct(matrix, rhs, reduction, initial, info, solver, {})
        assert len(calls) == summary["corrections"] == int(defect > witness.LIMIT)
        assert final_info.direct_refinement_iterations == len(calls)
        assert witness._measure(matrix, rhs, result) == summary["final"]
        assert summary["final"]["pass"]


def test_scope_is_complete_loaded_model():
    models = (
        Path(__file__).resolve().parents[2]
        / "qualification/studies/mitc4_static_030_sinus_t20_lot07/fixtures/inputs"
    )
    reader = JsonModelReader()
    exact = reader.read(models / "plate2mm_40x32/model.json")
    assert witness.applies(exact)
    assert not witness.applies(reader.read(models / "plate20mm_40x32/model.json"))
    assert not witness.applies(reader.read(models / "plate2mm_20x16/model.json"))
    exact.nodes[100, 0] += 1e-9
    assert not witness.applies(exact)


def test_qualified_scope_for_lot07_thin_plate():
    models = (
        Path(__file__).resolve().parents[2]
        / "qualification/studies/mitc4_static_030_sinus_t20_lot07/fixtures/inputs"
    )
    reader = JsonModelReader()
    exact = reader.read(models / "plate2mm_40x32/model.json")
    scope = "MITC4-STATIC-SINUS-030-T2-LOT07-40x32"
    preflight = preflight_model(exact)
    assert preflight.status == "SUPPORTED_ROUTE"
    assert preflight.qualified_scope == scope
    assert model_traceability_summary(exact) == {
        "status": "PASS",
        "scope": scope,
        "scope_status": "QUALIFIED_BOUNDED",
    }

    exact.analysis.parameters["backend"] = "scipy"
    assert preflight_model(exact).qualified_scope is None
    assert not witness.applies(exact)
    thick = reader.read(models / "plate20mm_40x32/model.json")
    assert preflight_model(thick).qualified_scope == "MITC4-STATIC-SINUS-030-T20-LOT07-40x32"
