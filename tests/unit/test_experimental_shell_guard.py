"""Exact decisions, fixed-state witnesses and negative provenance tests."""

from dataclasses import replace
from fractions import Fraction as Q
import json

import numpy as np
import pytest

from solveur.experimental.shells import assembly, constraints, guards
from solveur.experimental.shells.contracts import CheckEvidence
from solveur.experimental.shells.hct3 import dofs, geometry, operators, q12, residual
from solveur.experimental.shells.mitc4d.balance import direct_action
from test_experimental_shell_native import shell, plate, RESOURCE


def test_exact_guards():
    d, b = Q("1e-8"), Q.from_float(1e-8)
    for x, status in (
        (d, "PASS"),
        ((b + d) / 2, "INCONCLUSIVE"),
        (b, "INCONCLUSIVE"),
        (Q("1.1240805893777715e-8"), "FAIL"),
    ):
        result = q12.bound([1], [1 - x])
        assert result.status == status and result.upper == x
    assert q12.bound([0], [0]).status == "INCONCLUSIVE"
    assert q12.bound([1], [1 - d], Q(1, 10**18)).status == "INCONCLUSIVE"
    hi = Q(
        1667565430015765356265617958388049053970039323483519506068168390864181289773107635599,
        166828809788128251227249150932131127331613819424651815098047959369632117535675530816476151808,
    )
    assert 0 < d - hi <= q12.AC80_MARGIN and round(float(100 * (d - hi) / d), 5) == 0.04332
    assert "21667" in guards.HISTORY[0] and "FAIL" in guards.HISTORY[1]
    result, action, _ = operators.robust_residual(((0, 0, 1.0), (0, 1, 1.0), (1, 0, 0.5)), [2.0, 3.0], [5.0, 1.0])
    assert action == [5, 1] and result.status == "PASS"
    _, auth = shell("N")
    c = CheckEvidence(auth.approved.scope, "first", (), "PASS", 0, 0, d, None, ())
    assert guards.aggregate([c], ["first", "second"]) == "NOT_RUN"
    for status in ("FAIL", "INCONCLUSIVE", "NOT_RUN"):
        assert guards.aggregate([c, replace(c, check="other", decision=status)], ["first", "other"]) == status
    print("AC80 upper", float(hi), "relative margin (%)", float(100 * (d - hi) / d), "counterexample FAIL")


def manufactured(plate_geometry, addresses):
    # Independent P0 polynomial values. The quadratic gradient along an edge
    # integrates exactly by Simpson's rule, in the canonical normal direction.
    ratio = 0.02**2 / (5 * (1 - 0.3))

    def field(point):
        x, y = point
        z = 0.0
        if plate_geometry.law == geometry.QUADRATIC:
            return 1e-4 * np.array(
                [
                    x + 0.3 * y,
                    -0.2 * x + 0.5 * y,
                    -0.25,
                    x * x + 0.4 * x * y - 0.7 * y * y,
                    2 * x + 0.4 * y,
                    0.4 * x - 1.4 * y,
                    z,
                    z,
                ]
            )
        gx = ratio * (1 + 0.4 * y + 0.6 * x)
        gy = ratio * 0.4 * x
        w = x * x * (1 + x / 3 - y / 4) + ratio * (x * (1 + 0.4 * y) + 0.3 * x * x)
        return 1e-4 * np.array([z, z, z, w, 2 * x + x * x - 0.5 * x * y + gx, -x * x / 4 + gy, gx, gy])

    points = np.array(plate_geometry.xy)
    values = np.array([field(x) for x in points])
    u = list(values.ravel())
    for addr in addresses[len(u) :]:
        i, j = addr.edge
        d = points[j] - points[i]
        n = np.array([-d[1], d[0]]) / np.linalg.norm(d)
        p = values[i] + 4 * field((points[i] + points[j]) / 2) + values[j]
        u.append(n @ p[4:6] / 6)
    return np.asarray(u)


def imposed(a, u):
    s = a.store
    return (
        dofs.Port(s.scope, s.write, s).array("lifted", u, "m,1") if a.plate else s.array("lifted_solution", u, "m,rad")
    )


def summary(a, state, check):
    print(
        "METRICS",
        json.dumps(
            dict(
                model=a.model.resolved_id.value,
                law=a.plate.law if a.plate else None,
                assembly=a.seal.sha256,
                state=state.sha256,
                mechanics=check.record.sha256,
                decisions={c.check: [c.decision, None if c.upper is None else float(c.upper)] for c in check.checks},
                **check.metrics,
            ),
            allow_nan=False,
        ),
        flush=True,
    )


def test_imposed_physical_controls():
    for kind in (geometry.QUADRATIC, geometry.CUBIC):
        a = assembly.assemble(plate(kind), q12=RESOURCE)
        r = constraints.reduce_system(a)
        ref = imposed(a, manufactured(a.plate, a.plan.addresses))
        report = guards.physical(r, ref)
        summary(a, ref, report)
        reads = next(x for x in a.store.staged() if x.role == "virtual/reads")
        assert {assembly.reference(x) for x in a.store.json(reads)} == {ref, a.f12, a.rule}
        assert guards.aggregate(report.checks, ["assembled", "independent_Q12", "closed_f8", "balance"]) == "PASS"
        a.store.commit()
    for choice in ("N", "D"):
        model, authority = shell(choice)
        a = assembly.assemble(model, authority=authority)
        r = constraints.reduce_system(a)
        u = np.zeros(36)
        u[list(r.affine.free)] = np.sin(np.arange(24) + 0.25) * 1e-6
        direct, energy, blocks = direct_action(a, u)
        assert len(blocks) == 10 and energy > 0
        raw = a.store.unpack(a.stored) @ u
        assert np.max(abs(raw - direct)) <= 1e-10 * np.max(abs(direct))
        ref = imposed(a, u)
        report = guards.physical(r, ref)
        summary(a, ref, report)
        assert {c.check: c.decision for c in report.checks} == dict(assembled="FAIL", strain="FAIL", balance="FAIL")
        a.store.commit()


def test_changed_operands():
    model, authority = shell("D")
    a = assembly.assemble(model, authority=authority)
    r = constraints.reduce_system(a)
    for ref in (assembly.reference(a.store.json(a.stored)["data"]), r.b, a.constraints.permutation):
        print("corruption", ref.role, flush=True)
        original = a.store.bytes(ref)
        a.store._data[ref] = bytes([original[0] ^ 1]) + original[1:]
        with pytest.raises(ValueError, match="digest"):
            r.verify()
        a.store._data[ref] = original
    with pytest.raises(ValueError):
        replace(r, b=r.fr).verify()
    with pytest.raises(ValueError):
        replace(r, order=r.order[::-1]).verify()
    a.store.abort()
    model = plate()
    with pytest.raises(ValueError, match="Invalid Q12"):
        assembly.assemble(model, q12=RESOURCE[:-1] + bytes([RESOURCE[-1] ^ 1]))
    a = assembly.assemble(model, q12=RESOURCE)
    r = constraints.reduce_system(a)
    u = imposed(a, np.zeros(len(a.plan.addresses)))
    window = residual.VirtualInputs(a.store, u, a.f12, a.rule)
    for key in (a.stored, a.load, a.raw, r.kr):
        with pytest.raises(ValueError, match="Forbidden"):
            window.read(key)
    report = guards.physical(r, u)
    summary(a, u, report)
    assert all(c.decision == "FAIL" for c in report.checks if c.check in ("assembled", "independent_Q12"))
    assert guards.aggregate(report.checks, ["balance"]) == "FAIL"
    a.store.abort()
