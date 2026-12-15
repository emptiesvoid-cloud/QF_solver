"""Manufactured physical fields. Coefficients are in (w/h,vx,vy) on a centred unit square."""

import sys
import math
from pathlib import Path
import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
from fcore import AL, BE, B, G, W, CB, S, SET, TH, IN, H, read, sha, load, CASES, OUT, inf


def cases():
    return (
        [r for r in SET["cases"] if r["family"] != "rigid"]
        + [
            dict(family=family, id=family + str(i), degree=i, a=-1, b=-1)
            for family in ("order", "sum")
            for i in range(4)
        ]
        + [dict(family="B1", id="B1", degree=-1, a=-1, b=-1)]
    )


MODES = cases()
NM = len(MODES)
NC = 80


def derivative(c, i, j):
    x, y = c
    return (AL**i * BE**j) * math.sin(AL * x + i * math.pi / 2) * math.sin(BE * y + j * math.pi / 2)


def coefficients(cell):
    h = cell["h"]
    c = cell["centre"]
    mat = np.zeros((NM, 3, 5, 5))
    for k, m in enumerate(MODES[:NC]):
        a, b, f = m["a"], m["b"], m["family"]
        if f not in ("vx", "vy"):
            mat[k, 0, a, b] = TH
        if f in ("vx", "combined"):
            mat[k, 1, a, b] = TH
        if f in ("vy", "combined"):
            mat[k, 2, a, b] = TH if f == "vy" else -TH / 2
        if f in ("K", "Gx", "Gy", "Gxy"):
            if a:
                mat[k, 1, a - 1, b] = -a * TH
            if b:
                mat[k, 2, a, b - 1] = -b * TH
            if f in ("Gx", "Gxy"):
                mat[k, 1, 0, 0] += TH
            if f in ("Gy", "Gxy"):
                mat[k, 2, 0, 0] += TH if f == "Gy" else -TH / 2
    for d in range(4):
        k = NC + d
        for a in range(d + 2):
            b = d + 1 - a
            mat[k, 0, a, b] = W * derivative(c, a, b) * h**d / (math.factorial(a) * math.factorial(b))
        for a in range(d + 1):
            b = d - a
            factor = -B * h**d / (math.factorial(a) * math.factorial(b))
            mat[k, 1, a, b] = factor * derivative(c, a + 1, b)
            mat[k, 2, a, b] = factor * derivative(c, a, b + 1)
        mat[NC + 4 + d] = mat[NC : k + 1].sum(0)
        mat[NC + 4 + d, 0, 0, 0] = W * derivative(c, 0, 0) / h
    return mat


def falling(n, k):
    return math.factorial(n) / math.factorial(n - k)


def evaluate(cell, u, points):
    """Independent continuous load and boundary resultants, plus displacements."""
    h = cell["h"]
    xi, eta = ((points - cell["centre"]) / h).T
    X, Y = points.T

    def wave(i, j):
        return AL**i * BE**j * np.sin(AL * X + i * math.pi / 2) * np.sin(BE * Y + j * math.pi / 2)

    def part(i, j):
        a, b = np.indices((5 - i, 5 - j)).reshape(2, -1)
        v = np.asarray([falling(x + i, i) * falling(y + j, j) * xi**x * eta**y for x, y in zip(a, b)])
        z = u[:, :, i:, j:].reshape(NM * 3, -1) @ v
        z = z.reshape(NM, 3, -1).transpose(0, 2, 1) * np.array([h, 1.0, 1.0]) / h ** (i + j)
        z[-1] = np.stack((W * wave(i, j), -B * wave(i + 1, j), -B * wave(i, j + 1)), axis=1)
        return z

    f = part(0, 0)
    x, y = part(1, 0), part(0, 1)
    xx, xy, yy = part(2, 0), part(1, 1), part(0, 2)
    grad = np.stack([x[..., 0], y[..., 0]], -1)
    gamma = grad + f[..., 1:]
    gamma[-1] = G * np.stack([wave(1, 0), wave(0, 1)], -1)

    def bend(a, b):
        return np.stack((a[..., 1], b[..., 2], a[..., 2] + b[..., 1]), -1)

    k = bend(x, y)
    mx, my = bend(xx, xy) @ CB, bend(xy, yy) @ CB
    q = S * gamma
    divm = np.stack([mx[..., 0] + my[..., 2], mx[..., 2] + my[..., 1]], -1)
    load = -S * (xx[..., 0] + yy[..., 0] + x[..., 1] + y[..., 2])
    volume = np.concatenate((load[:, :, None], q - divm), axis=-1)
    volume[-1, :, 0] = -wave(0, 0)
    volume[-1, :, 1:] = 0.0
    return dict(values=f, gw=grad, gamma=gamma, Q=q, k=k, M=k @ CB, volume=volume)


def nodal(values):
    z = np.zeros((*values.shape[:2], 6))
    z[:, :, 2] = values[:, :, 0]
    z[:, :, 3] = -values[:, :, 2]
    z[:, :, 4] = values[:, :, 1]
    return z.reshape(len(values), -1)


def data(cell, j):
    z = read(IN / (cell["name"] + ".npz"))
    native = read(H / "native" / (cell["name"] + f"-{j}.npz"))
    x = z["xyz"][j]
    P = native["T"].T @ native["P"] @ native["T"][:18, :18]
    mat = coefficients(cell)
    u = nodal(evaluate(cell, mat, x[:, :2])["values"])
    assert inf(u[-1] - z["ui"][j].ravel()) < 1e-16
    u[-1] = z["ui"][j].ravel()
    return z, native, x, P, mat, u


def guard():
    for k, v in load(IN / "sha.json").items():
        assert sha(IN / k) == v
    files = list((H / "native").glob("*.npz"))
    assert len(files) == 2 * len(CASES) == 16
    with (OUT / "ELEMENT_OPERATOR_CHECKS.csv").open() as f:
        import csv

        r = list(csv.DictReader(f))
        assert len(r) == 16 and all(t["PASS"] == "True" for t in r)
    if (H / "operator-seal.json").exists():
        for k, v in load(H / "operator-seal.json").items():
            assert sha(H / k) == v, k


def field(A, V):
    return np.einsum("qij,mj->mqi", A, V, optimize=True)


def rms(f, w):
    return np.sqrt(np.einsum("mqi,mqi,q->m", f, f, w))


def average(f, w):
    return np.einsum("mqi,q->mi", f, w)


def dot(f, g, w):
    return np.einsum("mqi,mqi,q->m", f, g, w)
