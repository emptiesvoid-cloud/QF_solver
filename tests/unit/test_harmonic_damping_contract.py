"""Software-only damping admission tests. No mesh construction or assembly."""
from types import SimpleNamespace

import pytest

from solveur.core.analyses.dynamic_controls import rayleigh_damping_definition
from solveur.core.analyses.harmonic import HarmonicResponseSolver
from solveur.core.analyses.settings import AnalysisSettings
from solveur.core.errors import InputValidationError
from solveur.io.schema import JsonSchemaValidator


def _data(method, parameters, nested):
    analysis = {"type": "harmonic_response", "method": method}
    if nested:
        analysis["parameters"] = {"frequencies_hz": [0, 5.4, 8], **parameters}
    else:
        analysis.update({"frequencies_hz": [0, 5.4, 8], **parameters})
    data = {
        "analysis": analysis,
        "nodes": [[0, 0, 0], [1, 0, 0], [0, 1, 0], [0, 0, 1]],
        "elements": [{"type": "TET4", "nodes": [0, 1, 2, 3], "material": "steel"}],
        "materials": {"steel": {"type": "isotropic_3d", "E": 1000, "nu": 0.25, "density": 10}},
    }
    return analysis, data


def test_direct_explicit_reduced_prescriptions_rejected():
    # The default harmonic method is also direct.
    analysis, data = _data("direct_frequency", {"modal_damping_ratios": 0.1}, True)
    del analysis["method"]
    with pytest.raises(ValueError, match="modal_damping_ratios"):
        AnalysisSettings.from_raw(analysis)
    with pytest.raises(ValueError, match="modal_damping_ratios"):
        JsonSchemaValidator().validate(data)
    for method in ("direct_frequency", "harmonic_direct"):
        for nested in (False, True):
            for parameters in (
                {"reduced_damping_model": "prescribed_modal", "modal_damping_ratios": [0.1]},
                {"reduced_damping_model": "rayleigh_physical_projected"},
                {"reduced_damping_model": None},
                {"modal_damping_ratios": [0.0]},
                {"modal_damping_ratios": None},
                {"rayleigh_alpha": 0.0, "modal_damping_ratios": [0.1]},
                {"reduced_damping_projection": "legacy_direct"},
            ):
                analysis, data = _data(method, parameters, nested)
                with pytest.raises(ValueError):
                    JsonSchemaValidator().validate(data)
                with pytest.raises(ValueError):
                    AnalysisSettings.from_raw(analysis)


def test_direct_physical_prescriptions_remain_admissible():
    targets = [{"frequency_hz": 1.0, "damping_ratio": 0.1},
               {"frequency_hz": 2.0, "damping_ratio": 0.1}]
    for method in ("direct_frequency", "harmonic_direct"):
        for parameters in ({}, {"rayleigh_alpha": 0, "rayleigh_beta": 0},
                           {"damping_model": "rayleigh", "rayleigh_alpha": 6.928203230275509},
                           {"modal_damping_targets": targets}):
            analysis, data = _data(method, parameters, True)
            JsonSchemaValidator().validate(data)
            settings = AnalysisSettings.from_raw(analysis)
            definition = rayleigh_damping_definition(settings.parameters)
            assert definition.alpha >= 0 and definition.beta >= 0


def test_direct_invalid_physical_settings_rejected():
    for parameters in ({"damping_model": None}, {"modal_damping_targets": None},
                       {"rayleigh_alpha": None}, {"rayleigh_beta": float("nan")},
                       {"rayleigh_alpha": float("inf")}, {"damping_model": "modal"},
                       {"rayleigh_alpha": 0, "modal_damping_targets": [
                           {"frequency_hz": 1, "damping_ratio": 0.1},
                           {"frequency_hz": 2, "damping_ratio": 0.1}]}):
        analysis, data = _data("direct_frequency", parameters, True)
        with pytest.raises(ValueError):
            JsonSchemaValidator().validate(data)
        with pytest.raises(ValueError):
            AnalysisSettings.from_raw(analysis)


def test_harmonic_damping_duplicate_declarations_rejected():
    analysis, data = _data("direct_frequency", {"rayleigh_alpha": 0.2}, True)
    analysis["rayleigh_alpha"] = 0.0
    with pytest.raises(ValueError, match="only once"):
        JsonSchemaValidator().validate(data)
    with pytest.raises(ValueError, match="only once"):
        AnalysisSettings.from_raw(analysis)


def test_direct_constructor_cannot_bypass_before_assembly():
    settings = AnalysisSettings(type="harmonic_response", method="harmonic_direct",
                                parameters={"modal_damping_ratios": [0.1]})
    solver = HarmonicResponseSolver.__new__(HarmonicResponseSolver)
    with pytest.raises(InputValidationError, match="reduced/modal damping"):
        solver.solve(SimpleNamespace(analysis=settings))


def test_reduced_damping_contract_preserved():
    for parameters in ({}, {"rayleigh_alpha": 0, "rayleigh_beta": 0},
                       {"reduced_damping_model": "prescribed_modal", "modal_damping_ratios": [0.1]},
                       {"reduced_damping_projection": "rayleigh_structured"}):
        analysis, data = _data("modal_superposition", parameters, True)
        AnalysisSettings.from_raw(analysis)
        JsonSchemaValidator().validate(data)
    # The reduced resolver enforces the contract at solve time. Intermediate
    # Python settings may be constructed and then edited before resolution.
    from solveur.core.analyses.reduced_harmonic import _resolve_damping

    for parameters in (
        {"reduced_damping_model": "prescribed_modal", "modal_damping_ratios": [0.1], "rayleigh_alpha": 0},
        {"reduced_damping_model": "prescribed_modal"},
        {"modal_damping_ratios": [0.1]},
        {"reduced_damping_model": None},
        {"reduced_damping_model": "prescribed_modal", "modal_damping_ratios": [0.1], "damping_model": None},
        {"reduced_damping_model": "prescribed_modal", "modal_damping_ratios": [0.1], "modal_damping_targets": None},
    ):
        with pytest.raises(ValueError):
            _resolve_damping(None, None, parameters)


def test_reduced_json_and_mutated_model_reject_conflicts_before_preparation(monkeypatch):
    from solveur.core.analyses import reduced_harmonic
    from solveur.core.analyses.settings import reduced_harmonic_damping_errors

    class ModelStub(SimpleNamespace):
        pass

    monkeypatch.setattr(reduced_harmonic, "FiniteElementModel", ModelStub)
    for parameters in (
        {"reduced_damping_model": "prescribed_modal", "modal_damping_ratios": [0.1], "rayleigh_beta": 0},
        {"reduced_damping_model": "prescribed_modal", "modal_damping_ratios": None},
        {"reduced_damping_model": None},
        {"damping_model": None},
        {"modal_damping_targets": None},
    ):
        _, data = _data("modal_superposition", parameters, True)
        with pytest.raises(ValueError):
            JsonSchemaValidator().validate(data)
        settings = AnalysisSettings(type="harmonic_response", method="modal_superposition", parameters={})
        settings.parameters.update(parameters)
        assert reduced_harmonic_damping_errors(settings.parameters)
        solver = reduced_harmonic.ReducedHarmonicResponseSolver.__new__(
            reduced_harmonic.ReducedHarmonicResponseSolver
        )
        with pytest.raises(InputValidationError):
            solver.solve(ModelStub(analysis=settings))


def test_harmonic_numeric_inputs_reject_booleans_and_nonfinite_before_preparation():
    from solveur.core.analyses.settings import harmonic_damping_route_errors, reduced_harmonic_damping_errors

    for parameters in (
        {"rayleigh_alpha": True}, {"rayleigh_beta": False},
        {"rayleigh_alpha": 1 + 2j}, {"rayleigh_beta": "0.5"},
        {"modal_damping_targets": [{"frequency_hz": True, "damping_ratio": 0.1},
                                   {"frequency_hz": 2.0, "damping_ratio": 0.1}]},
    ):
        assert harmonic_damping_route_errors("harmonic_response", "direct_frequency", parameters)
        assert reduced_harmonic_damping_errors(parameters)
    for ratios in (True, [0.1, True], [float("nan")], [float("inf")], [-0.1], [], None):
        assert reduced_harmonic_damping_errors({
            "reduced_damping_model": "prescribed_modal", "modal_damping_ratios": ratios,
        })
    for ratios in (0.0, 0.1, [0.0, 0.1]):
        assert not reduced_harmonic_damping_errors({
            "reduced_damping_model": "prescribed_modal", "modal_damping_ratios": ratios,
        })


def test_reduced_physical_rayleigh_validation_precedes_preparation():
    from solveur.core.analyses.settings import reduced_harmonic_damping_errors

    targets = [{"frequency_hz": 1.0, "damping_ratio": 0.1},
               {"frequency_hz": 2.0, "damping_ratio": 0.1}]
    assert not reduced_harmonic_damping_errors({"modal_damping_targets": targets})
    for parameters in (
        {"damping_model": "unknown"}, {"rayleigh_alpha": float("nan")},
        {"rayleigh_beta": float("inf")}, {"modal_damping_targets": targets, "rayleigh_alpha": 0.0},
    ):
        assert reduced_harmonic_damping_errors(parameters)
