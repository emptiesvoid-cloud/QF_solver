"""Local and fail-closed checks only. The physical solve has its own Owner ledger."""

from decimal import Decimal as D, localcontext
from hashlib import sha256
from pathlib import Path
import gzip
import json

import numpy as np
import pytest

import qf_solver
from solveur.compatibility.mitc3_public_scope import model_sha256
from solveur.core.errors import NumericalConvergenceError
from solveur.elements.registry import ElementRegistry
from solveur.experimental.j7_l1 import pair
from solveur.experimental.j7_l1.assembly import CELLS, partition
from solveur.experimental.j7_l1.scope import FAMILY, MODEL_SHA256
from solveur.experimental.j7_l1.stability import certify_positive

STUDIES = Path(__file__).resolve().parents[2] / "qualification/studies"
MODEL = STUDIES / "j7_distorted_hex8_l1_16_native_030/model.json"


def test_scope_and_pair_partition():
    assert sha256(MODEL.read_bytes()).hexdigest() == "827bd5cdad860fd9d52097f170b871be7a95a7c4d0e5d7f420769b8efb8a150a"
    m = qf_solver.load_model(MODEL)
    assert model_sha256(m) == MODEL_SHA256
    assert qf_solver.preflight_model(m).status == "EXPERIMENTAL_ROUTE"
    assert qf_solver.check_mesh(m).status == "PASS"
    assert all(e.type == FAMILY for e in m.elements)
    cells = [e.nodes for e in m.elements]
    book = json.loads((STUDIES / "j7_distorted_hex8_l1_16/data/contrat-J7-L1-16.json").read_bytes())
    assert list(partition(cells)) == [p["nodes"] for p in book["pairs"]]
    with pytest.raises(ValueError, match="shared"):
        list(partition(cells[::-1]))
    with pytest.raises(ValueError, match="paired"):
        ElementRegistry.get(FAMILY).factory(None)
    m.nodes[1, 2] += 1e-8
    assert qf_solver.preflight_model(m).status == "UNSUPPORTED_ROUTE"


def test_positive_guard_distinguishes_a_weak_mode_from_a_null_mode():
    weak = np.diag([D(1), D("1e-17")])
    _, certificate = certify_positive(weak)
    assert certificate["svd_rank_K64"] == 1
    assert certificate["certified_rank"] == 2
    for bad in (np.diag([D(1), D(0)]), np.array([[D(1), D("0.21")], [D("0.21"), D("0.0441")]])):
        assert bad[0, 0] * bad[1, 1] == bad[0, 1] ** 2
        with pytest.raises(NumericalConvergenceError):
            certify_positive(bad)


def _patch(warp):
    points = []
    for x in (D("-1.25"), D(0), D("1.25")):
        for sign_z, sign_y in ((-1, -1), (-1, 1), (1, -1), (1, 1)):
            y = D(sign_y) / 4
            z = D(sign_z) / 100 + warp * D("0.0003") * (D("18.75") * y - x / 4 + x * y)
            points.append([x, y, z])
    xyz = np.array(points, dtype=object)
    frame = pair.assemble(xyz, CELLS, D(10**6), D("0.495"))
    return xyz, frame, pair.pair(frame)


def _work(frame, op, u):
    work = xz = D(0)
    reactions = []
    forces = pair.zeros(36)
    for el in op["bricks"]:
        v = pair.recover(el, frame["material"], u)
        assert pair.norm(v["stationarity"]) < D("1e-45")
        reactions.append(v["conjugate_link"])
        forces += v["force"]
        work += v["force"] @ u
        xz += frame["material"]["mu"] * sum(q["w"] * e[5] ** 2 for q, e in zip(el["points"], v["strain"], strict=True))
    assert abs(np.array(reactions) @ op["d"]) < D("1e-45")
    assert pair.norm(forces - op["K"] @ u) < D("1e-45")
    return work, xz


def test_straight_and_warped_patches_and_known_limits():
    reference = json.loads(gzip.decompress((STUDIES / "j7_distorted_hex8_l1_16/data/L1-local.json.gz").read_bytes()))
    with localcontext() as ctx:
        ctx.prec = 70
        a, g, b = D("0.002"), D("0.001"), D("0.004")
        for warp, name in enumerate(("straight_equal", "warped_equal")):
            xyz, frame, op = _patch(warp)
            assert np.linalg.matrix_rank(np.asarray(op["H_pair"], float)) == 11
            assert np.linalg.matrix_rank(np.asarray(op["K"], float)) == 30
            assert pair.norm(op["K"] - op["K"].T) < D("1e-45")
            x, y, z = xyz.T
            zero = pair.zeros(12)
            fields = {
                "F": (a * x * z, zero, -a * x * x / 2),
                "S": (a * x * z, zero, zero),
                "G": (g * z, zero, zero),
                "Y": (b * y * z / 2, -b * x * z / 2, b * x * y / 2),
            }
            for code, values in fields.items():
                u = np.column_stack(values).ravel()
                total, xz = _work(frame, op, u)
                row = reference["cases"][name]["fields"][code]
                assert float(total) == pytest.approx(row["W_J"]["total"], rel=1e-12, abs=1e-20)
                assert float(xz) == pytest.approx(row["ref_full_J"]["xz"], rel=1e-12, abs=1e-20)
                if code == "F" and warp:
                    assert 0.013 < float(total) / row["ref_full_J"]["total"] < 0.014
            for i in range(3):
                unit = pair.zeros(3)
                unit[i] = D(1)
                for rigid in (np.tile(unit, 12), np.array([pair.cross(unit, p) for p in xyz]).ravel()):
                    assert pair.norm(op["K"] @ rigid) < D("1e-45")
                for j in range(i, 3):
                    grad = pair.zeros(3, 3)
                    grad[i, j] = D(1)
                    u = (xyz @ grad.T).ravel()
                    strain = pair.strain_dir(unit, np.eye(3, dtype=int)[j].tolist())
                    for el in op["bricks"]:
                        v = pair.recover(el, frame["material"], u)
                        assert pair.norm(v["strain"] - strain) < D("1e-45")
            if not warp:
                # The two opposite shear slopes collide with alternating bending.
                colliding = np.array([D(str(v)) for v in reference["collision"]["nodal"]])
                assert _work(frame, op, colliding)[1] < D("1e-100")
                assert reference["collision"]["exact_S_xz"] > 0.004
