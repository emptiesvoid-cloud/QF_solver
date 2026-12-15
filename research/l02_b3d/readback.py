"""Separate process, FMA products and an independent covariant reconstruction."""

import math
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import numpy as np
from algebra import open_system
from common import FINE, HOME, dg, inf, load, no_product, origin, read, regions, save
from crosscheck import field_audit
from mechanics import Fields


def compensated(A, b, terms):
    out = []
    for i, (lo, hi) in enumerate(zip(A.indptr, A.indptr[1:])):
        q = [float(b[i])]
        for j, k in zip(A.indices[lo:hi], A.data[lo:hi]):
            y = float(k)
            for x in terms[:, j]:
                x = float(x)
                s = x * y
                q.extend([-s, -math.fma(x, y, -s)])
        out.append(math.fsum(q))
    return np.array(out)


def run(tag):
    no_product()
    start = time.perf_counter()
    dg.configure(80)
    p, A, K, b, _, _, prior = open_system(tag)
    dest = HOME / "check" / tag
    dest.mkdir(exist_ok=False, parents=True)
    s = read(HOME / "solves" / tag / "solution.npz")
    r = compensated(A, b, s["terms"])
    exact = s["final_r"]
    np.testing.assert_array_equal(r, exact)
    ext = np.zeros((len(s["terms"]), len(p["u"])))
    ext[:, p["free"]] = s["terms"]
    gr = compensated(K, p["f"], ext)[p["free"]]
    np.testing.assert_array_equal(gr, s["global_final_r"])
    u = p["u"].copy()
    u[p["free"]] = s["rounded"]
    x, c = p["xyz"], p["conn"]
    v = u[p["dofs"]]
    ca = field_audit(x, c, v, "MITC3", "plate", dg.T, None)
    a = load(HOME / "fields" / tag / "comparison.json")
    energies = {k: abs(x - a["energies"][k]) for k, x in zip(("Um", "Ub", "Us", "Ud"), ca["energies"])}
    gaps = {k: abs(ca["relative_L2"][k] - a["errors"][k]) for k in ("w", "Q", "M", "rot")}
    assert max(gaps.values()) <= 1e-9 and max(energies.values()) < 1e-13
    diag, F, _ = dg.decomposition(x, c, v, tag[:-2], tag, dest)
    reg = regions.calculate(tag, F, dest)
    np.testing.assert_array_equal(reg["widths"], a["widths"])
    b3c = origin(tag)[2]
    base = Fields(x[c, :2], p["u"][p["dofs"]][c], dg.T)
    du = np.zeros_like(u)
    du[p["free"]] = s["delta"]
    delta = Fields(x[c, :2], du[p["dofs"]][c], dg.T)
    # Independent global polarisation on native triangles, distinct from clipped profiles.
    V = np.zeros(4)
    for r0, s0, w in zip(*dg.rule(True)):
        pos = np.array([1 - r0 - s0, r0, s0]) @ F.x
        Q = dg.oracle(pos, F.D, F.S)[3]
        e = base.shear(r0, s0)[0] - Q
        m = delta.shear(r0, s0)[0]
        V += w * np.array([F.area @ dg.sq(e), 2 * F.area @ dg.dot(e, m), F.area @ dg.sq(m), F.area @ dg.sq(e + m)])
    E = a["quadratic"]
    qg = {k: abs(v - E[k]) for k, v in zip(("E0", "twice_inner", "delta2", "Eref"), V)}
    assert max(qg.values()) <= 1e-10 * E["Eref"]
    assert abs(V[3] - V[0] - V[1] - V[2]) / V[3] <= 1e-10
    assert diag["phases"] == a["phase"]
    pp = read(b3c / "operator.npz")
    old_norm = math.sqrt(np.sum(pp["weight"] * dg.sq(pp["Q_stiffness"] - pp["Q_edges"])) / dg.EXACT2)
    assert old_norm <= 1e-8
    save(
        dest / "check.json",
        dict(
            tag=tag,
            seconds=time.perf_counter() - start,
            dyadic_fma_exact=True,
            global_fma_exact=True,
            energy_gaps=energies,
            field_gaps=gaps,
            widths=reg["widths"],
            projection=diag["phases"],
            quadratic_gaps=qg,
            native_operator_gap=old_norm,
            closure=reg["max_gap"],
            reduced_B1=inf(exact) / max(inf(b), inf(b - exact)),
            factorizations=0,
            substitutions=0,
        ),
    )
    no_product()
    print(tag, "FMA and field readback", gaps, qg, flush=True)


if __name__ == "__main__":
    for tag in FINE:
        run(tag)
