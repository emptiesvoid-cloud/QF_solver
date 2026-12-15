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

    from solveur.core.assembly.assembler import GlobalAssembler
    from solveur.elements.shell.mitc3 import Mitc3ShellElement
    from solveur.elements.shell.mitc4.element import MITC4Element
    from solveur.elements.shell.mitc4.material import ShellMaterial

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
            # Single local kernels only, synthetic coordinates, no global assembly.
            material = ShellMaterial(E=2.0e11, nu=0.22, t=0.008)
            for shell in [Mitc3ShellElement(material), MITC4Element(material)]:
                n = 3 if isinstance(shell, Mitc3ShellElement) else 4
                entry = SimpleNamespace(
                    global_dofs=np.arange(6 * n),
                    coordinates=np.array([[0.0, 0.0, 0.0], [0.02, 0.0, 0.0], [0.02, 0.01, 0.0004], [0.0, 0.01, 0.0]])[
                        :n
                    ],
                )
                expected = shell.stiffness(entry.coordinates)
                k0 = GlobalAssembler()._element_stiffness(shell, entry)
                obs = store["elements"][-1]
                assert np.array_equal(expected, k0) and np.array_equal(k0, obs["Ke"])
                assert all(obs[z].shape == (6 * n, 6 * n) for z in ("membrane", "bending", "shear", "drilling"))
                if n == 3:
                    assert obs["recovery"].shape == (20, 18) and obs["expanded"].shape == (20, 20)
            assert ConstraintReduction.from_system(None, k, f, [], np.array([], dtype=int)) is obj
            assert SolverAudit.from_state(vectors={"loads": f}) == "audit"
            audit.side_effect = ValueError("unchanged")
            with pytest.raises(ValueError, match="unchanged"):
                SolverAudit.from_state(vectors={"loads": f})
        assert reduction.call_count == 1 and audit.call_count == 2
    assert ConstraintReduction.from_system.__func__ is original
    assert store["K"] is not k and (store["K"] != k).nnz == 0
    assert store["vectors"]["loads"] is not f and np.array_equal(store["vectors"]["loads"], f)
