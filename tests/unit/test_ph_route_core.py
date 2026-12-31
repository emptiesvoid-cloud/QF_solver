"""Contract tests for the neo-Hookean route using synthetic kernel doubles."""

from types import SimpleNamespace

import numpy as np
import pytest

from solveur.core.analyses import neo_hookean as route
from solveur.core.errors import InputValidationError, NumericalConvergenceError


class _Dofs:
    ndof = 12

    def index(self, node, name):
        return 3 * node + ("UX", "UY", "UZ").index(name)


def _model():
    return SimpleNamespace(
        nodes=np.vstack((np.zeros(3), np.eye(3))), schema_version=1,
        units={"system": "SI"}, verification_profile="engineering", node_count=4,
        elements=[SimpleNamespace(type="TET4", nodes=(0, 1, 2, 3), material="m")],
        materials={"m": {"type": "compressible_neo_hookean", "mu": 2.0, "bulk_modulus": 4.0}},
        analysis=SimpleNamespace(type="nonlinear_static", method="newton_raphson",
                                 parameters={"load_increments": 2, "max_iterations": 3}),
        fixed_dofs=[SimpleNamespace(node=0, dofs=("UX", "UY", "UZ"))],
        loads=[SimpleNamespace(node=1, dof="UX", value=2.0)],
        distributed_loads=[], springs=[], concentrated_masses=[], multipoint_constraints=[],
        rbe2=[], rbe3=[], contacts=[], dof_manager=lambda: _Dofs(),
    )


@pytest.mark.parametrize("change", ["mixed", "material", "ratio", "nonfinite", "contact", "control", "load"])
def test_neo_preflight_rejects_unsupported_inputs(change):
    model = _model()
    if change == "mixed":
        model.elements.append(SimpleNamespace(type="HEX8", nodes=tuple(range(8)), material="m"))
    elif change == "material":
        model.materials["m"]["type"] = "isotropic_3d"
    elif change == "ratio":
        model.materials["m"]["bulk_modulus"] = 20.1
    elif change == "nonfinite":
        model.materials["m"]["mu"] = float("nan")
    elif change == "contact":
        model.contacts.append(object())
    elif change == "control":
        model.analysis.parameters["load_increments"] = True
    else:
        model.loads[0].value = float("inf")
    with pytest.raises(InputValidationError):
        route.validate_neo(model)


def _install_doubles(monkeypatch, fail_at=None):
    calls = []

    def increment(x, cells, law, accepted, fixed, prescribed, target, *, max_steps):
        calls.append((accepted.copy(), target.copy(), max_steps))
        if len(calls) == fail_at:
            raise ValueError("synthetic rejection")
        candidate = accepted.copy()
        candidate[1, 0] = target[1, 0] / 10
        state = SimpleNamespace(energy=float(candidate[1, 0]), force=target.copy(), deformation=np.eye(3)[None])
        return candidate, state, np.array([[0.0, 0.0]])

    def assemble(x, cells, u, law):
        return SimpleNamespace(energy=float(u[1, 0]), force=np.zeros_like(u))

    monkeypatch.setattr(route, "tet4_neo_hookean", SimpleNamespace(increment=increment, assemble=assemble))
    monkeypatch.setattr(route, "MeshValidator", lambda: SimpleNamespace(
        validate=lambda model: SimpleNamespace(status="PASS", errors=[])))
    monkeypatch.setattr(route, "_recover_element", lambda index, family, state, coords: {
        "element": index, "stress": [0.0] * 6, "strain": [0.0] * 6,
        "principal_stress": [0.0] * 3, "principal_strain": [0.0] * 3,
        "stress_trace": 0.0, "strain_trace": 0.0, "hydrostatic_pressure": 0.0, "von_mises": 0.0,
    })
    return calls


def test_neo_route_commits_only_successful_increments(monkeypatch):
    calls = _install_doubles(monkeypatch)
    model = _model()
    result = route.solve_neo(model)
    assert len(calls) == 2
    assert calls[0][1][1, 0] == 1.0 and calls[1][1][1, 0] == 2.0
    assert calls[0][0][1, 0] == 0.0 and calls[1][0][1, 0] == 0.1
    assert calls[0][2] == calls[1][2] == 3
    assert result.status == "PASS"
    assert result.displacements[3] == pytest.approx(0.2)
    assert result.solver["converged"]
    assert len(result.solver["trace"]) == 2
    assert len(result.nodal_results) == 4 and len(result.element_results) == 1
    assert np.count_nonzero(model.nodes) == 3


def test_neo_route_preserves_last_accepted_state_on_rejection(monkeypatch):
    calls = _install_doubles(monkeypatch, fail_at=2)
    with pytest.raises(NumericalConvergenceError) as caught:
        route.solve_neo(_model())
    assert len(calls) == 2
    assert caught.value.diagnostics["accepted_factor"] == 0.5
    assert caught.value.diagnostics["accepted_displacement"][1][0] == 0.1


def test_support_load_and_free_residual(monkeypatch):
    from solveur.core.model import NodalLoad

    model = _model()
    model.loads.append(NodalLoad(node=0, dof="UX", value=1e15))
    calls = _install_doubles(monkeypatch)
    result = route.solve_neo(model)
    assert all(call[1][0, 0] == 0 for call in calls)
    assert result.displacements[3] == pytest.approx(.2)
    assert result.solver["reactions"][0][0] == -1e15
    step = route.tet4_neo_hookean.increment

    def corrupt(*args, **kwargs):
        u, state, history = step(*args, **kwargs)
        state.force[0, 0] = 1e15
        state.force[1, 0] = 0.
        return u, state, history

    monkeypatch.setattr(route.tet4_neo_hookean, "increment", corrupt)
    with pytest.raises(NumericalConvergenceError, match="Free residual"):
        route.solve_neo(model)


@pytest.mark.parametrize("reason", ["trial", "mutated"])
def test_failed_trial_cannot_change_checkpoint(monkeypatch, reason):
    _install_doubles(monkeypatch)
    step = route.tet4_neo_hookean.increment

    def corrupt(*args, **kwargs):
        u, state, history = step(*args, **kwargs)
        if args[6][1, 0] > 1:
            if reason == "trial":
                state.deformation[0, 1, 1] = 1.21
            else:
                args[3][:] = 99
                raise ValueError("destructive mock")
        return u, state, history

    monkeypatch.setattr(route.tet4_neo_hookean, "increment", corrupt)
    with pytest.raises(NumericalConvergenceError) as caught:
        route.solve_neo(_model())
    assert caught.value.diagnostics["accepted_factor"] == .5
    assert caught.value.diagnostics["accepted_displacement"][1][0] == .1


def test_extreme_finite_outputs(monkeypatch):
    model = _model()
    model.fixed_dofs = [SimpleNamespace(node=n, dofs=("UX","UY","UZ")) for n in range(4)]
    model.loads[0].value = 1e308
    _install_doubles(monkeypatch)
    step = route.tet4_neo_hookean.assemble

    def fixed(*args):
        state = step(*args)
        state.deformation = np.eye(3)[None]
        return state

    monkeypatch.setattr(route.tet4_neo_hookean, "assemble", fixed)
    result = route.solve_neo(model)
    assert result.solver["external_work_trapezoidal"] == 0.
    assert result.solver["reactions"][1][0] == -1e308
    assert np.isfinite(route._von_mises(np.diag([1e200, -1e200, 0.])))


@pytest.mark.parametrize("values", [(1e16, 1., -1e16), (1e16, -1e16, 1.)])
def test_load_permutation(monkeypatch, values):
    model = _model()
    model.loads = [SimpleNamespace(node=1, dof="UX", value=f) for f in values]
    calls = _install_doubles(monkeypatch)
    route.solve_neo(model)
    assert calls[-1][1][1, 0] == 1.


def test_nonfinite_recovered_record_cannot_be_published(monkeypatch):
    _install_doubles(monkeypatch)
    recover = route._recover_element

    def corrupt(*args):
        return dict(recover(*args), energy=float("inf"))

    monkeypatch.setattr(route, "_recover_element", corrupt)
    with pytest.raises(NumericalConvergenceError, match="Nonfinite Neo-Hookean output"):
        route.solve_neo(_model())


def test_subnormal_free_residual_never_uses_absolute_floor(monkeypatch):
    model = _model()
    model.loads[0].value = 1e-320
    _install_doubles(monkeypatch)
    step = route.tet4_neo_hookean.increment

    def false_equilibrium(*args, **kwargs):
        u, state, history = step(*args, **kwargs)
        state.force[:] = 0.
        return u, state, history

    monkeypatch.setattr(route.tet4_neo_hookean, "increment", false_equilibrium)
    with pytest.raises(NumericalConvergenceError, match="Free residual"):
        route.solve_neo(model)
