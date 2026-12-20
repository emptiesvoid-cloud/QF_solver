"""Read-only replay of physical inputs and generated evidence, without entering an engine."""

from __future__ import annotations

from dataclasses import asdict, replace

import numpy as np

from . import assembly, constraints, mitc4d
from .assembly import EvidenceStore, reference, require
from .contracts import DirectorBinding
from .hct3 import dofs
from .mitc4d import loads, work
from .model import Address
from .model_io import _canonical, verified_document


class ComparisonStore(EvidenceStore):
    """Treat every output of the ordinary producer as an assertion on the source.

    Re-evaluation uses exactly the same recording primitives. No writes, repairs,
    changes of state or read-through of a newly generated value are possible.
    """

    def __init__(self, source):
        super().__init__(source.scope)
        self.source = source
        refs = source.references()
        self.roles = {ref.role: ref for ref in refs}
        require(len(self.roles) == len(refs), "Duplicate native evidence role")

    def read(self, ref):
        return self.source.read(ref)

    def write(self, ref, payload):
        require(self.roles.get(ref.role) == ref and self.source.bytes(ref) == payload,
                "Replayed evidence differs: " + ref.role)

    def references(self):
        return self.source.references()

    def staged(self):
        # The P0 reaction oracle enumerates the excluded natural loads.
        return self.references()


def checked_solution(solution):
    """Share immutable operand references but compare all regenerated records."""
    r = solution.reduction
    a = r.assembly
    view = replace(a, store=ComparisonStore(a.store))
    return replace(solution, reduction=replace(r, assembly=view))


def _shell_inputs(a, check):
    model, plan = a.model, a.plan
    req = model.request
    keys = tuple(Address(d, node=i) for i in range(len(req.nodes)) for d in req.selection.nodal_dofs)
    require(plan.addresses == keys and len(plan.cells) == len(req.elements), "Shell address order")
    require(a.f12 is None and a.rule is None and a.pair_order is None, "Unexpected plate data")
    require(plan.scope.kernel_revision == mitc4d.KERNEL_REVISION
            and plan.scope.recovery_revision == mitc4d.RECOVERY_REVISION, "Shell revision")
    require("authority" in check.roles and "director_source" in check.roles, "Missing director evidence")
    authority = check.json(check.roles["authority"])
    source = check.roles["director_source"]
    binding = DirectorBinding(**authority["binding"])
    binding.require_model(model, check.bytes(source))
    require(authority["scope"] == asdict(plan.scope), "Wrong director scope")
    # Consistency with the recorded chart is distinct from outside campaign approval.
    assembly.verify_source_chart(model, check.bytes(source), authority["local"], authority["origin"])
    local = np.asarray(authority["local"])
    origin = np.asarray(authority["origin"])
    require(local.shape == (len(req.nodes), 3) and origin.shape == (3,)
            and np.array_equal(local + origin, req.nodes), "Wrong source translation")
    for p, cell in enumerate(plan.cells):
        chart = check.json(cell.reference_coordinates)
        ids = req.elements[p].nodes
        require(cell.indices == tuple(6 * i + j for i in ids for j in range(6))
                and cell.signs == (1,) * 24 and reference(chart["source_bytes"]) == source
                and chart["source"] == authority["binding"] and chart["scope"] == authority["scope"]
                and np.array_equal(chart["origin_m"], origin)
                and np.array_equal(chart["local_m"], local[list(ids)])
                and _canonical(chart["actions"]) == _canonical(loads.action_records(model, p)),
                "Unlinked shell chart or load rule")

    def array(role, values, unit, frame):
        buf = np.asarray(values, dtype="<f8")
        return check.capture(role, buf.tobytes(), buf.shape, mitc4d.FLOAT64, unit, frame)

    def record(role, obj, unit="1"):
        return check.capture(role, _canonical(obj), (), "json-utf8", unit, "global")

    # Recreate every slot from the request first, including exact nodal cancellation.
    # The independent resultant rules and the original scatter order are then replayed.
    expected = loads.load_stream(model, plan.scope, array)
    require(a.loads == expected, "Shell load provenance")
    require(a.constraints == loads.constraints(model, plan, record), "Shell support provenance")
    return assembly._shell_loads(model, check, plan, expected)


def _plate_inputs(a, check):
    # Archived Legendre weights can differ by ulps between NumPy versions.
    # Preserve the captured bytes and scatter. Recheck the local resultants
    # in the existing primary/independent load norm, never by rewriting weights.
    from .hct3.loads import checked_loads
    from .hct3.q12 import Rule

    port = dofs.Port(check.scope, check.write, check)
    plan = dofs.make_plan(a.model, a.plate, port)
    require(plan == a.plan, "Plate load map")
    rule = Rule.load(port.read(a.rule, "Q12", (), "npz", "1"))
    streams = iter(a.loads)
    for i, geo in enumerate(a.plate.cells):
        pair = checked_loads(geo, a.plate.law, rule)
        for channel, load in zip(("primary", "independent"), pair, strict=True):
            for name in ("volume", "natural", "excluded") if a.plate.p0 else ("volume",):
                role = f"load/{i}/{channel}/{name}"
                if name == "excluded":
                    require(port.prefix + role in check.roles, "Missing excluded load")
                    ref = check.roles[port.prefix + role]
                else:
                    item = next(streams, None)
                    require(item is not None, "Missing plate load")
                    ref = item.values
                stored = port.vector(ref, role, (27,), "N,Nm")
                expected = getattr(load, name) * geo.triangle.dual
                require(np.max(abs(stored - expected)) <= 1e-12 * np.max(abs(expected)),
                        "Plate load differs from prescribed field")
    return assembly._plate_loads(port, plan, a.loads, a.plate)


def verify_inputs(solution):
    """Rebuild loads from the bound request, including the constrained components."""
    r = solution.reduction
    a = r.assembly
    check = a.store if isinstance(a.store, ComparisonStore) else ComparisonStore(a.store)
    check.record("request", verified_document(a.model))
    require(check.scope.storage_revision == assembly.STORAGE, "Unsupported storage")
    if a.model.source_bytes is None:
        require("original" not in check.roles, "Unbound input bytes")
    else:
        check.capture("original", a.model.source_bytes, (), "source-bytes", "1")
    inventory = tuple(reference(x) for x in check.json(a.inventory))
    names = {x.role: x for x in inventory}
    require(len(names) == len(inventory) and all(check.roles.get(k) == v for k, v in names.items()),
            "Producer inventory binding")
    for ref in (a.load, a.stored, a.raw, a.stream, *(item.values for item in a.loads)):
        require(names.get(ref.role) == ref, "Missing producer evidence")
    expected = _plate_inputs(a, check) if a.plate is not None else _shell_inputs(a, check)
    require(expected == (a.load, a.f12), "Full load mismatch")
    require(solution.trace.load == a.load, "Detached consumed load")
    if a.plate is not None:
        from .hct3.attestation import verify_projection

        verify_projection(a, check, names)
    # Reuse the recorded constrained and free maps, including the affine lift.
    aff, order = constraints._kinematics(replace(a, store=check))
    require((aff, order) == (r.affine, r.order), "Wrong physical reduction")
    low = {name for name in check.roles if name.startswith(work.PREFIX)}
    require(low == {name for name in names if name.startswith(work.PREFIX)}, "Detached work expansion")


def legacy_work(a):
    """I4 predates the diagnostic expansion. Only an unexpanded readback can use this form."""
    return a.plate is None and not any(x.role.startswith(work.PREFIX) for x in a.store.references())
