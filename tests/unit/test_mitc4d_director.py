"""Physical director, its differentiated variation, smooth traces and the crease oracle."""

import numpy as np

from solveur.experimental.shells.mitc4d.geometry import CORNERS, SITES, TIES, shape
from solveur.experimental.shells.mitc4d.operators import Element


def test_normalized_director_gradient_and_shared_gauge():
    # TER manufactured isometry. The discrete twist has both a fibre and a metric term.
    h = np.deg2rad(2.0)
    radius = 25.0
    x = 1.25 * CORNERS[:, 0]
    angle = h * CORNERS[:, 1]
    d = np.c_[np.zeros(4), np.sin(angle), np.cos(angle)]
    tangent = np.c_[np.zeros(4), np.cos(angle), -np.sin(angle)]
    nodes = np.c_[x, np.zeros((4, 2))] + radius * (d - [0, 0, 1])
    cell = Element(nodes, d, SITES)
    eta = SITES[:, 1]
    co, si = np.cos(h), np.sin(h)
    rho = np.hypot(co, eta * si)
    # TER INCIDENTS.md and receipts/check/out/analytic_erratum.csv, including the normal part of U,x.
    target = 2e-3 * co / (radius * rho)
    np.testing.assert_allclose(cell.ds[:, 1, 1], si * co**2 / rho**3, rtol=1e-12, atol=0.0)
    np.testing.assert_allclose(cell.ds[:, 1, 2], -co * eta * si**2 / rho**3, rtol=1e-12, atol=0.0)
    assert abs(target[0] - 8e-5) < 2e-13 and np.all(target[5:] < target[0])
    for spin in (-1.0, 0.0, 1.0):
        displacement = 1e-3 * (x[:, None] * tangent - radius * angle[:, None] * [1.0, 0.0, 0.0])
        theta = 1e-3 * (spin * d - x[:, None] / radius * [1.0, 0.0, 0.0])
        q = np.column_stack((displacement, theta))
        for option in ("N", "D"):
            fields = cell.fields(q, option)
            np.testing.assert_allclose(fields["S"][:, 5], target, rtol=1e-10, atol=0)
            np.testing.assert_allclose(fields["S"][:, 6], 0, rtol=0, atol=2e-13)
    # A nonconstant nodal spin about the physical fibre is a pure physical gauge.
    q = np.zeros((4, 6))
    q[:, 3:] = d * np.array([0.12, -0.09, 0.21, 0.03])[:, None]
    for option in ("N", "D"):
        gauge = cell.fields(q, option)
        for field in (gauge["v"], gauge["vs"], gauge["S"][:, :8]):
            np.testing.assert_allclose(field, 0, rtol=0, atol=2e-13)
        assert np.max(abs(gauge["S"][:, 8])) > 0
        energy = Element(nodes, d).recover(q, option, 0.25, 432e6, 0.0)["energy"]
        assert energy[:4].sum() < 1e-16 and energy[4] > 0


def test_same_six_nodes_distinguish_smooth_and_crease():
    # B5d controls.fold. Evaluate two one-sided parents only, never admit the joint.
    h = np.pi / 6
    angles = np.repeat([-h, h], 2)
    chords = np.c_[np.cos(angles), np.sin(angles), np.zeros(4)]
    nodes = np.vstack((-0.14 * chords[:2], np.zeros((2, 3)), 0.14 * chords[2:]))
    nodes[:, 2] = np.tile([-0.06, 0.06], 3)
    cells = np.array([[0, 2, 3, 1], [2, 4, 5, 3]])
    q = np.zeros((6, 6))
    q[2:4, 4] = -0.001
    a = np.repeat([-2 * h, 0, 2 * h], 2)
    continuous = np.c_[np.sin(a), -np.cos(a), np.zeros(6)]
    for option in ("N", "D"):
        for smooth in (True, False):
            energies = []
            traces = []
            for j, ids in enumerate(cells):
                sign = 2 * j - 1
                sides = continuous[ids] if smooth else np.tile([sign * np.sin(h), -np.cos(h), 0.0], (4, 1))
                cell = Element(nodes[ids], sides)
                recovered = cell.recover(q[ids], option, 0.0508, 22752699.06745559, 0.35)
                energies.append(recovered["energy"][:4])
                edge = Element(nodes[ids], sides, TIES).fields(q[ids], option)
                traces.append(edge["S"][3 - j, 7])
            physical = np.sum(energies, axis=0)
            jump = traces[1] - traces[0]
            if smooth:
                assert np.sum(physical) == 0 and jump == 0
            else:
                np.testing.assert_allclose(
                    physical[2:], [1.9727509830218786e-5, 0.0004994357894066178], rtol=1e-10, atol=0
                )
                np.testing.assert_allclose(physical.sum(), 0.0005191632992368366, rtol=1e-10, atol=0)
                np.testing.assert_allclose(jump, 0.001, rtol=0, atol=1e-11)
            print("B5d", option, "smooth" if smooth else "fold", float(physical.sum()), float(jump))


def test_unilateral_traces_and_gradient_variation():
    # Two distinct tangents, common edge. Same d,v in opposite boundary order.
    nodes = np.array([[0, 0, 0], [1, 0, 0.2], [1, 1, 0.3], [0, 1, 0], [2, 0, 0.2], [2, 1, 0.3]], float)
    directors = np.c_[-0.1 * nodes[:, 0], -0.04 * nodes[:, 1], np.ones(6)]
    directors /= np.linalg.norm(directors, axis=1)[:, None]
    q = np.sin(np.arange(36)).reshape(6, 6) * 0.001
    results = []
    for ids, sign in (([0, 1, 2, 3], 1), ([1, 4, 5, 2], -1)):
        pts = np.array([[sign, t] for t in (-1, -0.38, 0, 0.51, 1)])
        cell = Element(nodes[ids], directors[ids], pts)
        fields = cell.fields(q[ids], "D")
        results.append((cell.d, fields["v"], cell.ds[:, 1], fields["vs"][:, 1]))
        # Independent derivative of (T - d (d.T T))/rho, not the matrix dP.
        f, df = shape(pts)
        m = f @ directors[ids]
        w = np.cross(q[ids, 3:], directors[ids])
        rho = np.linalg.norm(m, axis=1)[:, None]
        delta = f @ w
        dr = np.sum(cell.d * delta, axis=1)[:, None]
        for j in range(2):
            dt = df[:, j] @ w
            ds = cell.ds[:, j]
            dl = np.sum(cell.d * (df[:, j] @ directors[ids]), axis=1)[:, None]
            expected = (
                dt - ds * dr - cell.d * np.sum(ds * delta + cell.d * dt, axis=1)[:, None] - fields["v"] * dl
            ) / rho
            np.testing.assert_allclose(fields["vs"][:, j], expected, atol=2e-13, rtol=0)
    for left, right in zip(*results):
        np.testing.assert_allclose(left, right, atol=2e-13, rtol=0)
