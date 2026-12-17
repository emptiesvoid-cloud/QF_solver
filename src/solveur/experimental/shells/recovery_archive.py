"""Read an explicitly pinned I4 lifted state without reopening its transaction.

This is a provenance reader, not a recovery or qualification implementation.
The caller supplies independently authenticated archive and result digests.
"""

from __future__ import annotations

import hashlib
import json
import math
from dataclasses import dataclass
from pathlib import Path
from zipfile import ZipFile

import numpy as np


def _digest(data):
    return hashlib.sha256(data).hexdigest()


@dataclass(frozen=True)
class ArchivedState:
    scope: dict
    result: dict
    solution: dict
    assembly: dict
    lifted_ref: dict
    lifted_bytes: bytes
    refs: dict
    payloads: dict


def read_lifted(path, *, archive_sha256, result_sha256, selection):
    """Authenticate the entire archive and follow result → solution → lifted.

    ``selection`` is the complete expected selection mapping, including the
    mandatory N or D choice. A digest or matching vector alone cannot choose it.
    No scientific status is inferred from successfully reading the bytes.
    """
    admitted = (
        {"formulation": "QF-HCT3", "resolved_id": "QF-HCT3", "stabilization": None},
        *({"formulation": "QF-MITC4D", "resolved_id": "QF-MITC4D-" + v, "stabilization": v}
          for v in ("N", "D")),
    )
    if selection not in admitted:
        raise ValueError("Explicit supported selection required")
    raw = Path(path).read_bytes()
    if _digest(raw) != archive_sha256:
        raise ValueError("Archive digest mismatch")
    from io import BytesIO

    with ZipFile(BytesIO(raw)) as archive:
        names = archive.namelist()
        if len(set(names)) != len(names):
            raise ValueError("Duplicate archive member")
        inventory = json.loads(archive.read("inventory.json"))
        refs = inventory.get("refs", inventory.get("operands"))
        if inventory.get("state", inventory.get("kind")) != "COMMITTED" or not isinstance(refs, list):
            raise ValueError("Not a committed I4 store")
        scope = inventory["scope"]
        if scope["selection"] != selection:
            raise ValueError("Selection mismatch")
        revisions = (("hct3-ter-q8/1", "hct3-native/1") if selection["stabilization"] is None
                     else ("mitc4d-m2g/1", "mitc4d-native/1"))
        if (scope["kernel_revision"], scope["recovery_revision"], scope["storage_revision"],
            scope["domain_revision"]) != (*revisions, "native-i4/1", "shell-input/2"):
            raise ValueError("Revision mismatch")
        by_role = {ref["role"]: ref for ref in refs}
        if len(by_role) != len(refs):
            raise ValueError("Duplicate operand role")
        hashes = {ref["sha256"] for ref in refs}
        if set(names) != {"inventory.json", *("bytes/" + h for h in hashes)}:
            raise ValueError("Archive inventory mismatch")
        payloads = {}
        for digest in hashes:
            payload = archive.read("bytes/" + digest)
            if _digest(payload) != digest:
                raise ValueError("Operand digest mismatch")
            payloads[digest] = payload

    def resolve(ref):
        if by_role.get(ref["role"]) != ref:
            raise ValueError("Unbound operand reference")
        return payloads[ref["sha256"]]

    result_ref = by_role.get("result")
    if result_ref is None or result_ref["sha256"] != result_sha256:
        raise ValueError("Result digest mismatch")
    result = json.loads(resolve(result_ref))
    solution = json.loads(resolve(result["solution"]))
    reduction = json.loads(resolve(solution["reduction"]))
    assembly = json.loads(resolve(reduction["assembly"]))
    trace = solution["trace"]
    if trace["scope"] != scope:
        raise ValueError("Solution scope mismatch")
    if assembly["plan"]["scope"] != scope:
        raise ValueError("Assembly scope mismatch")
    ref = trace["lifted_solution"]
    data = resolve(ref)
    plate = selection.get("resolved_id") == "QF-HCT3"
    expected = ("<f8/C", "m,1", "plate") if plate else ("binary64-le-C", "m,rad", "global")
    if (ref["representation"], ref["unit"], ref["frame"]) != expected:
        raise ValueError("Lifted state metadata mismatch")
    scope_bytes = json.dumps(scope, sort_keys=True, allow_nan=False, separators=(",", ":")).encode("utf-8")
    expected_role = _digest(scope_bytes) + "/lifted" if plate else "lifted_solution"
    if ref["role"] != expected_role or ref["shape"] != [len(assembly["plan"]["addresses"])]:
        raise ValueError("Lifted state identity mismatch")
    if len(ref["shape"]) != 1 or len(data) != 8 * math.prod(ref["shape"]):
        raise ValueError("Lifted state shape mismatch")
    if not np.isfinite(np.frombuffer(data, dtype="<f8")).all():
        raise ValueError("Nonfinite lifted state")
    return ArchivedState(scope, result, solution, assembly, ref, data, by_role, payloads)
