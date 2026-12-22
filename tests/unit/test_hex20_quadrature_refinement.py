from types import SimpleNamespace

import numpy as np
from scipy.sparse import eye

from solveur.core.solvers import hex20_refinement as refinement
from solveur.core.solvers.linear import LinearSolveInfo
from solveur.core.model import NodalLoad
from solveur.loads import Quad8NodalTraction


def test_local_virtual_work_preserves_small_terms(monkeypatch):
    # A displacement gradient with cancellation and a small support residual.
    # This fixture exercises the contractions, load subtraction and DOF map.
    b = np.array([[1.0, 1.0, 1.0]])
    u = np.array([1.0, 2.0**55, -(2.0**55)])
    dofs = np.array([1, 0, 2])
    plan = SimpleNamespace(
        elements=[SimpleNamespace(definition=SimpleNamespace(material="m"), coordinates=None, global_dofs=dofs)]
    )
    model = SimpleNamespace(materials={"m": {}})
    monkeypatch.setattr(refinement.Hex20Element, "integration_data", lambda xyz: [(None, 1.0, b, 1.0)])
    monkeypatch.setattr(
        refinement.MaterialFactory, "create", lambda *a, **k: SimpleNamespace(elasticity_matrix=np.array([[3.0]]))
    )
    internal, residual = refinement.quadrature_forces(model, plan, u, np.array([1.0, 2.0, 4.0]))
    np.testing.assert_array_equal(internal, [3.0, 3.0, 3.0])
    np.testing.assert_array_equal(residual, [2.0, 1.0, -1.0])
    # Subtracting the load after rounding internal to binary64 loses 3 N.
    loads = np.full(3, 3.0 * 2.0**55)
    internal, residual = refinement.quadrature_forces(model, plan, np.array([1.0, 2.0**55, 0.0]), loads)
    np.testing.assert_array_equal(internal, loads)
    np.testing.assert_array_equal(residual, [3.0, 3.0, 3.0])


def test_refinement_preserves_supports_and_checks_returned_state(monkeypatch):
    # One independent coordinate. The stored equation is already satisfied
    # to working precision. The factored action resolves an omitted term.
    plan = object()
    eps = 2.0**-50
    model = SimpleNamespace(analysis=SimpleNamespace(parameters={}))
    reduction = SimpleNamespace(independent=np.array([1]), matrix=eye(1, format="csr"), rhs=np.array([1.0]))
    loads = np.array([2.0, 1.0])
    info = LinearSolveInfo("direct", 1, 0.0, True)
    solver = SimpleNamespace(solve=lambda matrix, rhs, **kw: (rhs.copy(), info))

    def action(model, plan, u, loads):
        return np.array([2 * u[1], u[1] - eps]), np.array([2 * u[1] - loads[0], (u[1] - 1.0) - eps])

    monkeypatch.setattr(refinement, "quadrature_forces", action)
    u, internal, residual, result, stats = refinement.refine(
        model, plan, reduction, loads, np.array([0.0, 1.0]), solver, info
    )
    np.testing.assert_array_equal(u, [0.0, 1.0 + eps])
    np.testing.assert_array_equal(internal, action(model, plan, u, loads)[0])
    np.testing.assert_array_equal(residual, action(model, plan, u, loads)[1])
    assert stats["free_residual_before"] == eps and stats["free_residual_after"] == 0.0
    assert result.residual_norm == eps


def test_scope_keeps_other_stiffness_terms_and_backends_on_existing_path():
    info = LinearSolveInfo("direct", 1, 0.0, True)
    model = SimpleNamespace(
        elements=[SimpleNamespace(type="HEX20", material="m")],
        materials={"m": {"type": "isotropic_3d"}},
        distributed_loads=[Quad8NodalTraction(0, 0, ((0.0, 0.0, 1.0),) * 8)],
        loads=[],
        concentrated_masses=[],
        contacts=[],
        springs=[],
        linear_constraints=lambda: [],
    )
    assert refinement.supports_refinement(model, info)
    assert not refinement.supports_refinement(model, LinearSolveInfo("cg", 1, 0.0, True))
    assert not refinement.supports_refinement(model, LinearSolveInfo("direct", 1, 0.0, True, backend="petsc"))
    for name, value in (
        ("springs", [object()]),
        ("contacts", [object()]),
        ("linear_constraints", lambda: [object()]),
        ("distributed_loads", []),
        ("elements", [SimpleNamespace(type="TET10", material="m")]),
    ):
        assert not refinement.supports_refinement(SimpleNamespace(**(vars(model) | {name: value})), info)

    model.distributed_loads = []
    model.loads = [NodalLoad(0, "UX", 1.0)]
    assert refinement.supports_refinement(model, info)
    assert refinement.supports_refinement(model, LinearSolveInfo("spsolve", 1, 0.0, True))
    for name, value in (
        ("loads", [NodalLoad(0, "UX", 0.0)]),
        ("distributed_loads", [object()]),
        ("concentrated_masses", [object()]),
        ("contacts", [object()]),
        ("springs", [object()]),
        ("linear_constraints", lambda: [object()]),
        ("elements", [*model.elements, SimpleNamespace(type="TET10", material="m")]),
        ("materials", {"m": {"type": "orthotropic_3d"}}),
    ):
        assert not refinement.supports_refinement(SimpleNamespace(**(vars(model) | {name: value})), info)
