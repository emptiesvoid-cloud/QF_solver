"""Second process. No solver or primary reader imports. Polynomial interpolation and complex variations."""

from pathlib import Path
import sys
import json
import csv
import numpy as np
from threadpoolctl import threadpool_info

home, out = map(Path, sys.argv[1:])
cfg = json.loads((Path(__file__).parent / "design.json").read_bytes())
r = dict(np.load(home / "local/native.npz"))
with np.load(home / "inputs/witness.npz") as arc:
    b, w = arc["basix"], arc["basix_weights"]
X = r["X"]


def basis(x):
    a, b, c = x.T
    return np.stack((a**0, a, b, c, a * a, b * b, c * c, a * b, b * c, c * a), axis=1)


step = cfg["complex_h"]
Id = np.eye(3)
nodes = X - X[0]
poly = np.linalg.inv(basis(nodes))
L = cfg["length_m"]
V = abs(np.linalg.det(nodes[1:4])) / 6
Y = cfg["young_Pa"]


def gradients(q):
    x = q @ nodes[:4]
    return np.stack([basis(x + 1j * step * e).imag @ poly / step for e in Id], axis=-1)


def trans(x):
    return np.swapaxes(x, -2, -1)


def fields(F):
    C = trans(F) @ F
    g = (C - Id) * 0.5
    s = (C - Id) * mu + lam * np.trace(g, axis1=-2, axis2=-1)[..., None, None] * Id
    piola = F @ s
    density = 0.5 * np.sum(s * g, axis=(-1, -2))
    return density, piola, g, s


def response(u):
    F = Id + u.reshape(10, 3).T @ G
    W, P, _, _ = fields(F)
    return W @ dv, (dv @ (G @ trans(P)).reshape(len(G), 30))


records = []


def compare(kind, target, value, scale):
    change = np.linalg.norm(target - value)
    records.append(dict(case=case, nu=nu, rule=rule, quantity=kind, absolute=change, scale=scale, error=change / scale))


for m, nu in enumerate(cfg["nu"]):
    mu = 0.5 * Y / (1 + nu)
    lam = 2 * mu * nu / (1 - 2 * nu)
    rule = "point"
    for case in cfg["constitutive_cases"]:
        k = f"c{m}_{case}_"
        F = r[k + "F"]
        W, P, E, S = fields(F)
        J = F[0] @ np.cross(F[1], F[2])
        compare("S", S, r[k + "S"], Y)
        compare("P", P, r[k + "P"], Y)
        compare("W", W, r[k + "W"], Y)
        compare("E", E, r[k + "E"], 1)
        compare("sigma", F @ (S @ F.T) / J, r[k + "sigma"], Y)
        compare("pullback", r[k + "sigma"] @ np.linalg.inv(F).T * J, r[k + "P"], Y)
        if case == "rotated_mixed":
            R = r["Q"]
            compare("rot_P", R.T @ r[k + "P"], r[f"c{m}_mixed_P"], Y)
            compare("rot_sigma", R.T @ r[k + "sigma"] @ R, r[f"c{m}_mixed_sigma"], Y)
        for t in r["DF"]:
            pert = fields(F + 1j * step * t)
            compare("action", pert[1].imag / step, (r[k + "A"].reshape(9, 9) @ t.ravel()).reshape(3, 3), Y)
            compare("virtual", pert[0].imag / step, (r[k + "P"] * t).sum(), Y)
    for case in [*cfg["constitutive_cases"], "quadratic"]:
        for native in cfg["rules"]:
            k = f"e{m}_{case}_{native}_"
            U = r[k + "u"].ravel()
            for exact in [False, True]:
                rule = native + ("_Basix14" if exact else "")
                prefix = k + ("exact_" if exact else "")
                G = gradients(b if exact else r[k + "site_p"])
                dv = 6 * V * w if exact else r[k + "site_w"]
                W, f = response(U)
                compare("energy", W, r[prefix + "energy"], Y * V)
                compare("internal", f, r[prefix + "f"], Y * V / L)
                if not exact:
                    F = Id + U.reshape(10, 3).T @ G
                    _, P, _, _ = fields(F)
                    compare("cauchy", P @ trans(F) / np.linalg.det(F)[:, None, None], r[k + "site_sigma"], Y)
                for vec in r["DU"]:
                    wp, fp = response(U + 1j * step * vec)
                    compare("virtual_element", wp.imag / step, r[prefix + "f"] @ vec, Y * V)
                    compare("action_element", fp.imag / step, r[prefix + "K"] @ vec, Y * V / L)
with (out / "SECOND_LOCAL.csv").open("w", newline="") as fp:
    wr = csv.DictWriter(fp, fieldnames=list(records[0]), lineterminator="\n")
    wr.writeheader()
    wr.writerows(records)
results = dict(
    count=len(records),
    maximum=max(row["error"] for row in records),
    threads=threadpool_info(),
    passed=all(row["error"] <= cfg["tolerance"] for row in records),
)
(out / "second.json").write_text(json.dumps(results, indent=2, sort_keys=True), encoding="utf-8")
print(results["count"], results["maximum"], results["passed"])
assert results["passed"] and all(z["num_threads"] == 1 for z in results["threads"])
