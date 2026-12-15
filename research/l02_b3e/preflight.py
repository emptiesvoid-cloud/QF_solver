"""Gate A. Physical load, solution, affine traces and sparse reduction. Never calls solve."""

import sys
import inspect
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from bench import C, H, NAMES, T, TAGS, crosscheck, dg, edge_actions, get, inf, load, np, ref, save, sha, trace
from evidence import verify_product, mapping, WHEEL
from solveur.api.public import load_model, solve_model
from solveur.compatibility.mitc3_public_scope import model_sha256
from solveur.compatibility.preflight import preflight_model
from solveur.core.assembly.assembler import GlobalAssembler
from solveur.core.constraints import ConstraintReduction
from solveur.core.qualification import model_maturity
from solveur.elements.shell.mitc3 import TWIST_TYING_DISTANCE, triangle_rule_7
from solveur.elements.shell.mitc4.material import ShellMaterial


def build(tag, dest):
    p, K, old, prior = get(tag)
    dest.mkdir(parents=True)
    file = dest / "model.json"
    initial = load(old / "model.json")
    assert not initial.get("multipoint_constraints")
    assert initial["materials"] == {
        "shell": dict(type="shell_isotropic", E=70e9, nu=0.3, t=T, density=1.0, shear_factor=5 / 6)
    }
    assert initial["analysis"] == dict(type="linear_static", method="direct", parameters={})
    assert initial["verification_profile"] == "engineering"
    xyz, ids, c = p["xyz"], p["dofs"], p["conn"]
    uI, extra, offset = trace(p)
    fixed = p["fixed"]
    g = np.arange(len(xyz)).reshape(dg.NX + 1, dg.NY + 1)
    constraints = []
    for node, k in np.argwhere(extra):
        i, j = np.unravel_index(node, g.shape)
        start = g[0, j] if k == 3 else g[i, 0]
        assert ids[start, k] in fixed and uI[ids[start, k]] == 0
        # Exact relative trace on the same side, using the same physical rotation.
        terms = [dict(node=n, dof=NAMES[k], coefficient=s) for n, s in ((node, 1.0), (start, -1.0))]
        constraints.append(
            dict(name=f"TRACE_{NAMES[k]}_{node}", terms=terms, value=uI[ids[node, k]] - uI[ids[start, k]])
        )
    assert len(constraints) == 2 * (dg.NX + dg.NY) - 4
    save(file, dict(initial, multipoint_constraints=constraints))
    assert load(file) == dict(initial, multipoint_constraints=constraints)
    model = load_model(file)
    route = preflight_model(model)
    dofs = model.dof_manager()
    assert np.array_equal(mapping(dofs, len(xyz)), ids)
    assert np.array_equal(xyz, model.nodes) and np.array_equal([el.nodes for el in model.elements], c)
    assert all(el.type == "MITC3" for el in model.elements)
    assert np.array_equal(GlobalAssembler().fixed_indices(model, dofs), fixed)
    assert route.ok and route.mesh_quality.classification == "VALID", str(route.status)
    assert len(model.linear_constraints()) == len(constraints)
    reduction = ConstraintReduction.from_system(dofs, K, p["f"], model.linear_constraints(), fixed)
    free = np.setdiff1d(p["free"], ids[extra])
    assert np.array_equal(reduction.independent, free) and np.array_equal(reduction.offset, offset)
    assert np.array_equal(reduction.expand(uI[free]), uI)
    mat = reduction.transform
    assert mat.nnz == len(free) and np.array_equal(mat.nonzero()[0], free)
    assert np.array_equal(mat.indices, np.arange(len(free))) and np.all(mat.data == 1)
    sub = K[free, :][:, free]
    assert (reduction.matrix != 0.5 * (sub + sub.T)).nnz == 0
    assert np.array_equal(reduction.rhs, (p["f"] - K @ offset)[free])
    actual = np.zeros_like(ids, dtype=float)
    for row in initial["loads"]:
        assert row["dof"] == "UZ"
        actual[row["node"], 2] += row["value"]
    assert np.array_equal(actual, p["f"][ids])
    f8, e8 = ref.plate_loads(xyz, c, 8)
    f12, e12 = ref.plate_loads(xyz, c, 12)
    alt = crosscheck.consistent_load(xyz, c, "MITC3", "plate", T)
    R8, R12 = edge_actions(p, 8), edge_actions(p, 12)
    W = ref.wrench(xyz, actual)
    wr = ref.wrench(xyz, R12[ids])
    eq = dict(
        nodal=inf(actual - f12) / inf(f12),
        cross=inf(alt - f12) / inf(f12),
        Q8_Q12=inf(f12 - f8) / inf(f12),
        element=inf(e12 - e8) / inf(e12),
        load_wrench=inf(W - ref.WRENCH) / abs(ref.FZ),
        reaction_wrench=inf(wr + W) / abs(ref.FZ),
        line_Q8_Q12=inf(R8 - R12) / inf(R12),
        line_work=abs(R12 @ uI) / C["work"],
    )
    assert max(eq.values()) < 1e-12, eq
    v = ref.wave(xyz, T)
    alt = crosscheck.analytical(xyz, T)
    rel = {k: inf(v[k] - alt[k]) / inf(v[k]) for k in ("w", "rot", "M", "Q")}
    rel["interpolant_rot"] = inf(uI[ids][:, 3:5] - alt["rot"]) / inf(alt["rot"])
    assert max(rel.values()) < 1e-13
    diffs = []
    for side, k in ((g[:, 0], 3), (g[:, -1], 3), (g[0, :], 4), (g[-1, :], 4)):
        mid = (xyz[side[:-1]] + xyz[side[1:]]) / 2
        a = uI[ids[side, k]]
        d = ref.wave(mid, T)["rot"][:, k - 3] - (a[1:] + a[:-1]) / 2
        diffs.append(dict(midpoint_inf=inf(d), peak=inf(a), minimum=float(a.min()), maximum=float(a.max())))
    np.savez_compressed(
        dest / "prescription.npz",
        interpolant=uI,
        extra=ids[extra],
        offset=offset,
        free=free,
        fixed=fixed,
        continuous_reactions=R12,
        element_load=e12,
    )
    result = dict(
        id=tag,
        model=sha(file),
        mixte=sha(old / "model.json"),
        loaded=model_sha256(model),
        sha_prescription=sha(dest / "prescription.npz"),
        compatible=route.ok,
        route=route.status,
        mesh=route.mesh_quality.classification,
        maturity=model_maturity(model),
        fixed=len(fixed),
        extra=len(constraints),
        free=len(free),
        total=len(uI),
        internal=2 * len(c),
        nonzero_min=min(abs(offset[ids[extra]])),
        peak=inf(offset),
        boundary=diffs,
        load=W,
        reaction=wr,
        balances=eq,
        analytic=rel,
        sparse_nnz=reduction.matrix.nnz,
        nodeid=f"research/l02_b3e/native.py::test_state[{tag}]",
    )
    save(dest / "checks.json", result)
    print(tag, result["route"], len(fixed), len(constraints), len(free), max(eq.values()), flush=True)
    return result


def main(dst):
    assert "enforce_policy" in inspect.signature(solve_model).parameters
    assert TWIST_TYING_DISTANCE == 1e-4 and tuple(ref.rule(True, "operator")) == triangle_rule_7()
    assert ShellMaterial(70e9, 0.3, 0.002).drilling_scale == 1e-4
    assert load(H / "reproduced.json")["history"]["public_calls"] == 0
    dst.mkdir(exist_ok=False)
    report = verify_product(dst, full=True)
    save(dst / "inventory.json", report)
    report = ref.check_oracle(T)
    save(dst / "oracle.json", report)
    items = [build(k, dst / "models" / k) for k in TAGS]
    save(dst / "preflight.json", dict(wheel=WHEEL, models=items, public_calls=0))


if __name__ == "__main__":
    main(H / sys.argv[1])
