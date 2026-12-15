"""Prospective geometry, load, product and fixed-corner checks. No global assembly or solve."""

import inspect
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(1, str(HERE.parent / "l02_b1"))
import crosscheck
import diagnostic as dg
import oracle as ref
import preflight as original
from diagnostic import B1, CHOICE, PLAN, REF, T, check_geometry, conn, pool
from evidence import inf, load, mapping, save, sha, utc, verify_product
from micro import check_one


def restrict(mesh, c, f):
    # Transpose of the nodal interpolation from the parent P1 triangles.
    # Prove containment by signed distances on the doubled integer lattice.
    i, j = np.indices((81, 65)).reshape(2, -1)
    left, low = i // 2, j // 2
    a = left * 33 + low
    b = a + 33 * (i % 2) + j % 2
    flip = ((left + low) % 2 == 1) & (i % 2 == 1) & (j % 2 == 1) & (mesh == "DAM")
    a[flip] += 1
    b[flip] -= 1
    result = np.zeros((1353, 6))
    np.add.at(result, a, f * 0.5)
    np.add.at(result, b, f * 0.5)
    x, y = i[c], j[c]
    u, v = x.min(1) // 2, y.min(1) // 2
    X, Y = x - 2 * u[:, None], y - 2 * v[:, None]
    assert max(X.max(), Y.max()) <= 2
    signed = np.where((((u + v) % 2 == 1) & (mesh == "DAM"))[:, None], X + Y - 2, X - Y)
    assert np.all(signed.min(1) * signed.max(1) >= 0)
    return result


def construct(key, xyz, dam):
    if key == "AC":
        faces = []
        for i in range(80):
            for j in range(64):
                a = i * 65 + j
                faces.extend([[a, a + 65, a + 66], [a, a + 66, a + 1]])
        c = np.array(faces)
    else:
        assert key == "DAM"
        c = dam
    check_geometry(xyz, c, key)
    return c


def check_case(data, case, orig, old, limits):
    from solveur.api.public import load_model
    from solveur.compatibility.mitc3_public_scope import model_sha256
    from solveur.compatibility.preflight import preflight_model
    from solveur.core.assembly.assembler import GlobalAssembler
    from solveur.core.qualification import model_maturity
    from solveur.core.solvers import mitc4_static_lot07

    key = case["id"]
    mesh = case["mesh"]
    folder = data / "models" / key
    folder.mkdir(parents=True)
    path = folder / "model.json"
    xyz, dam = original.geometry(case)
    assert np.array_equal(old["xyz"], xyz.reshape(81, 65, 3)[::2, ::2].reshape(-1, 3))
    c = construct(mesh, xyz, dam)
    stats = original.verify_mesh(xyz, c, 80, 64)
    turns = np.cross(xyz[c[:, 1]] - xyz[c[:, 0]], xyz[c[:, 2]] - xyz[c[:, 0]])
    normals = turns / np.linalg.norm(turns, axis=1)[:, None]
    assert inf(normals - [0, 0, 1]) == 0 and inf(turns[:, 2] - 0.0125**2) < 1e-16
    assert (c != dam).any(axis=1).sum() == (5120 if mesh == "AC" else 0)
    mask = original.supports(case)
    f8, e8 = ref.plate_loads(xyz, c, 8)
    f12, e12 = ref.plate_loads(xyz, c, 12)
    model_json = original.payload(case, xyz, c, mask, f12)
    assert model_json.keys() == orig.keys()
    assert all(model_json[k] == orig[k] for k in orig.keys() - {"elements", "loads", "fixed_dofs", "nodes"})
    assert model_json["analysis"] == dict(type="linear_static", method="direct", parameters={})
    assert model_json["materials"] == dict(
        shell=dict(type="shell_isotropic", E=70e9, nu=0.3, t=0.002, density=1.0, shear_factor=5 / 6)
    )
    save(path, model_json)
    raw = load(path)
    assert raw == original.payload(case, xyz, conn(mesh), mask, ref.plate_loads(xyz, conn(mesh), 12)[0])
    model = load_model(path)
    dofs = model.dof_manager()
    ids = mapping(dofs, len(xyz))
    fixed = GlobalAssembler().fixed_indices(model, dofs)
    assert np.array_equal(model.nodes, xyz)
    assert np.array_equal(mask.sum(axis=0), [1, 2, 288, 130, 162, 0])
    assert np.array_equal(mask.reshape(81, 65, 6)[::2, ::2].reshape(-1, 6), np.isin(old["dofs"], old["fixed"]))
    assert np.array_equal(np.sort(ids[mask]), fixed) and len(fixed) == 583
    assert (ids.size, ids.size - len(fixed)) == (31590, 31007)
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
    parent_f = old["f"][old["dofs"]]
    checks = dict(
        restricted_parent=inf(restrict(mesh, c, actual) - parent_f) / inf(parent_f),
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
        sigma=dg.MASKS[CHOICE[mesh]],
    )
    # Check both halves of neighboring squares at corner and near center.
    micro = [
        check_one(case, k, xyz[c[k]], limits)
        for i, j in [(0, 0), (1, 0), (38, 31), (39, 31)]
        for k in [2 * (64 * i + j), 2 * (64 * i + j) + 1]
    ]
    save(folder / "micro.json", micro)
    assert all(row[k]["passed"] for row in micro for k in ["expanded", "retained"])

    stats.update(
        normal=[0, 0, 1],
        changed_from_DAM80=int((c != dam).any(1).sum()),
        AC=int(np.sum(dg.MASKS[CHOICE[mesh]] > 0)),
        BD=int(np.sum(dg.MASKS[CHOICE[mesh]] < 0)),
        incidence_histogram=np.bincount(np.bincount(c.ravel())),
        parent_load_norm=inf(parent_f),
    )
    result = dict(
        **case,
        geometry=stats,
        total=31590,
        fixed=583,
        free=31007,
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


def main(data, history, prior):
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
    assert report["members"] == load(data / "inventory.json")["members"]
    b1 = load(B1 / "contract.json")
    assert b1 == load(history / "frozen/research/l02_b1/contract.json")
    assert b1["limits"]["n3"] == PLAN["criteria"]
    for k in ("balance", "loads", "post"):
        assert b1["limits"][k] == PLAN["limits"][k]
    save(data / "reference.json", ref.check_oracle(T))

    cases = []
    for case in PLAN["cases"]:
        mesh = case["mesh"]
        parent, key = (history, REF) if mesh == "DAM" else (prior, mesh)
        old = dict(np.load(parent / key / "primary.npz"))
        dg.configure(40)
        check_geometry(old["xyz"], old["conn"], mesh)
        orig = load(parent / "models" / key / "model.json")
        dg.configure(80)
        result = check_case(data, case, orig, old, b1["limits"])
        cases.append(result)
    assert len({c["loaded_sha256"] for c in cases}) == 2
    with np.load(data / "models/AC80/preflight.npz") as a, np.load(data / "models/DAM80/preflight.npz") as b:
        assert all(np.array_equal(a[k], b[k]) for k in ["xyz", "fixed", "mask", "dofs"])
        change = inf(a["f"] - b["f"]) / inf(b["f"])
        assert change > 0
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
            phaseA=sha(data / "phaseA.json"),
            delta_load_relative_to_DAM=change,
        ),
    )


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:]))
