"""Synthetic spectra only. No FE model or solver run."""
import numpy as np
import pytest
from scipy.sparse import csr_matrix

from solveur.core.analyses.buckling import LinearBucklingSolver
from solveur.core.errors import NumericalConvergenceError


def test_bounded_buckling_spectrum() -> None:
    def solve(values: list[float], maximum: float) -> float:
        n = len(values)
        factor, _, info = LinearBucklingSolver._critical_factor(
            csr_matrix(np.diag(values)), csr_matrix(-np.eye(n)), np.arange(n), n,
            {"maximum_factor": maximum},
        )
        assert float(str(info["lower"])) <= factor <= float(str(info["upper"])) <= maximum
        return factor

    for spectrum in ([3.5], [3.5, 4., 5., 6.], [21.5199859692]):
        with pytest.raises(NumericalConvergenceError, match="could not bracket"):
            solve(spectrum, 20. if spectrum[0] > 20 else 3.)
        assert solve(spectrum, 32.) == pytest.approx(spectrum[0], rel=1.e-4)
    assert solve([3.], 3.) == 3.
    with pytest.raises(NumericalConvergenceError, match="not positive definite"):
        solve([-9., 1., 2., 3.], 3.)
    with pytest.raises(NumericalConvergenceError, match="factor_tolerance"):
        LinearBucklingSolver._critical_factor(
            csr_matrix([[3.5]]), csr_matrix([[-1.]]), np.arange(1), 1,
            {"maximum_factor": 4., "bracket_iterations": 1},
        )
