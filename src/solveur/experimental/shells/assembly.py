"""Private evidence storage for an experimental shell execution.

This component alone does not assemble, dispatch, or authorize a solve. A caller
must validate the independent authority, plan and complete streams before commit.
"""

from __future__ import annotations

import hashlib
import math
from typing import Iterable

import numpy as np

from .contracts import OperandRef, Scope


class EvidenceStore:
    """One execution and one scope; full references, not role names, are keys.

    Staged bytes are readable to the producer for immediate verification but
    are not available through the committed view until the caller closes its
    transaction. A failed operation must be aborted by the caller.
    """

    def __init__(self, scope: Scope):
        if not isinstance(scope, Scope):
            raise TypeError("An explicit scope is required")
        self.scope = scope
        self._data: dict[OperandRef, bytes] = {}
        self._state = "OPEN"

    @staticmethod
    def _validate(ref: OperandRef, payload: bytes) -> None:
        if not isinstance(ref, OperandRef) or not isinstance(payload, bytes):
            raise TypeError("An operand reference and immutable bytes are required")
        if hashlib.sha256(payload).hexdigest() != ref.sha256:
            raise ValueError("Operand digest mismatch")
        if ref.representation in ("<f8/C", "binary64-le-C"):
            if len(payload) != 8 * math.prod(ref.shape):
                raise ValueError("Operand shape and length mismatch")
            if not np.isfinite(np.frombuffer(payload, dtype="<f8")).all():
                raise ValueError("Nonfinite operand")

    def write(self, ref: OperandRef, payload: bytes) -> None:
        if self._state != "OPEN":
            raise RuntimeError("Evidence transaction is not open")
        self._validate(ref, payload)
        previous = self._data.get(ref)
        if previous is not None and previous != payload:
            raise ValueError("Operand reference cannot be rebound")
        self._data[ref] = payload

    def read(self, ref: OperandRef) -> Iterable[bytes]:
        if self._state == "ABORTED":
            raise RuntimeError("Aborted evidence is unavailable")
        try:
            payload = self._data[ref]
        except KeyError as exc:
            raise ValueError("Unknown operand reference") from exc
        self._validate(ref, payload)
        return (payload,)

    def commit(self) -> None:
        if self._state != "OPEN":
            raise RuntimeError("Evidence transaction is not open")
        for ref, payload in self._data.items():
            self._validate(ref, payload)
        self._state = "COMMITTED"

    def committed_read(self, ref: OperandRef) -> Iterable[bytes]:
        if self._state != "COMMITTED":
            raise RuntimeError("Evidence is not committed")
        return self.read(ref)

    def abort(self) -> None:
        if self._state != "OPEN":
            raise RuntimeError("Evidence transaction is not open")
        self._data.clear()
        self._state = "ABORTED"
