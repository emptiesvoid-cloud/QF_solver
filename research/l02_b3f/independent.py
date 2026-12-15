"""Second process with no import from the benchmark or product. Algebra in powers of xi, eta."""

from pathlib import Path
import math
import cmath
import csv
import json
from fractions import Fraction
from functools import lru_cache
import sys
import numpy as np
from threadpoolctl import threadpool_info

C = Path(__file__).parent
H = Path.cwd()
OUT = H / "out"
A = 0.0001
E = 70000000000
t = 0.002
nu = 3 / 10
D = E * t**3 / (12 - 12 * nu**2)
S = 5 * E * t / (12 * (1 + nu))
L = D * np.array([[1.0, nu, 0], [nu, 1.0, 0], [0.0, 0.0, 0.35]])
U = math.pi
V = math.pi * 5 / 4
m = U * U + V * V
B = -1 / (m * m * D)
W = B - 1 / (m * S)
powers = [(n - j, j) for n in range(5) for j in range(n + 1)]
P = len(powers)


def e(i, j):
    return np.eye(P)[powers.index((i, j))]


ONE = e(0, 0)
X = e(1, 0)
Y = e(0, 1)


def mul(x, y):
    z = np.zeros(P)
    for k, (i, j) in enumerate(powers):
        for l0, (a, b) in enumerate(powers):
            if i + j + a + b <= 4:
                z[powers.index((i + a, j + b))] += x[k] * y[l0]
            else:
                assert x[k] * y[l0] == 0
    return z


def ev(x, y):
    return np.stack([x**i * y**j for i, j in powers], -1)


def deriv(axis):
    op = np.zeros((P, P))
    for k, (i, j) in enumerate(powers):
        if (i, j)[axis]:
            op[k] = i * e(i - 1, j) if axis == 0 else j * e(i, j - 1)
    return op


@lru_cache(None)
def moment(sig, j, i, k):
    total = Fraction(0)
    for a in range(i + 1):
        for b in range(k + 1):
            if sig == 1:
                raw = Fraction(1, (a + b + 2) * ((a if j else b) + 1))
            else:
                raw = Fraction(math.factorial(a) * math.factorial(b), math.factorial(a + b + 2))
                if j:
                    raw = Fraction(1, (a + 1) * (b + 1)) - raw
            total += math.comb(i, a) * math.comb(k, b) * Fraction(-1, 2) ** (i + k - a - b) * raw
    return float(total)


def build(c):
    # All coefficients are in physical units. Complex exponentials give the independent Taylor coefficients.
    h = c["h"]
    a, b = c["centre"]
    dx = deriv(0) / h
    dy = deriv(1) / h
    modes = json.loads((C / "MANUFACTURED_FIELDS.json").read_bytes())["cases"][:80]
    coeff = np.zeros((88, 3, P))
    for k, mode in enumerate(modes):
        f = mode["family"]
        poly = e(mode["a"], mode["b"]) * A
        if f in ("vx", "vy"):
            coeff[k, 1 if f == "vx" else 2] = poly
            continue
        coeff[k, 0] = h * poly
        if f == "combined":
            coeff[k, 1], coeff[k, 2] = poly, -0.5 * poly
        elif f != "w":
            coeff[k, 1] = -coeff[k, 0] @ dx
            coeff[k, 2] = -coeff[k, 0] @ dy
            for d, component in enumerate(dict(K=(0, 0), Gx=(1, 0), Gy=(0, 1), Gxy=(1, -0.5))[f]):
                coeff[k, 1 + d] += component * A * ONE

    def expo(w, z, i):
        return (cmath.exp(1j * w * z) * (1j * w * h) ** i).imag / math.factorial(i)

    for k, (i, j) in enumerate(powers):
        p = expo(U, a, i) * expo(V, b, j)
        if i + j:
            coeff[79 + i + j, 0, k] = W * p
        else:
            coeff[84:, 0, k] = W * p
    for d in range(4):
        coeff[80 + d, 1] = (-B / W) * (coeff[80 + d, 0] @ dx)
        coeff[80 + d, 2] = (-B / W) * (coeff[80 + d, 0] @ dy)
        coeff[84 + d] += coeff[80 : 81 + d].sum(0)
    return coeff


def curv(v, dx, dy):
    return np.stack([v[:, 0] @ dx, v[:, 1] @ dy, v[:, 0] @ dy + v[:, 1] @ dx], 1)


def maxabs(x):
    return float(np.max(np.abs(x)))


def verify(c, j, index, action):
    h = c["h"]
    sig = c["sigma"]
    x = np.array([[-0.5, -0.5], [0.5, -0.5], [0.5, 0.5], [-0.5, 0.5]])[c["order"][j]]
    jac = h * (x[1:] - x[0])
    dx, dy = deriv(0) / h, deriv(1) / h
    mat = build(c)
    z = np.load(OUT / "samples" / (c["name"] + f"-{j}.npz"))
    pts = (z["coordinates"] - c["centre"]) / h
    T = ev(*pts.T)
    nodes = ev(*x.T)
    lin = []
    for i in range(3):
        ax, ay = x[(i + 1) % 3]
        bx, by = x[(i + 2) % 3]
        lin.append((bx - ax) * (Y - ay * ONE) - (by - ay) * (X - ax * ONE))
    n = np.stack(lin)
    assert np.array_equal(n @ nodes.T, np.eye(3))
    bubble = 27 * mul(mul(lin[0], lin[1]), lin[2])
    J = h * h * np.array([[moment(sig, j, a + c0, b + d) for c0, d in powers] for a, b in powers])
    bx, by = bubble @ dx, bubble @ dy
    bh = (
        np.array(
            [
                [bx @ J @ bx + 0.35 * (by @ J @ by), 0.65 * (bx @ J @ by)],
                [0.65 * (bx @ J @ by), by @ J @ by + 0.35 * (bx @ J @ bx)],
            ]
        )
        * D
        * 2
        / h**2
    )
    # Invert the symmetric two-by-two block by cofactors, never call a system solver.
    ha, hb = bh[0]
    hd = bh[1, 1]
    aa, dd = ha + S / 4, hd + S / 4
    F = np.eye(2) - S / 4 * np.array([[dd, -hb], [-hb, aa]]) / (aa * dd - hb * hb)
    factors = np.array([0.5 * np.array([1.0, o]) @ F @ np.array([1.0, o]) for o in (sig, -sig)])
    xy = np.array(c["centre"]) + h * x
    ang = np.exp(1j * xy * [U, V])
    xi, eta = ang.imag.T
    cx, cy = ang.real.T
    trig = np.array([W * xi * eta, -B * U * cx * eta, -B * V * xi * cy])
    test = np.eye(9).reshape(9, 3, 3).transpose(0, 2, 1)[:, [0, 2, 1]]
    test[:, 2] *= -1
    nodal = np.concatenate((mat @ nodes.T, trig[None], test))
    P1 = nodal @ n
    grad = np.stack([P1[:, 0] @ dx, P1[:, 0] @ dy], 1)
    raw = grad + P1[:, 1:]

    def sample(poly):
        d = 1 / 10000
        one = 1 / 3
        rs = np.array(
            [
                [1 / 6, 2 / 3],
                [2 / 3, 1 / 6],
                [1 / 6, 1 / 6],
                [one + d, one - 2 * d],
                [one - 2 * d, one + d],
                [one + d, one + d],
            ]
        )
        pts = x[0] + rs @ (x[1:] - x[0])
        t = jac @ poly @ ev(*pts.T).T
        r, s = t.transpose(1, 2, 0)
        twist = r[5] - r[3] + s[4] - s[5]
        ca = (r[2] + s[2] + 2 * r[1] - s[1]) / 3
        cb = (r[2] + s[2] + 2 * s[0] - r[0]) / 3
        z1 = ca[:, None] * ONE + twist[:, None] * (n[2] - ONE / 3)
        z2 = cb[:, None] * ONE - twist[:, None] * (n[1] - ONE / 3)
        inv = np.array([[jac[1, 1], -jac[0, 1]], [-jac[1, 0], jac[0, 0]]]) / h**2
        return inv @ np.stack([z1, z2], axis=1), t.transpose(0, 2, 1)

    tied, t0 = sample(raw)
    avg = tied @ J[:, 0] * 2 / h**2
    delta = 2 * avg @ (F - np.eye(2))
    inc = delta[:, :, None] * bubble
    enriched = raw + inc
    linked, t1 = sample(enriched)
    k = curv(P1[:, 1:] + inc, dx, dy)
    kc = curv(mat[:, 1:], dx, dy)
    gc = mat[:, 1:] + np.stack([mat[:, 0] @ dx, mat[:, 0] @ dy], 1)

    def val(p):
        return (p @ T.T).transpose(0, 2, 1)

    def integral(g, k0, testg):
        return S * np.einsum("mip,nip->mn", g @ J, testg[-9:], optimize=True) + np.einsum(
            "mip,nip->mn", L @ k0 @ J, k[-9:], optimize=True
        )

    wc = integral(gc, kc, enriched)
    wd = integral(linked[:89], k[:89], linked)
    xy2 = z["coordinates"]
    ang = np.exp(1j * xy2 * [U, V])
    sx, sy = ang.imag.T
    cx, cy = ang.real.T
    qexact = -np.stack([U * cx * sy, V * cy * sx], 1) / (m * S)
    analytic = np.concatenate((val(gc), qexact[None]))
    pred = np.stack((analytic, val(raw[:89]), val(tied[:89]), val(linked[:89]), val(enriched[:89])))
    scale = np.tile([S * A * h, (S * h * h + D) * A, (S * h * h + D) * A], 3)
    p1 = np.stack([nodal[:89, 0], -nodal[:89, 2], nodal[:89, 1]], -1)
    comparison = dict(
        corners=maxabs((p1 - z["corner"].reshape(89, 3, 6)[:, :, 2:5]) / [h * A, A, A]),
        P1=maxabs(pred[1] - z["gamma"][1]) / A,
        compatible=maxabs(pred[3, 4:80:8] - z["gamma"][3, 4:80:8]) / A,
        samples=maxabs(np.stack([t0[:89], t1[:89]]) - z["sampled"]) / (h * A),
        all_fields=maxabs(pred - z["gamma"]) / A,
        taylor=maxabs(pred[:, 80:88] - z["gamma"][:, 80:88]) / A,
        delta=maxabs(delta[:89] - z["delta"]) / A,
        curvature=maxabs(val(k[:89]) - z["kappa"][3]) * h / A,
        continuous_work=maxabs((wc - action["c"][index, :88]) / scale),
        linked_work=maxabs((wd - action["d"][index]) / scale),
    )
    with (OUT / "ORIENTATION_TERMS.csv").open() as fp:
        records = [r for r in csv.DictReader(fp) if r["name"] == c["name"]]
    ids = z["order"].tolist()
    assert ids == [r["id"] for r in records]
    obs = np.array([[float(r["Q3_" + i]) for i in "xy"] for r in records])
    comparison["factors"] = maxabs(factors - [float(records[0]["fd"]), float(records[0]["fn"])])
    return comparison, (S * linked[:89] @ J[:, 0]) / h**2, obs


def run():
    assert not any(n.split(".")[0] in ("solveur", "qf_solver") for n in sys.modules)
    assert all(t["num_threads"] == 1 for t in threadpool_info())
    cases = json.loads((C / "SELECTION.json").read_bytes())
    all_rows = []
    action = np.load(OUT / "work.npz")
    for num, c in enumerate(cases):
        acc = 0
        for j in range(2):
            row, mean, obs = verify(c, j, 2 * num + j, action)
            acc = acc + mean
            all_rows.append(dict(name=c["name"], tri=j, **row))
        for row in all_rows[-2:]:
            row["orientation"] = maxabs(acc - obs) / (S * A)
    with (OUT / "INDEPENDENT_CHECKS.csv").open("w", newline="") as f:
        out = csv.DictWriter(f, fieldnames=all_rows[0].keys(), lineterminator="\n")
        out.writeheader()
        out.writerows(all_rows)
    maxima = {k: max(r[k] for r in all_rows) for k in row if k not in ("name", "tri")}
    print(maxima)
    assert max(maxima.values()) <= 1.0e-8


if __name__ == "__main__":
    run()
