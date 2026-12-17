"""Experimental fixed-state HCT3 recovery into a separate evidence store."""

from __future__ import annotations

from dataclasses import asdict
import json

from .assembly import EvidenceStore, reference
from .contracts import DirectorBinding, Scope
from .hct3 import dofs, geometry, traces
from .mitc4d import MITC4DKernel
from .mitc4d.directors import ApprovedInput
from .model_io import _canonical
from .recovery_archive import ArchivedState


def recover_hct3(state: ArchivedState, model, requested):
    """Recover specific (parent, site-index) pairs from an authenticated I4 state.

    The producer plan is rebuilt and compared to the sealed I4 plan before
    evaluating any field. Results are staged in a separate store; the I4 store
    and its result decision are never modified. No smoothing is performed.
    """
    if not isinstance(state, ArchivedState) or not model.request.selection.plate:
        raise ValueError("An HCT3 archived state and model are required")
    s = state.scope
    if model.semantic_sha256 != s["semantic_sha256"]:
        raise ValueError("Request differs from archived state")
    scope = Scope(model.request.selection, s["semantic_sha256"], s["kernel_revision"],
                  s["storage_revision"], s["recovery_revision"], s["domain_revision"])
    if _canonical(asdict(scope)) != _canonical(s):
        raise ValueError("Scope mismatch")
    store = EvidenceStore(scope)
    port = dofs.Port(scope, store.write, store)
    plate = geometry.certify(model)
    plan = dofs.make_plan(model, plate, port)
    if _canonical(asdict(plan)) != _canonical(state.assembly["plan"]):
        raise ValueError("Rebuilt plan differs from I4")
    lifted = reference(state.lifted_ref)
    store.write(lifted, state.lifted_bytes)
    sites = []
    for parent, index in requested:
        if type(parent) is not int or type(index) is not int or not 0 <= parent < len(plan.cells):
            raise ValueError("Unknown parent")
        cell = plan.cells[parent]
        if not 0 <= index < len(cell.sites):
            raise ValueError("Unknown site")
        sites.append(cell.sites[index])
    fields = tuple(traces.Recovery(port, plate).sample(model, plan, lifted, tuple(sites)))
    store.commit()
    return fields, store


def recover_mitc4d(state: ArchivedState, model, requested):
    """Recover specified I4 Q4 sites with the sealed source and explicit N/D."""
    if not isinstance(state, ArchivedState) or model.request.selection.plate:
        raise ValueError("An MITC4D archived state and model are required")
    s = state.scope
    if model.semantic_sha256 != s["semantic_sha256"]:
        raise ValueError("Request differs from archived state")
    scope = Scope(model.request.selection, s["semantic_sha256"], s["kernel_revision"],
                  s["storage_revision"], s["recovery_revision"], s["domain_revision"])
    if _canonical(asdict(scope)) != _canonical(s):
        raise ValueError("Scope mismatch")
    src_ref = state.refs["director_source"]
    src = state.payloads[src_ref["sha256"]]
    chart_ref = state.assembly["plan"]["cells"][0]["reference_coordinates"]
    if state.refs.get(chart_ref["role"]) != chart_ref:
        raise ValueError("Unbound source chart")
    chart = json.loads(state.payloads[chart_ref["sha256"]])
    source = json.loads(src)
    approval = ApprovedInput(scope, DirectorBinding(**chart["source"]), src,
                             tuple(map(tuple, source["local"])), tuple(source["origin"]))
    store = EvidenceStore(scope)
    kernel = MITC4DKernel(approval, store.write, store)
    plan = kernel.plan(model)
    if _canonical(asdict(plan)) != _canonical(state.assembly["plan"]):
        raise ValueError("Rebuilt plan differs from I4")
    lifted = reference(state.lifted_ref)
    store.write(lifted, state.lifted_bytes)
    sites = []
    for parent, index in requested:
        if type(parent) is not int or type(index) is not int or not 0 <= parent < len(plan.cells):
            raise ValueError("Unknown parent")
        if not 0 <= index < len(plan.cells[parent].sites):
            raise ValueError("Unknown site")
        sites.append(plan.cells[parent].sites[index])
    fields = tuple(kernel.sample(model, plan, lifted, tuple(sites)))
    store.commit()
    return fields, store
