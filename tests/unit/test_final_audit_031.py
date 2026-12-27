"""Analytic post-processing and input regressions. No model assembly or FEM solve."""

import csv
import itertools
from types import SimpleNamespace

import numpy as np
import pytest
from scipy.sparse import diags

from solveur.core.analyses.dynamic import NewmarkDynamicSolver
from solveur.core.analyses.dynamic_controls import rayleigh_damping_definition
from solveur.core.errors import InputValidationError
from solveur.core.model import FiniteElementModel
from solveur.core.nonlinear.driver import ContributionResponse, UnifiedNewtonEngine
from solveur.core.nonlinear.state import NonlinearState
from solveur.elements.solid.tet10 import Tet10Element
from solveur.elements.solid.tet10_jacobian import _classify, _coefficients, tet10_jacobian_status
from solveur.io.csv_writer import CsvResultWriter
from solveur.io.json_reader import JsonModelReader
from solveur.mesh.quality import MeshQualityThresholds
from solveur.mesh.quality_contract import assess_element
from solveur.mesh.validation_geometry import check_element_geometry
from solveur.post.stress import StressPostProcessor


EDGES = [(0, 1), (1, 2), (0, 2), (0, 3), (1, 3), (2, 3)]
CORNERS = np.vstack((np.zeros(3), np.eye(3)))
NODES = np.vstack((CORNERS, [(CORNERS[a] + CORNERS[b]) / 2 for a, b in EDGES]))


def positive_orders():
    for perm in itertools.permutations(range(4)):
        x = CORNERS[list(perm)]
        if np.linalg.det(x[1:] - x[0]) > 0:
            yield list(perm) + [4 + EDGES.index(tuple(sorted((perm[i], perm[j])))) for i, j in EDGES]


def test_nodal_permutations_and_quadrature(tmp_path):
    r, s, t = NODES.T
    orders = list(positive_orders())
    assert len(orders) == 12
    for curvature in (0.0, 0.035):
        # x = r + c*r². The imposed displacement is quadratic in reference
        # coordinates, so the exact physical gradient follows by the chain rule.
        coords = np.column_stack((r + curvature*r**2, s, t))
        u = np.zeros_like(coords)
        for field in ("axial", "projected", "linear"):
            projected = field == "projected"
            elastic = 210000.0 if projected else 1000.0
            h = 2.1e10 if projected else 1.0e8 if field == "axial" else 0.0
            u[:, 0] = 0.005 * (r**2/2 - r*s if projected else r**2)
            u[:, 1] = 0.005 * r**2/2 if projected else 0.0
            strain = np.zeros((10, 6))
            inverse = 1 / (1 + 2 * curvature * r)
            strain[:, 0] = 0.005 * (r-s if projected else 2*r) * inverse
            if projected:
                strain[:, 3] = 0.005 * r * (inverse - 1)
            weighted = strain * [1, 1, 1, 0.5, 0.5, 0.5]
            stress = (elastic + h * np.sum(strain * weighted, axis=1, keepdims=True)) * weighted
            mises = np.sqrt(stress[:, 0]**2 + 3*stress[:, 3]**2)
            material = dict(type="isotropic_3d", E=elastic, nu=0.0)
            if h:
                material.update(type="nonlinear_isotropic_3d", hardening=h)
            for order in orders:
                model = FiniteElementModel.from_raw(
                    nodes=coords.tolist(), elements=[dict(type="TET10", nodes=order, material="m")],
                    materials={"m": material}, analysis=dict(type="nonlinear_static", kinematics="small_strain"),
                )
                post = StressPostProcessor()
                elements = post.element_results(model, model.dof_manager(), u.ravel(), {})
                element = elements[0]
                points = element["integration_points"]
                assert len(points) == (64 if h or curvature else 4)
                if h and not curvature:
                    if projected:
                        work = sum(p["weight"]*p["stress"][0]*(p["coordinates"][0]-p["coordinates"][1])
                                   for p in points)
                        assert work == pytest.approx(30, rel=1e-12)
                    else:
                        assert element["stress"][0] == pytest.approx(4.0625, rel=1e-12)
                        assert sum(p["weight"]*p["stress"][0] for p in points)*6 == pytest.approx(7.5, rel=1e-12)
                rows = post.nodal_results(model, elements)
                for data in (element["nodal_results"], rows):
                    assert sorted(row["node"] for row in data) == list(range(10))
                    for row in data:
                        node = row["node"]
                        np.testing.assert_allclose(row["strain"], strain[node], rtol=1e-12, atol=1e-15)
                        np.testing.assert_allclose(row["stress"], stress[node], rtol=1e-12, atol=2e-11)
                        assert row["von_mises"] == pytest.approx(mises[node], rel=1e-12, abs=2e-11)
                CsvResultWriter().write(SimpleNamespace(element_results=elements, nodal_results=rows), tmp_path)
                with (tmp_path / "nodal_results.csv").open(encoding="utf-8") as stream:
                    exported = [float(row["von_mises"]) for row in csv.DictReader(stream)]
                np.testing.assert_allclose(exported, mises, rtol=1e-12, atol=2e-11)


def test_tet10_hidden_inversion_and_subdivision():
    r, s, t = NODES.T
    u, v = (0.365 - r)*s, (0.380 - r)*t
    folded = np.column_stack((r - 0.155*r*r + 0.155*(u+v), 0.15*u, 0.15*v))
    assert Tet10Element.jacobian_determinants(folded).min() > 0
    assert _classify(_coefficients(folded), max_cells=1) == "UNRESOLVED"
    for order in positive_orders():
        coords = folded[order]
        assert tet10_jacobian_status(coords) == "NONPOSITIVE"
        assert assess_element(0, "TET10", coords).classification == "INVALID"
        errors = []
        check_element_geometry(MeshQualityThresholds(), 0, "TET10", coords, errors, [])
        assert any("Jacobian" in error for error in errors)
        with pytest.raises(ValueError, match="Jacobian"):
            Tet10Element.stiffness_integration_rule(coords)
    # Strictly positive det = (r - 3/8)^2 + 1/64 requires subdivision.
    x = r - 0.375
    good = np.column_stack((r, x*s - t/8, x*t + s/8))
    assert _coefficients(good).min() < 0
    assert tet10_jacobian_status(good) == tet10_jacobian_status(good + 2**30) == "POSITIVE"
    assert tet10_jacobian_status(np.column_stack((r, x*s, x*t))) == "NONPOSITIVE"


def test_newton_force_units_and_unloading():
    class Cubic:
        name = "scalar"

        def __init__(self, scale):
            self.scale = scale

        def evaluate(self, state):
            u = state.displacement
            return ContributionResponse(name=self.name, internal_force=self.scale*(u + u**3),
                                        tangent=diags(self.scale*(1 + 3*u**2), format="csr"))

    for q in (1.0, 1.0e-6, 1.0e-9, 1.0e-180):
        for factors in ((1.0,), (1.0, 0.0), (0.0,)):
            result = UnifiedNewtonEngine().solve(
                initial_state=NonlinearState(np.zeros(1)), external_force=np.array([2*q]),
                fixed=np.array([], dtype=int), target_load_factors=factors, tolerance=1e-8, max_iterations=20,
                contributions=(Cubic(q),), linear_solve=lambda a, b: (b/a[0, 0], None),
            )
            assert result.state.displacement[0] == pytest.approx(factors[-1], abs=1e-8)
            row = result.diagnostics["increments"][0]
            assert row["residual_scale"] == 2*q*factors[0]
            assert row["residual_final"] <= 1e-8 * row["residual_scale"]
            if factors[0]:
                assert row["iterations"] > 1


def raw_model(**parameters):
    return dict(
        nodes=CORNERS.tolist(), elements=[dict(type="TET4", nodes=[0, 1, 2, 3], material="m")],
        materials={"m": dict(type="isotropic_3d", E=1000, nu=0.25, density=10)},
        loads=[dict(node=1, dof="UX", value=2), dict(node=2, dof="UY", value=3)],
        analysis=dict(type="transient_dynamic", method="newmark", steps=2, time_step=0.25, **parameters),
    )


def test_partial_history_fallback():
    for reader in (lambda data: FiniteElementModel.from_raw(**data), JsonModelReader().from_dict):
        for extra in (dict(load_function="sinus"), dict(load_function="sine"),
                      dict(parameters=dict(load_factors_by_load={"1": [2]}))):
            with pytest.raises(ValueError, match="load_function|load_factors_by_load|load_frequency_hz"):
                reader(raw_model(load_factors_by_load={"0": [0, 2]}, **extra))
        model = reader(raw_model(load_factors_by_load={"0": [0, 2]}, load_function="sine", load_frequency_hz=2))
        loads = [NewmarkDynamicSolver()._dynamic_load(
            model.analysis.parameters, i, 0.25*i, 2, 0.25, np.zeros(2), [np.array([2., 0]), np.array([0, 3.])]
        ) for i in range(3)]
        np.testing.assert_allclose(loads, [[0, 0], [4, 0], [4, 0]], atol=1e-14)


def test_dimensionless_rayleigh_targets():
    for f in (0.01, 100, 100000, 1e10):
        for ratio in (0.01, 0.025, 0.04, 0.1, 0.11):
            targets = [dict(frequency_hz=f, damping_ratio=0.05), dict(frequency_hz=2*f, damping_ratio=ratio)]
            for order in (targets, targets[::-1]):
                if ratio < 0.025 or ratio > 0.1:
                    with pytest.raises(InputValidationError, match="negative Rayleigh"):
                        rayleigh_damping_definition(dict(modal_damping_targets=order))
                    continue
                d = rayleigh_damping_definition(dict(modal_damping_targets=order))
                assert min(d.alpha, d.beta) >= 0
                w = 2*np.pi*np.array([f, 2*f])
                np.testing.assert_allclose((d.alpha/w + d.beta*w)/2, [0.05, ratio], rtol=1e-13)


def test_raw_supports_match_json():
    for reader in (lambda data: FiniteElementModel.from_raw(**data), JsonModelReader().from_dict):
        for node, dofs in ((0, {"UX": 0.02}), (1.9, ["UX"]), (True, ["UX"]), (4, ["UX"]),
                           (0, []), (1, [False]), (1, [-1]), (1, "UX")):
            with pytest.raises(ValueError, match="fixed_dofs"):
                reader(dict(raw_model(), fixed_dofs=[dict(node=node, dofs=dofs)]))
        fixed = reader(dict(raw_model(), fixed_dofs=[dict(node=1, dofs=["ux", 1])])).fixed_dofs
        assert fixed[0].node == 1 and fixed[0].dofs == ("UX", "UY")
