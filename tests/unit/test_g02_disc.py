"""Input validation and pointwise energy checks only. No FE assembly."""

from types import SimpleNamespace

import numpy as np
import pytest

from solveur.elements.discrete import ConcentratedMass, SpringDefinition
from solveur.io.discrete_schema import DiscreteEntitySchemaValidator
from solveur.mesh.validation import MeshValidator


def _check_routes(matrix, kind, allowed):
    values = matrix.tolist()
    if kind == "inertia":
        data = {"node": 0, "mass": 1.0, "inertia": values}
        entity = ConcentratedMass(**data)
        schema = [], [data]
        entities = [], [entity]
        native = entity.matrix
    else:
        data = {"node_a": 0, "dofs": ["UX", "RZ"], "stiffness": values}
        entity = SpringDefinition(**data)
        schema = [data], []
        entities = [entity], []
        native = entity.nodal_stiffness
    errors = []
    DiscreteEntitySchemaValidator().validate(*schema, 1, errors)
    mesh = []
    model = SimpleNamespace(springs=entities[0], concentrated_masses=entities[1], node_count=1)
    MeshValidator._check_discrete_entities(model, mesh)
    try:
        result = native()
    except ValueError as exc:
        kernel = str(exc)
    else:
        kernel = ""
        observed = result[3:, 3:] if kind == "inertia" else result[np.ix_([0, 5], [0, 5])]
        print("returned", observed.tolist())
        if allowed:
            np.testing.assert_allclose(observed, matrix, rtol=1e-12, atol=0)
    print("input", values, "schema", errors, "mesh", mesh, "kernel", kernel)
    assert (not errors, not mesh, not kernel) == (allowed,) * 3


@pytest.mark.parametrize("scale", [1e-200, 1e-13, 1e-11, 1.0, 1e6, 1e200])
@pytest.mark.parametrize(
    "diagonal,allowed",
    [((-0.25, 1, 1), False), ((1, 1, 3), False), ((1, 1, 1.5), True), ((0, 1, 1), True),
     ((-0.25, 1), False), ((0, 1), True), ((1, 2), True), ((0, 0), True)],
)
def test_admissibility_at_scale(diagonal, allowed, scale):
    _check_routes(np.diag(diagonal) * scale, "inertia" if len(diagonal) == 3 else "spring", allowed)


@pytest.mark.parametrize("units", [1e-60, 1e-3, 1.0, 1e3, 1e60])
@pytest.mark.parametrize(
    "coeffs,allowed",
    [(((1, 2), (2, 1)), False), (((1, 1), (1, 1)), True), (((2, -1), (-1, 2)), True),
     (((1, 0.5), (0, 1)), False), (((0, 1e-18), (1e-18, 1)), False), (((-1e-30, 0), (0, 1)), False)],
)
def test_spring_congruence(coeffs, allowed, units):
    # For A=[[1,2],[2,1]], (1,-1) has negative energy. Congruence
    # sends this witness to D^-1 (1,-1). The rank-one limit is legal.
    d = np.diag([units, 1.0])
    _check_routes(1e-13 * (d @ np.asarray(coeffs) @ d), "spring", allowed)


@pytest.mark.parametrize("scale", [1e-13, 1, 1e13])
@pytest.mark.parametrize("moments,valid", [((1, 1, 3), False), ((1, 1, 2), True), ((0, 1, 1), True)])
def test_principal_moments(scale, moments, valid):
    r = np.array([[0.6, -0.8, 0.0], [0.8, 0.6, 0.0], [0.0, 0.0, 1.0]])
    tensor = r @ np.diag(moments) @ r.T
    _check_routes((tensor + tensor.T) * (scale / 2), "inertia", valid)


def test_offset_energy():
    velocity = np.array([3.0, 4.0, -5.0])
    omega = np.array([6.0, -7.0, 8.0])
    offset = np.array([1.0, -2.0, 3.0])
    inertia = np.diag([0.0, 2.0, 2.0]) * 1e-13
    mass = 3.0e-13
    point = ConcentratedMass(0, mass, tuple(offset), tuple(map(tuple, inertia)))
    q = np.r_[velocity, omega]
    v = velocity + np.cross(omega, offset)
    expected = 0.5 * (mass * (v @ v) + omega @ inertia @ omega)
    assert 0.5 * q @ point.matrix() @ q == pytest.approx(expected, rel=1e-13, abs=0)
    with pytest.raises(ValueError, match="triangle"):
        ConcentratedMass(0, mass, tuple(offset), tuple(map(tuple, np.diag([1, 1, 3]) * 1e-13))).matrix()


@pytest.mark.parametrize("matrix", [
    [[1e-13, 1e-14, 0], [0, 1e-13, 0], [0, 0, 1e-13]],
    [[1e-13, 2e-13, 0], [2e-13, 1e-13, 0], [0, 0, 1e-13]],
])
def test_bad_central_inertia(matrix):
    _check_routes(np.array(matrix), "inertia", False)

@pytest.mark.parametrize("offset", [(float("nan"), 0.0, 0.0), (0.0, 0.0), (1e-190, 0.0, 0.0)])
def test_mass_offset_admission(offset):
    mass = ConcentratedMass(0, 1.0, offset)
    if len(offset) != 3 or not np.isfinite(offset).all():
        with pytest.raises(ValueError, match="center_of_mass"):
            mass.matrix()
    else:
        # A nonzero coupling can survive when squaring the offset underflows.
        assert len(mass.active_dofs()) == 6
        # At unit mass the associated squared-distance term is not
        # representable. Keeping its coupling alone makes M indefinite.
        with pytest.raises(ValueError, match="floating-point range"):
            mass.matrix()
        scaled = ConcentratedMass(0, 1e100, offset).matrix()
        assert scaled[1, 5] == 1e100 * offset[0]
        assert scaled[5, 5] == pytest.approx(1e-280, rel=1e-14, abs=0)
