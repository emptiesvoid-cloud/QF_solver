"""Independent regression cases for release-blocking input and restart defects."""

import json
import math
from fractions import Fraction
from itertools import permutations
from pathlib import Path

import numpy as np
import pytest

from solveur.core.analyses.dynamic import NewmarkDynamicSolver, _checkpoint_signature_payload, _validate_restart
from solveur.core.analyses.dynamic import _validated_newmark_parameters
from solveur.core.analyses.dynamic_checkpoint import DynamicCheckpoint
from solveur.core.analyses.prepared_dynamic_system import excitation_identity_for
from solveur.core.analyses.excitation_channels import ExcitationChannel, SpatialDofWeight
from solveur.core.errors import InputValidationError
from solveur.core.model import FiniteElementModel
from solveur.elements.solid.wedge6 import Wedge6Element
from solveur.io.dynamic_checkpoint import NpzDynamicCheckpointStore
from solveur.io.json_reader import JsonModelReader
from solveur.io.model_writer import model_to_dict
from solveur.materials.solid import SolidMaterial
from solveur.mesh.quality_contract import assess_element, wedge6_jacobian_certificate
from solveur.mesh.validation import MeshValidator


def _model(controls, example="newmark_history_contract"):
    data = json.loads((Path(__file__).parents[2] / "examples" / f"{example}.json").read_bytes())
    data["analysis"] = {"type": "transient_dynamic", "method": "newmark", **controls}
    return FiniteElementModel.from_raw(**data)


def _signature(model):
    return "qf-newmark-resume/v2:" + NpzDynamicCheckpointStore().signature(_checkpoint_signature_payload(model))


def test_coplanar_prism_is_invalid_in_every_numbering():
    # z = x + 2y identically. Both an affine and a warped parametrization
    # of this plane can have a spurious, all-positive floating certificate.
    for xy in (
        [(0, 0), (4, 5), (-3, -2), (4, -1), (8, 4), (1, -3)],
        [(10, -15), (20, 7), (18, -1), (-15, -13), (0, 4), (10, 12)],
    ):
        coords = np.array([(x, y, x + 2*y) for x, y in xy], dtype=float)
        for perm in permutations(range(3)):
            order = [*perm, *(i+3 for i in perm)]
            for indices in (order, order[3:] + order[:3]):
                values = coords[indices]
                certificate = wedge6_jacobian_certificate(values)
                assert not certificate["valid"]
                assert certificate["minimum_detJ"] <= 0.0
                assert certificate["floating_minimum_detJ"] == min(c["determinant"] for c in certificate["candidates"])
                assert assess_element(1, "WEDGE6", values).classification == "INVALID"
                with pytest.raises(ValueError, match="WEDGE6_JACOBIAN_ORIENTATION_INVALID"):
                    Wedge6Element.validate_geometry(values)


def test_prism_sign_keeps_small_well_resolved_volumes():
    # Independent of the physical units. A fixed positive volume floor would reject this case.
    for h in (2.0**-36, 1.0, 2.0**25):
        x = h * np.array([[0, 0, 0], [1, 0, 0], [0, 1, 0], [0, 0, 1], [2, 0, 1], [0, 3, 1]])
        certificate = wedge6_jacobian_certificate(x)
        assert certificate["valid"]
        assert math.isclose(certificate["minimum_detJ"], h**3 / 2, rel_tol=1e-12)
        assert not wedge6_jacobian_certificate(x[[0, 2, 1, 3, 5, 4]])["valid"]


def test_mass_rejects_bad_determinant_before_first_contribution(monkeypatch):
    x = np.array([[0, 0, 0], [1, 0, 0], [0, 1, 0], [0, 0, 1], [2, 0, 1], [0, 3, 1]], dtype=float)
    element = Wedge6Element(SolidMaterial(E=100, nu=0.25, density=7))
    # The geometry certificate uses the class method. Fault only the mass rule.
    for bad in (0.0, -1.0, math.nan, math.inf):
        monkeypatch.setattr(element, "jacobian_determinant", lambda *_, value=bad: value)
        with pytest.raises(ValueError, match="WEDGE6_JACOBIAN_ORIENTATION_INVALID"):
            element.mass(x)


def test_table_interpolation_at_knots_and_finite_extremes():
    solver = NewmarkDynamicSolver()
    for x, y, t in (
        (1e16, 1.0, 0.25),
        (1.0, 1e-17, 0.25),
        (1e16, 1.0, math.nextafter(0.25, 0.0)),
        (1.0, 1e16, math.nextafter(0.0, 0.25)),
        (-1e308, 1e308, 0.125),
        (1e308, -1e308, 0.0625),
    ):
        points = ((0.0, x), (0.25, y), (0.5, 0.0))
        table = [{"time": time, "factor": factor} for time, factor in points]
        controls = _model({"time_step": 0.125, "steps": 4, "load_table": table}).analysis.parameters
        channel = ExcitationChannel(
            "probe", (SpatialDofWeight(1, "UX", 1.0),), "N", "1", "N", "global", "positive UX",
            constant_amplitude=None, time_history=points,
        )
        alpha = Fraction(t) / Fraction(0.25)
        expected = float((1 - alpha) * Fraction(x) + alpha * Fraction(y))
        for actual in (solver._load_factor(controls, 1, t, 4, 0.125), channel.amplitude_at(t)):
            assert math.isfinite(actual)
            if t == 0.25:
                assert actual == y
            else:
                assert abs(actual - expected) <= 8 * math.ulp(expected)


def test_restart_identity_survives_time_grid_export():
    for params in ({}, {"steps": 2}, {"time_step": 0.125}, {"dt": 0.2, "time_steps": 3}):
        model = _model(params)
        snapshot = model_to_dict(model)
        reloaded = JsonModelReader().from_dict(json.loads(json.dumps(snapshot, allow_nan=False)))
        assert _signature(model) == _signature(reloaded)
        assert _signature(model) != _signature(_model({"time_step": 0.25, "steps": 17}))
        assert _signature(model) != _signature(_model({**params, "load_factors": [0.0]}))


def test_resume_identity_distinguishes_changed_operators():
    # Reconstruct the former parameter-only v2 identity on explicit grids.
    # Preserve old identity on the unaffected control, reject changed physics.
    controls = {"time_step": 0.01, "steps": 3}
    for model, changed in (
        (_model(controls), False),
        (_model(controls, "wedge6_032"), True),
        (_model({**controls, "load_table": [{"time": 0.0, "factor": 1.0},
                                            {"time": 1e-32, "factor": 0.0}]}), True),
    ):
        payload = _checkpoint_signature_payload(model)
        legacy = {key: value for key, value in payload.items() if key in {
            "checkpoint_identity_schema", "schema_version", "units", "nodes", "elements", "materials",
            "fixed_dofs", "springs", "concentrated_masses", "multipoint_constraints", "rbe2", "rbe3",
            "contacts", "loads", "distributed_loads", "analysis",
        }}
        legacy["checkpoint_identity_schema"] = "qf-newmark-physical-resume/v2"
        legacy["analysis"] = {"type": model.analysis.type, "method": model.analysis.method,
                              "parameters": model.analysis.parameters}
        old_signature = "qf-newmark-resume/v2:" + NpzDynamicCheckpointStore().signature(legacy)
        signature = _signature(model)
        assert (signature != old_signature) is changed
        ndof = model.dof_manager().ndof
        state = DynamicCheckpoint(
            old_signature, 1, 0.01, 0.01, 0.25, 0.5, 0.0, np.zeros(ndof), np.zeros(ndof), np.zeros(ndof)
        )
        if changed:
            with pytest.raises(InputValidationError, match="does not match the current physical model"):
                _validate_restart(state, signature, ndof, 3, 0.01, 0.25, 0.5)
        else:
            _validate_restart(state, signature, ndof, 3, 0.01, 0.25, 0.5)


def _shell_strip(family):
    path = Path(__file__).parents[2] / "examples" / f"{family.lower()}_shell_static.json"
    data = json.loads(path.read_bytes())
    # Only the first panel is too slender. Keep the 192 DOFs above
    # the small-model rank-check limit to isolate mesh diagnostics.
    data["nodes"] = [[x, y, 0] for x in [0, *range(12, 27)] for y in (0, 1)]
    data["elements"] = []
    for i in range(0, 30, 2):
        a, b, c, d = i, i + 2, i + 3, i + 1
        panels = [[a, b, c, d]] if family == "MITC4" else [[a, b, c], [a, c, d]]
        data["elements"].extend({"type": family, "nodes": panel, "material": "skin"} for panel in panels)
    data["loads"] = [{"node": 31, "dof": "UZ", "value": -1.0}]
    data["fixed_dofs"][1]["node"] = 1
    data["verification_profile"] = "qualification"
    return JsonModelReader().from_dict(data)


def test_published_report_cannot_mutate_the_quality_cache(monkeypatch):
    from solveur.core.assembly.assembler import GlobalAssembler

    def no_assembly(*args, **kwargs):
        pytest.fail("A geometry check must not assemble the system in this witness.")

    monkeypatch.setattr(GlobalAssembler, "assemble_stiffness", no_assembly)
    for family in ("MITC3", "MITC4"):
        model = _shell_strip(family)
        validator = MeshValidator()
        expected = MeshValidator().validate(model)
        assert expected.status == "FAIL" and expected.errors
        assert all("bounded mesh-quality domain" in message for message in expected.errors)
        for _ in range(3):
            report = validator.validate(model)
            assert report.to_dict() == expected.to_dict()
            rows = report.to_dict()["details"]["element_quality"]
            rows[0]["quality_warnings"].clear()
            rows.clear()
        model.nodes[:2, 0] = 11.0
        assert validator.validate(model).status == "PASS"
        model.nodes[:2, 0] = 0.0
        assert validator.validate(model).to_dict() == expected.to_dict()


def test_prism_nested_findings_are_private_on_cache_hits():
    model = _model({"steps": 2, "time_step": 0.125}, "wedge6_032")
    validator = MeshValidator()
    for _ in range(3):
        row = validator._element_quality_details(model, [])[0]
        assert not row["quality_fatal_findings"]
        row["quality_fatal_findings"].append("caller edit")


def test_load_identity_tracks_pulse_and_chirp_durations():
    for controls, duration in (
        ({"load_function": "half_sine_pulse"}, "pulse_duration"),
        ({"load_function": "linear_chirp", "chirp_start_hz": 0.0, "chirp_end_hz": 2.0}, "chirp_duration"),
    ):
        model = _model({"time_step": 0.25, "steps": 4, **controls, duration: 1.0})
        original = excitation_identity_for(model)
        params = model.analysis.parameters
        initial = NewmarkDynamicSolver._load_factor(params, 1, 0.25, 4, 0.25)
        params[duration] = 2.0
        assert NewmarkDynamicSolver._load_factor(params, 1, 0.25, 4, 0.25) != initial
        assert excitation_identity_for(model) != original
        params[duration] = 1.0
        assert excitation_identity_for(model) == original


def test_newmark_grid_aliases_and_split_controls_agree():
    data = json.loads((Path(__file__).parents[2] / "examples/newmark_history_contract.json").read_bytes())
    common = {"type": "transient_dynamic", "method": "newmark", "time_step": 0.25, "steps": 4}
    for read in (lambda obj: FiniteElementModel.from_raw(**obj), JsonModelReader().from_dict):
        for updates in (
            {"dt": 0.75}, {"time_steps": -3}, {"time_step": True}, {"time_steps": 4.0},
            {"parameters": {"dt": 0.1}}, {"parameters": {"steps": 2}},
            {"load_function": "sine", "load_frequency_hz": 1.0, "parameters": {"load_frequency_hz": 0.5}},
            {"newmark_gamma": 1e308},
        ):
            with pytest.raises(InputValidationError):
                model = read({**data, "analysis": {**common, **updates}})
                _validated_newmark_parameters(model.analysis.parameters)
        same = {"dt": 0.25, "parameters": {"time_steps": 4, "time_step": 0.25}}
        model = read({**data, "analysis": {**common, **same}})
        assert _validated_newmark_parameters(model.analysis.parameters) == (0.25, 4, 0.25, 0.5)
        model.analysis.parameters["dt"] = 0.125
        with pytest.raises(InputValidationError):
            _validated_newmark_parameters(model.analysis.parameters)


def test_quality_cache_publishes_key_and_diagnostics_together(monkeypatch):
    from solveur.core.assembly.assembler import GlobalAssembler
    from solveur.mesh import validation

    def no_assembly(*args, **kwargs):
        pytest.fail("The mesh witness must stay on the validation path.")

    monkeypatch.setattr(GlobalAssembler, "assemble_stiffness", no_assembly)
    outcomes = {}
    for family in ("MITC3", "MITC4"):
        good = _shell_strip(family)
        good.nodes[:2, 0] = 11.0
        bad = _shell_strip(family)
        expected = MeshValidator().validate(bad)
        assert expected.status == "FAIL" and expected.errors
        for interrupted in (True, False):
            validator = MeshValidator()
            assert validator.validate(good).status == "PASS"
            observed = []

            def interleave(value):
                # Stop exactly between computing and publishing a new report.
                # A nested read models a second caller without scheduler timing.
                patch.undo()
                if interrupted:
                    raise MemoryError("interrupted snapshot")
                observed.append(validator.validate(bad))
                return validation.deepcopy(value)

            with monkeypatch.context() as patch:
                patch.setattr(validation, "deepcopy", interleave)
                if interrupted:
                    with pytest.raises(MemoryError, match="interrupted snapshot"):
                        validator.validate(bad)
                else:
                    observed.append(validator.validate(bad))
            observed.append(validator.validate(bad))
            outcomes[family, interrupted] = [
                report.status for report in observed if report.to_dict() != expected.to_dict()
            ]
            assert validator.validate(good).status == "PASS"
    assert not any(outcomes.values()), outcomes


def test_unrepresentable_tetra_edge_lengths_fail_closed():
    # Coordinates are distinct, but all squared edge lengths underflow in binary64.
    tetra = np.array([[0, 0, 0], [1, 0, 0], [0, 1, 0], [0, 0, 1]]) * 1e-200
    with np.errstate(under="ignore"):
        result = assess_element(0, "TET4", tetra)
    assert result.classification == "INVALID"
    assert result.fatal_findings == ("GEOMETRY_EVALUATION_FAILED",)
