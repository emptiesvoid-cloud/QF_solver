"""Dimensionally separate result maxima, using imposed vectors only."""

import csv
from copy import deepcopy
from types import SimpleNamespace

import numpy as np
import pytest
from scipy.sparse import eye

from solveur.core.analyses.dynamic_history import history_row
from solveur.core.analyses.residual_flexibility_results import ResidualFlexibilityHarmonicResult
from solveur.core.dofs import DofManager
from solveur.core.result_serialization import max_dof_component, max_signature_component
from solveur.core.results import DynamicResult, HarmonicResult, ModalNewmarkResult, ReducedHarmonicResult, SolveResult
from solveur.io.csv_writer import CsvResultWriter, _frequency_rows
from solveur.mesh.validation import MeshReport
from solveur.verification.framework.runner import _metrics


def dofs(names=("UX", "UY", "UZ", "RX", "RY", "RZ")):
    return DofManager.from_node_requirements({0: set(names)})


@pytest.mark.parametrize("names,translation,rotation", [
    (("UX", "UY", "UZ"), 0., 0.), (("UX", "UY", "UZ"), .001, 0.),
    (("UX", "UY", "UZ", "RX", "RY", "RZ"), 0., 0.),
    (("UX", "UY", "UZ", "RX", "RY", "RZ"), .001, 0.),
    (("UX", "UY", "UZ", "RX", "RY", "RZ"), 0., .02),
    (("UX", "UY", "UZ", "RX", "RY", "RZ"), .001, .02),
])
def test_static_transient_and_harmonic_results(names, translation, rotation):
    mapping = dofs(names)
    values = np.zeros(mapping.ndof)
    values[mapping.index(0, "UY")] = -translation
    if "RX" in names:
        values[mapping.index(0, "RX")] = rotation
    report = MeshReport(status="PASS")
    static = SolveResult("PASS", values, mapping, report, 1, 0)
    dynamic = DynamicResult("PASS", values, 2 * values, 3 * values, mapping, report, 1, 0)
    harmonic = HarmonicResult("PASS", np.array([5.]), [values * (1 + 1j) / np.sqrt(2)], mapping, report, 1, 0)
    for result in (static, dynamic, harmonic):
        assert result.max_displacement == pytest.approx(translation)
        assert result.max_rotation == pytest.approx(rotation)
        assert result.to_dict()["max_displacement"] == pytest.approx(translation)
        assert result.to_dict()["max_rotation"] == pytest.approx(rotation)
    data = dynamic.to_dict()
    assert data["max_velocity"] == pytest.approx(2 * translation)
    assert data["max_angular_velocity"] == pytest.approx(2 * rotation)
    assert data["max_acceleration"] == pytest.approx(3 * translation)
    assert data["max_angular_acceleration"] == pytest.approx(3 * rotation)
    assert _metrics(static.to_dict())["max_displacement"] == pytest.approx(translation)
    np.testing.assert_array_equal(static.displacements, values)


def test_separated_history_and_legacy_mixed_history_are_not_mislabeled():
    mapping = dofs(("UX", "RX"))
    state = np.array([0.001, 0.02])
    matrix = eye(2, format="csr")
    row = history_row(1, .1, 1., state, 2 * state, 3 * state, matrix, matrix, matrix, 0., 1., [],
                      model=None, dofs=mapping, shell_stress_probes=[], shell_stress_post=None)
    for field, expected in {"max_displacement": .001, "max_rotation": .02, "max_velocity": .002,
                            "max_angular_velocity": .04, "max_acceleration": .003,
                            "max_angular_acceleration": .06}.items():
        assert row[field] == pytest.approx(expected)
    legacy = {"max_displacement": .02, "max_velocity": .04, "max_acceleration": .06}
    result = DynamicResult("PASS", state, 2 * state, 3 * state, mapping, MeshReport(status="PASS"), 1, 0,
                           solver={"time_history": [legacy]})
    observed = result.to_dict()["solver"]["time_history"][0]
    assert observed["max_displacement"] is None
    assert observed["max_velocity"] is None and observed["max_acceleration"] is None
    assert observed["maxima_status"] == "UNAVAILABLE_LEGACY_MIXED_DOF"
    assert legacy["max_displacement"] == .02


def harmonic_fixture():
    frequencies = np.array([5., 12.])
    natural = 2 * np.pi * frequencies
    mass = np.array([1., .001])
    stiffness = mass * natural**2
    damping = 2 * .02 * mass * natural
    force = 2 * .02 * stiffness * np.array([.001, .03])
    responses = [force / (stiffness - mass * (2 * np.pi * f)**2 + 1j * (2 * np.pi * f) * damping)
                 for f in frequencies]
    return frequencies, responses


def test_harmonic_translation_and_rotation_peaks_and_csv_are_distinct(tmp_path):
    frequencies, responses = harmonic_fixture()
    result = HarmonicResult("PASS", frequencies, responses, dofs(("UX", "RX")), MeshReport(status="PASS"), 1, 0)
    payload = result.to_dict()
    assert payload["peak_response"]["frequency_hz"] == 5.
    assert payload["peak_rotation_response"]["frequency_hz"] == 12.
    assert payload["max_displacement"] == pytest.approx(.001)
    assert payload["max_rotation"] == pytest.approx(.03)
    paths = CsvResultWriter().write(result, tmp_path)
    with paths["frequency_response"].open(newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    assert len(rows) == 4
    assert float(rows[0]["max_displacement_amplitude"]) == pytest.approx(abs(responses[0][0]))
    assert float(rows[0]["max_rotation_amplitude"]) == pytest.approx(abs(responses[0][1]))


def test_legacy_csv_recomputes_from_component_values_and_never_uses_mixed_maximum():
    old = {"index": 0, "frequency_hz": 1., "omega_rad_s": 2*np.pi,
           "max_displacement_amplitude": .02,
           "displacements": [{"node": 0, "dofs": {"UX": {"amplitude": .001}, "RX": {"amplitude": .02}}}]}
    rows = _frequency_rows([old], ((0, ("UX", "RX")),))
    assert rows[0]["max_displacement_amplitude"] == .001
    assert rows[0]["max_rotation_amplitude"] == .02
    assert old["max_displacement_amplitude"] == .02


def reduced_result():
    frequencies, responses = harmonic_fixture()
    return ReducedHarmonicResult(numerical_status="PASS", frequencies_hz=frequencies,
        responses=tuple(responses), modal_coordinates=(np.array([1.+0j]), np.array([2.+0j])),
        dof_signature=((0, ("UX", "RX")),), full_dof_count=2, node_count=1, element_count=0,
        solver={}, provenance={}, result_availability={}, execution_identity={}, execution_key="key",
        qualification_scope_id="research", mesh_report={})


def test_reduced_versioned_roundtrip_and_legacy_alias_validation():
    result = reduced_result()
    payload = result.to_dict()
    assert result.max_displacement == pytest.approx(.001)
    assert result.max_rotation == pytest.approx(.03)
    assert payload["peak_response"]["frequency_hz"] == 5.
    assert payload["peak_rotation_response"]["frequency_hz"] == 12.
    assert ReducedHarmonicResult.from_dict(payload).max_displacement == pytest.approx(.001)
    legacy = deepcopy(payload)
    for key in ("max_displacement", "max_rotation", "peak_response", "peak_rotation_response", "maxima_convention"):
        legacy.pop(key)
    for row, values in zip(legacy["frequency_response"], result.responses, strict=True):
        row.pop("max_rotation_amplitude")
        row["max_displacement_amplitude"] = float(np.max(np.abs(values)))
    assert ReducedHarmonicResult.from_dict(legacy).to_dict()["peak_response"]["frequency_hz"] == 5.
    legacy["frequency_response"][0]["max_displacement_amplitude"] += 1.
    with pytest.raises(ValueError, match="frequency_response"):
        ReducedHarmonicResult.from_dict(legacy)


def test_reduced_signature_order_and_residual_wrapper_property():
    sig = ((4, ("RX", "UZ")), (0, ("RY", "UX")))
    values = np.array([.4j, .03, -.2, .01])
    assert max_signature_component(sig, values) == pytest.approx(.03)
    assert max_signature_component(sig, values, rotation=True) == pytest.approx(.4)
    fake = SimpleNamespace(wp05_result=SimpleNamespace(dof_signature=sig), responses=(values,))
    assert ResidualFlexibilityHarmonicResult.max_displacement.fget(fake) == pytest.approx(.03)
    assert ResidualFlexibilityHarmonicResult.max_rotation.fget(fake) == pytest.approx(.4)
    with pytest.raises(ValueError, match="DOF"):
        max_signature_component(sig, values[:-1])


def test_modal_newmark_legacy_history_is_marked_unavailable(tmp_path):
    mapping = dofs(("UX", "RX"))
    state = np.array([.001, .02])
    legacy = {"step": 0, "time_s": 0., "max_displacement": .02,
              "max_velocity": .04, "max_acceleration": .06}
    result = ModalNewmarkResult(numerical_status="PASS", times=np.array([0.]), displacements=state,
        velocities=2*state, accelerations=3*state, modal_displacements=np.array([0.]),
        modal_velocities=np.array([0.]), modal_accelerations=np.array([0.]), dofs=mapping,
        node_count=1, element_count=0, solver={}, provenance={}, result_availability={},
        execution_identity={}, execution_key="key", qualification_scope_id="research", mesh_report={},
        time_history=(legacy,))
    assert result.max_displacement == .001 and result.max_rotation == .02
    payload = result.to_dict()
    assert payload["time_history"][0]["max_displacement"] is None
    assert payload["time_history"][0]["maxima_status"] == "UNAVAILABLE_LEGACY_MIXED_DOF"
    assert ModalNewmarkResult.from_dict(payload).max_displacement == .001
    historical = deepcopy(payload)
    historical["time_history"] = [legacy]
    for key in ("max_displacement", "max_rotation", "maxima_convention"):
        historical.pop(key)
    decoded = ModalNewmarkResult.from_dict(historical).to_dict()
    assert decoded["time_history"][0]["max_displacement"] is None
    assert decoded["time_history"][0]["max_rotation"] is None
    assert historical["time_history"][0]["max_displacement"] == .02
    with CsvResultWriter().write(result, tmp_path)["time_history"].open(newline="", encoding="utf-8") as handle:
        assert next(csv.DictReader(handle))["max_displacement"] == ""


def test_max_component_refuses_wrong_vector_length():
    with pytest.raises(ValueError, match="DOF map"):
        max_dof_component(dofs(("UX", "RX")), np.array([1.]))


def test_partial_history_and_csv_do_not_promote_mixed_maxima(tmp_path):
    from solveur.core.result_serialization import HISTORY_MAXIMA_CONVENTION
    mapping = dofs(("UX", "RX"))
    partial = {"maxima_convention": deepcopy(HISTORY_MAXIMA_CONVENTION),
               "max_displacement": .001, "max_rotation": .02, "max_velocity": .04}
    state = np.array([.001, .02])
    result = DynamicResult("PASS", state, state, state, mapping, MeshReport(status="PASS"), 1, 0,
                           solver={"time_history": [partial]})
    row = result.to_dict()["solver"]["time_history"][0]
    assert row["max_displacement"] == .001 and row["max_rotation"] == .02
    assert row["max_velocity"] is None and row["max_angular_velocity"] is None
    with CsvResultWriter().write(result, tmp_path)["time_history"].open(newline="", encoding="utf-8") as handle:
        exported = next(csv.DictReader(handle))
    assert exported["max_velocity"] == "" and exported["max_angular_velocity"] == ""
    assert partial["max_velocity"] == .04


def test_reduced_rejects_hybrid_conventions_and_duplicate_dofs():
    from dataclasses import replace
    result = reduced_result()
    payload = result.to_dict()
    for row, values in zip(payload["frequency_response"], result.responses, strict=True):
        row.pop("max_rotation_amplitude")
        row["max_displacement_amplitude"] = float(np.max(np.abs(values)))
    with pytest.raises(ValueError, match="frequency_response"):
        ReducedHarmonicResult.from_dict(payload)
    with pytest.raises(ValueError, match="duplicate"):
        replace(result, dof_signature=((0, ("UX", "UX")),))
    with pytest.raises(ValueError, match="duplicate"):
        replace(result, dof_signature=((0, ("UX",)), (0, ("RX",))))
    assert replace(result, dof_signature=((0, ("RX", "UX")),)).dof_signature == ((0, ("RX", "UX")),)


def test_csv_aggregates_require_complete_consistent_dofs():
    sig = ((0, ("UX", "RX")),)
    row = {"index": 0, "frequency_hz": 1., "omega_rad_s": 2*np.pi,
           "max_displacement_amplitude": .03, "max_rotation_amplitude": .03,
           "displacements": [{"node": 0, "dofs": {"UX": {"amplitude": .001}, "RX": {"amplitude": .03}}}]}
    with pytest.raises(ValueError, match="aggregate"):
        _frequency_rows([row], sig)
    row["displacements"][0]["dofs"].pop("UX")
    assert _frequency_rows([row], sig)[0]["max_displacement_amplitude"] is None
    row["displacements"][0]["dofs"]["ZZ"] = {"amplitude": 1.}
    with pytest.raises(ValueError, match="unknown"):
        _frequency_rows([row], sig)
    row["displacements"][0]["dofs"].pop("ZZ")
    row["displacements"][0]["dofs"]["RX"]["node"] = 5
    with pytest.raises(ValueError, match="reserved"):
        _frequency_rows([row], sig)


def test_residual_wrapper_csv_uses_corrected_response(tmp_path):
    from dataclasses import replace
    from solveur.core.analyses.residual_flexibility_results import ResidualFlexibilityFrequencyResult
    from solveur.io.checkpoint_common import checkpoint_signature
    base = replace(reduced_result(), execution_identity={"case_definition": {"operator_identity": "op", "basis_identity": "basis"}, "source_sha": "sha"})
    identity = {"wp05_execution_key": base.execution_key, "operator_identity": "op", "modal_basis_identity": "basis", "source_sha": "sha"}
    key = checkpoint_signature(identity, label="WP-D01 residual-flexibility execution identity")
    entries = tuple(ResidualFlexibilityFrequencyResult(float(frequency), raw, np.array([.005, .006]), raw + np.array([.005, .006]), {})
                    for frequency, raw in zip(base.frequencies_hz, base.responses, strict=True))
    result = ResidualFlexibilityHarmonicResult(base, entries, {}, identity, key)
    with CsvResultWriter().write(result, tmp_path)["frequency_response"].open(newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    assert float(rows[0]["amplitude"]) == pytest.approx(abs(result.responses[0][0]))
    assert float(rows[0]["amplitude"]) != pytest.approx(abs(base.responses[0][0]))


@pytest.mark.parametrize("name,absent", [("UX", "peak_rotation_response"), ("RY", "peak_response")])
def test_no_peak_frequency_for_absent_quantity(name, absent):
    result = HarmonicResult("PASS", np.array([4.]), [np.array([.01j])],
                            dofs((name,)), MeshReport(status="PASS"), 1, 0)
    assert result.to_dict()[absent] == {}


@pytest.mark.parametrize("kind", [SolveResult, DynamicResult])
def test_tuple_history_is_filtered(kind):
    mapping = dofs(("UX", "RX"))
    values = np.array([0., .02])
    fields = [values] if kind is SolveResult else [values]*3
    result = kind("PASS", *fields, mapping, MeshReport(status="PASS"), 1, 0,
                  solver={"time_history": ({"max_displacement": .02},)})
    assert result.to_dict()["solver"]["time_history"][0]["max_displacement"] is None
