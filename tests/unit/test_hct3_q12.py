"""Unit-size H2 witnesses and a pass-through byte store. No calls to a solver."""

from dataclasses import asdict, replace
from decimal import Decimal
from fractions import Fraction as Q
import base64
import hashlib
import json
import os
import zlib

import numpy as np
import pytest

from solveur.experimental.shells import hct3
from solveur.experimental.shells.hct3 import dofs, geometry, operators, q12
from test_hct3_jets import TRIANGLES, analytic, real
from test_hct3_traces import small

pytestmark = pytest.mark.numerical_unit

# Test fixture only. P3-TER receipts/reproduce/result/Q12.npz, unchanged bytes.
# Production provisioning belongs to I6. Never resolve a scientific checkout at runtime.
RESOURCE = base64.b64decode(
    "UEsDBC0AAAAIAAAAIQBb+kzd//////////8FABQATC5ucHkBABAAAA4AAAAAAABdBQAAAAAAAJ3WeVDVVRTAcWwoEQdUMjEjY3IBA3O051iC"
    "3jQFwxDMmAZEFPWBTI7oQ5+7LOKWYxqMSDISRvhwGSQSF8JRBAGXhOI90tQAFYQA0dGM3Mim+z1/9Gf8dz8/7j3n3He31GkhgcGh3ezMdqs9"
    "5hvj5pk8xrp7+Ea96+Ht7hEVa1pqilw0O9Y03/iP+0UujDM+97gFkYuNz9ueIw0Gb/d3hnm7r3X/n3+O9SNW3SxrSFIXs+wdDYVJqtg+wO3b"
    "mA6Fx4SlfVQ7PVft/i5308wRd8QDncwrgt8+qdJC5l3Pc24TH9535KqeXueV4edGp6PDWsQretxf8MjRqsJTOo89zmsU7zOns8a++Koac3tZ"
    "krm2QZy2i/6O05/xcOKN0PFx8iNfnHrm6vpw6m/V87GgaFDC2a25qvnwpFccHiVKPzww09WaHGFR5oDisJnd2sVTttleCHcsVrku2R6df/wu"
    "3n6lcofPkHPqt20XSh8MbxZ3Co3tMk2sUTWufp6OtbfETX9N9d6y71eVVfFLn65BDeK04/R3nP6MhxOvQ8fHyY98ceqZrOvDqf+l/H/nw7N0"
    "zyRr3EnlkOibtK8wQeYb9wlKfWI9niNx8DWzDpVF9i5SbT/Ujl/Zq0X8tsmUuW52hWo4UFWVs7JJ/FHMAb/Wpp9UpourtVfETfHC090zss9e"
    "VgmXqmdEX68Tp31Uf8fpz3g48Zp1fJz8yBenHoOuD6f+wXo+nHvHP4iMOa/ybhrWFnWulXWK32gIuOe1Olt+H/zK5uR0pznHJC8ZJ8wryudh"
    "mQo2huzv73lLPGlv0euDnauVT+sLS3dGNIg3BrX2XTSmVrl42u7Wp14Tp92kv+P0ZzycePk6Pk5+5ItTzzVdH079DXo+RlkOxp4Ya1WjXvyx"
    "f2XNStnf+IQPJzz78lyWrGvc/1J6VsbgI/J74nn2e4LH9D4jdeBLwkKDvj54QaUdtDSbO66L+06Of9VuSI1Kedlm9su6LE6b7zj9GQ8nXr6O"
    "j5Mf+eLU46vrw6k/Qs9HRdyZxH7PrqqZpthPBqplci7i66rqcgszM+Q8wOsfFux3SMmXfYCn7dg7+s3jJ+X3xwPvVTv7lZZL3Xi53cj1G+Kr"
    "lK1nTvHQiVZxaevvOP0ZDydeuo6Pkx/54tSzTNeHU3+8ng+38oGnHtjdUMb2ZNNnyYvlvsA/zon+1LZip5yT+PZ02+hdpfvlfMA3bg//fu+A"
    "Y7IvcNdZG6u9C0pkPeCVTTMSLGsqZR5w2uf0d5z+jIcTb7OOj5Mf+eLUM1XXh1N/op6PaO+3pmTfaFRuhdPC19dFy72J7y7b0v2Sw3a5L/Az"
    "LT2mLMn8Rs5J/FS/Mv+Qgnw5H/Cm24/fsKSekH2BUyfrAafNd5z+jIcT77SOj5Mf+eLUs0PXh1P/ZD0fT3zqkyzGFuV/9+nQcV6z5f2Au86d"
    "5xM1MVnuTXxcy/z8AUHpcl/gCbZp7+2+mCPnJE7enA/4Jv17sy9w2qwHnP6MJ67jJen4OPmRL049fXR9OPWv0fOR4b9w+YbpbarE3N7j/pzp"
    "8o7CjaHr3ZJ3meX9gEcO39qV+tpWuTdxX50H9wXO78c5iX+h1z3nA06bfYHTn/Fw4jEPOPmRL049s3R9OPXX6fkIK3tq+WD5HeXUdbj8qz99"
    "5T2JF5SUnHa0zpV3FM64vB/wXvr34N7EWcfcF3iA3v+ckzhtzgec/oyHE4/1gJMf+eLUc0jXh1P/eD0f77ua2lYc6VCGzyuKFk7pJ+9q3F//"
    "H+9JnPnlHYWv0uuS9wPOfubexBP0Och9gdPmnMTpz3g48dgXOPmRL049/50H6g/T8/E3UEsDBC0AAAAIAAAAIQBR6Kss//////////8FABQA"
    "dy5ucHkBABAAAAUAAAAAAAAKAwAAAAAAAJ2Q/y/UcRzH2ZoV7fI1M5bzpQ5hnCOj7iUiP5xvh3wdXfeFqd25cw7ny3xLZRo6abaTLzllXN/Q"
    "Vlgp5fuN5TSjfNllNvNlGNG10tbr8wf0/uW592PP5+OHlyw0OiQ8TldHopNL4XAz2CKKD5lynudNcSZTeAKRWMTiJwtEHO5fHsS6kcE95Bmp"
    "rHTu4d/BnUZzdnQm55P/++nLhRKSp6E/9OmqLN1yoqD2kjhdpkgCl2ne9S4RG1YYkwp1HA9cmrpyxTMpRBL8Xw936EGvtCzpeHxHJHRnfi5n"
    "MngwuZXdlvY8HfLo03NC10zgb4yoVTHZENznK3+4n0MkcuzhDj3o1acESCqTE8BcqlHe0ROAtS+jv8E7C4aDk8cGsvPB03t1XbxRCPKTBS1k"
    "42IikWMPd+hBb7zSrTHSIRn27cuGLz8RwoOg+3VCvhReDr1rXv5YCLWkU+qJoBIwOub6uL26lEjk2MMdetCrOXerN3r28G6Kuh1FnhC+7ajY"
    "Ni5SOEKbp4rlhUC12mlzNS+B6FibtS9JpUQixx7u0INe+ln/3l9mCVDFSDOldPJhbOmDyutAAlNa2sVKx3yIMpmZ2uwvhPWmsMjKxSIikWMP"
    "d+hBb/pij1kFKRpUHXZPP31Nga6qVwtLc0JYaZGZjbZLYLSs+70JSQqtB7WDgeO5RCLHHu7Qg96OR2EsxU0GFCiHgtYdr4J35hutBTUVYvXb"
    "fHjdfNiXMY+mKIQwpLW/FzglIhI59nCHHvRa/fCqyPXwA+ZdDnM2kQk/n23uvs1LgOLVWJJAyALDRuWLbQMOUK1nDPU4XCKRYw936EFv/8jp"
    "EZdsZ8ioCcxj2PpBSHNRjPJMMHBCq2OWW0MhQHvFyLg+Amwt9utYo0wikWMPd+hBb09WhJW48wRsDOqbkvdswLoOGrM0TmBQX2U6ZugOCxNu"
    "dhq5B6TudoaXrtGIRI493KEHveWJv9XfS9R03oXbr4eurdB1t5cHBH5bdFlAw7yd0x6dfWDJDm44oI/XUBVeqVoikWMPd+hB7x9QSwECLQAt"
    "AAAACAAAACEAW/pM3V0FAAAADgAABQAAAAAAAAAAAAAAgAEAAAAATC5ucHlQSwECLQAtAAAACAAAACEAUeirLAoDAAAABQAABQAAAAAAAAAA"
    "AAAAgAGUBQAAdy5ucHlQSwUGAAAAAAIAAgBmAAAA1QgAAAAA"
)


def resource():
    return q12.Rule.load(RESOURCE)


def test_sealed_rule_and_jacobian():
    rule = resource()
    assert hashlib.sha256(RESOURCE).hexdigest() == q12.RULE_SHA
    for tri in TRIANGLES:
        points, w = rule.mapped(tri)
        assert points.shape == (3, 144, 2) and w.shape == (3, 144)
        for k in range(3):
            assert abs(sum(w[k]) / float(q12.polar(tri).determinant / 6) - 1) < 1e-13
            assert np.max(abs(points[k] - rule.L @ tri.vertices(k))) <= 1e-14
    with pytest.raises(ValueError):
        q12.Rule.load(RESOURCE[:-1] + bytes([RESOURCE[-1] ^ 1]))
    for col in range(3):
        L = rule.L.copy()
        L[0, col] = np.nextafter(L[0, col], 1.0)
        with pytest.raises(ValueError):
            q12.validate_rule(L, rule.weights)
    with pytest.raises(ValueError):
        q12.validate_rule(rule.L[::-1].copy(), rule.weights)
    weights = rule.weights.copy()
    weights[1] = np.nextafter(weights[1], 1.0)
    with pytest.raises(ValueError):
        replace(rule, weights=weights).mapped(TRIANGLES[0])


def test_physical_polar_construction():
    rule = resource()
    for tri in TRIANGLES:
        form = q12.polar(tri)
        pts, W = rule.mapped(tri)
        for k in range(3):
            u = real(tri, "mixed")
            w, p, B = form.sample(k, rule.L)
            x, y = pts[k].T
            target = x * x + x * y - y * y / 2 + x**3 / 3 - x * x * y / 4
            slope = np.column_stack([2 * x + y + x * x - x * y / 2, x - y - x * x / 4])
            assert np.max(abs(w @ u[9:21] - target)) <= 1e-10
            assert np.max(abs(p @ u[9:21] - slope)) <= 1e-10
            assert np.max(abs(B @ operators.rigid(tri))) <= 1e-10
            assert np.max(abs(B @ u - rule.L @ np.asarray(form.B[k] @ analytic(tri, "mixed"), float))) <= 1e-10
        reference = None
        for variant in ("closed", "q12", "split"):
            M = q12.moments(form, rule, W, variant)
            A, d = q12.contract(form, 2, M)
            assert np.array_equal(A, A.T)
            physical = A * Q(1, d)
            if reference is None:
                reference = physical
            assert np.max(abs(physical - reference)) <= Q(1, 10**10) * np.max(abs(reference))


def test_integer_grids_and_reverse_action():
    for sign in (-1, 1):
        a = q12.truncate(sign * 11, 7, Q(2))
        assert a * sign > 0 and a * a * 98 <= (121 << 448) < (abs(a) + 1) ** 2 * 98
    with pytest.raises(ArithmeticError):
        q12.grid(2.0**-385, 384)
    with pytest.raises(ArithmeticError):
        q12.grid(2.0**-609, 608)
    m = np.eye(27, dtype=object) * (1 << 224)
    u = np.array([0.25] + [0.0] * 26)
    z = q12.action(m, u)
    assert z[0] == 1 << 606 and not any(z[1:])
    affine = dofs.Affine.from_rows(27, {0: (0.0, {1: -0.5, 2: -0.5})})
    assert affine.project([1] + [0] * 26)[:2] == [Q(-1, 2), Q(-1, 2)]
    assert q12.certify_action(affine, z, u, 1, u).status == "PASS"
    with pytest.raises(ArithmeticError):
        q12.certify_action(dofs.Affine.from_rows(27, {0: (0.0, {1: 0.25})}), [1] + [0] * 26, u, 1, u)


def test_rational_threshold_and_zero_scale():
    limit, b = q12.LIMIT, q12.HISTORICAL
    assert limit < b
    for r, expected in [
        (limit, "PASS"),
        ((limit + b) / 2, "INCONCLUSIVE"),
        (b, "INCONCLUSIVE"),
        (b + Q(1, 10**20), "FAIL"),
    ]:
        result = q12.bound([1 - r], [Q(1)])
        assert result.status == expected and result.lower == result.upper == r
    assert q12.bound([1 - limit], [1], limit / 10).status == "INCONCLUSIVE"
    assert q12.bound([0], [0]).status == "INCONCLUSIVE"
    with pytest.raises((ValueError, OverflowError)):
        q12.bound([np.nan], [1])
    # Exact stored action, with adjacent large terms that cancel in the real sum.
    entries = [(0, 0, 2.0**60), (0, 1, 1.0), (0, 2, -(2.0**60))]
    result, left, right = operators.robust_residual(entries, [1.0, 1.0, 1.0], [1.0])
    assert left == right == [1] and result.status == "PASS"
    bad = [(0, 0, 2.0**60), (0, 1, 1.0000001), (0, 2, -(2.0**60))]
    assert operators.robust_residual(bad, [1.0, 1.0, 1.0], [1.0])[0].status == "FAIL"
    dec = Decimal("1.0000000000000000000000000000001")
    _, left, _ = operators.robust_residual([(0, 0, dec)], [1], [1], binary64=False)
    assert left == [Q(dec)] and left != [1]
    # Archived AC80 counterexample, not a reconstruction or a product result.
    assert q12.bound([1 - Q("1.1240805893777715e-8")], [1]).status == "FAIL"
    assert q12.bound([1 - Q("9.995668207029499e-9")], [1]).status == "PASS"


def test_independent_action_inputs(monkeypatch):
    # A single imposed-cell double. Only domain matching is doubled, never the numerical path.
    model, plate, plan, port, memory = small(one=True)
    with pytest.raises(ValueError):
        geometry.certify(model)
    monkeypatch.setattr(q12, "certify", lambda m: plate)

    def forbidden(*args, **kwargs):
        raise AssertionError("Independent action used a primary operator")

    monkeypatch.setattr(operators, "construct", forbidden)
    monkeypatch.setattr(hct3.basis, "jets", forbidden)
    monkeypatch.setattr(operators, "jets", forbidden)
    rule = port.send("Q12", RESOURCE, (), "npz", "1")
    u = np.zeros(27)
    u[24] = 1 / 16
    solution = port.array("lifted", u, "m,1")
    f = port.array("f12", np.zeros(27), "N,Nm")
    evaluator = q12.IndependentAction(port, solution, f)
    evidence = evaluator.evaluate(model, plan, solution, f, rule)
    assert evidence.decision == "FAIL" and evidence.lower > q12.LIMIT
    assert set(memory.reads) == {solution, f, rule}
    fake = port.array("f8", np.zeros(27), "N,Nm")
    with pytest.raises(ValueError):
        evaluator.evaluate(model, plan, solution, fake, rule)
    with pytest.raises(ValueError):
        evaluator.evaluate(model, plan, replace(solution, unit="mm"), f, rule)
    with pytest.raises(ValueError):
        evaluator.evaluate(model, plan, solution, f, replace(rule, role="other"))
    with pytest.raises(ValueError):
        evaluator.evaluate(model, replace(plan, scope=replace(plan.scope, storage_revision="other")), solution, f, rule)


def test_negative_dofs_and_missing_evidence():
    rule = resource()
    system = dofs.Affine.from_rows(27, {})
    for tri in TRIANGLES:
        form = q12.polar(tri)
        _, W = rule.mapped(tri)
        A, d = q12.contract(form, 2, q12.moments(form, rule, W, "q12"))
        matrix = q12.encode(A, d, form.rad)
        force = np.asarray((A @ analytic(tri, "shear")) * Q(1, d), float) / np.sqrt(np.asarray(form.rad, float))
        for index in (-1, 0, 2, 9, 10, 18, 21):
            v = real(tri, "shear")
            if index >= 0:
                v[index] += 1 / 16
            result = q12.certify_action(system, q12.action(matrix, v), force, 1, v)
            assert result.status == ("PASS" if index < 0 else "FAIL")
        zero = np.zeros(27)
        assert q12.certify_action(system, [0] * 27, zero, 1, zero).status == "INCONCLUSIVE"


def test_sealed_local_handoff(monkeypatch):
    model, plate, plan, port, memory = small()
    rule = port.send("Q12", RESOURCE, (), "npz", "1")
    kernel = hct3.HCTKernel(port, rule)
    with pytest.raises(ValueError):
        kernel.plan(model)
    # Reuse the BIS two-triangle contract without constructing a full plate.
    monkeypatch.setattr(hct3, "certify", lambda m: plate)
    assert kernel.plan(model) == plan
    assert plan.cells[0].signs[20] == -plan.cells[1].signs[18]
    bad = replace(plan.cells[0], signs=(1,) * 27)
    with pytest.raises(ValueError):
        replace(plan, cells=(bad, plan.cells[1])).require_model(model)
    with pytest.raises(ValueError):
        replace(plan, addresses=(plan.addresses[0],) * 37)
    with pytest.raises(ValueError):
        replace(plan, scales=(0.0,) * 37)
    constraints = kernel.constraints(model, plan)
    contributions = list(kernel.contributions(model, plan))
    assert [(x.parent, x.sequence, x.mechanism) for x in contributions] == [
        (0, 0, "plane_drill"),
        (0, 1, "transverse"),
        (1, 2, "plane_drill"),
        (1, 3, "transverse"),
    ]
    for item in contributions:
        ref = item.stiffness
        data = json.loads(memory.data[item.operator])
        stored = np.frombuffer(memory.data[ref], "<f8").reshape(ref.shape)
        raw = np.frombuffer(
            memory.data[dofs.OperandRef(**{**data["raw"], "shape": tuple(data["raw"]["shape"])})], "<f8"
        )
        signs = np.array(data["signs"])
        assert (stored * signs[:, None] * signs).tobytes() == raw.tobytes()
        entries = [(i, j, float(stored[i, j])) for i, j in np.ndindex(stored.shape)]
        u = np.arange(len(stored), dtype=float) / 16
        summary, _, _ = operators.robust_residual(entries, u, stored @ u)
        assert summary.status == "PASS"
    loads = list(kernel.loads(model, plan))
    assert len(loads) == 4 and {v.channel for v in loads} == {"primary", "independent"}
    sol = port.array("lifted", np.zeros(37), "m,1")
    fields = list(kernel.sample(model, plan, sol, [plan.cells[0].sites[8], plan.cells[1].sites[0]]))
    assert len(fields) == 2 * len(hct3.traces.UNITS)
    assert all(hashlib.sha256(v).hexdigest() == r.sha256 for r, v in memory.data.items())
    if os.environ.get("QF_HCT3_LOCAL_RECEIPT") == "1":
        doc = dict(
            fixture="Two local triangles, doubled plate coverage and byte store, no assembly",
            request=model.to_dict(),
            plan=asdict(plan),
            constraints=asdict(constraints),
            blocks=list(map(asdict, contributions)),
            loads=list(map(asdict, loads)),
            fields=list(map(asdict, fields)),
            records=[dict(ref=asdict(r), data=base64.b64encode(v).decode("ascii")) for r, v in memory.data.items()],
        )
        print("I2_LOCAL_HANDOFF", base64.b64encode(zlib.compress(dofs.pack(doc))).decode("ascii"))
    ref = contributions[0].stiffness
    original = memory.data[ref]
    memory.data[ref] = bytes([original[0] ^ 1]) + original[1:]
    with pytest.raises(ValueError, match="digest"):
        port.vector(ref, "element/0/plane_drill/K", (9, 9), "work-conjugate SI")
    with pytest.raises(ValueError, match="provenance"):
        port.vector(replace(ref, unit="N"), "element/0/plane_drill/K", (9, 9), "work-conjugate SI")


def test_local_192_transverse_evidence():
    # Canonical archived integer tables, P3-BIS inputs/fixed/local192.json.
    expected = [
        "dea85e4710e4362901d2bada8934ae46e03975b0ea9d7e53431b8566991e5431",
        "3fa56b8c56acc223002b8a647493be626b998ad79fca42360fd0883457267314",
        "3accc3610c26a43881114b0669c6ee2faaddbe937d8f7c5f54bd08f56914ca14",
        "16b2db4e830b17432875f1f2ba29655223dc8823d083ea42426198c6e5c9d3fc",
    ]
    corners = ((0.0, 0.0), (1 / 80, 0.0), (1 / 80, 1 / 80), (0.0, 1 / 80))
    for ids, seal in zip(((0, 1, 2), (0, 2, 3), (0, 1, 3), (1, 2, 3)), expected, strict=True):
        tri = geometry.Triangle.from_points([corners[i] for i in ids], [(0, 2, 3, 1)[i] for i in ids])
        local = operators.local192(tri)
        assert local.shape == (18, 18) and np.array_equal(local, local.T)
        assert hashlib.sha256(dofs.pack(local.tolist())).hexdigest() == seal
        u = np.zeros(18)
        u[0] = 1.0
        force = operators.transverse192(tri, u)
        assert force == [Q(v, 1 << 192) for v in local[:, 0]]
        assert operators.compare192(force, force, 1, 1).status == "PASS"
        assert operators.compare192(force, [0] * 18, 1, 1).status == "FAIL"
        print("LOCAL192", ids, seal)
    with pytest.raises(ValueError):
        operators.local192(TRIANGLES[0])
