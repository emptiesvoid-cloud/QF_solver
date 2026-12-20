"""Read an explicitly pinned I4 lifted state without reopening its transaction.

This is a provenance reader, not a recovery or qualification implementation.
The caller supplies independently authenticated archive and result digests.
"""

from __future__ import annotations

import hashlib
import json
import math
from dataclasses import asdict, dataclass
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


def restore_native_run(state: ArchivedState, model):
    """Keep adverse evidence inspectable while enforcing the release scope on success."""
    from .catalog import require_release_family

    run = _replay_native_run(state, model)
    if run.decision == "PASS":
        require_release_family(run.solution.reduction.assembly.model.request.selection, "archive")
    return run


def _replay_native_run(state: ArchivedState, model):
    """Rehydrate and verify an authenticated I4 run without assembling or solving.

    The caller must first use read_lifted with independently trusted pins.
    Every stored reference is rechecked and the original I4 verification methods
    validate the reconstructed assembly, reduction, trace and result seals.
    """
    from fractions import Fraction

    from .assembly import Assembly, EvidenceStore, reference
    from .constraints import Reduction
    from .contracts import (CellMap, CheckEvidence, ConstraintSet, Contribution, GeneralizedLoad, KinematicPlan,
                            NodalSupport, Reaction, Scope, ShellResult, Site, SystemTrace)
    from .hct3 import dofs, geometry
    from .model import Address
    from .model_io import _canonical
    from .results import NativeRun
    from .solver import Solution

    if not isinstance(state, ArchivedState) or model.semantic_sha256 != state.scope["semantic_sha256"]:
        raise ValueError("Wrong archived request")
    s = state.scope
    scope = Scope(model.request.selection, s["semantic_sha256"], s["kernel_revision"], s["storage_revision"],
                  s["recovery_revision"], s["domain_revision"])
    if _canonical(asdict(scope)) != _canonical(s):
        raise ValueError("Wrong archived selection")
    store = EvidenceStore(scope)
    for role, item in state.refs.items():
        if role != item["role"]:
            raise ValueError("Wrong operand role")
        ref = reference(item)
        if ref.sha256 not in state.payloads:
            raise ValueError("Missing archived payload")
        store.write(ref, state.payloads[ref.sha256])
    store.commit()

    def r(item):
        if item is None:
            return None
        if state.refs.get(item["role"]) != item:
            raise ValueError("Unbound operand")
        return reference(item)

    def address(item):
        return Address(item["dof"], item["node"], tuple(item["edge"]) if item["edge"] is not None else None)

    def site(item):
        return Site(item["parent"], item["kind"], item["index"], tuple(item["natural"]), tuple(item["position"]),
                    r(item["frame"]), item["sector"], item["face"], item["weight_reference"], item["weight_physical"])

    # Re-check detached decoded objects too. A successful byte read conveys no verdict.
    if not {"assembly", "solution", "result"} <= state.refs.keys():
        raise ValueError("Missing archived record")
    for role, record in (("assembly", state.assembly), ("solution", state.solution), ("result", state.result)):
        if store.bytes(r(state.refs[role])) != _canonical(record):
            raise ValueError("Detached archived " + role)
    lifted = state.solution["trace"]["lifted_solution"]
    if state.lifted_ref != lifted or store.bytes(r(lifted)) != state.lifted_bytes:
        raise ValueError("Detached archived displacement")

    a = state.assembly
    p = a["plan"]
    if p["scope"] != s:
        raise ValueError("Wrong plan scope")
    cells = tuple(CellMap(c["parent"], tuple(c["indices"]), tuple(c["signs"]), r(c["reference_coordinates"]),
                          tuple(site(x) for x in c["sites"])) for c in p["cells"])
    plan = KinematicPlan(scope, tuple(address(x) for x in p["addresses"]), tuple(p["scales"]), cells)
    c = a["constraints"]
    constraints = ConstraintSet(scope, *(r(c[k]) for k in ("equations", "prescribed", "lifting", "free_basis",
                                                             "permutation", "dual")),
                                tuple(r(x) for x in c["natural_boundaries"]))
    blocks = tuple(Contribution(scope, x["parent"], x["mechanism"], x["sequence"], r(x["operator"]),
                                r(x["stiffness"])) for x in a["blocks"])
    loads = []
    for item in a["loads"]:
        support = item["support"]
        if isinstance(support, dict):
            support = NodalSupport(support["node"], tuple(support["rows"]))
        loads.append(GeneralizedLoad(scope, item["parent"], item["channel"], support, r(item["values"])))
    refs = [r(x) for x in a["refs"]]
    plate = geometry.certify(model) if scope.selection.plate else None
    assembly = Assembly(model, store, plan, constraints, blocks, tuple(loads), *refs[:6], plate,
                        refs[6], refs[7], r(state.refs["assembly"]))
    red_data = store.json(r(state.solution["reduction"]))
    aff = red_data["affine"]
    def pairs(rows):
        return tuple(tuple(tuple(pair) for pair in row) for row in rows)
    affine = dofs.Affine(tuple(aff["pivots"]), tuple(aff["free"]), tuple(aff["lift"]), pairs(aff["rows"]),
                         pairs(aff["equations"]))
    reduction = Reduction(assembly, affine, tuple(red_data["order"]), *(r(x) for x in red_data["operands"]),
                          r(state.solution["reduction"]))
    tr = state.solution["trace"]
    if tr["scope"] != s or _canonical(tr["constraints"]) != _canonical(asdict(constraints)):
        raise ValueError("Wrong trace scope or constraints")
    trace = SystemTrace(scope, r(tr["raw"]), r(tr["stored"]), r(tr["load"]), constraints, r(tr["reduced"]),
                        r(tr["reduced_load"]), r(tr["scaling"]), r(tr["engine_matrix"]), r(tr["engine_rhs"]),
                        r(tr["engine_options"]), tuple(r(x) for x in tr["factor_checks"]), r(tr["raw_solution"]),
                        r(tr["lifted_solution"]))
    solution = Solution(reduction, trace, r(state.solution["permuted"]), r(state.solution["free"]),
                        r(state.result["solution"]))
    checks = tuple(CheckEvidence(scope, x["check"], tuple(r(v) for v in x["operands"]), x["decision"],
                                 *(None if x[k] is None else Fraction(x[k]) for k in ("lower", "upper", "limit")),
                                 None if x["peak"] is None else address(x["peak"]), tuple(x["warnings"]))
                   for x in state.result["checks"])
    reactions = tuple(Reaction(scope, address(x["address"]), r(x["value"]), tuple(x["origin"]))
                      for x in state.result["reactions"])
    result = ShellResult(trace, checks, reactions, (), tuple(state.result["warnings"]))
    run = NativeRun(solution, result, state.result["decision"], r(state.refs["result"]))
    run.verify()
    return run
