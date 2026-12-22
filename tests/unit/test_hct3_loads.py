"""Prescribed work on one or two local triangles from the primary conventions."""

import numpy as np
import pytest

from solveur.experimental.shells.hct3 import geometry, loads, operators, traces
from test_hct3_q12 import resource

pytestmark = pytest.mark.numerical_unit


def patch(outer=(True, True, True)):
    return geometry.CellGeometry(
        geometry.Triangle.from_points(
            [(0.0, 0.0), (0.125 + 0.1 / 8, 0.8 / 6 - 0.1 * 0.8 / 6), (0.0, 0.8 / 6)], (0, 8, 1)
        ),
        (0.0, 0.0),
        (1,),
        outer,
    )


def nodal(tri, kind):
    A = 1e-4
    _, D, S = operators.constants(0.02, True)

    def values(x, y):
        if kind == geometry.QUADRATIC:
            return (
                np.array(
                    [
                        x + 0.3 * y,
                        -0.2 * x + 0.5 * y,
                        -0.25,
                        x * x + 0.4 * x * y - 0.7 * y * y,
                        2 * x + 0.4 * y,
                        0.4 * x - 1.4 * y,
                        0,
                        0,
                    ]
                )
                * A
            )
        g = D / S * np.array([1 + 0.4 * y + 0.6 * x, 0.4 * x])
        p = g + np.array([2 * x + x * x - 0.5 * x * y, -0.25 * x * x])
        w = x * x * (1 + x / 3 - y / 4) + D / S * (x * (1 + 0.4 * y) + 0.3 * x * x)
        return np.array([0, 0, 0, w, *p, *g]) * A

    X = tri.points
    n = np.array([values(*x) for x in X])
    m = []
    for i, j in geometry.EDGES:
        mid = values(*((X[i] + X[j]) / 2))
        m.append(tri.signs[i] * tri.normal(i) @ (n[i, 4:6] + n[j, 4:6] + 4 * mid[4:6]) / 6)
    return np.r_[n[:, :3].ravel(), n[:, 3:6].ravel(), m, n[:, 6:].ravel()]


def test_pressure_twelve_columns():
    for X in ([(0, 0), (0.1, 0), (0.1, 0.1)], [(0, 0), (0.11, 0.01), (0.09, 0.11)]):
        cell = geometry.CellGeometry(geometry.Triangle.from_points(X), (0.2, 0.3), (0,), (False,) * 3)
        primary, second = loads.checked_loads(cell, geometry.PRESSURE, resource())
        for data in (primary, second):
            f = data.applied
            assert np.count_nonzero(f[9:21]) == 12 and not f[:9].any() and not f[21:].any()
            assert np.sum(f[[9, 12, 15]]) < 0
            delta = np.zeros(27)
            delta[18] = 1.0
            assert f @ delta != 0
            assert abs(f @ delta - (cell.triangle.dual * f) @ (cell.triangle.dual * delta)) == 0
        assert np.max(abs(primary.applied - second.applied)) <= 1e-12 * np.max(abs(second.applied))


def test_manufactured_body_and_edges():
    cell = patch()
    for kind in (geometry.QUADRATIC, geometry.CUBIC):
        u = nodal(cell.triangle, kind)
        primary, independent = loads.checked_loads(cell, kind, resource())
        for load in (primary, independent):
            assert load.natural.any()
            if kind == geometry.CUBIC:
                assert load.volume.any() and np.array_equal(load.excluded, load.edges[2])
                assert abs(load.excluded @ u) <= 1e-12 * np.linalg.norm(load.excluded) * np.linalg.norm(u)
            else:
                assert not load.volume.any() and not load.excluded.any()
        for k in range(3):
            L = np.array([[0.25, 0.25, 0.5], [0.5, 0.5, 0.0]])
            y = L @ cell.triangle.vertices(k)
            f = traces.fields(cell.triangle, 0.02, True, u, k, L)
            N, M, Q, _, _ = loads.manufactured(y, kind)
            for name, expected in [("N", N), ("M", M), ("Q", Q)]:
                error = np.max(abs(f[name] - expected))
                assert error <= 1e-8 * np.max(abs(expected))
            if kind == geometry.QUADRATIC:
                assert np.max(abs(f["RZ"] + 0.25e-4)) < 1e-12
            if kind == geometry.CUBIC and k == 2:
                assert np.max(abs(f["v"][1])) < 1e-12 and f["g"][1, 0] != 0


def test_virtual_work_and_opposite_tractions():
    for kind in (geometry.QUADRATIC, geometry.CUBIC):
        cell = patch()
        other = geometry.CellGeometry(
            geometry.Triangle.from_points([(0.0, 0.0), (0.125, 0.0), cell.triangle.xy[1]], (0, 7, 8)),
            (0.0, 0.0),
            (0,),
            (True,) * 3,
        )
        for rule in (None, resource()):
            left = loads.integrate(cell, kind, rule=rule)
            right = loads.integrate(other, kind, rule=rule)
            for load in (left, right):
                error = load.internal - load.applied - load.excluded
                assert np.max(abs(error)) <= 1e-12 * np.max(abs(load.internal))
                variation = np.cos(0.71 * (1 + np.arange(27)))
                assert abs(error @ variation) <= 1e-12 * np.linalg.norm(variation) * np.linalg.norm(load.internal)
            # Same physical nodes 0 and 8. Edge 01 on one side and 20 on the other.
            i = [0, 1, 2, 3, 4, 5, 9, 10, 11, 12, 13, 14, 18, 21, 22, 23, 24]
            j = [0, 1, 2, 6, 7, 8, 9, 10, 11, 15, 16, 17, 20, 21, 22, 25, 26]
            a, b = left.edges[0, i], right.edges[2, j]
            assert np.max(abs(a + b)) <= 1e-12 * np.max(abs(a))
            assert np.max(abs(a - b)) > np.max(abs(a))


def test_archived_local_loads():
    """Isolated rows of local8/local12 P1 and P2, and P0 local.json/local12.json."""
    reference = {
        "pressure": {
            "P1": [
                [
                    -2.4379341408821598e-05,
                    -5.803487602214051e-07,
                    -4.611392978830998e-07,
                    -4.248975441543645e-05,
                    1.3012203821187826e-07,
                    -6.882826272455125e-07,
                    -8.435864601600212e-05,
                    6.831488132983825e-07,
                    1.5818282722822948e-06,
                    -2.957363385198847e-07,
                    -6.305176890547654e-07,
                    3.674832774490783e-07,
                    0.0,
                    0.0,
                    0.0,
                    0.0,
                    0.0,
                    0.0,
                ],
                [
                    -2.4379341408821547e-05,
                    -5.803487602214034e-07,
                    -4.6113929788310295e-07,
                    -4.2489754415436445e-05,
                    1.3012203821187763e-07,
                    -6.882826272455124e-07,
                    -8.435864601600204e-05,
                    6.831488132983837e-07,
                    1.5818282722822944e-06,
                    -2.957363385198835e-07,
                    -6.305176890547591e-07,
                    3.6748327744907964e-07,
                    0.0,
                    0.0,
                    0.0,
                    0.0,
                    0.0,
                    0.0,
                ],
            ],
            "P2": [
                [
                    -2.0619643114542798e-05,
                    -5.417365831060905e-07,
                    -3.6280947339362897e-07,
                    -3.689325377017656e-05,
                    4.8482040910107014e-08,
                    -5.280642018210041e-07,
                    -7.314903223886734e-05,
                    7.376958336620192e-07,
                    1.237150726401499e-06,
                    -2.257374579456288e-07,
                    -5.367498311381406e-07,
                    2.8526300240465743e-07,
                    0.0,
                    0.0,
                    0.0,
                    0.0,
                    0.0,
                    0.0,
                ],
                [
                    -2.0619643114542787e-05,
                    -5.417365831060906e-07,
                    -3.6280947339362653e-07,
                    -3.689325377017654e-05,
                    4.848204091010864e-08,
                    -5.280642018210041e-07,
                    -7.314903223886731e-05,
                    7.376958336620154e-07,
                    1.2371507264014987e-06,
                    -2.2573745794562853e-07,
                    -5.367498311381382e-07,
                    2.852630024046559e-07,
                    0.0,
                    0.0,
                    0.0,
                    0.0,
                    0.0,
                    0.0,
                ],
            ],
        },
        "patches": {
            "1": [
                {
                    "volume": [
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                    ],
                    "natural": [
                        -11794.871794871791,
                        -358.9743589743589,
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        -11794.871794871793,
                        -358.97435897435895,
                        0.0,
                        1.4358974358974372,
                        2.2210734335705666e-16,
                        -2.0242054560304368e-16,
                        9.44339419200756e-16,
                        4.444854059289427e-16,
                        1.471647334031117e-16,
                        -1.435897435897434,
                        2.9565564668903082e-16,
                        -2.654126918244515e-16,
                        1.34379747801529e-16,
                        -1.0400903391910033e-15,
                        1.0803418803418803,
                        0.5401709401709404,
                        0.09572649572649576,
                        0.0,
                        0.0,
                        0.5401709401709404,
                        0.09572649572649576,
                    ],
                    "excluded": [
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                    ],
                },
                {
                    "volume": [
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                    ],
                    "natural": [
                        -11794.871794871795,
                        -358.974358974359,
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        -11794.871794871795,
                        -358.974358974359,
                        0.0,
                        1.4358974358974377,
                        -1.0755285551056204e-16,
                        2.0296264668928643e-16,
                        0.0,
                        0.0,
                        0.0,
                        -1.4358974358974306,
                        8.109832250191573e-17,
                        -3.0357660829594124e-17,
                        0.0,
                        0.0,
                        1.08034188034188,
                        0.54017094017094,
                        0.09572649572649573,
                        0.0,
                        0.0,
                        0.54017094017094,
                        0.09572649572649572,
                    ],
                    "excluded": [
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                    ],
                },
            ],
            "2": [
                {
                    "volume": [
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        -0.07447670940170933,
                        -0.02538396901709397,
                        0.0008008173472617904,
                        -1.0574188034188023,
                        0.024134449192782542,
                        0.022366726812282384,
                        1.103690384615385,
                        0.0014456499287748437,
                        -0.02317532193732197,
                        6.938893903907228e-18,
                        -3.642919299551295e-17,
                        -4.85722573273506e-17,
                        0.0477286918328585,
                        -0.007619301994301997,
                        0.04823990978157644,
                        -0.007403846153846156,
                        0.04793761870845206,
                        -0.007619301994301999,
                    ],
                    "natural": [
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                    ],
                    "excluded": [
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        -0.34735042735042476,
                        -0.003798670465336697,
                        -0.007759417537195468,
                        1.7556653177945792e-15,
                        5.878165757077722e-16,
                        2.946510941631319e-16,
                        -0.354643874643873,
                        0.00379867046533739,
                        0.007840455840455618,
                        2.7080594858795175e-16,
                        -1.2762274183635847e-15,
                        1.3447293447293451,
                        0.6761633428300097,
                        0.0,
                        0.0,
                        0.0,
                        0.6685660018993355,
                        0.0,
                    ],
                },
                {
                    "volume": [
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        -0.07447670940170988,
                        -0.025383969017094034,
                        0.0008008173472617809,
                        -1.0574188034188037,
                        0.024134449192782532,
                        0.02236672681228238,
                        1.1036903846153852,
                        0.00144564992877492,
                        -0.02317532193732194,
                        -2.2551405187698492e-17,
                        1.8214596497756474e-17,
                        2.0816681711721685e-17,
                        0.04772869183285852,
                        -0.007619301994301998,
                        0.04823990978157642,
                        -0.007403846153846153,
                        0.04793761870845206,
                        -0.007619301994301997,
                    ],
                    "natural": [
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                    ],
                    "excluded": [
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        -0.3473504273504248,
                        -0.0037986704653373005,
                        -0.007759417537195036,
                        0.0,
                        0.0,
                        0.0,
                        -0.354643874643869,
                        0.0037986704653372428,
                        0.007840455840455831,
                        0.0,
                        0.0,
                        1.3447293447293442,
                        0.6761633428300095,
                        0.0,
                        0.0,
                        0.0,
                        0.6685660018993351,
                        0.0,
                    ],
                },
            ],
        },
    }

    def compare(observed, archived, tag):
        norm = float(np.max(abs(np.asarray(archived))))
        error = float(np.max(abs(observed - archived)))
        print("LOCAL_LOAD", tag, error, norm)
        assert error <= 1e-12 * norm

    for name, C in (("P1", (0.1, 0.1)), ("P2", (0.11, 0.09))):
        tri = geometry.Triangle.from_points([(0, 0), (0.1, 0), C], (0, 9, 10))
        cell = geometry.CellGeometry(tri, (0.0, 0.0), (0,), (True, False, False))
        pair = loads.checked_loads(cell, geometry.PRESSURE, resource())
        for channel, load in enumerate(pair):
            compare(load.volume[9:], reference["pressure"][name][channel], name + str(channel))
    for case, kind in (("1", geometry.QUADRATIC), ("2", geometry.CUBIC)):
        cell = patch((False, False, True))
        for channel, load in enumerate(loads.checked_loads(cell, kind, resource())):
            for name in ("volume", "natural", "excluded"):
                compare(
                    getattr(load, name),
                    reference["patches"][case][channel][name],
                    "P0-" + case + "/" + str(channel) + "/" + name,
                )
