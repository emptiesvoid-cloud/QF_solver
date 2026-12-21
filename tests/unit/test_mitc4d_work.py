"""M2-J A2. Frozen local state only, no native execution or campaign authority."""

import json
from pathlib import Path

import numpy as np

from solveur.experimental.shells.mitc4d import work
from solveur.experimental.shells.mitc4d.geometry import DomainError


def test_archived_drill_work_has_two_distinct_readings():
    data = json.loads(Path(__file__).with_name("mitc4d_work_47.json").read_bytes())
    rows = np.array(data["rows"]).reshape(4, 24, 1)
    weights = np.array(data["weights"])
    law = np.array([[data["law"]]])
    high = np.array(data["high"]).reshape(24, 24)
    q = np.array(data["q"])
    direct = data["direct"]
    low = work.low_coefficients(rows, law, weights, high)
    detail = work.evaluate(rows, law, weights, high, low, q, direct)
    # Native rejection must remain visible, even with exact evaluation of H.
    assert abs(data["matrix"] - direct) / direct == 8.275619985399502e-6
    assert 5.0941308842e-6 < detail["stored_relative"] < 5.0941308843e-6
    assert 1.06199746e-11 < detail["relative"] < 1.06199748e-11
    assert abs(detail["residual_J"]) <= detail["bound_J"] < 4.53e-37
    assert detail["diagnostic"] == "WITHIN"
    assert work.evaluate(rows, law, weights, high, low, q, 2 * direct)["diagnostic"] == "OUTSIDE"
    assert work.evaluate(rows, law, weights, high, low, np.zeros(24), 0.0)["diagnostic"] == "EXACT_ZERO"
    index = np.argmax(abs(low))
    low.flat[index] = np.nextafter(low.flat[index], np.inf)
    with np.testing.assert_raises(DomainError):
        work.evaluate(rows, law, weights, high, low, q, direct)
