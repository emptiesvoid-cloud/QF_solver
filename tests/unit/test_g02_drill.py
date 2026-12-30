"""Hand-constructed pencils and facet frames, no mesh assembly or FE solve."""

from types import SimpleNamespace

import numpy as np
import pytest
from scipy.linalg import eigvalsh
from scipy.sparse import csr_matrix

from solveur.core.analyses.dynamic_reduction import DynamicDofReducer
from solveur.core.dofs import DOF_ORDER, DofManager
from solveur.core.errors import InputValidationError, NumericalConvergenceError

ROT = np.array([[0.8, 0, 0.6], [0, 1, 0], [-0.6, 0, 0.8]])


def _problem(kind, angle, axes, *, first=0, inertia=8e-11, units=1.0, extra=0.0, lazy=False):
    s, c = np.sin(np.deg2rad(angle)), np.cos(np.deg2rad(angle))
    right = np.array([c, 0, -s])
    left = np.array([-c, 0, -s])
    edge = np.array([0, 1, 0])
    nodes = np.array([np.zeros(3), edge, right, left, right + edge, left + edge]) @ axes.T
    cells = ((0, 2, 1), (0, 1, 3)) if kind == "MITC3" else ((0, 2, 4, 1), (0, 1, 5, 3))
    model = SimpleNamespace(
        nodes=nodes,
        elements=[SimpleNamespace(type=kind, nodes=row) for row in cells],
        analysis=SimpleNamespace(parameters={"lazy_drilling_condensation": lazy}),
    )
    dofs = DofManager.from_node_requirements({i: set(DOF_ORDER) for i in range(len(nodes))})
    fixed = np.arange(6, dofs.ndof)
    # Sum of the two tangent projectors at the shared node in bisector axes.
    j = 2 * inertia * s**2 + extra
    mass = np.zeros((dofs.ndof, dofs.ndof))
    mass[:3, :3] = 0.25 * units**2 * np.eye(3)
    mass[3:6, 3:6] = axes @ np.diag([2 * inertia * c**2, 2 * inertia, j]) @ axes.T
    if first:
        a, b = np.array([s, 0, c]), np.array([-s, 0, c])
        block = np.cross(np.eye(3), a + first * b).T
        mass[:3, 3:6] = 1.2e-7 * units * axes @ block @ axes.T
        mass[3:6, :3] = mass[:3, 3:6].T
    stiff = np.eye(dofs.ndof)
    stiff[:3, :3] *= 3 * units**2
    stiff[3:6, 3:6] = axes @ np.diag([5.0, 6.0, 4.0]) @ axes.T
    state = np.zeros(dofs.ndof)
    state[3:6] = axes[:, 2]
    return model, dofs, mass, stiff, fixed, state, j


def _reduce(model, dofs, mass, stiff, fixed):
    return DynamicDofReducer.from_system(model, dofs, csr_matrix(mass), csr_matrix(stiff), fixed)


@pytest.mark.parametrize("kind", ["MITC3", "MITC4"])
@pytest.mark.parametrize("axes", [np.eye(3), ROT], ids=["aligned", "tilted"])
@pytest.mark.parametrize(
    "angle,units,first",
    [(0, 1.0, 0), (0, 1.0, 1), (30, 1.0, 0), (1, 1.0, 0), (30, 1e-3, 0),
     (30, 1e3, 0), (30, 1.0, 1), (30, 1.0, -1), (45, 1.0, 0)],
)
def test_projection_and_receptance(kind, axes, angle, units, first):
    model, dofs, mass, stiff, fixed, u, j = _problem(kind, angle, axes, units=units, first=first)
    reduced = _reduce(model, dofs, mass, stiff, fixed)
    q = reduced.reduce_state(u)
    captured = 0.5 * float(q @ (reduced.mass @ q))
    # A direct inversion of the prescribed six-coordinate algebraic pencil
    # supplies the response oracle even with first-moment cross terms.
    omega = 1e5
    full = stiff[:6, :6] - omega**2 * mass[:6, :6]
    frf = u[:6] @ np.linalg.solve(full, u[:6])
    dynamic = reduced.stiffness.toarray() - omega**2 * reduced.mass.toarray()
    value = np.linalg.solve(dynamic, reduced.reduce_load(u))
    response = u @ reduced.expand_state(value, u)
    print("J", j / 2, captured, "FRF", frf, response, "count", reduced.reduced_size)
    assert reduced.reduced_size == (5 if j == 0 else 6)
    assert captured == pytest.approx(j / 2, rel=1e-10, abs=1e-38)
    assert response == pytest.approx(frf, rel=1e-10)
    if not first and angle == 30:
        assert frf == pytest.approx(1 / (4 - omega**2 * 4e-11), rel=1e-12)
    if angle and units == 1 and not first:
        expected = np.sort([12.0] * 3 + [5 / (1.6e-10 - j), 6 / 1.6e-10, 4 / j])
        values = eigvalsh(reduced.stiffness.toarray(), reduced.mass.toarray())
        np.testing.assert_allclose(values, expected, rtol=1e-10, atol=0)


@pytest.mark.parametrize("kind", ["MITC3", "MITC4"])
@pytest.mark.parametrize("extra", [0.0, 1e-30, 1e-12, 1e-4])
@pytest.mark.parametrize("partial", [False, True])
def test_incident_inertia(kind, extra, partial):
    model, dofs, mass, stiff, fixed, u, _ = _problem(kind, 0, np.eye(3), extra=extra)
    if partial:
        fixed = np.r_[3, 4, fixed]
    result = _reduce(model, dofs, mass, stiff, fixed)
    print("extra", extra, "massless", result.massless)
    assert result.has_condensation == (extra == 0)
    if extra:
        q = result.reduce_state(u)
        assert q @ (result.mass @ q) == pytest.approx(extra, rel=1e-12, abs=0)
    assert not _reduce(model, dofs, mass, stiff, np.r_[5, fixed]).has_condensation


@pytest.mark.parametrize("level", [1e-16, 1.0, 1e12])
def test_resolved_fold_with_large_spectator_mass(level):
    model, dofs, mass, stiff, fixed, u, j = _problem("MITC4", 1e-4, ROT, inertia=level)
    mass[1, 1] = 1e30
    result = _reduce(model, dofs, mass, stiff, fixed)
    assert result.reduced_size == 6
    q = result.reduce_state(u)
    # Angular inertia is nearly cancelled by the rotation of the stored
    # pencil. Check rank and an absolute binary64 bound at the block scale.
    assert abs(q @ (result.mass @ q) - j) <= 16 * np.finfo(float).eps * level


def test_drilling_guards():
    model, dofs, mass, stiff, fixed, _, _ = _problem("MITC4", 0, ROT)
    with pytest.raises(InputValidationError, match="Partial rotational"):
        _reduce(model, dofs, mass, stiff, np.r_[3, fixed])
    model.analysis.parameters["drilling_mass_tolerance"] = float("nan")
    with pytest.raises(InputValidationError, match="tolerance"):
        _reduce(model, dofs, mass, stiff, fixed)
    model.analysis.parameters.clear()
    mass[5, 5] = np.nan
    with pytest.raises((InputValidationError, NumericalConvergenceError), match="finite"):
        _reduce(model, dofs, mass, stiff, fixed)

@pytest.mark.parametrize("lazy", [False, True])
def test_flat_coupled_schur_complement(lazy):
    a = np.array([1.0, 2.0, 3.0])
    axes = np.outer(a, a) / 7 - np.eye(3)
    model, dofs, mass, stiff, fixed, u, _ = _problem("MITC3", 0.0, axes, first=1, lazy=lazy)
    stiff[0, 3:6] = stiff[3:6, 0] = 0.5 * u[3:6]
    result = _reduce(model, dofs, mass, stiff, fixed)
    assert result.has_condensation
    assert result.diagnostics["lazy_condensation"] == lazy
    x = np.arange(1, 6, dtype=float)
    expected = np.diag([3 - 0.5**2 / 4, 3, 3, 5, 6])
    # K in the director basis can rotate the two bending coordinates.
    expected[3:, 3:] = (result.transform @ stiff[:6, :6] @ result.transform.T)[3:5, 3:5]
    np.testing.assert_allclose(result.stiffness @ x, expected @ x, rtol=1e-12, atol=1e-14)
    load = u.copy()
    load[0] = 1.0
    restored = result.expand_state(x, load)
    assert u @ (stiff @ restored - load) == pytest.approx(0, abs=1e-13)


def test_separate_point_inertia_and_unresolved_fold():
    from solveur.elements.discrete import ConcentratedMass

    model, dofs, mass, stiff, fixed, _, _ = _problem("MITC4", 0.0, ROT, inertia=1.0)
    # A resolved, independent spherical point inertia lies underneath a
    # large, obliquely represented plate block. Its own projection is not null.
    tensor = 1e-12 * np.eye(3)
    model.concentrated_masses = [ConcentratedMass(0, 1, inertia=tuple(map(tuple, tensor)))]
    mass[:3, :3] += np.eye(3)
    mass[3:6, 3:6] += tensor
    result = _reduce(model, dofs, mass, stiff, fixed)
    assert not result.has_condensation
    assert result.diagnostics["protected_inertial_rotation_count"] == 1
    model, dofs, mass, stiff, fixed, _, _ = _problem("MITC3", 1.0, np.eye(3))
    mass[5, 5] = 0.0
    with pytest.raises(NumericalConvergenceError, match="unresolved"):
        _reduce(model, dofs, mass, stiff, fixed)
    model.analysis.parameters["drilling_mass_tolerance"] = 1.0
    with pytest.raises(InputValidationError, match="less than one"):
        _reduce(model, dofs, mass, stiff, fixed)

@pytest.mark.parametrize("kind", ["MITC3", "MITC4"])
@pytest.mark.parametrize("first", [0, 1])
def test_flat_rigid_rotations(kind, first):
    # Rotate the same planar projector and its two synthetic facet frames
    # together. Every nonzero column must still cancel in its own units.
    rng = np.random.default_rng(1033)
    for _ in range(24):
        frame, _ = np.linalg.qr(rng.normal(size=(3, 3)))
        frame[:, 2] = np.cross(frame[:, 0], frame[:, 1])
        model, dofs, mass, stiff, fixed, _, _ = _problem(kind, 0.0, frame, first=first)
        result = _reduce(model, dofs, mass, stiff, fixed)
        assert result.reduced_size == 5
        assert result.diagnostics["condensed_mass_coupling_ratio"] <= 1e-10


@pytest.mark.parametrize("kind", ["MITC3", "MITC4"])
@pytest.mark.parametrize("first", [-1, 0, 1])
@pytest.mark.parametrize("tilt", [0.4, 1.3])
def test_flat_director_in_coordinate_plane(kind, first, tilt):
    # The director lies in XZ. A rotation within the facet should not
    # change the null space even when a tiny off-diagonal entry survives.
    cy, sy, cz, sz = np.cos(tilt), np.sin(tilt), np.cos(0.22), np.sin(0.22)
    axes = np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]]) @ np.array(
        [[cz, -sz, 0], [sz, cz, 0], [0, 0, 1]]
    )
    model, dofs, mass, stiff, fixed, u, _ = _problem(kind, 0, axes)
    # Construct the prescribed tensor from the two tangent vectors.
    mass[3:6, 3:6] = 1.6e-10 * (axes[:, :2] @ axes[:, :2].T)
    block = -2.4e-7 * first * np.cross(axes[:, 2], np.eye(3)).T
    mass[:3, 3:6] = block
    mass[3:6, :3] = block.T
    assert np.linalg.norm(mass[3:6, 3:6] @ u[3:6]) <= 8 * np.finfo(float).eps * 1.6e-10
    reduced = _reduce(model, dofs, mass, stiff, fixed)
    print("director", u[3:6], "mass column", mass[3:6, 4], reduced.diagnostics)
    assert reduced.reduced_size == 5
    assert np.linalg.eigvalsh(reduced.mass.toarray())[0] > 0
