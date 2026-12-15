"""Fifty decimal digits, only small sample cells. No global stiffness operation."""

from pathlib import Path
import sys
import csv
import json
from functools import lru_cache
import numpy as np
from mpmath import mp
from threadpoolctl import threadpool_info

assert all(x["num_threads"] == 1 for x in threadpool_info())
home, out = map(Path, sys.argv[1:])
mp.dps = 50
maps = dict(np.load(home / "measure/facets.npz"))
p = maps["PHYS_12"]
loss = maps["K0_2"][:, 0] - maps["K1_2"][:, 0]
score = (p[:, 3] + p[:, 4]) / np.maximum(abs(p[:, 3] - p[:, 4]), 1e-300)
cells = sorted({0, 191, int(np.argmax(abs(loss))), int(np.argmax(score))})
L = mp.mpf(".3048")
b = mp.mpf(".02794")
ds = L / 48
dy = b / 4
kap = mp.pi / 2 / L
nu = mp.mpf(".22")
coef = mp.mpf("199947961501.88248") * mp.mpf(".008128") / (1 + nu)
F = np.load(home / "gate/fields.npz")
G = np.load(home / "data/study/geometry.npz")


def vec(a):
    return tuple(mp.mpf(float(x)) for x in a)


def add(a, b):
    return tuple(x + y for x, y in zip(a, b))


def sub(a, b):
    return tuple(x - y for x, y in zip(a, b))


def mult(v, s):
    return tuple(s * x for x in v)


def cross(u, v):
    return (u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0])


def dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def lin(a, b, s, t):
    return add(mult(a, s), mult(b, t))


def read(A):
    return [[vec(row[:3]) for row in station] for station in A.reshape(49, 5, -1)]


X, D, M = [read(z) for z in [G["X"], F["D2"], F["BIS2"]]]
zero = (mp.zero,) * 3


def omega(U):
    out = []
    for i in range(49):
        lo = max(i - 1, 0)
        hi = min(i + 1, 48)
        der = mult(sub(U[hi][2], U[lo][2]), 1 / ((hi - lo) * ds))
        g = mult(sub(X[i][-1], X[i][0]), 1 / b)
        u = mult(sub(U[i][-1], U[i][0]), 1 / b)
        out.append((cross(g, u)[0], -der[2], der[1]))
    return out


def fit(U):
    x = sum((mp.matrix(r) for row in X for r in row), mp.matrix(3, 1)) / 245
    K = mp.matrix(3, 3)
    v = mp.matrix(3, 1)
    for i in range(49):
        for j in range(5):
            r = mp.matrix(X[i][j]) - x
            K += mp.eye(3) * mp.fdot(r, r) - r * r.T
            v += mp.matrix(cross(r, U[i][j]))
    return tuple(mp.lu_solve(K, v))


sec = [omega(r) for r in [D, M]]
fits = [fit(r) for r in [D, M]]


def quadrature(n):
    for i in range(n):
        x = mp.cos(mp.pi * (i + mp.mpf(".75")) / (n + mp.mpf(".5")))
        for _ in range(10):
            y = mp.legendre(n, x)
            dy0 = n * (mp.legendre(n - 1, x) - x * y) / (1 - x * x)
            x -= y / dy0
        yield (x + 1) / 2, 1 / ((1 - x * x) * dy0**2)


gauss = {n: list(quadrature(n)) for n in [2, 12]}


def moments(v, kind):
    n = len(v)
    d = [zero] + [mult(sub(add(v[i - 1], v[i + 1]), mult(v[i], 2)), 6) for i in range(1, n - 1)] + [zero]
    if kind == "LIN":
        return [zero] * n
    A = [mp.mpf(4)] * n
    low = [1] * n
    high = [1] * n
    if kind == "NAK":
        A[1] = A[-2] = mp.mpf(6)
        high[1] = low[-2] = 0
    for i in range(2, n - 1):
        r = low[i] / A[i - 1]
        A[i] -= r * high[i - 1]
        d[i] = sub(d[i], mult(d[i - 1], r))
    for i in reversed(range(1, n - 1)):
        d[i] = mult(sub(d[i], mult(d[i + 1], high[i])), 1 / A[i])
    if kind == "NAK":
        d[0] = sub(mult(d[1], 2), d[2])
        d[-1] = sub(mult(d[-2], 2), d[-3])
    return d


def at(v, q, i, x, h):
    a = 1 - x
    u = add(lin(v[i], v[i + 1], a, x), lin(q[i], q[i + 1], (a**3 - a) / 6, (x**3 - x) / 6))
    du = mult(add(sub(v[i + 1], v[i]), lin(q[i], q[i + 1], (1 - 3 * a * a) / 6, (3 * x * x - 1) / 6)), 1 / h)
    return u, du


def first(grid, kind, i):
    cols = list(zip(*grid))
    moms = [moments(v, kind) for v in cols]
    for x, wx in gauss[12]:
        vals, slopes = zip(*(at(v, q, i, x, ds) for v, q in zip(cols, moms)))
        yield vals, moments(vals, kind), slopes, moments(slopes, kind)


def second(data, j, y):
    u, q, v, r = data
    f, fy = at(u, q, j, y, dy)
    return f, at(v, r, j, y, dy)[0], fy


def work(a, c, grad):
    g = dot(a, a)
    z = dot(a, c) / g
    h = dot(c, c) - z * z * g

    def eng(u, v):
        v = sub(v, mult(u, z))
        e = sub(c, mult(a, z))
        return dot(a, u) / g, dot(e, v) / h, (dot(a, v) + dot(e, u)) / mp.sqrt(g * h)

    def A(e, f):
        return (
            coef
            * mp.sqrt(g * h)
            * (e[0] * f[0] + e[1] * f[1] + e[2] * f[2] / 2 + nu / (1 - nu) * (e[0] + e[1]) * (f[0] + f[1]))
        )

    e, f = [eng(*r) for r in grad]
    return (A(e, e), A(f, f), A(e, f))


@lru_cache(None)
def hel(i, j, x, y):
    s = (i + x) * ds
    z = (j + y - 2) * dy
    c = mp.cos(kap * s)
    sn = mp.sin(kap * s)
    return (s, z * c, z * sn), (1, -kap * z * sn, kap * z * c), (0, c, sn)


def face(e):
    i, j = divmod(e, 4)
    totals = {}
    for kind in ("LIN", "NAK", "NAT"):
        pairs = list(zip(*[first(grid, kind, i) for grid in [X, D, M]]))
        fitted = [moments(q, kind) for q in sec]
        for ix, (x, wx) in enumerate(gauss[12]):
            local = [at(v, q, i, x, ds) for v, q in zip(sec, fitted)]
            for y, wy in gauss[12]:
                pos, a, c = hel(i, j, x, y)
                (p, xs, xy), *vals = [second(t, j, y) for t in pairs[ix]]
                for est in (["PHYS"] if kind == "LIN" else []) + ["RAW", "SEC", "FIT"]:
                    tag = "PHYS_12" if est == "PHYS" else kind + "_" + est + "_12"
                    ts, ty = (xs, xy) if est == "PHYS" else (a, c)
                    grad = []
                    for r, (_, u, v) in enumerate(vals):
                        if est in ["SEC", "FIT"]:
                            w, dw = local[r] if est == "SEC" else (fits[r], zero)
                            u = add(add(u, cross(w, sub(a, xs))), cross(dw, sub(pos, p)))
                            v = add(v, cross(w, sub(c, xy)))
                        grad.append((u, v))
                    totals[tag] = add(totals.get(tag, zero), mult(work(ts, ty, grad), wx * wy * ds * dy))
    for o in [0, 1]:
        tag = f"K{o}_2"
        dr = list(map(vec, G["d"][e]))
        r = [add(vec(G["X"][n]), arm) for n, arm in zip(F["conn"][e], dr)]
        for f in [F["D2"], F["BIS2"]]:
            vals = [add(vec(f[n, :3]), mult(cross(vec(f[n, 3:]), arm), o)) for n, arm in zip(F["conn"][e], dr)]
            r.extend(vals)
        for a, wa in gauss[2]:
            for c, wc in gauss[2]:
                grads = []
                for h in (0, 4, 8):
                    v0, v1, v2, v3 = r[h : h + 4]
                    grads.append((lin(sub(v1, v0), sub(v2, v3), 1 - c, c), lin(sub(v3, v0), sub(v2, v1), 1 - a, a)))
                totals[tag] = add(totals.get(tag, zero), mult(work(*grads[0], grads[1:]), wa * wc))
    return totals


rows = []
for e in cells:
    for tag, v in face(e).items():
        a = maps[tag][:, :2].sum(0)
        scale = [*a, np.sqrt(a[0] * a[1])]
        for key, val, ref, den in zip(["DD", "MM", "DM"], v, maps[tag][e, :3], scale):
            gap = abs(val - float(ref))
            rows.append(
                dict(
                    element=e,
                    tag=tag,
                    work=key,
                    mp50=mp.nstr(val, 45),
                    float64=ref,
                    abs_gap=float(gap),
                    scaled=float(gap / float(den)),
                )
            )
with (out / "PRECISION.csv").open("x", encoding="utf-8", newline="") as f:
    wr = csv.DictWriter(f, fieldnames=rows[0].keys(), lineterminator="\n")
    wr.writeheader()
    wr.writerows(rows)
peak = max(z["scaled"] for z in rows)
report = dict(
    digits=50,
    elements=cells,
    cancellation_ratio=max(score),
    results=len(rows),
    max_scaled=peak,
    passed=bool(peak <= 1e-8),
)
(out / "precision.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8", newline="\n")
print(report)
assert report["passed"]
