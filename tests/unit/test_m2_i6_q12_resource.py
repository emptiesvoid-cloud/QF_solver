"""Packaging checks only: no assembly or global mechanical solve."""

import hashlib

import pytest

from solveur.experimental.shells.hct3 import q12, resources


def test_packaged_q12_preserves_sealed_archive_and_arrays():
    data = resources.sealed_q12_bytes()
    assert len(data) == 2385
    assert hashlib.sha256(data).hexdigest() == q12.RULE_SHA
    rule = q12.Rule.load(data)
    assert rule.L.shape == (144, 3)
    assert rule.weights.shape == (144,)
    assert not rule.L.flags.writeable
    assert not rule.weights.flags.writeable


def test_packaged_q12_rejects_modified_resource(monkeypatch):
    class ModifiedResource:
        def joinpath(self, name):
            return self

        def read_bytes(self):
            return b"modified sealed quadrature"

    monkeypatch.setattr(resources, "files", lambda package: ModifiedResource())
    with pytest.raises(ValueError, match="Invalid Q12 resource"):
        resources.sealed_q12_bytes()
