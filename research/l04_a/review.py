"""Second historical reading. Corner affine field plus bubbles, cofactors, virtual force and power."""

import json
import sys
import csv
import math
from pathlib import Path
import numpy as np
from threadpoolctl import threadpool_info

home, out = map(Path, sys.argv[1:])


def read(f):
    return json.loads(f.read_bytes())


def data(f):
    return dict(np.load(home / "inputs" / (f + ".npz")))


base = home / "audit/registry"
rules = read(base / "registry.json")["acceptance"]["observables"]
witness = data("witness")
curve = data("paths")
X, conn, clamp, load, p = [witness[k] for k in ("x", "cells", "clamp", "load", "factor")]
axial = load[curve["active"], 2]
work = np.zeros((472, 2))
for n in range(1, len(work)):
    change = curve["UZ"][n] - curve["UZ"][n - 1]
    work[n] = work[n - 1] + change @ (axial * ((p[n] + p[n - 1]) / 2))


def size(x):
    return math.sqrt(float(np.sum(x * x)))


def swap(x):
    return x.swapaxes(-1, -2)


def det(x):
    return np.sum(np.cross(x[..., 0, :], x[..., 1, :]) * x[..., 2, :], axis=-1)


D = np.array([[-1, -1, -1], [1, 0, 0], [0, 1, 0], [0, 0, 1]])
pairs = [(0, 1), (1, 2), (2, 0), (0, 3), (1, 3), (2, 3)]


def interp(q):
    h = np.zeros((len(q), 10, 3))
    h[:, :4] = D
    for edge, (i, j) in enumerate(pairs, 4):
        h[:, edge] = 4 * (q[:, i, None] * D[j] + q[:, j, None] * D[i])
        h[:, i] -= 0.5 * h[:, edge]
        h[:, j] -= 0.5 * h[:, edge]
    return h


def mapping(q, weight):
    g = interp(q)
    x = X[conn]
    jac = np.einsum("qnr,enc->eqrc", g, x - x[:, :1])
    cofactor = np.cross(np.roll(jac, -1, axis=-2), np.roll(jac, -2, axis=-2))
    jacdet = det(jac)
    assert jacdet.min() > 0
    return g @ (cofactor / jacdet[..., None, None]), jacdet * weight


b14 = mapping(witness["basix"], witness["basix_weights"])
b5 = mapping(np.vstack(([0.25] * 4, (np.eye(4) * 2 + 1) / 6)), np.array([-16.0, 9, 9, 9, 9]) / 120)


def reduce(u, operators, tail=None):
    G, dv = operators
    # Form exact nodal edge differences with the rounding term of a subtraction.
    a = u[conn]
    b = a[:, 0:1]
    diff = a - b
    if tail is not None:
        back = a - diff
        diff += ((a - (diff + back)) + (back - b)) + (tail[conn] - tail[conn[:, 0:1]])
    h = np.einsum("eni,eqnj->eqij", diff, G)
    f = h + np.eye(3)
    green = 0.5 * (np.einsum("...ki,...kj->...ij", h, h) + swap(h) + h)
    s = green * 2100000000
    sigma = (f @ (s @ swap(f))) / det(f)[..., None, None]
    energy = np.sum(np.sum(s * green, axis=(-2, -1)) * dv) * 0.5
    forces = np.einsum("eqni,eqij,eqkj,eq->enk", G, s, f, dv, optimize=True)
    internal = np.column_stack(
        [np.bincount(conn.ravel(), weights=z.ravel(), minlength=len(u)) for z in forces.transpose(2, 0, 1)]
    )
    return energy, internal, 0.5 * (sigma + swap(sigma))


def tip(u):
    face = witness["tip"]
    a, b, c = X[face[:, :3]].transpose(1, 0, 2)
    weights = np.linalg.norm(np.cross(a - c, b - c), axis=1)
    return np.average(u[face[:, 3:], 2].mean(1), weights=weights)


def torseur(x, r):
    return np.sum(r, axis=0), np.array(
        [np.sum(x[:, j] * r[:, k] - x[:, k] * r[:, j]) for j, k in [(1, 2), (2, 0), (0, 1)]]
    )


def stress(x, y, scale):
    e = abs(x - y)
    return dict(count=int((e > 1e-4 + abs(scale) * 1e-10).sum()), maximum=float(e.max()))


decisions = []
comparison = []


def verify(key, e, r):
    limits = rules[key]
    threshold = limits["rtol"] * abs(r) + limits["atol"]
    decisions.append(dict(step=int(level), key=key, error=e, limit=threshold, passes=bool(e <= threshold)))


for level in witness["levels"]:
    z = data(f"level{level}")
    u, v = z["hi"], z["u"]
    eq, q, s = reduce(u, b14, z["lo"])
    ea, a, _ = reduce(v, b5)
    common, _, t = reduce(v, b14)
    applied = load * p[level]
    comparison.append(stress(s, t, t))
    R = q - applied
    A = z["anet"]
    netdef = []
    for n, (name, y, net, en) in enumerate([("left", u, R, eq), ("aster", v, A, ea)]):
        f, m = torseur((X + y)[clamp], net[clamp])
        fe, me = torseur(X + y, applied)
        verify(name + "_work_balance_J", abs(work[level, n] - en), en)
        verify(name + "_resultant_balance_N", size(f + fe), size(fe))
        verify(name + "_current_moment_balance_Nm", size(m + me), size(m))
        verify(name + "_free_L2_N", size(net[~clamp]), size(applied[~clamp]))
        netdef.append((f, m))
    verify("tip_uz_m", abs(tip(v) - tip(u)), tip(u))
    verify("clamp_force_L2_N", size((R - A)[clamp]), size(R[clamp]))
    verify("cross_resultant_N", size(netdef[0][0] - netdef[1][0]), size(fe))
    verify("cross_current_moment_Nm", size(netdef[0][1] - netdef[1][1]), size(netdef[0][1]))
    verify("energy_common_J", abs(common - eq), eq)
    verify("energy_native_rules_J", abs(ea - eq), eq)
    verify("aster_force_export_L2_N", size(a - (applied + A)), size(a))
    if level == 471:
        verify("left_terminal_force_export_L2_N", size(q - (applied + data("terminal-vectors")["residual"])), size(q))
        recovered = stress(data("terminal-fields")["cauchy_stress"], s, s)
fix = data("fixed")
ref = fix["ref"]
pairs2 = [("v8", "ref"), ("probe", "ref"), ("v8", "probe"), ("v8", "R1"), ("probe", "R1"), ("R1", "ref")]
checks = {name + "_" + other: stress(fix[name], fix[other], ref) for name, other in pairs2}
correction = (
    np.einsum("...ij,...jk,...lk->...il", fix["F"], (fix["E"] - fix["Eref"]) * 2.1e9, fix["F"])
    / fix["J"][..., None, None]
)
checks["v8_anchored"] = stress(fix["v8"], ref + correction, ref)
checks["export471_QF14"] = recovered


# Only now open primary reader decisions.
def table(name):
    with (home / "history" / (name + ".csv")).open() as f:
        return list(csv.DictReader(f))


old = {(int(d["step"]), d["observable"]): d for d in table("C48_EVIDENCE_MATRIX")}
for d in decisions:
    t = old[d["step"], d["key"]]
    d.update(
        agree=d["passes"] == (t["status"] == "PASS"),
        delta_error=d["error"] - float(t["error"]),
        delta_limit=d["limit"] - float(t["limit"]),
    )
with (out / "SECOND_HISTORY.csv").open("w", newline="") as fh:
    writer = csv.DictWriter(fh, fieldnames=list(decisions[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(decisions)
summary = dict(
    total=len(decisions),
    agree=sum(z["agree"] for z in decisions),
    fixed=checks,
    trajectory=comparison,
    threads=threadpool_info(),
    primary_error_gap=max(abs(z["delta_error"]) for z in decisions),
    primary_limit_gap=max(abs(z["delta_limit"]) for z in decisions),
)
summary["passed"] = (
    len(old) == len(decisions) == summary["agree"] == 91
    and all(d["count"] == int(t["count"]) for t, d in zip(table("STRESS_PATHS"), comparison, strict=True))
    and all(checks[t["pair"]]["count"] == int(t["count"]) for t in table("FIXED_KINEMATICS"))
    and read(home / "second/second.json")["passed"]
    and all(z["num_threads"] == 1 for z in summary["threads"])
)
(out / "review.json").write_text(json.dumps(summary, indent=2, sort_keys=True), encoding="utf-8")
print(summary["agree"], summary["primary_error_gap"], comparison, recovered, summary["passed"])
assert summary["passed"]
