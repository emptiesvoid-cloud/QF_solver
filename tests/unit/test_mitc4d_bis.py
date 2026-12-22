"""A2 BIS. Fixed arrays only, with no factorization and no solve."""

import json
from pathlib import Path
from types import SimpleNamespace

import numpy as np
from scipy import sparse

from solveur.experimental.shells import results
from solveur.experimental.shells.assembly import EvidenceStore
from solveur.experimental.shells.catalog import resolve_selection
from solveur.experimental.shells.contracts import Scope
from solveur.experimental.shells.mitc4d import work
from solveur.experimental.shells.mitc4d.geometry import DomainError


def test_signed_underflow_and_exact_zero_have_different_cells():
    def check(n, shift, x):
        work._check_rounding(np.array([n], dtype=object), 1 << shift, np.array([x]))

    check(0, 0, 0.0)
    with np.testing.assert_raises_regex(DomainError, "WORK_ZERO_SIGN"):
        check(0, 0, -0.0)
    for sign in (-1, 1):
        check(sign, 1076, sign * 0.0)
        check(sign, 1075, sign * 0.0)
        with np.testing.assert_raises_regex(DomainError, "WORK_ZERO_SIGN"):
            check(sign, 1075, -sign * 0.0)
        with np.testing.assert_raises_regex(DomainError, "WORK_LOW_ROUNDING"):
            check(3 * sign, 1076, sign * 0.0)


def test_archived_drill_signed_tail_erasure_is_refused():
    data = json.loads(Path(__file__).with_name("mitc4d_work_47.json").read_bytes())
    rows = np.array(data["rows"]).reshape(4, 24, 1)
    weights = np.array(data["weights"])
    law = np.array([[data["law"]]])
    high = np.array(data["high"]).reshape(24, 24)
    q = np.array(data["q"])
    low = work.low_coefficients(rows, law, weights, high)
    assert work.evaluate(rows, law, weights, high, low, q, data["direct"])["diagnostic"] == "WITHIN"
    for pair, zero in [((4, 5), -0.0), ((22, 10), 0.0)]:
        altered = low.copy()
        assert altered[pair] != 0 and np.signbit(altered[pair]) == np.signbit(zero)
        altered[pair] = zero
        with np.testing.assert_raises_regex(DomainError, "WORK_LOW_ROUNDING"):
            work.evaluate(rows, law, weights, high, altered, q, data["direct"])


def test_resealed_binary_factors_cannot_rely_on_a_valid_summary():
    selection = resolve_selection({"formulation": "QF-MITC4D", "stabilization": "D"})
    store = EvidenceStore(Scope(selection, "0" * 64, "test", "test", "test"))
    identity = sparse.eye(2, format="csc")
    perm = np.arange(2, dtype="<i4")
    matrix = store.matrix("engine/B", identity, "1")
    rhs = store.array("engine/b", np.ones(2), "sqrt(J)")
    assembly = SimpleNamespace(plate=None, store=store, raw=matrix, stored=matrix, load=rhs)
    scale = store.array("scaling", np.ones(2), "1")
    reduction = SimpleNamespace(assembly=assembly, decimal=False, order=(0, 1), kr=matrix, fr=rhs, scale=scale)
    options = dict(
        DiagPivotThresh=0.0, ColPerm="NATURAL", PanelSize=None, Relax=None,
        Equil=False, SymmetricMode=True, IterRefine="NOREFINE",
    )
    evaluation = store.record("engine/quality", dict(
        factor_defect=0.0, structure_defect=0.0, pivot_min=1.0, pivot_max=1.0,
        half_band=0, scaled_condition_lower=1.0, scaled_condition_upper=2.0,
    ))
    trace = SimpleNamespace(
        raw=matrix, stored=matrix, load=rhs, reduced=matrix, reduced_load=rhs, scaling=scale,
        engine_matrix=matrix, engine_rhs=rhs, raw_solution=store.array("engine/z", np.ones(2), "sqrt(J)"),
        engine_options=store.record("engine/options", dict(
            engine="scipy._superlu.gstrf", version="fixture", options=options, ilu=False,
            n=2, nnz=2, transpose="N", nrhs=1,
        )),
    )
    solution = SimpleNamespace(reduction=reduction, trace=trace)
    checks = [
        evaluation, store.matrix("engine/L", identity, "1"), store.matrix("engine/U", identity, "1"),
        store.array("engine/perm_r", perm, "index"), store.array("engine/perm_c", perm, "index"),
        store.array("engine/pivots", np.ones(2), "1"),
    ]
    trace.factor_checks = tuple(checks)
    assert results._factor_check(solution).decision == "PASS"
    for index, replacement, reason in (
        (1, store.matrix("engine/L", sparse.csc_matrix([[1.0, 0.0], [0.125, 1.0]]), "1"), "SuperLU factors"),
        (2, store.matrix("engine/U", 1.125 * identity, "1"), "pivot disagreement"),
        (3, store.array("engine/perm_r", perm[::-1], "index"), "Hidden factor permutation"),
        (4, store.array("engine/perm_c", perm[::-1], "index"), "Hidden factor permutation"),
        (5, store.array("engine/pivots", np.array([-1.0, 1.0]), "1"), "pivot disagreement"),
    ):
        changed = checks.copy()
        changed[index] = replacement
        trace.factor_checks = tuple(changed)
        with np.testing.assert_raises_regex(ValueError, reason):
            results._factor_check(solution)
