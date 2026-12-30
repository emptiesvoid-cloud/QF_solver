"""Targeted G0.1 FEM exploration. Run only under an approved FEM manifest."""

import math

import numpy as np
import pytest

from solveur.core.analyses.harmonic import HarmonicResponseSolver
from solveur.core.analyses.reduced_harmonic import ReducedHarmonicResponseSolver
from solveur.core.errors import InputValidationError
from solveur.core.model import FiniteElementModel

_FREQUENCIES = [0.0, 5.4, 8.0]
_MASS = 1.0 / 6.0
_STIFFNESS = 200.0
_ZETA = 0.1
_C = 2.0 * _ZETA * math.sqrt(_STIFFNESS * _MASS)
_ALPHA = _C / _MASS


def _tet4(method, damping, *, multimode=False):
    parameters = {
        "type": "harmonic_response",
        "method": method,
        "frequencies_hz": _FREQUENCIES,
        **damping,
    }
    if method == "modal_superposition":
        parameters.update(modal_mode_count=3 if multimode else 1,
                          modal_extraction_method="dense", modal_dense_limit=64)
    fixed = [{"node": node, "dofs": ["UX", "UY", "UZ"]} for node in (0, 2, 3)]
    if not multimode:
        fixed.append({"node": 1, "dofs": ["UY", "UZ"]})
    loads = [{"node": 1, "dof": "UX", "value": 1.0}]
    if multimode:
        loads.extend([{"node": 1, "dof": "UY", "value": -0.5},
                      {"node": 1, "dof": "UZ", "value": 0.25}])
    return FiniteElementModel.from_raw(
        analysis=parameters,
        nodes=[[0, 0, 0], [1, 0, 0], [0, 1, 0], [0, 0, 1]],
        elements=[{"type": "TET4", "nodes": [0, 1, 2, 3], "material": "mat"}],
        materials={"mat": {"type": "isotropic_3d", "E": 1000.0, "nu": 0.25, "density": 10.0}},
        fixed_dofs=fixed, loads=loads,
    )


def _check_sdof(result, dofs, coefficient=_C):
    index = dofs.index(1, "UX")
    np.testing.assert_array_equal(result.frequencies_hz, _FREQUENCIES)
    for frequency, response in zip(result.frequencies_hz, result.responses):
        omega = 2.0 * math.pi * frequency
        expected = 1.0 / (_STIFFNESS - _MASS * omega**2 + 1j * omega * coefficient)
        actual = response[index]
        assert actual.real == pytest.approx(expected.real, rel=1e-10, abs=1e-14)
        assert actual.imag == pytest.approx(expected.imag, rel=1e-10, abs=1e-14)
        assert abs(actual) == pytest.approx(abs(expected), rel=1e-10, abs=1e-14)
        assert np.angle(actual / expected) == pytest.approx(0.0, abs=1e-10)
        # Input power and dissipated power are derived separately from the result.
        input_power = 0.5 * (1.0 * np.conj(1j * omega * actual)).real
        dissipated = 0.5 * coefficient * omega**2 * abs(actual)**2
        expected_power = 0.5 * coefficient * omega**2 * abs(expected)**2
        assert input_power == pytest.approx(expected_power, rel=1e-10, abs=1e-14)
        assert dissipated == pytest.approx(expected_power, rel=1e-10, abs=1e-14)


@pytest.mark.parametrize("damping", [{}, {"rayleigh_alpha": 0.0, "rayleigh_beta": 0.0}])
def test_direct_undamped_tet4(damping):
    result = HarmonicResponseSolver().solve(_tet4("harmonic_direct", damping))
    assert result.solver["rayleigh_alpha"] == result.solver["rayleigh_beta"] == 0.0
    _check_sdof(result, result.dofs, coefficient=0.0)


def test_direct_rayleigh_tet4():
    model = _tet4("direct_frequency", {"rayleigh_alpha": _ALPHA, "rayleigh_beta": 0.0})
    result = HarmonicResponseSolver().solve(model)
    assert result.solver["rayleigh_alpha"] == pytest.approx(_ALPHA)
    _check_sdof(result, result.dofs)


def test_reduced_rayleigh_tet4():
    model = _tet4("modal_superposition", {"rayleigh_alpha": _ALPHA, "rayleigh_beta": 0.0})
    result = ReducedHarmonicResponseSolver().solve(model)
    assert result.solver["damping"]["physical_rayleigh_coefficients"]["alpha_s_inv"] == pytest.approx(_ALPHA)
    _check_sdof(result, model.dof_manager())


def test_reduced_prescribed_tet4():
    model = _tet4("modal_superposition", {
        "reduced_damping_model": "prescribed_modal", "modal_damping_ratios": _ZETA,
    })
    result = ReducedHarmonicResponseSolver().solve(model)
    assert result.solver["damping"]["source"] == "PRESCRIBED_MODAL_REDUCED_MODEL"
    _check_sdof(result, model.dof_manager())


def test_multimode_full_basis_tet4():
    # The two shear modes form a degenerate cluster. A full basis preserves it.
    model = _tet4("modal_superposition", {"rayleigh_alpha": _ALPHA, "rayleigh_beta": 0.0}, multimode=True)
    result = ReducedHarmonicResponseSolver().solve(model)
    dofs = model.dof_manager()
    for frequency, response in zip(result.frequencies_hz, result.responses):
        omega = 2.0 * math.pi * frequency
        for direction, stiffness, force in (("UX", 200.0, 1.0), ("UY", 400.0 / 6.0, -0.5),
                                            ("UZ", 400.0 / 6.0, 0.25)):
            expected = force / (stiffness - _MASS * omega**2 + 1j * omega * _C)
            assert response[dofs.index(1, direction)] == pytest.approx(expected, rel=1e-10, abs=1e-14)


def test_direct_prescribed_historical_rejected_before_assembly(monkeypatch):
    # Doty first_attempt/cases/direct_prescribed__runtime_Python_settings.json
    # Mutate the valid model to check the solve entry point independently of input validation.
    model = _tet4("direct_frequency", {})
    model.analysis.parameters.update(
        reduced_damping_model="prescribed_modal", modal_damping_ratios=0.1,
    )
    solver = HarmonicResponseSolver()

    def unexpected_preparation(*args, **kwargs):
        raise AssertionError("Incompatible damping reached mesh validation or assembly")

    monkeypatch.setattr(solver.validator, "validate", unexpected_preparation)
    monkeypatch.setattr(solver.assembler, "assemble_stiffness_and_mass", unexpected_preparation)
    with pytest.raises(InputValidationError, match="reduced/modal damping"):
        solver.solve(model)
