"""Local and sparse operations on sealed inputs. Only MITC4 modules of historical wheels can be loaded."""

import csv
import hashlib
import importlib
import json
from pathlib import Path
import sys
import types

import numpy as np
from scipy import sparse
from threadpoolctl import threadpool_info

L, B, P = 0.3048, 0.02794, 4.4482216152605
names = ("membrane", "bending", "shear", "drilling")
axes = "UX UY UZ RX RY RZ".split()
loads = ("FY", "FZ")
fields = (slice(0, 3), slice(3, 6), slice(6, 8), slice(8, 9))
scale = np.tile([1, 1, 1, 1 / L, 1 / L, 1 / L], 245)
dofs = np.arange(1470).reshape(-1, 6)
conn = np.array([[5 * i + j, 5 * i + j + 5, 5 * i + j + 6, 5 * i + j + 1] for i in range(48) for j in range(4)])
idx = dofs[conn].reshape(192, 24)
free = np.arange(30, 1470)


def peak(x):
    return float(np.max(np.abs(x), initial=0))


def read(p):
    return json.loads(p.read_bytes())


def save(path, data):
    with path.open("x", encoding="utf-8", newline="\n") as f:
        json.dump(data, f, sort_keys=True, indent=2, allow_nan=False, default=lambda v: v.tolist())
        f.write("\n")


def table(path, rows):
    with path.open("x", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(
            stream, fieldnames=list(dict.fromkeys(k for row in rows for k in row)), lineterminator="\n"
        )
        writer.writeheader()
        writer.writerows(rows)


def cube(path):
    with np.load(path, allow_pickle=False) as data:
        return dict(data)


def info():
    pools = [{k: p[k] for k in ("internal_api", "prefix", "num_threads", "version")} for p in threadpool_info()]
    assert pools and all(p["num_threads"] == 1 for p in pools)
    return dict(python=sys.version, numpy=np.__version__, blas=pools)


def sparse_norm(A):
    return float(np.linalg.norm(A.data))


def scaled(A, ids):
    D = scale[ids]
    return A.multiply(D[:, None]).multiply(D[None, :]).tocsr()


def assemble(matrices):
    ij = np.broadcast_to(idx[:, :, None], matrices.shape)
    M = sparse.coo_matrix((matrices.ravel(), (ij.ravel(), ij.transpose(0, 2, 1).ravel())), shape=(1470, 1470)).tocsr()
    M.eliminate_zeros()
    return M


def spin_matrix(x):
    a, b, c = x
    return np.array([[0, -c, b], [c, 0, -a], [-b, a, 0]])


def wrench(x, g):
    v = g.reshape(-1, 6)
    return np.r_[v[:, :3].sum(0), (np.cross(x.reshape(-1, 3), v[:, :3]) + v[:, 3:]).sum(0)]


def physical_geometry():
    k = np.arange(245)
    x = L * (k // 5) / 48
    y = B * ((k % 5) / 4 - 0.5)
    a = np.pi * x / (2 * L)
    return np.column_stack((x, y * np.cos(a), y * np.sin(a)))


def archived_elements(root, material):
    spec = material.copy()
    assert spec.pop("type") == "shell_isotropic"
    result = []
    for k in ("K0", "K1"):
        package = "historical_" + k
        module = types.ModuleType(package)
        module.__path__ = [str(root / k)]
        sys.modules[package] = module
        code = importlib.import_module(package + ".element")
        assert Path(code.__file__).resolve() == (root / k / "element.py").resolve()
        result.append(code.MITC4Element(code.ShellMaterial(**spec)))
    assert not any(k == "solveur" or k.startswith("solveur.") for k in sys.modules)
    return result


def authenticate(root):
    for k, d in read(root / "provenance.json")["operands"].items():
        assert hashlib.sha256((root / k).read_bytes()).hexdigest() == d, k


def reading(folder, case, op):
    here = folder / case / ("K" + str(op))
    p = cube(here / "primary.npz")
    A = sparse.load_npz(here / "K.npz").tocsr()
    R = sparse.load_npz(here / "reduced.npz").tocsr()
    return p, A, R


def metric(a):
    return np.tile([1.0, 1.0, 1.0, 1 / a, 1 / a, 1 / a], 240)


def source(root, op, a=L):
    K = sparse.load_npz(root / "FY" / f"K{op}" / "reduced.npz").tocoo()
    d = metric(a)
    out = sparse.csc_matrix((K.data * (d[K.row] * d[K.col]), (K.row, K.col)), shape=K.shape)
    out.eliminate_zeros()
    assert (out - out.T).nnz == 0
    return out


class Products:
    def __init__(self, out, op):
        self.path = out / f"actions{op}.jsonl"
        self.path.touch(exist_ok=False)
        self.n = 0

    def apply(self, A, x, label):
        y = A @ x
        for u, v in zip(np.atleast_2d(x.T), np.atleast_2d(y.T)):
            self.n += 1
            assert self.n <= 500
            with self.path.open("a", encoding="utf-8", newline="\n") as f:
                f.write(json.dumps([self.n, label, *[hashlib.sha256(t.tobytes()).hexdigest() for t in (u, v)]]) + "\n")
        return y
