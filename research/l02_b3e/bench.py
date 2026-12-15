"""Paths relative to the extracted B3c/B3d proofs. No QF import."""

import sys
from pathlib import Path
import numpy as np
from scipy.sparse import load_npz

sys.path.insert(0, str(Path.cwd() / "dproof/scripts"))
import common
import diagnostic as dg
import oracle as ref
from evidence import load, save, inf, sha, NAMES
from mechanics import Fields, sq, dot
import crosscheck
import post
import regions
import residuals
import rotations
from reconstruction import Recovery

H = Path.cwd()
THIS = Path(__file__).resolve().parent


TAGS = ("AC40", "DAM40", "AC80", "DAM80")
T = 0.002
DATA = H / "campaign"
C = ref.constants(T)


def get(tag):
    assert tag in TAGS
    dg.configure(int(tag[-2:]))
    root, name, prior, job = common.origin(tag)
    src = root / name
    p = common.read(src / "primary.npz")
    dg.check_geometry(p["xyz"], p["conn"], tag[:-2])
    residuals.classify(p)
    return p, load_npz(src / "K.npz").tocsr(), root / "models" / name, prior


def trace(p):
    xyz, ids = p["xyz"], p["dofs"]
    exact = ref.wave(xyz, T)
    v = np.zeros_like(ids, dtype=float)
    v[:, 2] = exact["w"]
    v[:, 3:5] = exact["rot"]
    # Set only analytical sine zeros to exact zero, including corner rotations.
    x, y = xyz[:, :2].T
    X, Y = (x == 0) | (x == 1), (y == 0) | (y == 0.8)
    v[X | Y, 2] = 0
    v[X, 3] = 0
    v[Y, 4] = 0
    extra = np.zeros_like(ids, dtype=bool)
    extra[Y & ~X, 3] = True
    extra[X & ~Y, 4] = True
    z = np.zeros_like(p["u"])
    z[ids] = v
    offset = np.zeros_like(z)
    offset[ids[extra]] = v[extra]
    assert inf(z[p["fixed"]]) == 0 and np.all(v[extra] != 0)
    return z, extra, offset


def zones():
    i, j = dg.IX, dg.JY
    x, y = np.minimum(i, dg.NX - 1 - i), np.minimum(j, dg.NY - 1 - j)
    b = dg.NX // 40
    r = np.minimum(x, y)
    return dict(
        plate=r >= 0,
        ring1=r == 0,
        ring2=r == 1,
        band25=r < b,
        inside25=r >= b,
        inside50=r >= 2 * b,
        core=(x >= dg.NX // 4) & (y >= dg.NY // 4),
        left=(i < b) & (y >= b),
        right=(i >= dg.NX - b) & (y >= b),
        bottom=(j < b) & (x >= b),
        top=(j >= dg.NY - b) & (x >= b),
        SW=(i < b) & (j < b),
        SE=(i >= dg.NX - b) & (j < b),
        NW=(i < b) & (j >= dg.NY - b),
        NE=(i >= dg.NX - b) & (j >= dg.NY - b),
    )


def edge_actions(p, degree):
    x = p["xyz"]
    grid = np.arange(len(x)).reshape(dg.NX + 1, dg.NY + 1)
    nodes = np.r_[grid[:-1, 0], grid[-1, :-1], grid[:0:-1, -1], grid[0, :0:-1]]
    ends = np.roll(nodes, -1)
    ds = x[ends, :2] - x[nodes, :2]
    n = np.c_[ds[:, 1], -ds[:, 0]]
    out = np.zeros_like(p["dofs"], dtype=float)
    err = 0
    for z, wt in zip(*np.polynomial.legendre.leggauss(degree)):
        L, R = (1 - z) / 2, (1 + z) / 2
        q = ref.wave(L * x[nodes] + R * x[ends], T)
        a, b, c = q["M"].T
        nx, ny = n.T
        t = np.c_[dot(q["Q"], n), -c * nx - b * ny, a * nx + c * ny]
        out[nodes, 2:5] += L * wt * t / 2
        out[ends, 2:5] += R * wt * t / 2
        err = max(err, inf(t[:, 1:] * np.c_[ny != 0, nx != 0]) / dg.H)
    raw = np.zeros_like(p["u"])
    raw[p["dofs"]] = out
    assert err < 1e-14 and inf(raw[p["free"]]) < 1e-15
    raw[p["free"]] = 0
    return raw


def bins(values, ix):
    return dict(n=int(ix.sum()), inf=inf(values[ix]), l2=np.linalg.norm(values[ix]))


def norm(x):
    return np.linalg.norm(x)


def cases(tag):
    return dict(kind="plate", t=T, id=tag, family="MITC3")


__all__ = [
    "C",
    "DATA",
    "Fields",
    "H",
    "NAMES",
    "Recovery",
    "T",
    "TAGS",
    "THIS",
    "bins",
    "cases",
    "common",
    "crosscheck",
    "dg",
    "dot",
    "edge_actions",
    "get",
    "inf",
    "load",
    "load_npz",
    "norm",
    "np",
    "post",
    "ref",
    "regions",
    "residuals",
    "rotations",
    "save",
    "sha",
    "sq",
    "trace",
    "zones",
]
