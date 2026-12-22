"""Synthetic I4 storage tests: no assembly or global solve."""

from dataclasses import replace
import hashlib

import numpy as np
import pytest

from solveur.experimental.shells.assembly import EvidenceStore
from solveur.experimental.shells.catalog import Selection, ShellIdentity
from solveur.experimental.shells.contracts import OperandRef, Scope


def scope():
    return Scope(Selection("QF-MITC4D", "N", ShellIdentity.MITC4D_N), "1" * 64,
                 "mitc4d-m2g/1", "private-test/1", "mitc4d-native/1")


def ref(raw, role="stiffness", shape=(2,)):
    return OperandRef(role, hashlib.sha256(raw).hexdigest(), shape, "binary64-le-C", "SI", "global")


def test_evidence_is_immutable_and_requires_full_reference():
    store = EvidenceStore(scope())
    a = np.array([1.0, -0.0], dtype="<f8").tobytes()
    b = np.array([2.0, 0.0], dtype="<f8").tobytes()
    ra, rb = ref(a), ref(b)
    store.write(ra, a)
    store.write(rb, b)
    assert b"".join(store.read(ra)) == a
    assert b"".join(store.read(rb)) == b
    with pytest.raises(ValueError):
        tuple(store.read(replace(ra, unit="wrong")))
    with pytest.raises(RuntimeError):
        tuple(store.committed_read(ra))
    store.commit()
    assert b"".join(store.committed_read(ra)) == a
    with pytest.raises(RuntimeError):
        store.write(ra, a)


def test_evidence_abort_prevents_publication():
    store = EvidenceStore(scope())
    raw = np.array([1.0, 2.0], dtype="<f8").tobytes()
    r = ref(raw)
    store.write(r, raw)
    store.abort()
    with pytest.raises(RuntimeError):
        tuple(store.read(r))
    with pytest.raises(RuntimeError):
        store.commit()
    with pytest.raises(RuntimeError):
        tuple(store.committed_read(r))


def test_evidence_rejects_malformed_and_nonfinite_binary64():
    store = EvidenceStore(scope())
    raw = np.array([1.0, 2.0], dtype="<f8").tobytes()
    with pytest.raises(ValueError, match="digest"):
        store.write(ref(raw), bytes([raw[0] ^ 1]) + raw[1:])
    with pytest.raises(ValueError, match="length"):
        store.write(ref(raw, shape=(3,)), raw)
    bad = np.array([float("nan"), 0.0], dtype="<f8").tobytes()
    with pytest.raises(ValueError, match="Nonfinite"):
        store.write(ref(bad), bad)
