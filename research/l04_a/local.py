"""Frozen source, local calls only. All references use independent tensor forms."""

import sys
import json
import csv
import hashlib
import itertools
from pathlib import Path
import numpy as np
from threadpoolctl import threadpool_info

home, out = map(Path, sys.argv[1:])
src = Path(__file__).parent
d = json.loads((src / "design.json").read_bytes())
root = home / "repo/src"
sys.path.insert(0, str(root))
from solveur.materials.finite_strain_elastic import StVenantKirchhoff  # noqa: E402
from solveur.materials.solid import SolidMaterial  # noqa: E402
from solveur.elements.solid.total_lagrangian_j2 import TotalLagrangianJ2Tet10Element as Element  # noqa: E402

Id = np.eye(3)
Y = d["young_Pa"]
ell = d["length_m"]
norm = np.linalg.norm
v = np.array(d["vertices_m"])
edges = np.asarray(d["edges"])
X = np.vstack((v, v[edges].mean(axis=1)))
J0 = (v[1:] - v[0]).T
volume = np.linalg.det(J0) / 6
assert volume > 0
W0 = Y * volume
f0 = W0 / ell
k0 = f0 / ell
axis = d["rotation"]["axis"] / norm(d["rotation"]["axis"])
angle = d["rotation"]["angle_rad"]
skew = np.cross(axis, Id).T
Q = Id + np.sin(angle) * skew + (1 - np.cos(angle)) * skew @ skew
cases = dict(identity=Id, rotation=Q, **{k: np.array(f, float) for k, f in d["F"].items()})
cases["rotated_mixed"] = Q @ cases["mixed"]
assert list(cases) == d["constitutive_cases"] and norm(Q @ Q.T - Id) < 1e-14 and np.linalg.det(Q) > 0


def directions(n):
    j = np.arange(1, n + 1)
    a = np.array([np.sin(k * j) + np.cos((k + 1) * j / 3) for k in range(1, 4)])
    assert np.linalg.matrix_rank(a) == 3
    return a / norm(a, axis=1)[:, None]


df = directions(9).reshape(3, 3, 3)
du = directions(30) * ell
cs = []
es = []
raw = dict(X=X, DF=df, DU=du, Q=Q)


def record(rows, name, value, expected, scale, category="direct", direction=0, h=None, tol=None):
    err = norm(np.asarray(value) - expected)
    limit = d["tolerance"] if tol is None else tol
    ratio = err / scale
    assert np.isfinite(ratio) and scale > 0
    decision = "trend" if category == "FD" and h not in d["decision_h"] else "required"
    rows.append(
        dict(
            nu=nu,
            case=case,
            rule=rule,
            category=category,
            quantity=name,
            direction=direction,
            h=h,
            absolute=err,
            scale=scale,
            normalized=ratio,
            reference_norm=norm(expected),
            value_norm=norm(value),
            limit=limit,
            decision=decision,
            status="PASS" if ratio <= limit else "FAIL",
        )
    )


def oracle(F):
    E = (F.T @ F - Id) / 2
    S = lam * np.trace(E) * Id + 2 * mu * E
    P = F @ S
    J = np.linalg.det(F)
    return dict(F=F, E=E, S=S, P=P, sigma=P @ F.T / J, W=0.5 * lam * np.trace(E) ** 2 + mu * np.sum(E**2), J=J)


def delta(F, S, T):
    g = F.T @ T
    e = (g + g.T) / 2
    return T @ S + F @ (lam * np.trace(e) * Id + 2 * mu * e), e


def response(F):
    a = law.evaluate(F)
    return dict(
        F=a.deformation_gradient,
        E=a.green_lagrange_strain,
        S=a.second_piola_kirchhoff_stress,
        P=a.first_piola_kirchhoff_stress,
        sigma=a.cauchy_stress,
        W=a.strain_energy_density,
        J=a.jacobian_determinant,
        C=a.material_tangent_dS_dE,
        A=a.first_piola_tangent_dP_dF,
    )


def ruledata(key):
    if key == "hammer4":
        b = (5 - np.sqrt(5)) / 20
        return [(p, 1 / 24) for p in (1 - 4 * b) * np.eye(4) + b]
    if key == "code_aster_5":
        return [(np.ones(4) / 4, -2 / 15)] + [(p, 3 / 40) for p in np.eye(4) / 3 + 1 / 6]
    a, b = np.polynomial.legendre.leggauss(d["exact_duffy"])
    data = []
    for (x, i), (y, j), (z, k) in itertools.product(zip((a + 1) / 2, b / 2), repeat=3):
        r, s, t = x, (1 - x) * y, (1 - x) * (1 - y) * z
        data.append((np.array([1 - r - s - t, r, s, t]), i * j * k * (1 - x) ** 2 * (1 - y)))
    return data


def integrate(U, key):
    Kmat = np.zeros((30, 30))
    Kgeo = np.zeros_like(Kmat)
    f = np.zeros(30)
    energy = 0.0
    points = []
    dl = np.vstack((-np.ones(3), Id)) @ np.linalg.inv(J0)
    i, j = edges.T
    for p, w in ruledata(key):
        G = np.vstack(((4 * p - 1)[:, None] * dl, 4 * (p[i, None] * dl[j] + p[j, None] * dl[i])))
        F = Id + U.T @ G
        t = oracle(F)
        assert t["J"] > 0
        dv = 6 * volume * w
        B = np.einsum("ij,ak->aijk", Id, G).reshape(30, 3, 3)
        DE = F.T @ B
        DE = (DE + DE.transpose(0, 2, 1)) / 2
        tr = np.trace(DE, axis1=1, axis2=2)
        Kmat += dv * (2 * mu * DE.reshape(30, 9) @ DE.reshape(30, 9).T + lam * np.outer(tr, tr))
        Kgeo += dv * np.kron(G @ t["S"] @ G.T, Id)
        energy += dv * t["W"]
        f += dv * (G @ t["P"].T).ravel()
        points.append(dict(**t, G=G, p=p, w=dv))
    return dict(energy=energy, f=f, K=Kmat + Kgeo, geo=Kgeo, mat=Kmat), points


def native(U, full):
    u = U.ravel()
    f, K, state = el.internal_force_tangent_state(X, u)
    assert not state
    rows = el.integration_point_results(X, u)
    W = sum(0.5 * t["weight"] * np.sum(np.array(t["green_lagrange_strain"]) * t["second_piola_stress"]) for t in rows)
    if not full:
        return W, f
    points = []
    geo = np.zeros_like(K)
    mat = np.zeros_like(K)
    for t, (p, _), (w, G) in zip(rows, el._rule(), el._reference_data(X), strict=True):
        F, E, S, sigma = [
            np.array(t[k])
            for k in ("deformation_gradient", "green_lagrange_strain", "second_piola_stress", "cauchy_stress")
        ]
        geo += w * el._tangent(F, S, np.zeros((6, 6)), G)
        mat += w * el._tangent(F, np.zeros((3, 3)), material.elasticity_matrix, G)
        points.append(
            dict(
                F=F,
                E=E,
                S=S,
                P=F @ S,
                sigma=sigma,
                J=t["det_f"],
                p=np.array(p),
                w=t["weight"],
                G=G,
                W=np.sum(E * S) / 2,
            )
        )
        for k, T, m in [("stress", S, 1), ("strain", E, 2)]:
            record(
                es,
                k + "_" + str(t["index"]),
                t[k],
                np.array([*np.diag(T), m * T[0, 1], m * T[1, 2], m * T[0, 2]]),
                Y if m == 1 else 1,
            )
    return dict(energy=W, f=f, K=K, geo=geo, mat=mat), points


for m, nu in enumerate(d["nu"]):
    lam = Y * nu / ((1 + nu) * (1 - 2 * nu))
    mu = Y / (2 * (1 + nu))
    law = StVenantKirchhoff(lam, mu)
    material = SolidMaterial(Y, nu)
    rule = "point"
    for case, F in cases.items():
        t = response(F)
        a = oracle(F)
        for key, val in t.items():
            raw[f"c{m}_{case}_{key}"] = val
        for key, val in a.items():
            record(cs, key, t[key], val, 1 if key in ["F", "J", "E"] else Y)
        for key in ["S", "sigma"]:
            record(cs, key + "_sym", t[key], t[key].T, Y)
        C = lam * np.einsum("ij,kl->ijkl", Id, Id) + mu * (
            np.einsum("ik,jl->ijkl", Id, Id) + np.einsum("il,jk->ijkl", Id, Id)
        )
        record(cs, "dS_dE", t["C"], C, Y)
        A = np.stack([delta(F, a["S"], b)[0] for b in np.eye(9).reshape(9, 3, 3)], axis=-1).reshape(3, 3, 3, 3)
        record(cs, "dP_dF", t["A"], A, Y)
        record(cs, "major_sym", t["A"], t["A"].transpose(2, 3, 0, 1), Y)
        if case in ("rotated_mixed", "rotation"):
            o = response(cases["mixed"] if case == "rotated_mixed" else Id)
            for key in ["W", "E", "S", "P", "sigma"]:
                target = Q @ o[key] @ Q.T if key == "sigma" else Q @ o[key] if key == "P" else o[key]
                record(cs, "rotation_" + key, t[key], target, 1 if key == "E" else Y, "objectivity")
        for j, G in enumerate(df, 1):
            dp, de = delta(F, a["S"], G)
            action = np.einsum("ijkl,kl->ij", t["A"], G)
            work = np.sum(t["P"] * G)
            record(cs, "virtual", work, np.sum(t["S"] * de), Y, "virtual", j)
            record(cs, "action", action, dp, Y, "action", j)
            for h in d["difference_h"]:
                plus, minus = response(F + h * G), response(F - h * G)
                for k, target in [("W", work), ("P", action)]:
                    record(cs, "D" + k, (plus[k] - minus[k]) / (2 * h), target, Y, "FD", j, h)
    case = "linear_limit"
    H = cases["mixed"] - Id
    small = lam * np.trace(H) * Id + mu * (H + H.T)
    trend = []
    for h in d["small_h"]:
        sig = response(Id + h * H)["sigma"] / h
        trend.append(norm(sig - small) / Y)
        record(cs, "sigma_over_h", sig, small, Y, "limit", h=h, tol=d["small_limit"])
        if h != d["small_h"][-1]:
            cs[-1]["decision"] = "trend"
    record(cs, "decreasing", int(np.any(np.diff(trend) >= 0)), 0, 1, "limit")
    for case, F in list(cases.items()) + [("quadratic", cases["mixed"])]:
        U = X @ (F - Id).T
        if case == "quadratic":
            U[4:] += ell * d["quadratic_amplitude"] * np.array(d["quadratic_edge_offsets_over_length"])
        exact, _ = integrate(U, "duffy")
        for rule in d["rules"]:
            el = Element(material, nonlinear_quadrature=rule)
            key = f"e{m}_{case}_{rule}_"
            raw[key + "u"] = U
            actual, points = native(U, True)
            expected, ref = integrate(U, rule)
            for k, scale in dict(energy=W0, f=f0, K=k0, geo=k0, mat=k0).items():
                raw[key + k] = actual[k]
                raw[key + "exact_" + k] = exact[k]
                record(es, k, actual[k], expected[k], scale)
                record(es, k, actual[k], exact[k], scale, "integration")
            for k, scale in dict(F=1, E=1, S=Y, P=Y, sigma=Y, J=1, p=1, w=volume, G=1 / ell, W=Y).items():
                raw[key + "site_" + k] = np.array([pt[k] for pt in points])
                record(es, k, raw[key + "site_" + k], np.array([pt[k] for pt in ref]), scale, "sites")
            K = actual["K"]
            record(es, "K_sym", K, K.T, k0)
            record(es, "K_parts", K, actual["geo"] + actual["mat"], k0)
            record(es, "net_force", actual["f"].reshape(10, 3).sum(0), np.zeros(3), f0)
            record(es, "net_moment", np.cross(X + U, actual["f"].reshape(10, 3)).sum(0), np.zeros(3), W0)
            for j, g in enumerate(du, 1):
                record(es, "action", K @ g, expected["K"] @ g, f0, "action", j)
                record(es, "virtual", actual["f"] @ g, expected["f"] @ g, W0, "virtual", j)
                for h in d["difference_h"]:
                    ep, fp = native(U + h * g.reshape(10, 3), False)
                    em, fm = native(U - h * g.reshape(10, 3), False)
                    record(es, "Denergy", (ep - em) / (2 * h), actual["f"] @ g, W0, "FD", j, h)
                    record(es, "Dforce", (fp - fm) / (2 * h), K @ g, f0, "FD", j, h)
guards = {}
for case, call in [
    ("negative_J", lambda: law.evaluate(-Id)),
    ("inverted_F", lambda: el.internal_force_tangent_state(X, -2 * X.ravel())),
    ("inverted_X", lambda: el.internal_force_tangent_state(-X, np.zeros(30))),
    ("basix_degree4", lambda: Element(material, "basix_degree4")),
]:
    try:
        call()
    except ValueError as exc:
        guards[case] = str(exc)
    else:
        guards[case] = None
    record(cs if case == "negative_J" else es, "refusal", int(guards[case] is None), 0, 1, "guard")
np.savez_compressed(out / "native.npz", **raw)
inventory = json.loads((home / "audit/SOURCE_INVENTORY.json").read_bytes())
used = {}
for name, module in list(sys.modules.items()):
    if (name == "solveur" or name.startswith("solveur.")) and getattr(module, "__file__", None):
        f = Path(module.__file__).resolve()
        key = f.relative_to(root.resolve()).as_posix()
        assert hashlib.sha256(f.read_bytes().replace(b"\r\n", b"\n")).hexdigest() == inventory[key]
        used[key] = inventory[key]
info = dict(threads=threadpool_info(), volume_m3=volume, guards=guards, modules=used)
assert used and all(x["num_threads"] == 1 for x in info["threads"])
for tag, rows in [("CONSTITUTIVE_TESTS", cs), ("ELEMENT_TESTS", es)]:
    with (out / (tag + ".csv")).open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    for c in sorted({r["category"] for r in rows}):
        v0 = [r for r in rows if r["category"] == c and r["decision"] == "required"]
        print(tag, c, len(v0), sum(r["status"] == "FAIL" for r in v0), max(r["normalized"] for r in v0))
(out / "local.json").write_text(json.dumps(info, indent=2, sort_keys=True), encoding="utf-8")
