"""Independent material points, small arrays, checkpoints and signal metadata."""

from types import SimpleNamespace
import json

import numpy as np
import pytest
from scipy.sparse import csr_matrix

from solveur.contact import restart
from solveur.core.analyses import modal_tracking as tracking
from solveur.core.analyses.uniform_base_acceleration import UniformBaseAcceleration, UNIFORM_BASE_ACCELERATION_SCHEMA
from solveur.core.errors import InputValidationError
from solveur.experimental.eas_residual import experimental_acceptance as exact
from solveur.materials.finite_strain_elastic import CompressibleNeoHookean, StVenantKirchhoff
from test_modal_tracking import _result
from test_reduced_harmonic import _model


@pytest.mark.parametrize("law", [StVenantKirchhoff, CompressibleNeoHookean])
def test_local_energy_stress_and_consistent_tangent(law):
    material = law(8.0, 3.0)
    rotation = np.array([[0.0, -1, 0], [1, 0, 0], [0, 0, 1]])
    rigid = material.evaluate(rotation)
    np.testing.assert_array_equal(rigid.first_piola_kirchhoff_stress, np.zeros((3, 3)))
    assert rigid.strain_energy_density == 0
    f = np.array([[1.1, 0.2, 0.1], [0.0, 0.9, -0.05], [0.0, 0.0, 1.08]])
    result = material.evaluate(f)
    changed = material.evaluate(rotation @ f)
    p = result.first_piola_kirchhoff_stress
    assert result.jacobian_determinant == pytest.approx(1.1 * 0.9 * 1.08)
    assert changed.strain_energy_density == pytest.approx(result.strain_energy_density)
    np.testing.assert_allclose(changed.first_piola_kirchhoff_stress, rotation @ p, atol=1e-14)
    np.testing.assert_allclose(result.cauchy_stress, p @ f.T / np.linalg.det(f), atol=1e-14)
    direction = np.array([[0.1, 0.2, 0.3], [0.0, -0.2, 0.5], [0.3, -0.1, 0.0]])
    h = 1e-5
    plus, minus = (material.evaluate(f + sign * h * direction) for sign in (1, -1))
    derivative = (plus.strain_energy_density - minus.strain_energy_density) / (2 * h)
    assert derivative == pytest.approx(np.sum(p * direction), abs=1e-9)
    dp = (plus.first_piola_kirchhoff_stress - minus.first_piola_kirchhoff_stress) / (2 * h)
    np.testing.assert_allclose(dp, np.einsum("ijkl,kl->ij", result.first_piola_tangent_dP_dF, direction),
                               rtol=1e-8, atol=1e-9)


@pytest.mark.parametrize("law", [StVenantKirchhoff, CompressibleNeoHookean])
def test_elastic_domain_is_orientation_preserving(law):
    for coefficients in [(np.nan, 2), (-10, 1), (3, 0), (None, 1)]:
        with pytest.raises(ValueError):
            law(*coefficients)
    for f in (np.eye(2), np.zeros((3, 3)), np.diag([1, 1, -1]), np.diag([np.inf, 1, 1]), np.eye(3) * 1e150):
        with pytest.raises(ValueError):
            law(8, 3).evaluate(f)


def _checkpoint(path):
    model = _model()
    dofs = model.dof_manager()
    data = dict(model=model, dofs=dofs, load_path=[np.zeros(dofs.ndof), np.ones(dofs.ndof)])
    state = SimpleNamespace(slip_references=[[0.125, -0.25], [0, 0]], tangential_forces=[[2, 1], [0, 0]],
                            states=["stick", "open"], active=[0], displacement=np.zeros(dofs.ndof),
                            multipliers=[10], gaps=[0, 1], pressures=[10, 0])
    restart.save_contact_checkpoint(path, completed_step=1, state=state, cumulative_dissipation=0.25, **data)
    return data


def test_checkpoint_preserves_accepted_memory_and_binds_future_loads(tmp_path):
    path = tmp_path / "accepted.json"
    data = _checkpoint(path)
    assert restart.checkpoint_paths({"contact_restart_from": str(path)}) == (None, path)
    assert not path.with_suffix(".json.tmp").exists()
    loaded = restart.load_contact_checkpoint(path, contact_count=2, **data)
    assert loaded["states"] == ("stick", "open") and loaded["active"] == (0,)
    assert loaded["completed_step"] == 1 and loaded["cumulative_dissipation"] == 0.25
    np.testing.assert_array_equal(loaded["slip_references"][0], [0.125, -0.25])
    np.testing.assert_array_equal(loaded["tangential_forces"][1], [0, 0])
    data["load_path"][1][0] += 1
    with pytest.raises(InputValidationError, match="load path"):
        restart.load_contact_checkpoint(path, contact_count=2, **data)


@pytest.mark.parametrize("key,value", [
    ("schema_version", 1), ("kind", "trial"), ("completed_step", True), ("completed_step", 2),
    ("load_path_length", 3), ("slip_references", []), ("tangential_forces", []), ("displacement", []),
    ("tangential_states", ["open", "open"]), ("tangential_states", ["slip", "slip"]),
    ("active_contacts", [0, 0]), ("active_contacts", [2]), ("pressures", []),
    ("multipliers", []), ("cumulative_dissipation", -1),
])
def test_restart_refuses_damaged_or_incompatible_state(tmp_path, key, value):
    path = tmp_path / "accepted.json"
    data = _checkpoint(path)
    saved = json.loads(path.read_bytes())
    path.write_text(json.dumps({**saved, key: value}), encoding="utf-8")
    with pytest.raises(InputValidationError):
        restart.load_contact_checkpoint(path, contact_count=2, **data)


def _base(route, **values):
    return UniformBaseAcceleration.from_mapping({
        "schema": UNIFORM_BASE_ACCELERATION_SCHEMA, "direction_frame": "global_model_axes",
        "direction": [1, 0, 0], "acceleration_unit": "m/s^2",
        "support_policy": "all_homogeneous_fixed_supports_comoving", **values,
    }, route=route, model=_model())


def test_base_motion_frequency_identity_and_interpolation():
    points = [dict(frequency_hz=2, real=1, imag=-2), dict(frequency_hz=0, real=0, imag=0)]
    harmonic = _base("harmonic", harmonic_phasors=points)
    assert harmonic.identity == _base("harmonic", harmonic_phasors=points[::-1]).identity
    assert harmonic.phasor_at(2) == 1 - 2j and harmonic.phasor_at(0) == 0j
    with pytest.raises(InputValidationError):
        harmonic.phasor_at(np.nextafter(2.0, 3.0))
    with pytest.raises(InputValidationError):
        harmonic.acceleration_at(0)
    history = dict(time_unit="s", interpolation="linear_endpoint_hold",
                   samples=[dict(time_s=t, value=v) for t, v in [(0, 1), (1, -1), (2, 5)]])
    transient = _base("transient", time_history=history)
    assert [transient.acceleration_at(t) for t in (0, 0.5, 1.5, 3)] == [1, 0, 2, 5]
    with pytest.raises(InputValidationError):
        transient.phasor_at(2)
    with pytest.raises(InputValidationError):
        transient.acceleration_at(-1)


@pytest.mark.parametrize("change", [
    dict(direction=[2, 0, 0]), dict(direction=[1, 0]), dict(direction_frame="local"),
    dict(acceleration_unit="g"), dict(support_policy="unknown"), dict(harmonic_phasors=[]),
    dict(harmonic_phasors=[dict(frequency_hz=0, real=1, imag=0)]), dict(extra=1),
])
def test_refuse_ambiguous_base_input(change):
    with pytest.raises(InputValidationError):
        _base("harmonic", **{"harmonic_phasors": [dict(frequency_hz=1, real=2, imag=0)], **change})


@pytest.mark.parametrize("spin,sign,whirl", [(1, 1, "BACKWARD"), (-1, 1, "FORWARD"), (1, -1, "FORWARD")])
def test_whirl_is_relative_to_spin(spin, sign, whirl):
    result = _result(spin, [10], np.array([[1], [sign * 1j], [1], [sign * 1j]]))
    result.dofs = SimpleNamespace(node_dofs={0: ("UY", "UZ"), 1: ("UY", "UZ")},
                                  index=lambda node, name: 2 * node + int(name == "UZ"))
    pol = tracking.estimate_polarization(result, 0)
    assert pol.defined and pol.relative_whirl == whirl and pol.chi == -sign
    result.modes[3, 0] *= -1
    assert tracking.estimate_polarization(result, 0).classification == "INCONSISTENT"
    result.modes[:] = 1
    assert tracking.estimate_polarization(result, 0).classification == "WEAKLY_POLARIZED"


def test_merger_keeps_both_modal_parents():
    eye = np.eye(2)
    merged = np.array([[1, 1], [-1, 1]]) / np.sqrt(2)
    branches, events = tracking.track_modal_sweep([_result(0, [9, 11], eye), _result(1, [10, 10], merged)], eye)
    event, = [e for e in events if e.get("event") == "CLUSTER_MERGE"]
    assert len(event["parent_branch_ids"]) == 2
    assert event["combined_subspace_minimum_singular_value"] == pytest.approx(1)
    assert all(event["cluster_branch_id"] in b["child_branch_ids"] for b in branches
               if b["branch_id"] in event["parent_branch_ids"])


@pytest.mark.parametrize("invalid", [np.zeros(2), np.ones(3), np.array([1.0, np.inf])])
def test_mac_requires_finite_compatible_nonzero_vectors(invalid):
    with pytest.raises(InputValidationError):
        tracking.complex_mac(invalid, np.ones(2), np.eye(2))


def _system():
    return csr_matrix([[2., -1.], [-1., 2.]]), np.array([0., 3.]), np.array([1., 2.])


def test_refinement_preserves_initial_guess_and_records_both_decisions(monkeypatch):
    # Synchronous pipe double for the worker protocol, using only two scalar coordinates.
    def local(target, args, timeout, rss_limit):
        messages = []
        pipe = SimpleNamespace(send=messages.append, close=lambda: None)
        target(pipe, *args)
        return messages[0], {"reason": "CHILD_EXIT", "child_exitcode": 0}

    monkeypatch.setattr(exact.supervisor, "_spawn_monitored", local)
    matrix, rhs, solution = _system()
    initial = np.zeros(2)
    candidate, report = exact.recover_candidate(matrix, rhs, initial, exact.THRESHOLD)
    np.testing.assert_array_equal(initial, np.zeros(2))
    np.testing.assert_allclose(candidate, solution, atol=1e-15, rtol=0)
    assert report["correction_count"] == 1
    assert [row["decision"] for row in report["trials"]] == ["FAIL", "PASS"]
    assert report["trials"][-1]["identity"] == report["candidate_identity"]
    for x, expected in ((solution, "ACCEPTED"), (initial, "REJECTED")):
        result = exact.supervisor.supervise(matrix.data, matrix.indices, matrix.indptr, matrix.shape, rhs, x, 1e-7)
        assert result["historical_decision"] == expected
        assert result["supplemental"] == ("PASS" if expected == "ACCEPTED" else "FAIL")


@pytest.mark.parametrize("reason", ["TIMEOUT", "RSS_LIMIT", "CHILD_EXIT"])
def test_failed_worker_never_yields_a_candidate(monkeypatch, reason):
    monkeypatch.setattr(exact.supervisor, "_spawn_monitored",
                        lambda *args: (None, {"reason": reason, "child_exitcode": int(reason != "CHILD_EXIT")}))
    matrix, rhs, initial = _system()
    candidate, report = exact.recover_candidate(matrix, rhs, initial, exact.THRESHOLD)
    assert candidate is None and report["supplemental"] == "INCONCLUSIVE"
    assert report["reason"] == ("INVALID_EXACT_RESPONSE" if reason == "CHILD_EXIT" else reason)


def test_supplemental_limits_apply_before_worker(monkeypatch):
    matrix, rhs, x = _system()
    monkeypatch.setattr(exact.supervisor, "_spawn_monitored", lambda *args: pytest.fail("unexpected worker"))
    for m, limit in [(matrix.tocsc(), exact.THRESHOLD), (matrix, 0.0), (matrix[:, :1], exact.THRESHOLD)]:
        candidate, report = exact.recover_candidate(m, rhs, x, limit)
        assert candidate is None and report["reason"] == "OUTSIDE_EXPERIMENT_BUDGET"
    for params, reason in [({"timeout": -1}, "INVALID_LIMIT_OR_INPUT_SIZE"),
                           ({"input_limit": 1}, "INVALID_LIMIT_OR_INPUT_SIZE")]:
        result = exact.supervisor.supervise(matrix.data, matrix.indices, matrix.indptr, matrix.shape, rhs, x, 1e-7, **params)
        assert result["reason"] == reason
    monkeypatch.setattr(exact.supervisor, "psutil", None)
    assert exact.recover_candidate(matrix, rhs, x, exact.THRESHOLD)[1]["reason"] == "PSUTIL_UNAVAILABLE"
