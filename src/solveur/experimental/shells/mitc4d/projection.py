"""Read back the actual MITC4D chain. No solve, factorization or second assembly."""

from __future__ import annotations

import numpy as np

from ..assembly import reference, require, sparse_digest
from ..hct3.dofs import Affine


def same(x, y, reason):
    require(x.shape == y.shape and x.dtype == y.dtype and x.tobytes() == y.tobytes(), reason)


def check_lower(row, col, values, h, raw=None):
    """Match the lower sums to existing CSC entries, including the zero policy."""
    n = h.shape[0]
    require(h.format == "csc" and h.shape == (n, n) and h.has_canonical_format, "Work CSC format")
    require((h != h.T).nnz == 0 and not (h.data == 0).any(), "Work CSC symmetry or zero")
    key = col.astype(np.int64) * n + row
    order = np.argsort(key, kind="stable")
    unique, first = np.unique(key[order], return_index=True)
    total = np.add.reduceat(values[order], first)

    def coordinates(m):
        return np.repeat(np.arange(n, dtype=np.int64), np.diff(m.indptr)) * n + m.indices

    if raw is not None:
        require(raw.shape == h.shape and raw.format == "csc", "Work lower format")
        same(coordinates(raw), unique, "Work lower keys")
        same(raw.data, total, "Work lower sums")
    full = coordinates(h)
    lower = full % n >= full // n
    active = total != 0
    same(full[lower], unique[active], "Work CSC keys")
    same(h.data[lower], total[active], "Work CSC values")


def verify_system(solution):
    """Called after Solution.verify, which also authenticates the engine captures."""
    r, t = solution.reduction, solution.trace
    a = r.assembly
    s = a.store
    require(a.plate is None and not r.decimal, "Work family")
    fixed = {(item.node, dof) for item in a.model.request.fixed_dofs for dof in item.dofs}
    pivots = [i for i, key in enumerate(a.plan.addresses) if (key.node, key.dof) in fixed]
    expected = Affine.from_rows(len(a.plan.addresses), {i: (0.0, {}) for i in pivots})
    require(r.affine == expected and r.order == tuple(range(len(expected.free))), "Work restriction")
    require(
        s.json(a.constraints.prescribed) == dict(indices=pivots, value=0.0)
        and s.json(a.constraints.free_basis) == dict(scatter=list(expected.free))
        and s.json(a.constraints.permutation) == dict(identity=len(expected.free)),
        "Work support records",
    )
    require(
        (t.raw, t.stored, t.load, t.reduced, t.reduced_load, t.scaling)
        == (a.raw, a.stored, a.load, r.kr, r.fr, r.scale),
        "Work trace",
    )
    stream = s.json(a.stream)
    row, col, values = (s.values(reference(v)) for v in stream["triplets"])
    require(stream["base"] == 0 and len(row) == len(col) == len(values) == 300 * len(a.plan.cells), "Work COO")
    require(len(a.blocks) == 5 * len(a.plan.cells), "Work block cardinality")
    for p, cell in enumerate(a.plan.cells):
        ids = np.asarray(cell.indices)
        parts = a.blocks[p * 5 : p * 5 + 5]
        high = np.stack([s.values(part.stiffness) for part in parts])
        local = high[:4].sum(axis=0) + high[4]
        i, j = np.nonzero(ids[:, None] >= ids)
        sl = slice(300 * p, 300 * (p + 1))
        require(np.array_equal(row[sl], ids[i]) and np.array_equal(col[sl], ids[j]), "Work addresses")
        same(values[sl], (local[i, j] + local[j, i]) * 0.5, "Work triplets")
    h = s.unpack(a.stored)
    check_lower(row, col, values, h, s.unpack(a.raw))
    f = s.values(a.load)
    free = np.asarray(r.affine.free)
    ordered = free[list(r.order)]
    for ids, matrix, load in ((free, r.kr, r.fr), (ordered, r.kp, r.fp)):
        restricted = h[ids, :][:, ids].tocsc()
        restricted.sort_indices()
        require(sparse_digest(restricted) == sparse_digest(s.unpack(matrix)), "Work restricted CSC")
        same(f[ids], s.values(load), "Work restricted load")
    kp = s.unpack(r.kp)
    scale = 1.0 / np.sqrt(kp.diagonal())
    same(scale, s.values(r.scale), "Work scaling")
    engine = s.unpack(t.engine_matrix)
    same(engine.indptr, kp.indptr, "Work engine columns")
    same(engine.indices, kp.indices, "Work engine rows")
    product = scale[kp.indices] * np.repeat(scale, np.diff(kp.indptr))
    same(engine.data, kp.data * product, "Work engine coefficients")
    same(s.values(t.engine_rhs), f[ordered] * scale, "Work engine load")
    yp = scale * s.values(t.raw_solution)
    same(yp, s.values(solution.permuted), "Work permuted state")
    u = np.zeros(len(f))
    u[ordered] = yp
    same(u[free], s.values(solution.free), "Work free state")
    same(u, s.values(t.lifted_solution), "Work lifted state")
