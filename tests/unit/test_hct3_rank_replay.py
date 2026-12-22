"""Cross-platform replay of the normalized HCT3 rank diagnostic."""

from dataclasses import asdict, replace
import math
from types import SimpleNamespace

import numpy as np
import pytest

from solveur.experimental.shells import assembly
from solveur.experimental.shells.hct3 import attestation, dofs, geometry, operators
from solveur.experimental.shells.validation import ComparisonStore
from test_hct3_traces import small


def _check(stored, current, *, p0=False):
    return attestation._rank_report({"checks": {"ratio": stored}}, current, p0)


def test_b1_transverse_rank_ratio_round_trip():
    # Identical parent 0 transverse matrices, distinct LAPACK Householder norms.
    windows = 0.00020497609974761246
    linux = 0.00020497609974762528
    assert _check(windows, linux) == windows
    assert _check(linux, windows) == linux
    assert _check(windows, windows) == windows


def test_rank_report_uses_spectral_scale_and_preserves_svd_rule():
    current = 0.25
    for direction in (-1, 1):
        edge = current + direction * math.ulp(1.0)
        assert _check(edge, current) == edge
        beyond = math.nextafter(edge, direction * math.inf)
        with pytest.raises(ValueError, match="HCT3 reported rank ratio"):
            _check(beyond, current)
        assert _check(beyond, current, p0=True) == beyond
        with pytest.raises(ValueError, match="HCT3 reported rank ratio"):
            _check(current + direction * 2e-11, current, p0=True)


def test_rank_report_rejects_malformed_and_threshold_crossing_values():
    floor = 1e-11
    above = math.nextafter(floor, math.inf)
    for p0 in (False, True):
        for value in (None, True, 1, "1", math.nan, math.inf, math.nextafter(1., math.inf)):
            with pytest.raises(ValueError, match="HCT3 reported rank ratio"):
                _check(value, 1., p0=p0)
        assert _check(above, above, p0=p0) == above
        for stored, current in ((floor, above), (above, floor), (above, math.nan)):
            with pytest.raises(ValueError, match="HCT3 reported rank ratio"):
                _check(stored, current, p0=p0)
        for record in (None, {}, {"checks": []}, {"checks": {}}):
            with pytest.raises(ValueError, match="HCT3 reported rank ratio"):
                attestation._rank_report(record, 1., p0)


def test_replay_still_binds_rank_and_triplets_after_ratio_roundoff():
    model, plate, plan, source, _ = small(one=True)
    geo, cell = plate.cells[0], plan.cells[0]
    blocks = operators.construct(geo.triangle, model.request.material.t, False)
    first, second = blocks.checks
    rounded = math.nextafter(first["ratio"], 1.)
    for rank, reason in ((6, "HCT3 signed triplets"), (5, "HCT3 producer binding .*/plane_drill/operator")):
        store = assembly.EvidenceStore(source.scope)
        port = dofs.Port(source.scope, store.write, store)
        for n in (3, 8, 12):
            nodes, weights = geometry.gauss(n)
            port.array(f"line/{n}/abscissae", nodes, "1")
            port.array(f"line/{n}/weights", weights, "1")
        saved = replace(blocks, checks=[dict(first, ratio=rounded, rank=rank), second])
        parts = tuple(operators.emit(port, 0, cell, geo, saved, k, k) for k in range(2))
        # Deliberately omit the triplets. A changed rank must fail even earlier.
        refs = [store.array("coo/row", np.array([], dtype=np.int64), "index"),
                store.array("coo/column", np.array([], dtype=np.int64), "index"),
                store.array("coo/values", np.array([], dtype=float), assembly.STIFFNESS)]
        stream = store.record("stream", dict(triplets=[asdict(v) for v in refs]))
        state = SimpleNamespace(model=model, plate=plate, plan=plan, blocks=parts, stream=stream)
        check = ComparisonStore(store)
        with pytest.raises(ValueError, match=reason):
            attestation.verify_projection(state, check, check.roles)
