"""Second reader. No import from other bench modules. Spline moments, metric traces."""

import sys
import json
import csv
import math
from pathlib import Path
import numpy as np
from threadpoolctl import threadpool_info

home, out = map(Path, sys.argv[1:])
assert all(i["num_threads"] == 1 for i in threadpool_info())
src = home / "data"
fields = np.load(src / "figures-doublet/doublet.npz")
D, H = fields["difference2"], fields["bisector2"]
U = np.array([D, H, D + H, D - H])
p = np.load(src / "inputs/FY/K0/primary.npz")
conn = p["conn"]
X = p["xyz"]
m = json.loads((src / "inputs/FZ/model.json").read_bytes())["materials"]["shell"]
C = m["E"] * m["t"] / (1 + m["nu"])
beta = m["nu"] / (1 - m["nu"])
L = 0.3048
b = 0.02794
ds = L / 48
dy = b / 4
k = math.pi / (2 * L)
V = U[:, :, :3].reshape(4, 49, 5, 3)
result = {}


def moment_matrix(n, method):
    if method == "LIN":
        return np.zeros((n, n))
    A = np.eye(n)
    B = np.zeros_like(A)
    for i in range(1, n - 1):
        A[i, i - 1 : i + 2] = [1, 4, 1]
        B[i, i - 1 : i + 2] = [6, -12, 6]
    if method == "NAK":
        A[0, :3] = A[-1, -3:] = [1, -2, 1]
    return np.linalg.solve(A, B)


def coeff(t, P, h):
    n = len(P)
    ident = np.eye(n)
    a = 1 - t
    return (
        a * ident[:-1] + t * ident[1:] + ((a**3 - a) * P[:-1] + (t**3 - t) * P[1:]) / 6,
        (ident[1:] - ident[:-1] + ((1 - 3 * a * a) * P[:-1] + (3 * t * t - 1) * P[1:]) / 6) / h,
    )


def interp(A, B, v):
    # field, station, rib, component
    y = np.einsum("pj,fijc->fipc", B, v)
    return np.einsum("qi,fipc->fqpc", A, y)


def dot(a, b0):
    return np.einsum("...i,...i->...", a, b0)


def density(a, d0, F, G):
    # Covariant strain → mixed tensor. No tangent basis or Voigt factors.
    aa = dot(a, a)
    ab = dot(a, d0)
    bb = dot(d0, d0)
    det = aa * bb - ab * ab
    assert det.min() > 0
    e = dot(a, F)
    f = dot(d0, G)
    h = 0.5 * (dot(a, G) + dot(d0, F))
    r = (bb * e - ab * h) / det
    s = (bb * h - ab * f) / det
    t = (aa * h - ab * e) / det
    u = (aa * f - ab * h) / det

    def form(i, j):
        return (
            C
            * np.sqrt(det)
            * (r[i] * r[j] + s[i] * t[j] + t[i] * s[j] + u[i] * u[j] + beta * (r[i] + u[i]) * (r[j] + u[j]))
        )

    return np.array([form(i, j) for i, j in [(0, 0), (1, 1), (0, 1), (2, 2), (3, 3)]]).reshape(5, 192).T


def gauss(n):
    # Newton on the Legendre polynomial, independent of SciPy's quadrature.
    for i in range(n):
        x = math.cos(math.pi * (i + 0.75) / (n + 0.5))
        for _ in range(12):
            a, b0 = 1.0, x
            for j in range(2, n + 1):
                a, b0 = b0, ((2 * j - 1) * x * b0 - (j - 1) * a) / j
            der = n * (x * b0 - a) / (x * x - 1)
            if abs(b0 / der) < 1e-16:
                break
            x -= b0 / der
        yield (x + 1) / 2, 1 / ((1 - x * x) * der**2)


# Rigid slope from translations, with the axial spin measured by edge differences.
om = np.zeros((4, 49, 3))
for i in range(49):
    a = max(i - 1, 0)
    j = min(i + 1, 48)
    v = (V[:, j, 2] - V[:, a, 2]) / ((j - a) * ds)
    om[:, i, 1] = -v[:, 2]
    om[:, i, 2] = v[:, 1]
    w = V[:, i, 4] - V[:, i, 0]
    om[:, i, 0] = (math.cos(k * i * ds) * w[:, 2] - math.sin(k * i * ds) * w[:, 1]) / b
# Centered skew regression, assembled a point at a time.
N = np.zeros((3, 3))
rhs = np.zeros((3, 4))
for j, (x, y, z) in enumerate(X - X.mean(axis=0)):
    A = np.array([[0, z, -y], [-z, 0, x], [y, -x, 0]])
    N += A.T @ A
    rhs += A.T @ (U[:, j, :3] - U[:, :, :3].mean(axis=1)).T
fit = np.linalg.solve(N, rhs).T[:, None, None, :]
for method in ("LIN", "NAK", "NAT"):
    Ms = moment_matrix(49, method)
    My = moment_matrix(5, method)
    for n in (4, 8, 12):
        acc = {u: np.zeros((192, 5)) for u in ["RAW", "SEC", "FIT", "PHYS"]}
        for x, wx in gauss(n):
            A, Ap = coeff(x, Ms, ds)
            s = (np.arange(48) + x)[:, None] * ds
            cs = np.cos(k * s)
            sn = np.sin(k * s)
            local = np.einsum("qi,fic->fqc", A, om)[:, :, None]
            grad = np.einsum("qi,fic->fqc", Ap, om)[:, :, None]
            for y, wy in gauss(n):
                B, Bp = coeff(y, My, dy)
                z = (np.arange(4)[None, :] + y - 2) * dy
                Xs = np.stack(np.broadcast_arrays(1.0, -k * z * sn, k * z * cs), -1)
                Xy = np.stack(np.broadcast_arrays(0.0, cs, sn), -1)
                target = np.stack(np.broadcast_arrays(s, z * cs, z * sn), -1)
                xs = interp(Ap, B, X.reshape(1, 49, 5, 3))[0]
                xy = interp(A, Bp, X.reshape(1, 49, 5, 3))[0]
                off = target - interp(A, B, X.reshape(1, 49, 5, 3))[0]
                u = interp(Ap, B, V)
                v = interp(A, Bp, V)
                wt = wx * wy * ds * dy
                if method == "LIN":
                    acc["PHYS"] += wt * density(xs, xy, u, v)
                acc["RAW"] += wt * density(Xs, Xy, u, v)
                for name, r0 in [("SEC", local), ("FIT", fit)]:
                    us = u + np.cross(r0, Xs - xs)
                    if name == "SEC":
                        us += np.cross(grad, off)
                    acc[name] += wt * density(Xs, Xy, us, v + np.cross(r0, Xy - xy))
        for name, val in acc.items():
            if name == "PHYS" and method != "LIN":
                continue
            tag = "PHYS" if name == "PHYS" else method + "_" + name
            result[f"{tag}_{n}"] = val
# Planar reference independently from the projected vertices and dual convention.
xp = np.load(src / "inputs/FY/B4a.npz")["xp"]
d = xp - X[conn]
for i in (0, 1):
    v = U[:, conn, :3] + i * np.cross(U[:, conn, 3:], d)
    total = np.zeros((192, 5))
    for a, wa in gauss(2):
        for c, wc in gauss(2):
            g = np.array([c - 1, 1 - c, c, -c])
            h = np.array([a - 1, -a, a, 1 - a])
            total += wa * wc * density(g @ xp, h @ xp, g @ v, h @ v)
    result[f"K{i}_2"] = total
orig = dict(np.load(home / "measure/facets.npz"))
assert set(orig) == set(result)
records = []
for tag, v in result.items():
    a = orig[tag][:, :5]
    totals = np.array([math.fsum(t0) for t0 in a.T])
    alt = np.array([math.fsum(t0) for t0 in v.T])
    scale = totals.copy()
    scale[2] = math.sqrt(scale[0] * scale[1])
    err = abs(totals - alt)
    records.append(
        dict(
            tag=tag,
            max_total_rel=max(err / scale),
            max_cell_scaled=float(np.max(abs(a - v) / scale)),
            polarization=abs((alt[3] - alt[4]) / 4 - alt[2]) / scale[2],
            **dict(zip(["DD", "MM", "DM", "plus", "minus"], alt)),
            **dict(zip(["gap_DD", "gap_MM", "gap_DM", "gap_plus", "gap_minus"], err)),
        )
    )
with (out / "SECOND_READING.csv").open("x", encoding="utf-8", newline="") as f:
    w = csv.DictWriter(f, fieldnames=records[0].keys(), lineterminator="\n")
    w.writeheader()
    w.writerows(records)
maxerr = max(max(r["max_total_rel"], r["max_cell_scaled"], r["polarization"]) for r in records)
summary = dict(
    passed=bool(maxerr <= 1e-8 and json.loads((home / "measure/checks.json").read_bytes())["passed"]),
    maximum=maxerr,
    references=len(result),
    cell_works=len(result) * 192 * 5,
)
(out / "review.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8", newline="\n")
print(summary)
assert summary["passed"]
