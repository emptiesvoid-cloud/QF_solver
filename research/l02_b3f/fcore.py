"""Common units, Cartesian corner maps and the independent circulation calculation."""

import csv
import hashlib
import json
import math
from pathlib import Path
import numpy as np
from threadpoolctl import threadpool_info

C = Path(__file__).resolve().parent
H = Path.cwd()
IN = H / "source"
OUT = H / "out"
OUT.mkdir(exist_ok=True)


def load(p):
    return json.loads(p.read_bytes())


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def save(p, obj):
    p.write_bytes(
        (
            json.dumps(obj, indent=2, sort_keys=True, allow_nan=False, ensure_ascii=False, default=lambda x: x.tolist())
            + "\n"
        ).encode()
    )


def csvout(n, rows):
    cols = list(dict.fromkeys(k for row in rows for k in row))
    with (OUT / n).open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def inf(v):
    return float(np.max(np.abs(v)))


def read(p):
    with np.load(p, allow_pickle=False) as src:
        return {k: src[k] for k in src.files}


def identity(tag):
    return dict(
        name=tag["name"], tag=tag["tag"], side=tag["zone"], diagonal=tag["diagonal"], sigma=tag["sigma"], h_m=tag["h"]
    )


def validate(files):
    for name, value in files.items():
        assert sha(H / name) == value, name


def entry():
    import sys

    assert __debug__ and sys.flags.isolated and sys.flags.dont_write_bytecode
    assert not any(n.split(".")[0] in ("solveur", "qf_solver") for n in sys.modules)
    assert all(t["num_threads"] == 1 for t in threadpool_info())


CASES = load(C / "SELECTION.json")
SET = load(C / "MANUFACTURED_FIELDS.json")
TH = SET["theta"]
E = 70e9
NU = 0.3
T = 0.002
S = 5 / 6 * E * T / (2 * (1 + NU))
D = E * T**3 / (12 * (1 - NU**2))
CD = 1.0e-4 * E * T
L = np.array([[1, NU, 0], [NU, 1, 0], [0, 0, (1 - NU) / 2]])
CB = D * L
CM = E * T / (1 - NU**2) * L
CS = S * np.eye(2)
CON = (CM, CB, CS, np.array([[CD]]))
DIST = 1e-4
AL, BE = math.pi, math.pi / 0.8
S2 = AL**2 + BE**2
B = -1 / (D * S2**2)
G = -1 / (S * S2)
W = B + G
QR = 0.5 / math.sqrt(S2)
SWAP = np.array([[0.0, 1.0], [1.0, 0.0]])
DN = np.array([[-1.0, -1.0], [1.0, 0.0], [0.0, 1.0]])
R7 = np.array(
    [(1 / 3, 1 / 3, 0.225)]
    + [
        (r, s, w * 2)
        for a, b, w in (
            (0.059715871789770, 0.470142064105115, 0.066197076394253),
            (0.797426985353087, 0.101286507323456, 0.062969590272414),
        )
        for r, s in ((a, b), (b, a), (b, b))
    ]
)
TIES = np.array(
    [
        (1 / 6, 2 / 3),
        (2 / 3, 1 / 6),
        (1 / 6, 1 / 6),
        (1 / 3 + DIST, 1 / 3 - 2 * DIST),
        (1 / 3 - 2 * DIST, 1 / 3 + DIST),
        (1 / 3 + DIST, 1 / 3 + DIST),
    ]
)


def bary(rs):
    return np.column_stack((1 - rs.sum(1), rs))


def quad(n=8):
    x, w = np.polynomial.legendre.leggauss(n)
    x = (1 + x) / 2
    w = w / 2
    r, s = np.meshgrid(x, x, indexing="ij")
    weights = 2 * (1 - r) * np.outer(w, w)
    return bary(np.c_[r.ravel(), ((1 - r) * s).ravel()]), weights.ravel()


def factors(h):
    hd, hn = 4.05 * D / h**2 * (2 * (1 - NU) + (1 + NU) * np.array([0.5, 1.5]))
    fd, fn = hd / (hd + S / 4), hn / (hn + S / 4)
    return hd, hn, fd, fn, (fd + fn) / 2, (fd - fn) / 2


def make(xyz, rs):
    # All rows map the expanded global QF vector (including absolute RX_i, RY_i).
    x = xyz[:, :2]
    J = x[1:] - x[0]
    A = np.linalg.det(J) / 2
    ji = np.linalg.inv(J)
    grad = ji @ DN.T
    N = bary(rs)
    b = 27 * np.prod(N, axis=1)
    db = 27 * np.stack([N[:, 1] * N[:, 2], N[:, 0] * N[:, 2], N[:, 0] * N[:, 1]], axis=1) @ grad.T
    eye = np.eye(20)
    ux, uy, w, rx, ry, rz = eye[:18].reshape(3, 6, 20).transpose(1, 0, 2)
    v = np.stack((ry, -rx), axis=1)
    dv = np.stack((eye[19], -eye[18])) - v.mean(0)
    dvx = grad @ ry
    dvy = -grad @ rx
    gw = grad @ w
    t = J[0] @ (v[2] - v[0]) - J[1] @ (v[1] - v[0])
    m = np.stack([w[i] - w[0] + J[i - 1] @ ((v[0] + v[i]) * 0.5) for i in [1, 2]])
    g = ji @ (m + np.array([[1.0], [-1.0]]) * t / 6)
    twist = 3 * DIST * (np.c_[rs[:, 1] - 1 / 3, 1 / 3 - rs[:, 0]] @ ji.T)[:, :, None] * t
    shear = g[None, :, :] + twist + 0.5 * dv
    raw = gw[None] + np.stack([N @ ry, -N @ rx], axis=1) + b[:, None, None] * dv
    Vx = dvx[None] + db[:, :, None] * dv[0]
    Vy = dvy[None] + db[:, :, None] * dv[1]
    bend = np.stack((Vx[:, 0], Vy[:, 1], Vx[:, 1] + Vy[:, 0]), 1)
    ex, ey = grad @ ux, grad @ uy
    mem = np.broadcast_to(np.stack((ex[0], ey[1], ex[1] + ey[0])), (len(N), 3, 20))
    drill = (N @ rz + 0.5 * (ex[1] - ey[0]))[:, None, :]
    return dict(
        N=N,
        b=b,
        db=db,
        J=J,
        area=A,
        grad=grad,
        g=g,
        t=t,
        dv=dv,
        raw=raw,
        membrane=mem,
        bending=bend,
        shear=shear,
        drilling=drill,
    )


def matrices(op, weights):
    return np.stack(
        [
            op["area"] * np.einsum("q,qai,ab,qbj->ij", weights, op[k], c, op[k], optimize=True)
            for k, c in zip(["membrane", "bending", "shear", "drilling"], CON)
        ]
    )


def stationary(op):
    ji = np.linalg.inv(op["J"])
    R = 4.05 * ji @ np.array([[2.0, 1.0], [1.0, 2.0]]) @ ji.T
    h = D / 2 * ((1 - NU) * np.trace(R) * np.eye(2) + (1 + NU) * R)
    delta = np.linalg.solve(h + S / 4 * np.eye(2), -S / 2 * op["g"][:, :18])
    p = np.eye(20)[:, :18]
    p[18:] = SWAP @ np.diag([-1.0, 1.0]) @ (-delta + op["dv"][:, :18])
    return p, h


def contract(v):
    return np.array([v[1], -v[0]])


def vectors(prefix, z):
    return {f"{prefix}_{k}": float(a) for k, a in zip("xy", z)}
