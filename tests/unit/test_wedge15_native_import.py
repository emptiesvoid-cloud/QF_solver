"""No mechanics. Test the read-only precision and provenance diagnostic."""
from copy import deepcopy
from fractions import Fraction as Q
import json

import numpy as np
import pytest

from solveur.elements.solid.wedge15_reference import NODES
from solveur.mesh.wedge15 import mesh_contract
from solveur.mesh.wedge15_import import inspect_affine_import

CELL = [list(range(15))]


def oblique(length, origin=Q(0)):
    return [[str(origin + length * c) for c in (Q(r) + (Q(s) + Q(t)) / 2, Q(s), Q(t))]
            for r, s, t in NODES]


def exported(design, q=Q(0)):
    return np.array([[float(round(Q(v) / q) * q if q else Q(v)) for v in row] for row in design])


def test_exact_round_trip_preserves_signed_zero():
    design = oblique(Q(1))
    x = exported(design)
    x[0, 1] = -0.0
    original = x.tobytes()
    record = inspect_affine_import(x, CELL, design=design, unit="mm", protected_nodes=(0, 6))
    assert record["classification"] == "A" and record["strict_binary"]
    assert record["affected_protected"] == [] and record["max_abs_delta"] == "0"
    assert record["original_hex"][0][1] == "-0x0.0p+0" and record["moved_nodes"] == 0
    assert x.tobytes() == original
    assert json.loads(json.dumps(record, allow_nan=False)) == record


def test_unit_conversion_is_not_a_permission_to_snap():
    for scale, unit, expected in ((10**6, "m", "B"), (1000, "mm", "A")):
        design = oblique(Q(1, scale))
        x = exported(design)
        original = x.tobytes()
        report = inspect_affine_import(x, CELL, design=design, unit=unit, protected_nodes=(1, 2, 6))
        assert report["classification"] == expected
        assert report["affected_protected"] and report["moved_nodes"] == 0
        if expected == "B":
            with pytest.raises(ValueError):
                mesh_contract(x, CELL)
            assert report["action"] == "reexport_and_review"
            no_source = inspect_affine_import(x, CELL, unit=unit)
            assert no_source["classification"] == "C" and "indeterminate" in no_source["reason"]
        assert original == x.tobytes()


def test_masked_curvature_and_inconsistent_source():
    design = oblique(Q(1))
    x = exported(design)
    design[6][2] = str(Q(-1) + Q(1, 2**60))
    assert np.array_equal(x, exported(design))
    report = inspect_affine_import(x, CELL, design=design, unit="mm")
    assert report["strict_binary"] and report["classification"] == "C"
    assert "non-affine" in report["reason"]
    design[6][2] = "-0.99"
    assert "disagrees" in inspect_affine_import(x, CELL, design=design, unit="mm")["reason"]
    for quantum in ("-1", "unknown", "1/0", "1e1234567"):
        assert inspect_affine_import(x, CELL, unit="mm", quantum=quantum, design=design)["classification"] == "C"


def test_quantization_and_unresolved_direction():
    design = oblique(Q(1, 1000000), Q(1, 10))
    q = Q(1, 1000000000)
    x = exported(design, q)
    report = inspect_affine_import(x, CELL, unit="m", quantum=str(q), design=design)
    assert report["classification"] in ("A", "B") and report["rows"][0]["quality"]["resolved"]
    for v in (0, -1, 2**-31):
        x = np.array(NODES)
        x[:, 2] *= v
        assert inspect_affine_import(x, CELL, unit="m")["classification"] == "C"
    far = oblique(Q(1, 10**6), Q(10**9))
    report = inspect_affine_import(exported(far), CELL, design=far, unit="m")
    # The M2 1um_m_skew1 far witness still resolves all three directions.
    assert report["classification"] == "B" and not report["strict_binary"]
    assert report["rows"][0]["quality"]["lower_ratio_estimate"] > 0
    unresolved = oblique(Q(1, 10**8), Q(10**9))
    lost = inspect_affine_import(exported(unresolved), CELL, design=unresolved, unit="m")
    assert lost["classification"] == "C" and "coincident" in lost["reason"]


def test_shared_nodes_have_one_design_and_one_delta():
    base = oblique(Q(1, 10**6))
    upper = [[str(Q(x) + Q(1, 10**6)), y, str(Q(z) + Q(2, 10**6))] for x, y, z in base]
    nodes = {}
    cells = [[nodes.setdefault(tuple(row), len(nodes)) for row in part] for part in (base, upper)]
    table = [list(row) for row in nodes]
    original = deepcopy(table)
    x = exported(table)
    report = inspect_affine_import(x, cells, design=table, unit="m", protected_nodes=(3, 3, 9))
    assert report["incidence"]["shared_tri6"] == 1
    assert report["classification"] == "B" and len(report["received_minus_design"]) == 24
    assert report["protected_nodes"] == [3, 9] and table == original
    table[9][0] = str(Q(table[9][0]) + Q(1, 10**8))
    assert inspect_affine_import(x, cells, design=table, unit="m")["classification"] == "C"
    with pytest.raises(ValueError):
        inspect_affine_import(x, cells, unit="m", protected_nodes=(True,))


def test_json_preserves_lexemes_and_separates_declared_intent():
    from solveur.mesh.wedge15_import import inspect_json_import

    data = {"nodes": NODES, "elements": [{"type": "WEDGE15", "nodes": CELL[0]}], "units": {"length": "mm"}}
    body = json.dumps(data).replace("[0.5, 0.0, -1.0]", "[0.50000000000000000001, 0.0, -1.0]", 1).encode()
    report = inspect_json_import(body, unit="mm")
    assert report["classification"] == "A" and report["coordinate_tokens"][6][0] == "0.50000000000000000001"
    design = inspect_json_import(body, unit="mm", literals_are_design=True)
    assert report["file_sha256"] == design["file_sha256"]
    assert design["strict_binary"] and design["classification"] == "C"
    assert "non-affine" in design["reason"]
    for raw in (body.replace(b'"nodes":', b'"nodes": [], "nodes":', 1),
                body.replace(b"[0, 1, 2,", b"[0, 1.0, 2,"),
                body.replace(b'"mm"', b'"m"')):
        with pytest.raises(ValueError):
            inspect_json_import(raw, unit="mm")
