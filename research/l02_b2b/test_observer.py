"""Synthetic I/O handshake. No model or global analysis."""

import sys
from pathlib import Path
from unittest.mock import patch
from types import SimpleNamespace
import numpy as np
from scipy import sparse
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_native import observe
from solveur.core.constraints import ConstraintReduction
from solveur.core.audit import SolverAudit

HERE = Path(__file__).resolve().parent


def test_observer_round_trip():
    from solveur.post.stress import StressPostProcessor

    original = ConstraintReduction.from_system.__func__
    k = sparse.eye(3, format="csr")
    f = np.array([0.0, 2.0, 3.0])
    obj = SimpleNamespace(matrix=k, rhs=f, independent=np.arange(3), transform=k, offset=f * 0)
    store = {}
    with (
        patch.object(StressPostProcessor, "nodal_results", return_value=[{"node": 0}]),
        patch.object(ConstraintReduction, "from_system", return_value=obj) as reduction,
        patch.object(SolverAudit, "from_state", return_value="audit") as audit,
    ):
        with observe(store):
            assert StressPostProcessor.nodal_results(None, [{"element": 0}]) == [{"node": 0}]
            assert store["post"][0]["before"] == store["post"][0]["after"]
            assert ConstraintReduction.from_system(None, k, f, [], np.array([], dtype=int)) is obj
            assert SolverAudit.from_state(vectors={"loads": f}) == "audit"
            audit.side_effect = ValueError("unchanged")
            with pytest.raises(ValueError, match="unchanged"):
                SolverAudit.from_state(vectors={"loads": f})
        assert reduction.call_count == 1 and audit.call_count == 2
    assert ConstraintReduction.from_system.__func__ is original
    assert store["K"] is not k and (store["K"] != k).nnz == 0
    assert store["vectors"]["loads"] is not f and np.array_equal(store["vectors"]["loads"], f)
