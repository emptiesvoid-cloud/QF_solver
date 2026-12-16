"""Prescribed-displacement regression for finite-kinematic solid recovery."""

import numpy as np

from solveur.core.analyses.settings import AnalysisSettings
from solveur.core.model import ElementDefinition, FiniteElementModel
from solveur.post.stress import StressPostProcessor


def test_tet10_finite_kinematic_gauss_positions_match_distinct_stresses():
    corners = np.vstack((np.zeros(3), np.eye(3)))
    edges = ((0, 1), (1, 2), (2, 0), (0, 3), (1, 3), (2, 3))
    parametric_nodes = np.vstack((corners, [(corners[a] + corners[b]) / 2 for a, b in edges]))
    r, s, t = parametric_nodes.T
    size = 0.1
    young = 2.1e9
    curvature = 0.12
    coords = size * np.column_stack((r + curvature * r * s, s, t))
    displacement = size * np.column_stack((r * (0.012 * r + 0.014 * s + 0.023 * t), 0 * r, 0 * r))
    displacement += np.array([0.03, -0.02, 0.04])

    model = FiniteElementModel(
        nodes=coords,
        elements=[ElementDefinition("TET10", (1, 2, 0, 3, 5, 6, 4, 8, 9, 7), "solid")],
        materials={"solid": {"type": "isotropic_3d", "E": young, "nu": 0.0}},
        analysis=AnalysisSettings("nonlinear_static", "newton_raphson", {"kinematics": "total_lagrangian"}),
    )
    recovered = StressPostProcessor().element_results(model, model.dof_manager(), displacement.ravel())[0]
    points = recovered["integration_points"]

    a = (5 + 3 * np.sqrt(5)) / 20
    b = (5 - np.sqrt(5)) / 20
    expected_r, expected_s, expected_t = np.array([[a, b, b], [b, a, b], [b, b, b], [b, b, a]]).T
    expected_positions = size * np.column_stack(
        (expected_r + curvature * expected_r * expected_s, expected_s, expected_t)
    )
    du_dx = (0.024 * expected_r + 0.014 * expected_s + 0.023 * expected_t) / (1 + curvature * expected_s)
    expected_pk2_xx = young * (du_dx + 0.5 * du_dx**2)

    assert recovered["element"] == 0
    assert [point["index"] for point in points] == [0, 1, 2, 3]
    assert np.min(np.diff(np.sort(expected_pk2_xx))) > 1000
    diameter = float(np.max(np.linalg.norm(coords[:, None, :] - coords[None, :, :], axis=2)))
    np.testing.assert_allclose([point["coordinates"] for point in points], expected_positions,
                               atol=diameter * 1e-10, rtol=0)
    np.testing.assert_allclose([point["second_piola_stress"][0][0] for point in points], expected_pk2_xx,
                               atol=young * 1e-10, rtol=0)
