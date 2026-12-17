"""I4 coordination only. The physical channel cannot read the assembled operator."""

from __future__ import annotations

from dataclasses import asdict, replace
from fractions import Fraction as Q

import numpy as np

from ..assembly import require
from ..contracts import CheckEvidence
from . import HCTKernel, dofs, operators, q12


class VirtualInputs:
    def __init__(self, store, *allowed):
        self._read = store.read
        self._allowed = frozenset(allowed)
        self.seen = []

    def read(self, ref):
        require(ref in self._allowed, "Forbidden Q12 operand")
        self.seen.append(ref)
        return self._read(ref)


def _extra(a, aff, action, load, delta, name, operands):
    decision = q12.bound(aff.project(action), aff.project(load), delta)
    ref = a.store.record(name, dict(bounds=decision.record(), full=list(map(str, action))))
    return CheckEvidence(
        a.plan.scope,
        name,
        (*operands, ref),
        decision.status,
        decision.lower,
        decision.upper,
        q12.LIMIT,
        a.plan.addresses[aff.free[decision.peaks[0][0]]],
        (),
    )


def independent(reduction, lifted):
    a = reduction.assembly
    s = a.store
    aff = reduction.affine
    allowed = (lifted, a.f12, a.rule)
    inputs = VirtualInputs(s, *allowed)
    port = dofs.Port(s.scope, s.write, inputs)
    kernel = HCTKernel(port, a.rule)
    physical = kernel.independent(lifted, a.f12).evaluate(a.model, a.plan, *allowed)
    require(set(inputs.seen) == set(allowed), "Incomplete Q12 read set")
    read_set = s.record("virtual/reads", [asdict(x) for x in inputs.seen])
    proof = s.json(physical.operands[-1])
    require(proof["free"] == list(aff.free) and proof["exponent"] == 608, "Wrong Q12 projection")
    readings = proof["readings"]
    require(set(readings) == {"q12", "closed", "split"}, "Missing moment diagnostic")
    u = s.values(lifted)
    incidence = proof["incidence"]
    vectors = {name: [Q(int(x, 16), 1 << 608) for x in data] for name, data in proof["actions"].items()}
    delta = aff.projection_norm * 27 * incidence * max(map(lambda x: abs(Q(x)), u)) / (1 << 224)
    f12 = list(map(Q, s.values(a.f12)))
    for name in ("q12", "closed", "split"):
        require(len(vectors[name]) == len(u), "Truncated physical action")
        replay = q12.bound(aff.project(vectors[name]), aff.project(f12), delta)
        require(
            s.bytes(physical.operands[-1]) and dofs.pack(replay.record()) == dofs.pack(readings[name]),
            "Physical evidence does not reproduce",
        )
    checks = [replace(physical, operands=(*physical.operands, read_set))]
    # H3 supplementary cross-reading outside the isolated Q12 evaluation.
    f8 = list(map(Q, s.values(a.load)))
    checks.append(_extra(a, aff, vectors["closed"], f8, delta, "closed_f8", (lifted, a.load, physical.operands[-1])))
    if a.plate.nx == 80:
        action = [Q(0)] * len(u)
        for geo, cell in zip(a.plate.cells, a.plan.cells, strict=True):
            ids = cell.indices[9:]
            terms = operators.transverse192(geo.triangle, u[list(ids)])
            for j, v in zip(ids, terms, strict=True):
                action[j] += v
        error = 18 * incidence * aff.projection_norm * Q(max(abs(u))) * Q(116, 117 * (1 << 192))
        checks.append(_extra(a, aff, action, f8, error, "local192", (lifted, a.load, a.seal)))
    return checks, vectors["q12"], f12


def excluded(a):
    """P0 only. Excluded natural boundary work is a reaction oracle, never an applied load."""
    s = a.store
    port = dofs.Port(s.scope, s.write, s)
    result = np.zeros(len(a.plan.addresses))
    by_role = {r.role: r for r in s.staged() if r.role.endswith("/primary/excluded")}
    require(len(by_role) == len(a.plan.cells), "Missing P0 boundary data")
    for cell in a.plan.cells:
        role = f"load/{cell.parent}/primary/excluded"
        local = port.vector(by_role[port.prefix + role], role, (27,), "N,Nm")
        result[list(cell.indices)] += local * np.asarray(cell.signs)
    return result
