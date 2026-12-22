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


def smooth_frame(x, y=0.0):
    a = np.pi * x / (2 * L)
    g = np.array([0.0, np.cos(a), np.sin(a)])
    t = np.array([1.0, 0.0, 0.0]) + y * np.pi / (2 * L) * np.array([0.0, -np.sin(a), np.cos(a)])
    t /= np.linalg.norm(t)
    return np.vstack([t, g, np.cross(t, g)])


def edges():
    pairs = {}
    for e, face in enumerate(conn):
        for i, j in zip(face, np.roll(face, -1)):
            k = tuple(sorted((int(i), int(j))))
            pairs.setdefault(k, []).append((e, 1 if i < j else -1))
    records = []
    for (a, b), rows in sorted(pairs.items()):
        if len(rows) == 1:
            continue
        (e, i), (g, j) = rows
        assert i + j == 0 and set(conn[e]) & set(conn[g]) == {a, b}
        records.append((a, b, e, g, i))
    assert len(records) == 332 and sum(b - a == 1 for a, b, *_ in records) == 188
    return records


def regions():
    for k in range(4):
        yield "quarter" + str(k + 1), np.arange(k * 48, k * 48 + 48)
    yield "after_Q1", np.arange(48, 192)
    yield "foot", np.arange(4)
    yield "tip", np.arange(188, 192)
    for k in range(48):
        yield f"band{k:02}", np.arange(k * 4, k * 4 + 4)
    for j in range(4):
        yield f"lane{j}", np.arange(j, 192, 4)


def neighborhoods():
    for e in range(192):
        yield "facet", e, [e]
    for k, (_, _, e, g, _) in enumerate(edges()):
        yield "pair", k, [e, g]
    for i in range(47):
        for j in range(3):
            yield "macro", 3 * i + j, [4 * i + j + d for d in (0, 1, 4, 5)]
        yield "double", i, list(range(4 * i, 4 * i + 8))
    for name, ids in regions():
        if name.startswith("band"):
            yield "band", int(name[4:]), ids.tolist()
        if name.startswith("lane"):
            yield "lane", int(name[4:]), ids.tolist()
        if name.startswith("quarter"):
            yield "quarter", int(name[7:]), ids.tolist()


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


def normed_rigid(X, h):
    return np.vstack(
        [np.block([[np.eye(3), -spin_matrix(x) / h], [np.zeros((3, 3)), np.eye(3) / h]]) for x in X - X.mean(0)]
    )


def gauss_map(el, xy):
    tying = el.shear_tying_vectors(xy)
    layers = []
    weights = []
    normals = []
    for s, t in el.gauss_pts:
        m = el.strain_matrices_local(xy, s, t, tying)
        layers.append(np.vstack([m.Bm, m.Bb, m.Bs, m.Bd]))
        weights.append(m.detJ)
        normals.append(el.shape_functions(s, t)[0])
    return np.array(layers), np.array(weights), np.array(normals)


def evaluate_energy(v, K, w):
    return np.einsum("ei,...eij,ej->...e", v, K, w, optimize=True)


def nodal_actions(v, K):
    return np.einsum("...eij,ej->...ei", K, v, optimize=True)


def reading(folder, case, op):
    here = folder / case / ("K" + str(op))
    p = cube(here / "primary.npz")
    A = sparse.load_npz(here / "K.npz").tocsr()
    R = sparse.load_npz(here / "reduced.npz").tocsr()
    return p, A, R
