"""Cumulative guards for stored, reduced, consumed and independent actions."""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction as Q
import math

import numpy as np

from .assembly import require
from .constraints import read_decimal, rigid_modes, row_matrix
from .contracts import CheckEvidence, OperandRef
from .hct3 import operators, q12, residual
from .mitc4d.balance import direct_action


HISTORY = (
    "P2-12 / P3-01 AC80 WARNING: Q12 9.995668207029499e-9, margin 0.04332%, w 21667",
    "Excluded alternative FAIL 1.1240805893777715e-8 at 21667 (224 and 320 bits)",
    "P3-03 raw reduced FAIL 1.002974592e-8. P3-04 previous Q12 FAIL 1.377155347e-8",
)
SHELL_HISTORY = (
    "N03-N/D excluded, mixed shear FAIL. Lot07 forbidden",
    "Scordelis-Lo 20x20 FAIL, 40x40 displacements only. Local curved shear INCONCLUSIVE",
)


def required_names(*, plate, local192=False):
    names = {"factorization", "engine", "permuted", "reduced", "assembled", "balance"}
    if plate:
        names.update(("independent_Q12", "closed_f8"))
        if local192:
            names.add("local192")
    else:
        names.add("strain")
    return names


def aggregate(checks, required):
    return combine([(c.check, c.decision) for c in checks], required)


def combine(items, required):
    """Same vetoes for native and serialized checks. Claims alone never authorize recovery."""
    decisions = dict(items)
    require(len(decisions) == len(items), "Duplicate decision")
    if "FAIL" in decisions.values():
        return "FAIL"
    if not required or not set(required) <= decisions.keys() or "NOT_RUN" in decisions.values():
        return "NOT_RUN"
    if set(decisions) != set(required) or any(v != "PASS" for v in decisions.values()):
        return "INCONCLUSIVE"
    return "PASS"


def entries(matrix):
    coo = matrix.tocoo()
    return tuple((int(i), int(j), v) for i, j, v in zip(coo.row, coo.col, coo.data, strict=True))


def _check(a, label, bounds, operands, addresses, left, right):
    proof = a.store.record(
        "guard/" + label, dict(bounds=bounds.record(), left=list(map(str, left)), right=list(map(str, right)))
    )
    return CheckEvidence(
        a.plan.scope,
        label,
        (*operands, proof),
        bounds.status,
        bounds.lower,
        bounds.upper,
        q12.LIMIT,
        addresses[bounds.peaks[0][0]],
        (),
    )


def algebraic(solution):
    """Check all actual algebraic systems, including the working decimal digits."""
    solution.verify()
    r = solution.reduction
    a = r.assembly
    s = a.store
    t = solution.trace
    if a.plate is None:
        from .mitc4d.projection import verify_system

        verify_system(solution)
    checks = []
    for label, matrix, load, state, order in (
        ("reduced", r.kr, r.fr, solution.free, range(len(r.order))),
        ("permuted", r.kp, r.fp, solution.permuted, r.order),
        ("engine", t.engine_matrix, t.engine_rhs, t.raw_solution, r.order),
    ):
        if r.decimal:
            values = read_decimal(s, matrix)
            if label == "engine":
                values.update({(j, i): x for (i, j), x in values.items() if i != j})
            terms = tuple((i, j, x) for (i, j), x in values.items())
            u = read_decimal(s, state)
            f = read_decimal(s, load)
        else:
            terms = entries(s.unpack(matrix))
            u = s.values(state)
            f = s.values(load)
        result, left, right = operators.robust_residual(terms, u, f, binary64=not r.decimal)
        labels = [a.plan.addresses[r.affine.free[j]] for j in order]
        checks.append(_check(a, label, result, (matrix, load, state), labels, left, right))
    return checks


@dataclass(frozen=True)
class Balance:
    checks: tuple[CheckEvidence, ...]
    reactions: OperandRef
    record: OperandRef
    metrics: dict


def _dot(x, y):
    return math.fsum(float(i) * float(j) for i, j in zip(x, y, strict=True))


def _resultant(rigid, forces):
    return np.array([_dot(v, forces) for v in rigid.T])


def _relative(gap, scale):
    if not scale:
        return None
    return float(abs(gap) / scale)


def _balance(r, lifted, full, force, other, external, energy, extra):
    a = r.assembly
    s = a.store
    aff = r.affine
    u = s.values(lifted)
    residuals = [x - f for x, f in zip(full, force, strict=True)]
    reactions = aff.reactions(residuals)
    dual = aff.reactions([x - f for x, f in zip(other, external, strict=True)])
    reaction = np.array(reactions, float)
    reaction_ref = s.array("reactions", reaction, a.load.unit)
    R = rigid_modes(a)
    F = np.array(force, float)
    applied = _resultant(R, F)
    support = _resultant(R, reaction)
    balance = applied + support
    offset = np.array([1.0, -0.5, 0.25])
    shifted = R.copy()
    # Subtract the rigid translation omega x offset at the second origin.
    shifted[:, 3:] -= R[:, :3] @ np.cross(np.eye(3), offset).T
    second = _resultant(shifted, F) + _resultant(shifted, reaction)
    transfer = second[3:] - (balance[3:] - np.cross(offset, balance[:3]))
    w = _dot(u, F)
    wr = _dot(u, reaction)
    internal = _dot(u, full)
    strain = _dot(u, other)
    # Unit length = 1 m for the H3 plate and synthetic G patch.
    amplitude = max(abs(F))
    scale = max(amplitude, max(abs(reaction)), float(max(map(abs, full))))
    work_scale = max(abs(internal), abs(w + wr))
    virtual_rhs = float(_dot(np.array(u)[list(aff.free)], aff.project(force))) + _dot(aff.lift, F)
    gaps = dict(
        force=_relative(max(abs(balance[:3])), scale),
        moment=_relative(max(abs(balance[3:])), scale),
        second_origin=_relative(max(abs(second)), scale),
        transport=_relative(max(abs(transfer)), scale),
        recovery=_relative(max(abs(x - y) for x, y in zip(residuals, reactions)), scale),
        reaction=_relative(max(abs(x - y) for x, y in zip(reactions, dual)), scale),
        work=_relative(internal - w - wr, work_scale),
        energy=_relative(internal - 2 * energy, work_scale),
        virtual=_relative(strain - internal, work_scale),
        load_work=_relative(virtual_rhs - w, work_scale),
    )
    if a.plate and a.plate.p0:
        oracle = residual.excluded(a)
        gaps["natural_reaction"] = _relative(max(abs(reaction - oracle)), max(abs(oracle)) or amplitude)
    if a.plate is None:
        # Keep the raw mixed readings visible. For a nonzero energy, the
        # cancellation-aware action check cannot override the 1e-8 mixed check.
        for item in extra:
            key = f"{item['parent']}/{item['name']}"
            gaps[key] = item["mixed_relative"] if item["direct_J"] else (0.0 if not item["matrix_J"] else None)
    ratios = [Q(x) for x in gaps.values() if x is not None]
    peak = max(ratios, default=None)
    status = "INCONCLUSIVE"
    if peak is not None and peak > q12.HISTORICAL:
        status = "FAIL"
    elif peak is not None and peak <= q12.LIMIT and None not in gaps.values():
        status = "PASS"
    metrics = dict(
        energy_J=energy,
        internal_J=internal,
        external_J=w,
        reaction_J=wr,
        strain_work_J=strain,
        applied=applied.tolist(),
        supports=support.tolist(),
        net=balance.tolist(),
        second_origin_m=offset.tolist(),
        net_second=second.tolist(),
        gaps=gaps,
        status=status,
    )
    record = s.record(
        "mechanics",
        dict(
            metrics=metrics,
            full=list(map(str, full)),
            reaction=list(map(str, reactions)),
            dual=list(map(str, dual)),
            independent=list(map(str, other)),
            blocks=extra,
        ),
    )
    check = CheckEvidence(
        s.scope, "balance", (lifted, a.load, reaction_ref, record), status, peak, peak, q12.LIMIT, None, ()
    )
    return Balance((check,), reaction_ref, record, metrics)


def physical(r, lifted, *, legacy=False):
    """Check an actual lifted vector or a clearly identified fixed-state witness.

    This function never asserts that any engine ran.
    """
    r.verify()
    a = r.assembly
    s = a.store
    u = s.values(lifted)
    aff = r.affine
    require(u.shape == (len(aff.rows),), "Wrong lifted state")
    C = row_matrix(aff.equations, len(u))
    require(np.max(abs(C @ u - np.array(aff.lift)[list(aff.pivots)])) <= 1e-8 * max(abs(u)), "Inadmissible state")
    f = s.values(a.load)
    h = s.unpack(a.stored)
    _, full, force = operators.robust_residual(entries(h), u, f)
    left, right = aff.project(full), aff.project(force)
    bounds = q12.bound(left, right)
    labels = [a.plan.addresses[k] for k in aff.free]
    checks = [_check(a, "assembled", bounds, (a.stored, lifted, a.load, r.seal), labels, left, right)]
    raw = h @ u
    raw_data = dict(full=raw.tolist(), projected=list(map(float, aff.project(raw - f))))
    if not r.decimal:
        reduced = s.unpack(r.kr) @ u[list(aff.free)] - s.values(r.fr)
        raw_data.update(reduced=reduced.tolist(), reduced_ratio=_relative(max(abs(reduced)), max(bounds.A, bounds.F)))
    s.record("raw/diagnostics", raw_data)
    if a.plate:
        virtual, other, external = residual.independent(r, lifted)
        checks.extend(virtual)
        energy = 0.5 * _dot(u, other)
        extra = []
    else:
        require(
            (lifted.role, lifted.unit, lifted.frame, lifted.representation)
            == ("lifted_solution", "m,rad", "global", "binary64-le-C"),
            "Wrong delivered displacement",
        )
        direct, energy, extra = direct_action(a, u, legacy=legacy)
        other = list(map(Q, direct))
        external = force
        direct_free = aff.project(other)
        checks.append(
            _check(a, "strain", q12.bound(direct_free, right), (a.seal, lifted, a.load), labels, direct_free, right)
        )
    report = _balance(r, lifted, full, force, other, external, energy, extra)
    return Balance((*checks, *report.checks), report.reactions, report.record, report.metrics)
