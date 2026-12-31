"""Software-only solver selection, no solve or assembly."""
import numpy as np
import pytest
from scipy.sparse import csr_matrix

from solveur.core.errors import InputValidationError
from solveur.core.solvers.policy import LinearSolverPolicy


@pytest.mark.parametrize("scale", [1e-300, 1e-16, 1e-13, 1e-10, 1e-6, 1., 1e200])
@pytest.mark.parametrize("flip", [True, False])
@pytest.mark.parametrize("values,method", [
    ([[2, 1], [1, 2]], "cg"),
    ([[1, 2], [2, 1]], "minres"),
    ([[2, 3], [0, 2]], "gmres"),
    ([[2, 1j], [-1j, 2]], "direct"),
])
def test_similarity(scale, flip, values, method):
    matrix = scale * np.array(values)
    if flip:
        matrix = matrix[::-1, ::-1]
    result = LinearSolverPolicy.assess(csr_matrix(matrix), "auto", {"auto_direct_max_dofs": 0})
    assert result.recommended_method == method
    assert result.matrix_real == (method != "direct")
    assert result.matrix_symmetric == (method in {"cg", "minres"})
    assert (result.positive_definite_evidence == "dense_cholesky") == (method == "cg")


@pytest.mark.parametrize("value", [np.inf, np.nan, -np.inf])
def test_invalid_operator(value):
    with pytest.raises(ValueError, match="finite"):
        LinearSolverPolicy.assess(csr_matrix([[value, 0.], [0., 1.]]), "auto", {})


def test_one_triangle_is_not_a_proof():
    for value in (1e-11, 1e-15j):
        op = csr_matrix([[1., value], [0., 1.]])
        assert LinearSolverPolicy.assess(op, "cg", {}).positive_definite_evidence == "not_proven"


def test_empty_and_declared():
    for values in (np.zeros((2, 2)), np.empty((0, 0))):
        assert LinearSolverPolicy.assess(csr_matrix(values), "auto", {}).positive_definite_evidence == "not_proven"
    result = LinearSolverPolicy.assess(csr_matrix(np.eye(3)), "cg", {"assume_spd": True})
    assert result.positive_definite_evidence == "user_declared"


@pytest.mark.parametrize("imag", [1e-13, np.nextafter(0., 1.)])
@pytest.mark.parametrize("declare", [True, False])
def test_any_stored_imaginary_component_requires_complex_route(imag, declare):
    op = csr_matrix(np.diag([1 + 1j * imag, 2]))
    selection = LinearSolverPolicy.assess(op, "auto", {"assume_spd": declare, "auto_direct_max_dofs": 0})
    assert not selection.matrix_real
    assert selection.recommended_method == "direct"
    assert selection.positive_definite_evidence == "not_proven"
    for method in ("cg", "minres"):
        params = {"assume_spd": declare}
        with pytest.raises(InputValidationError):
            LinearSolverPolicy.enforce_method_contract(LinearSolverPolicy.assess(op, method, params), params)


def test_optional_pc_cannot_supply_a_missing_spd_proof():
    parameters = {"backend": "petsc", "preconditioner": "gamg"}
    matrix = csr_matrix([[1., 2.], [0., 1.]])
    for method in ("cg", "minres"):
        with pytest.raises(InputValidationError):
            LinearSolverPolicy.enforce_method_contract(
                LinearSolverPolicy.assess(matrix, method, parameters), parameters
            )
