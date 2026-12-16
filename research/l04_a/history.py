"""Offline C48. Integrate prescribed P2 fields. Never construct a stiffness matrix."""

import csv
import json
import sys
from pathlib import Path
import numpy as np
from threadpoolctl import threadpool_info

home, out = map(Path, sys.argv[1:])
inputs = home / "inputs"
base = home / "audit/registry"


def read(f):
    return json.loads(f.read_bytes())


def arrays(key):
    return dict(np.load(inputs / (key + ".npz")))


def save(name, rows):
    with (out / (name + ".csv")).open("w", newline="", encoding="utf-8") as fp:
        w = csv.DictWriter(fp, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


reg = read(base / "registry.json")
criteria = reg["acceptance"]["observables"]
frozen = {
    (t["step"], t["observable"]): t["sol"] for t in read(base / "evidence/global-agreement.json")["mechanical_checks"]
}
z = arrays("witness")
path = arrays("paths")
terminal = arrays("terminal-vectors")
export = arrays("terminal-fields")
Y = 2.1e9
xyz = z["x"]
cells = z["cells"]
X = xyz[cells]
mask = z["clamp"]
p = z["p"]
factor = z["factor"]
load = z["load"]
edges = np.array([[0, 1], [1, 2], [2, 0], [0, 3], [1, 3], [2, 3]])
i, j = edges.T


def ma(x):
    return float(np.max(np.abs(x)))


def tr(x):
    return x.swapaxes(-1, -2)


norm = np.linalg.norm
assert ma(0.5 * (X[:, i] + X[:, j]) - X[:, 4:]) < 3e-16


def rule(b, w):
    dl = np.vstack((-np.ones(3), np.eye(3)))
    N = np.hstack((b * (2 * b - 1), 4 * b[:, i] * b[:, j]))
    dn = np.concatenate(((4 * b[..., None] - 1) * dl, 4 * (dl[j] * b[:, i, None] + dl[i] * b[:, j, None])), axis=1)
    jac = tr(dn) @ (X - X[:, :1])[:, None]
    dv = w * np.linalg.det(jac)
    assert np.min(np.linalg.det(jac)) > 0 and abs(dv.sum() - 2**-10) < 1e-16
    return dn @ tr(np.linalg.inv(jac)), dv, N @ X


b14 = rule(z["basix"], z["basix_weights"])
five = rule(np.vstack((np.full(4, 0.25), (np.eye(4) / 3 + 1 / 6)[[2, 1, 0, 3]])), np.array([-2 / 15] + [3 / 40] * 4))
gap = norm(b14[2][:, :, None] - five[2][:, None], axis=-1).min()
assert gap > 0 and ma(export["coordinates"] - b14[2]) < 2e-12 and ma(export["barycentric"] - z["basix"]) < 1e-15
assert np.all(export["index"] == np.arange(14))


def push(F, E, J):
    a = (F @ (Y * E)) @ tr(F) / J[..., None, None]
    return 0.5 * (a + tr(a))


def evaluate(u, quad, lo=None):
    G, dv, _ = quad
    a = u[cells]
    b = a[:, :1]
    dx = a - b
    if lo is not None:
        r = dx - a
        sub = lo[cells]
        dx += ((a - (dx - r)) + (-b - r)) + (sub - sub[:, :1])
    H = tr(dx)[:, None] @ G
    F = np.eye(3) + H
    J = np.linalg.det(F)
    assert J.min() > 0
    E = (H + tr(H) + tr(H) @ H) * 0.5
    P = F @ (Y * E)
    f = np.zeros_like(u)
    np.add.at(f, cells, np.einsum("eqij,eqaj,eq->eai", P, G, dv))
    return dict(H=H, F=F, J=J, E=E, f=f, s=push(F, E, J), W=0.5 * Y * np.einsum("eqij,eqij,eq->", E, E, dv))


def compare(x, y, ref=None):
    limit = 1e-4 + 1e-10 * abs(y if ref is None else ref)
    err = abs(x - y)
    bad = err > limit
    return dict(
        count=int(bad.sum()),
        distinct=int(bad[..., np.triu_indices(3)[0], np.triu_indices(3)[1]].sum()),
        sites=int(bad.any(axis=(-2, -1)).sum()),
        max_Pa=ma(err),
        max_ratio=ma(err / limit),
        max_limit_Pa=ma(limit),
        min_limit_Pa=float(limit.min()),
        status="FAIL" if bad.any() else "PASS",
    )


def tip(u):
    return u[z["tip"][:, 3:], 2].sum(-1) @ z["areas"] / (3 * z["areas"].sum())


dwork = path["UZ"] @ load[path["active"], 2]
works = np.vstack(([0.0, 0.0], np.cumsum(np.diff(dwork, axis=0) * (0.5 * (factor[1:] + factor[:-1]))[:, None], axis=0)))
ref = factor * norm(load[~mask])
lim = criteria["left_free_L2_N"]
bound = lim["atol"] + lim["rtol"] * ref
strict = np.maximum(1e-9, 1e-8 * ref)
checks = []
levels = []
stresses = []


def check(key, err, reference):
    t = criteria[key]
    old = frozen[step, key]
    b = t["atol"] + t["rtol"] * abs(reference)
    assert np.isfinite(err) and err >= 0 and b > 0
    checks.append(
        dict(
            step=step,
            p=p[step],
            observable=key,
            unit=t["units"],
            error=err,
            reference=reference,
            atol=t["atol"],
            rtol=t["rtol"],
            limit=b,
            ratio=err / b,
            archived_error=old["error"],
            archived_limit=old["limit"],
            delta_error=err - old["error"],
            delta_limit=b - old["limit"],
            status="PASS" if err <= b else "FAIL",
            agrees=bool((err <= b) == old["passes"]),
        )
    )


def stat(u, net):
    r = net[mask]
    return r, r.sum(0), np.cross((xyz + u)[mask], r).sum(0), norm(net[~mask])


for step in z["levels"].tolist():
    state = arrays("level" + str(step))
    hi, lo, u, ar = [state[k] for k in ("hi", "lo", "u", "anet")]
    ext = factor[step] * load
    q = evaluate(hi, b14, lo)
    a = evaluate(u, five)
    t = evaluate(u, b14)
    qr = q["f"] - ext
    left = stat(hi, qr)
    right = stat(u, ar)
    total = norm(ext.sum(0))
    check("tip_uz_m", abs(tip(hi) - tip(u)), tip(hi))
    check("clamp_force_L2_N", norm(left[0] - right[0]), norm(left[0]))
    check("cross_resultant_N", norm(left[1] - right[1]), total)
    check("cross_current_moment_Nm", norm(left[2] - right[2]), norm(left[2]))
    check("energy_common_J", abs(q["W"] - t["W"]), q["W"])
    check("energy_native_rules_J", abs(q["W"] - a["W"]), q["W"])
    check("aster_force_export_L2_N", norm(a["f"] - ext - ar), norm(a["f"]))
    if step == 471:
        check("left_terminal_force_export_L2_N", norm(qr - terminal["residual"]), norm(q["f"]))
    for tag, (r, res, m, free), v, U, work in zip(
        ["left", "aster"], [left, right], [q, a], [hi, u], works[step], strict=True
    ):
        check(tag + "_work_balance_J", abs(work - v["W"]), v["W"])
        check(tag + "_resultant_balance_N", norm(res + ext.sum(0)), total)
        check(tag + "_current_moment_balance_Nm", norm(m + np.cross(xyz + U, ext).sum(0)), norm(m))
        check(tag + "_free_L2_N", free, ref[step])
    levels.append(
        dict(
            step=step,
            p=p[step],
            traction_factor=factor[step],
            QF_tip_m=tip(hi),
            Aster_tip_m=tip(u),
            QF14_J=q["W"],
            Aster5_J=a["W"],
            Aster14_J=t["W"],
            QF_work_J=works[step, 0],
            Aster_work_J=works[step, 1],
            QF_force_recovery_N=norm(qr - state["qnet"]),
            Aster14_free_N=norm((t["f"] - ext)[~mask]),
            QF_min_J=q["J"].min(),
            Aster_min_J=a["J"].min(),
            QF_moment_Nm=norm(left[2]),
            Aster_moment_Nm=norm(right[2]),
        )
    )
    elastic = push(q["F"], q["E"] - t["E"], q["J"])
    moving = push(q["F"], t["E"], q["J"]) - t["s"]
    stats = compare(q["s"], t["s"])
    stresses.append(
        dict(
            step=step,
            p=p[step],
            **stats,
            max_node_delta_m=norm(hi - u, axis=-1).max(),
            dH_inf=ma(q["H"] - t["H"]),
            dJ_inf=ma(q["J"] - t["J"]),
            dE_inf=ma(q["E"] - t["E"]),
            dS_inf_Pa=ma(Y * (q["E"] - t["E"])),
            material_at_QF_F_Pa=ma(elastic),
            transport_at_Aster_S_Pa=ma(moving),
            closure_Pa=ma(q["s"] - t["s"] - elastic - moving),
        )
    )
    print(step, stats["count"], stats["max_Pa"], levels[-1]["QF_force_recovery_N"])
alt = evaluate(hi, five, lo)
rounded = evaluate(hi, b14)
fixed = arrays("fixed")
ref0 = fixed["ref"]
tolerance = 1e-4 + 1e-10 * abs(ref0)
assert np.array_equal(fixed["limit"], tolerance)
anchored = ref0 + push(fixed["F"], fixed["E"] - fixed["Eref"], fixed["J"])
tests = {"export471_QF14": compare(export["cauchy_stress"], q["s"])}
for k, other in [("v8", "ref"), ("probe", "ref"), ("R1", "ref"), ("v8", "probe"), ("v8", "R1"), ("probe", "R1")]:
    tests[k + "_" + other] = compare(fixed[k], fixed[other], ref0)
tests["v8_anchored"] = compare(fixed["v8"], anchored, ref0)
common = int(np.sum((abs(fixed["probe"] - ref0) > tolerance) & (abs(fixed["v8"] - ref0) > tolerance)))
details = dict(
    threads=threadpool_info(),
    checks=len(checks),
    passed=sum(x["status"] == "PASS" for x in checks),
    agree=sum(x["agrees"] for x in checks),
    max_error_diff=max(abs(x["delta_error"]) for x in checks),
    max_limit_diff=max(abs(x["delta_limit"]) for x in checks),
    fixed=tests,
    site_gap_m=gap,
    R1_dU_m=ma(fixed["u"] - fixed["ud"]),
    common_exceedances=common,
    recovery_dF=ma(export["deformation_gradient"] - q["F"]),
    recovery_dE=ma(export["green_lagrange_strain"] - q["E"]),
    recovery_dJ=ma(export["det_f"] - q["J"]),
    weight_dV_m3=ma(export["weight"] - b14[1]),
    export_dX_m=ma(export["coordinates"] - b14[2]),
    low_effect_Pa=ma(rounded["s"] - q["s"]),
    QF5_free_N=norm((alt["f"] - ext)[~mask]),
    QF5_minus_QF14_J=alt["W"] - q["W"],
    Aster14_minus_Aster5_J=t["W"] - a["W"],
    strict_outside=[np.flatnonzero(r > strict).tolist() for r in path["free"].T],
    main_outside=[np.flatnonzero(r > bound).tolist() for r in path["free"].T],
)
assert all(a["num_threads"] == 1 for a in details["threads"])
save("C48_EVIDENCE_MATRIX", checks)
save("C48_LEVELS", levels)
save("STRESS_PATHS", stresses)
save("FIXED_KINEMATICS", [dict(pair=k, **v) for k, v in tests.items()])
save(
    "C48_CURVE",
    [
        dict(
            step=k,
            p=p[k],
            factor=factor[k],
            QF_work_J=works[k, 0],
            Aster_work_J=works[k, 1],
            QF_free_N=path["free"][k, 0],
            Aster_free_N=path["free"][k, 1],
            limit_N=bound[k],
            historical_strict_N=strict[k],
        )
        for k in range(472)
    ],
)
(out / "history.json").write_text(json.dumps(details, indent=2, sort_keys=True, allow_nan=False), encoding="utf-8")
print(details["passed"], details["agree"], [(k, v["count"]) for k, v in tests.items()])
