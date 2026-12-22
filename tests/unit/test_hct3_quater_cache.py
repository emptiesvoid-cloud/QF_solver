"""Exact recovery precontraction is independent of cache history."""

import numpy as np
import pytest

from solveur.experimental.shells.hct3 import geometry, traces


@pytest.mark.numerical_unit
def test_recovery_cache_changes_eviction_and_input_mutation():
    tri = geometry.Triangle.from_points(((-.25, .125), (.75, -.125), (1.125, .875)))
    sites = [[1., 0., 0.], [.5, .5, 0.], [.125, .375, .5]]
    state = np.array([((i * 13) % 31 - 14) * 2.**-13 for i in range(27)])
    state[0], state[3], state[9], state[12] = 2.**-10, 2.**-68, -2.**-10, -2.**-68

    def fields():
        return traces.fields(tri, .002, False, state, 1, sites)

    traces._prepare_recovery.cache_clear()
    expected = fields()
    warm = fields()
    assert all(warm[key].tobytes() == expected[key].tobytes() for key in expected)
    assert traces._prepare_recovery.cache_info().hits >= 1

    original = state.copy()
    for i in range(129):
        state[3] = (i + 1) * 2.**-68
        fields()
    state[:] = original
    after_eviction = fields()
    assert all(after_eviction[key].tobytes() == expected[key].tobytes() for key in expected)
    state[3] = -2.**-68
    changed = fields()
    traces._prepare_recovery.cache_clear()
    fresh = fields()
    assert all(fresh[key].tobytes() == changed[key].tobytes() for key in changed)
    assert changed['U'][0, 0] == -2.**-68
