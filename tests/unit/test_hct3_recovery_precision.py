"""Represented nodal data survive HCT3 recovery at every parent corner."""

from fractions import Fraction

import numpy as np
import pytest

from solveur.experimental.shells.hct3 import geometry, traces


@pytest.mark.numerical_unit
def test_nodal_values_and_slopes_with_different_scales():
    xy = np.array([[-.25, .125], [.75, -.125], [1.125, .875]])
    tiny = 2.**-68
    for sign in (-1., 1.):
        for perm in ((0, 1, 2), (1, 2, 0), (2, 0, 1)):
            tri = geometry.Triangle.from_points(xy[list(perm)], perm)
            state = np.zeros(27)
            anchor = perm.index(0)
            target = perm.index(1)
            state[3 * anchor] = state[9 + 3 * anchor] = sign * 2.**-10
            state[3 * target] = state[9 + 3 * target] = sign * tiny
            state[10 + 3 * target] = sign * tiny
            for k in range(3):
                for side, L in enumerate(((1., 0., 0.), (0., 1., 0.))):
                    vertex = (k + side) % 3
                    result = traces.fields(tri, .002, False, state, k, [L])
                    assert result['U'][0, 0] == state[3 * vertex]
                    assert result['w'][0] == state[9 + 3 * vertex]
                    assert np.array_equal(result['p'][0], state[10 + 3 * vertex:12 + 3 * vertex])


@pytest.mark.numerical_unit
def test_center_cancellation_and_small_shear_are_permutation_invariant():
    xy = np.array(((0., 0.), (1., 0.), (1., 1.)))
    a, tiny = 2.**-10, 2.**-68
    expect = float(Fraction(tiny) / 3)
    for perm in ((0, 1, 2), (1, 2, 0), (2, 0, 1)):
        tri = geometry.Triangle.from_points(xy[list(perm)], perm)
        state = np.zeros(27)
        for i, node in enumerate(perm):
            state[3*i] = (a, -a, tiny)[node]
        value = traces.fields(tri, .002, False, state, 0, [[0., 0., 1.]])
        assert value['U'][0, 0] == expect

    xy = ((0., 0.), (.0125, 0.), (.0125, .0125))
    tri = geometry.Triangle.from_points(xy)
    state = np.zeros(27)
    state[[0, 3]] = [a, tiny]
    expected_shear = float(-Fraction(tiny) / Fraction(.0125))
    for k in range(3):
        result = traces.fields(tri, .002, False, state, k, [[.5, .5, 0.]])
        assert result['eps'][0, 2] == expected_shear
