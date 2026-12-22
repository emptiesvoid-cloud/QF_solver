"""Small analytic operator and response checks, independent of global FE solves."""

from dataclasses import replace
import json

import numpy as np
import pytest
from scipy.sparse import csr_matrix

from solveur.core.analyses.modal_basis import ModalBasis
from solveur.core.analyses.modal_basis_numerics import positive_definite_screen
from solveur.core.analyses.residual_flexibility import ResidualFlexibilityCorrector
from solveur.core.analyses.residual_flexibility_results import (
    ResidualFlexibilityFrequencyResult,
    ResidualFlexibilityHarmonicResult,
)
from solveur.core.errors import InputValidationError
from solveur.core.results import ReducedHarmonicResult
from solveur.io.checkpoint_common import checkpoint_signature
from solveur.post import dynamic_stress as stress
from test_reduced_harmonic import _model


def _operators(count=2, omitted=True):
    # Hadamard eigenvectors give an independent exact retained/omitted split.
    q = np.array([[1, 1, 1, 1], [1, -1, 1, -1], [1, 1, -1, -1], [1, -1, -1, 1]]) / 2
    k = csr_matrix(q @ np.diag([1, 4, 9, 16]) @ q.T)
    m = csr_matrix(np.eye(4))
    basis = ModalBasis._from_operators(
        k, m, operator_identity="four-coordinate-system", dof_signature=tuple((i, ("UX",)) for i in range(4)),
        requested_modes=count, method="dense", dense_limit=8, include_first_omitted_evidence=omitted and count < 4,
        spectral_screens={"mass": positive_definite_screen(m, "mass"),
                          "stiffness": positive_definite_screen(k, "stiffness")},
    )
    return q, k, m, basis


def _corrector(k, m, basis, alpha=0.0, beta=0.0):
    return ResidualFlexibilityCorrector(k, m, alpha * m + beta * k, basis,
                                        operator_identity=basis.operator_identity,
                                        rayleigh_alpha=alpha, rayleigh_beta=beta)


@pytest.mark.parametrize("count", [2, 4])
def test_retained_subspace_and_static_tail(count):
    q, k, m, basis = _operators(count)
    corrector = _corrector(k, m, basis)
    force = q[:, 0] + q[:, 3]
    for omega in (0.0, 0.15, 0.30, 0.60):
        retained = q[:, 0] / (1 - omega**2)
        if count == 4:
            retained += q[:, 3] / (16 - omega**2)
        response = corrector.correct(
            omega, force, retained, basis.modes.T @ retained, excitation_identity="mixed",
            verification_fixture_id="COMPLETE_MODAL_BASIS" if count == 4 else "MIXED_RETAINED_OMITTED",
        )
        expected = np.zeros(4) if count == 4 else q[:, 3] / 16
        np.testing.assert_allclose(response.correction, expected, atol=2e-14, rtol=0)
        np.testing.assert_allclose(response.corrected, retained + expected, atol=2e-14, rtol=0)
        assert not response.corrected.flags.writeable
        assert response.diagnostics["C1"]["status"] == "PASS"
        assert response.diagnostics["C3" if count == 4 else "C7"]["status"] == "PASS"
        if omega == 0:
            np.testing.assert_allclose(k @ response.corrected, force, atol=2e-14, rtol=0)
    assert corrector.telemetry["stiffness_factorization_count"] == 1
    assert corrector.telemetry["stiffness_factorization_reuse_count"] == 3


@pytest.mark.parametrize("omitted,omega,status", [(False, 0.1, "NOT_EVALUABLE"),
                                                   (True, 0.1, "IN_BAND_ELIGIBLE"),
                                                   (True, 0.9, "CHARACTERIZATION_ONLY")])
def test_omitted_mode_evidence_and_complex_load(omitted, omega, status):
    q, k, m, basis = _operators(omitted=omitted)
    corrector = _corrector(k, m, basis, 0.02, 0.001)
    result = corrector.correct(omega, (1 + 2j) * q[:, 3], np.zeros(4), np.zeros(2), excitation_identity="tail")
    np.testing.assert_allclose(result.corrected, (1 + 2j) * q[:, 3] / 16, atol=1e-14)
    assert "ZERO_REFERENCE" in result.diagnostics["C7"]["reference_flags"]
    assert result.diagnostics["frequency_eligibility"]["status"] == status
    assert result.diagnostics["C7"]["status"] == "CHARACTERIZATION_ONLY"


@pytest.mark.parametrize("bad", ["basis", "identity", "mass", "asymmetry", "rayleigh", "negative", "nan"])
def test_modal_input_binding(bad):
    _, k, m, basis = _operators()
    options = dict(stiffness=k, mass=m, damping=0 * k, basis=basis, operator_identity=basis.operator_identity,
                   rayleigh_alpha=0.0, rayleigh_beta=0.0)
    options.update({
        "basis": dict(basis=None), "identity": dict(operator_identity="other"), "mass": dict(mass=m[:3, :3]),
        "asymmetry": dict(stiffness=csr_matrix(np.triu(k.toarray()))), "rayleigh": dict(damping=m),
        "negative": dict(rayleigh_beta=-1), "nan": dict(rayleigh_alpha=np.nan),
    }[bad])
    with pytest.raises(InputValidationError):
        ResidualFlexibilityCorrector(**options)


@pytest.mark.parametrize("bad", ["force", "state", "coordinates", "frequency", "identity", "fixture", "complete"])
def test_inconsistent_response_never_certified(bad):
    _, k, m, basis = _operators()
    corrector = _corrector(k, m, basis)
    args = dict(omega_rad_s=0.1, force=np.ones(4), uncorrected=np.zeros(4),
                modal_coordinates=np.zeros(2), excitation_identity="unit")
    args.update({"force": dict(force=[np.nan] * 4), "state": dict(uncorrected=np.ones(4)),
                 "coordinates": dict(modal_coordinates=[0]), "frequency": dict(omega_rad_s=-1),
                 "identity": dict(excitation_identity=""), "fixture": dict(verification_fixture_id="MIXED_RETAINED_OMITTED"),
                 "complete": dict(verification_fixture_id="COMPLETE_MODAL_BASIS")}[bad])
    with pytest.raises(InputValidationError):
        corrector.correct(**args)
    assert corrector.telemetry["frequency_calculation_seconds_total"] == 0


def _wrapped():
    identity = {"source_sha": "a" * 40, "case_definition": {"operator_identity": "unit", "basis_identity": "xy"}}
    u = np.array([1 + 2j, 0j])
    delta = np.array([0, 0.25j])
    result = ReducedHarmonicResult(
        numerical_status="PASS", frequencies_hz=np.array([0.25]), responses=(u,), modal_coordinates=(u[:1],),
        dof_signature=((0, ("UX", "UY")),), full_dof_count=2, node_count=1, element_count=0, solver={},
        provenance={}, result_availability={}, execution_identity=identity, execution_key="base",
        qualification_scope_id="unit", mesh_report={},
    )
    row = ResidualFlexibilityFrequencyResult(0.25, u, delta, u + delta, {"source": "synthetic"})
    extension = dict(wp05_execution_key="base", operator_identity="unit", modal_basis_identity="xy",
                     source_sha=identity["source_sha"])
    key = checkpoint_signature(extension, label="WP-D01 residual-flexibility execution identity")
    return ResidualFlexibilityHarmonicResult(result, (row,), {"calls": 1}, extension, key)


def test_complex_response_round_trip():
    original = _wrapped()
    payload = json.loads(json.dumps(original.to_dict(), allow_nan=False))
    result = ResidualFlexibilityHarmonicResult.from_dict(payload)
    assert result.execution_key == original.execution_key
    assert result.execution_identity == original.execution_identity
    assert result.max_displacement == pytest.approx(np.sqrt(5))
    assert result.result_availability["residual_flexibility"]["computed"]
    np.testing.assert_array_equal(result.responses[0], result.uncorrected_responses[0] + result.corrections[0])
    assert result.frequencies_hz[0] == 0.25
    assert not result.responses[0].flags.writeable
    with pytest.raises(ValueError):
        replace(result.frequency_results[0], corrected=np.zeros(2))


@pytest.mark.parametrize("field", ["schema", "method", "extension_execution_key", "extension_identity",
                                   "uncorrected_response_source", "corrected_response_is_primary",
                                   "frequency_results", "result_availability"])
def test_reject_inconsistent_serialized_extension(field):
    data = _wrapped().to_dict()
    data["residual_flexibility"][field] = None
    with pytest.raises(ValueError):
        ResidualFlexibilityHarmonicResult.from_dict(data)


@pytest.mark.parametrize("phase", [1.0, 1j, 3 - 4j])
def test_affine_strain_and_harmonic_phase_peak(phase):
    # Local post-processing of prescribed kinematics, no stiffness assembly.
    model = _model()
    u = np.zeros((4, 3), dtype=np.result_type(phase))
    u[:, 0] = model.nodes[:, 0] * phase * 1e-4
    u += phase * 0.125
    result = stress.recover_solid_stress_field(model, u.ravel())
    point, = result["elements"][0]["integration_points"]
    assert result["qualification_decision"] == "NOT_ASSESSED"
    assert point["weight"] == pytest.approx(1 / 6)
    shear = 210e9 / (2 * 1.3)
    lame = 2 * shear * 0.3 / 0.4
    tensor = np.diag([lame + 2 * shear, lame, lame]) * 1e-4 * phase
    actual = point["stress_tensor"]
    if np.iscomplexobj(u):
        actual = np.array(actual["real"]) + 1j * np.array(actual["imag"])
        assert point["von_mises_phase_peak"] == pytest.approx(2 * shear * 1e-4 * abs(phase))
    else:
        assert point["von_mises"] == pytest.approx(2 * shear * 1e-4)
    np.testing.assert_allclose(actual, tensor, rtol=1e-12)


@pytest.mark.parametrize("bad", ["size", "rank", "finite", "convention", "material", "geometry"])
def test_invalid_stress_input(bad):
    model = _model()
    values = np.zeros(12)
    if bad == "material":
        model.materials["steel"]["type"] = "unrecognized"
    if bad == "geometry":
        model.nodes[1] = model.nodes[2]
    with pytest.raises(InputValidationError):
        if bad == "convention":
            stress.recover_solid_stress_field(model, values, stress_convention="unknown")
        else:
            stress.recover_solid_stress_field(model, {"size": values[:-1], "rank": values.reshape(4, 3),
                                              "finite": values + np.inf}.get(bad, values))
