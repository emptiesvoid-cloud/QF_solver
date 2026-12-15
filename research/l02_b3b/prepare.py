"""Prospective geometry, load, product and fixed-corner checks. No global assembly or solve."""

import inspect
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(1, str(HERE.parent / "l02_b1"))
import crosscheck
import oracle as ref
import preflight as original
from crossed import EXACT2, ip, overlay
from diagnostic import B1, B3A, CHOICE, MASKS, NX, NY, PLAN, REF, T, check_geometry, conn, decomposition, pool, state
from evidence import inf, load, mapping, save, sha, utc, verify_product
from matrix_points import operator_check
from micro import check_one


def construct(key, xyz):
    faces = []
    for i in range(40):
        for j in range(32):
            a = i * 33 + j
            b, c, d = a + 33, a + 34, a + 1
            if key == "AC" or (key == "COL" and i % 2 == 0):
                faces.extend([[a, b, c], [a, c, d]])
            else:
                assert key == "COL"
                faces.extend([[a, b, d], [b, c, d]])
    c = np.array(faces)
    check_geometry(xyz, c, key)
    assert np.array_equal(c, conn(key))
    return c


def check_case(data, case, orig, old, limits):
    from solveur.api.public import load_model
    from solveur.compatibility.mitc3_public_scope import model_sha256
    from solveur.compatibility.preflight import preflight_model
    from solveur.core.assembly.assembler import GlobalAssembler
    from solveur.core.qualification import model_maturity
    from solveur.core.solvers import mitc4_static_lot07

    key = case["id"]
    folder = data / "models" / key
    folder.mkdir(parents=True)
    path = folder / "model.json"
    xyz = old["xyz"]
    c = construct(key, xyz)
    stats = original.verify_mesh(xyz, c, NX, NY)
    turns = np.cross(xyz[c[:, 1]] - xyz[c[:, 0]], xyz[c[:, 2]] - xyz[c[:, 0]])
    normals = turns / np.linalg.norm(turns, axis=1)[:, None]
    assert inf(normals - [0, 0, 1]) == 0 and inf(turns[:, 2] - 0.025**2) < 1e-16
    assert (c != old["conn"]).any(axis=1).sum() == 1280
    mask = original.supports(case)
    f8, e8 = ref.plate_loads(xyz, c, 8)
    f12, e12 = ref.plate_loads(xyz, c, 12)
    model_json = original.payload(case, xyz, c, mask, f12)
    assert model_json.keys() == orig.keys()
    assert all(model_json[k] == orig[k] for k in orig.keys() - {"elements", "loads"})
    assert model_json["analysis"] == dict(type="linear_static", method="direct", parameters={})
    assert model_json["materials"] == dict(
        shell=dict(type="shell_isotropic", E=70e9, nu=0.3, t=0.002, density=1.0, shear_factor=5 / 6)
    )
    save(path, model_json)
    raw = load(path)
    assert raw == original.payload(case, xyz, conn(key), mask, ref.plate_loads(xyz, conn(key), 12)[0])
    model = load_model(path)
    dofs = model.dof_manager()
    ids = mapping(dofs, len(xyz))
    fixed = GlobalAssembler().fixed_indices(model, dofs)
    assert np.array_equal(model.nodes, xyz)
    assert np.array_equal(old["dofs"], ids) and np.array_equal(fixed, old["fixed"])
    assert np.array_equal(np.sort(ids[mask]), fixed) and len(fixed) == 295
    assert (ids.size, ids.size - len(fixed)) == (8118, 7823)
    assert np.array_equal(np.array([el.nodes for el in model.elements]), c)
    assert model.analysis.parameters == {} and model.verification_profile == "engineering"
    assert not mitc4_static_lot07.applies(model)
    fingerprint = model_sha256(model)
    route = preflight_model(model)
    actual = np.zeros_like(f12)
    for row in raw["loads"]:
        assert row["dof"] == "UZ"
        actual[row["node"], 2] += row["value"]
    independent = crosscheck.consistent_load(xyz, c, "MITC3", "plate", T)
    checks = dict(
        element_q8_q12=inf(e8 - e12) / inf(e12),
        nodal_q8_q12=inf(f8 - f12) / inf(f12),
        independent=inf(independent - f12) / inf(f12),
        model_vs_q12=inf(actual - f12) / inf(f12),
    )
    wrenches = {}
    for tag, loadcase in [("input", actual), ("q8", f8), ("q12", f12)]:
        wrenches[tag] = ref.wrench(xyz, loadcase)
        residual = wrenches[tag] - ref.WRENCH
        checks[tag + "_resultant"] = inf(residual[:3]) / abs(ref.FZ)
        checks[tag + "_moment"] = inf(residual[3:]) / abs(ref.FZ)
    assert max(checks.values()) <= limits["loads"]
    np.savez_compressed(
        folder / "preflight.npz",
        xyz=xyz,
        conn=c,
        dofs=ids,
        fixed=fixed,
        mask=mask,
        f8=f8,
        f12=f12,
        f=actual,
        e8=e8,
        e12=e12,
        normals=normals,
        detJ=turns[:, 2],
        sigma=MASKS[CHOICE[key]],
    )
    # Include both halves of two neighboring columns. All four orientations for COL.
    micro = [
        check_one(case, k, xyz[c[k]], limits) for i in [18, 19] for k in [2 * (32 * i + 15), 2 * (32 * i + 15) + 1]
    ]
    save(folder / "micro.json", micro)
    assert all(row[k]["passed"] for row in micro for k in ["expanded", "retained"])
    base = old["f"][ids]
    stats.update(
        normal=[0, 0, 1],
        changed_facets=1280,
        AC=int(np.sum(MASKS[CHOICE[key]] > 0)),
        BD=int(np.sum(MASKS[CHOICE[key]] < 0)),
        incidence_histogram=np.bincount(np.bincount(c.ravel())),
        B1_load_change_inf=inf(actual - base) / inf(base),
    )
    result = dict(
        **case,
        geometry=stats,
        total=8118,
        fixed=295,
        free=7823,
        model_sha256=sha(path),
        loaded_sha256=fingerprint,
        route=route.status,
        scope=route.qualified_scope,
        compatible=route.ok,
        native_mesh_quality=route.mesh_quality.classification,
        description=list({v.reason: v.as_dict() for v in route.results}.values()),
        maturity=model_maturity(model),
        loads=checks,
        force_scale=abs(ref.FZ),
        wrenches=wrenches,
    )
    save(folder / "checks.json", result)
    assert route.ok and route.mesh_quality.classification == "VALID"
    return result


def main(data, history):
    from solveur.api.public import solve_model
    from solveur.core.audit import SolverAudit
    from solveur.core.constraints import ConstraintReduction
    from solveur.elements.shell.mitc3 import TWIST_TYING_DISTANCE, triangle_rule_7
    from solveur.elements.shell.mitc4.material import ShellMaterial

    assert TWIST_TYING_DISTANCE == 1e-4 and tuple(ref.rule(True, "operator")) == triangle_rule_7()
    assert ShellMaterial(70e9, 0.3, 0.002).drilling_scale == 1e-4
    assert "enforce_policy" in inspect.signature(solve_model).parameters
    assert list(inspect.signature(ConstraintReduction.from_system).parameters) == [
        "dofs",
        "stiffness",
        "loads",
        "constraints",
        "fixed",
    ]
    assert {"vectors", "matrices", "fixed", "free"} <= set(inspect.signature(SolverAudit.from_state).parameters)
    report = verify_product(data, full=True)
    save(data / "inventory.json", report)
    b1 = load(B1 / "contract.json")
    assert b1 == load(history / "frozen/research/l02_b1/contract.json")
    assert b1["limits"]["n3"] == PLAN["criteria"]
    for k in ("balance", "loads", "post"):
        assert b1["limits"][k] == PLAN["limits"][k]
    save(data / "reference.json", ref.check_oracle(T))
    old = dict(np.load(history / REF / "primary.npz"))
    x, c, u = state(history / REF)
    check_geometry(x, c, "DAM")
    orig = load(history / "models" / REF / "model.json")
    ids = old["dofs"]
    assert inf(ref.plate_loads(x, c, 12)[0] - old["f"][ids]) / inf(old["f"]) < 1e-12
    cases = [check_case(data, case, orig, old, b1["limits"]) for case in PLAN["cases"]]
    assert len({c["loaded_sha256"] for c in cases}) == 2
    (data / "predictions").mkdir()
    from analyse import one

    tab, details = one(
        "DAM",
        history,
        load(history / "models" / REF / "checks.json"),
        history / REF,
        history / "jobs" / REF,
        data / "predictions" / "historical_test",
        False,
    )
    assert tab["max_reproduction"] <= 1e-9 and details["decisions"]["closure"]
    predictions = {}
    for key in CHOICE:
        folder = data / "predictions" / key
        folder.mkdir(parents=True)
        row, F, d = decomposition(x, conn(key), u, key, key + "_DAM", folder)
        row.update(kind="archived" if key == "DAM" else "fixed_B1_corners", global_calls=0)
        q = overlay(x, key, F)
        row["sector_gap"] = abs(ip(q, q) * EXACT2 / (2 * F.S * row["Us"]) - 1)
        assert row["sector_gap"] < 1e-10 and row["closure_ok"] and row["operator_identity"] < 1e-9
        if key == "DAM":
            prior = load(history / REF / "metrics.json")
            assert abs(prior["errors"]["Q"] - row["Q"]) <= 1e-9
            assert abs(row["phases"]["checker"]["fraction"] - 0.996578083886975) < 1e-9
            row["operator"] = operator_check(x, c, u, F, history / REF, folder)
            assert row["operator"]["stiffness_vs_edges"] < 1e-8
        predictions[key] = row
        save(folder / "fixed.json", row)
        print(key, "fixed predictions", row["Q"], row["phases"], flush=True)
    save(
        data / "preflight.json",
        dict(
            utc=utc(),
            cases=cases,
            global_calls=0,
            threads=pool(),
            rule=triangle_rule_7(),
            twist=TWIST_TYING_DISTANCE,
            drilling=1e-4,
            rotations="v=(RY,-RX), gamma=grad(w)+v",
            history=sha(history / REF / "primary.npz"),
            prior=sha(B3A / "provenance.json"),
            predictions=predictions,
        ),
    )


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:]))
