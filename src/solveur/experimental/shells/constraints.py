"""BIS affine reduction. Keep P0's represented decimals separate from binary64."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import asdict, dataclass
from decimal import Context, Decimal, ROUND_HALF_EVEN, localcontext

import numpy as np
from scipy import sparse

from .assembly import Assembly, require, sparse_digest
from .contracts import OperandRef
from .hct3 import dofs
from .model_io import _canonical


P0_CONTEXT = Context(prec=50, rounding=ROUND_HALF_EVEN)


def decimal(x):
    return Decimal.from_float(float(x))


def decimal_vector(store, role, values, unit):
    require(all(v.is_finite() for v in values), "Invalid decimal")
    return store.record(role, dict(context=str(P0_CONTEXT), digits=list(map(str, values))), (len(values),), unit)


def decimal_matrix(store, role, entries, n, unit):
    require(all(v.is_finite() for v in entries.values()), "Invalid decimal coefficient")
    return store.record(
        role,
        dict(context=str(P0_CONTEXT), base=0, entries=[(i, j, str(x)) for (i, j), x in entries.items()]),
        (n, n),
        unit,
    )


def read_decimal(store, ref):
    data = store.json(ref)
    require(data["context"] == str(P0_CONTEXT), "Changed working context")
    if len(ref.shape) == 1:
        result = tuple(map(Decimal, data["digits"]))
        require(len(result) == ref.shape[0] and all(x.is_finite() for x in result), "Invalid decimal vector")
        return result
    entries = {(i, j): Decimal(v) for i, j, v in data["entries"]}
    require(
        data["base"] == 0
        and len(entries) == len(data["entries"])
        and all(0 <= i < ref.shape[0] and 0 <= j < ref.shape[1] and x.is_finite() for (i, j), x in entries.items()),
        "Invalid decimal sparse matrix",
    )
    return entries


def rigid_modes(a):
    """Translations and rotations at the declared origin, including canonical m."""
    r = np.zeros((len(a.plan.addresses), 6))
    if a.plate is None:
        z = r.reshape(-1, 6, 6)
        z[:] = np.eye(6)
        for i, point in enumerate(a.model.request.nodes):
            z[i, :3, 3:] = np.cross(np.eye(3), point).T
    else:
        xy = np.array(a.plate.xy)
        for i, (x, y) in enumerate(xy):
            m = 8 * i
            r[m, 0] = r[m + 1, 1] = r[m + 3, 2] = r[m + 2, 5] = 1
            r[m, 5], r[m + 1, 5] = -y, x
            r[m + 3, 3:5] = y, -x
            r[m + 4, 4], r[m + 5, 3] = -1, 1
        for k in range(8 * len(xy), len(r)):
            i, j = a.plan.addresses[k].edge
            d = xy[j] - xy[i]
            r[k, 3:5] = d / np.linalg.norm(d)
    return r


def row_matrix(rows, n):
    entries = [(i, j, x) for i, row in enumerate(rows) for j, x in row]
    i, j, data = zip(*entries)
    return sparse.csr_matrix((data, (i, j)), shape=(len(rows), n))


def _kinematics(a):
    c, s = a.constraints, a.store
    n = len(a.plan.addresses)
    if a.plate:
        aff = dofs.constraints(a.model.request, a.plate, a.plan.addresses)
        order = dofs.permutation(a.plan, a.plate, aff, a.model.request.hct3_free_order)

        # Rebuild the producer's contract from the submitted supports, then
        # check every reference (including the natural/excluded boundary list).
        def check(ref, raw):
            require(s.bytes(ref) == raw, "Changed constraint record")

        expected = dofs.constraint_set(
            a.plan, a.plate, aff, dofs.Port(s.scope, check, s), a.model.request.hct3_free_order
        )
        require(c == expected, "Wrong plate constraint set")
    else:
        fixed = {(item.node, d) for item in a.model.request.fixed_dofs for d in item.dofs}
        pivots = [i for i, k in enumerate(a.plan.addresses) if (k.node, k.dof) in fixed]
        aff = dofs.Affine.from_rows(n, {i: (0.0, {}) for i in pivots})
        order = list(range(len(aff.free)))
        require(
            s.json(c.equations) == []
            and s.json(c.prescribed) == dict(indices=pivots, value=0.0)
            and s.json(c.lifting) == dict(size=n, constant=0.0)
            and s.json(c.free_basis) == dict(scatter=list(aff.free))
            and s.json(c.dual) == dict(gather=list(aff.free))
            and s.json(c.permutation) == dict(identity=len(order))
            and not c.natural_boundaries,
            "Invalid shell constraints",
        )
    require(len(aff.pivots) >= 6 and sorted(order) == list(range(len(aff.free))), "Incomplete supports or permutation")
    C = row_matrix(aff.equations, n)
    T = row_matrix(aff.rows, len(order))
    require(
        (C @ T).nnz == 0 and np.array_equal(C @ aff.lift, np.array(aff.lift)[list(aff.pivots)]), "Invalid affine lift"
    )
    require(
        (C[:, list(aff.pivots)] - sparse.eye(len(aff.pivots))).nnz == 0
        and (T[list(aff.free)] - sparse.eye(len(order))).nnz == 0,
        "Dependent constraints",
    )
    R = rigid_modes(a)
    require(np.linalg.matrix_rank(C @ R) == 6, "Unrestrained rigid motion")
    h = s.unpack(a.stored)
    leakage = float(np.max(abs(h @ R)) / np.max(abs(h.data)))
    require(leakage <= 1e-10, "Stored operator loses rigid modes")
    s.record(
        "kinematics",
        dict(
            C=asdict(s.matrix("C/actual", C, "SI")),
            T=asdict(s.matrix("T/actual", T, "SI")),
            permutation=order,
            pivots=aff.pivots,
            free=aff.free,
            lift=aff.lift,
            rigid_rank=6,
            rigid_leakage=leakage,
        ),
    )
    return aff, tuple(order)


def _decimal_projection(a, aff, order):
    """Pure restriction, congruence and front order, also used to verify a sealed trace."""
    store = a.store
    h = store.unpack(a.stored).tocoo()
    coefficients = {(int(i), int(j)): v for i, j, v in zip(h.row, h.col, h.data)}
    visit = store.values(a.pair_order)
    require(len(visit) == h.nnz and len(set(map(tuple, visit))) == h.nnz, "Changed P0 visit")
    f = list(map(decimal, store.values(a.load)))
    c = list(map(decimal, aff.lift))
    rows = [[(k, decimal(v)) for k, v in row] for row in aff.rows]
    n = len(order)
    kr = defaultdict(Decimal)
    fr = [Decimal(0)] * n
    for i, j in visit:
        v = decimal(coefficients[i, j])
        f[i] -= v * c[j]
        for u, w in rows[i]:
            for r, t in rows[j]:
                kr[u, r] += w * v * t
    for i, row in enumerate(rows):
        for u, w in row:
            fr[u] += w * f[i]
    pos = {x: i for i, x in enumerate(order)}
    kp = {(pos[i], pos[j]): x for (i, j), x in kr.items()}
    fp = [fr[i] for i in order]
    require(all(kp[k, k] > 0 for k in range(n)), "Nonpositive diagonal")
    d = [Decimal(1) / kp[i, i].sqrt() for i in range(n)]
    upper = {}
    for (i, j), v in kp.items():
        require(abs(v - kp[j, i]) < Decimal("1e-32"), "Asymmetric decimal reduction")
        if i <= j:
            upper[i, j] = (d[i] * v) * d[j]
    # The elimination order is already applied to the indices. Keep each
    # front in increasing original free-index order, as in the P0 reference.
    graph = [set() for _ in order]
    for i, j in upper:
        if i < j:
            graph[i].add(j)
    fronts = []
    for i, g in enumerate(graph):
        front = sorted(g, key=order.__getitem__)
        fronts.append(front)
        for j in g:
            graph[j].update(k for k in g if k > j)
    rhs = [v * x for v, x in zip(d, fp)]
    return kr, fr, kp, fp, d, upper, rhs, fronts


def _decimal_reduction(a, aff, order):
    store = a.store
    n = len(order)
    kr, fr, kp, fp, d, upper, rhs, fronts = _decimal_projection(a, aff, order)
    return (
        decimal_matrix(store, "Kr", kr, n, "SI"),
        decimal_vector(store, "fr", fr, "N,Nm"),
        decimal_matrix(store, "Kpi", kp, n, "SI"),
        decimal_vector(store, "fpi", fp, "N,Nm"),
        decimal_vector(store, "D", d, "SI"),
        decimal_matrix(store, "B/upper", upper, n, "1"),
        decimal_vector(store, "b", rhs, "sqrt(J)"),
        store.record("fronts", fronts, unit="index"),
    )


def _binary_reduction(a, aff, order):
    s = a.store
    h, f = s.unpack(a.stored), s.values(a.load)
    require(not any(aff.lift) and all(not aff.rows[i] for i in aff.pivots), "Expected a homogeneous selector")
    free = np.array(aff.free)
    permuted = free[list(order)]
    kr = h[free, :][:, free].tocsc()
    kr.sort_indices()
    kp = kr[list(order), :][:, list(order)].tocsc()
    kp.sort_indices()
    reference = h[permuted, :][:, permuted].tocsc()
    reference.sort_indices()
    require(sparse_digest(kp) == sparse_digest(reference), "Wrong ordered restriction")
    fr = f[free]
    fp = fr[list(order)]
    require(np.array_equal(fp, f[permuted]), "Wrong ordered load")
    diagonal = kp.diagonal()
    require(np.all(diagonal > 0), "Nonpositive diagonal")
    d = 1.0 / np.sqrt(diagonal)
    B = kp.copy()
    B.data *= d[B.indices] * np.repeat(d, np.diff(B.indptr))
    b = d * fp
    require((B - B.T).nnz == 0, "Asymmetry after scaling")
    return (
        s.matrix("Kr", kr),
        s.array("fr", fr, a.load.unit),
        s.matrix("Kpi", kp),
        s.array("fpi", fp, a.load.unit),
        s.array("D", d, "SI"),
        s.matrix("B", B, "1"),
        s.array("b", b, "sqrt(J)"),
        None,
    )


@dataclass(frozen=True)
class Reduction:
    assembly: Assembly
    affine: dofs.Affine
    order: tuple[int, ...]
    kr: OperandRef
    fr: OperandRef
    kp: OperandRef
    fp: OperandRef
    scale: OperandRef
    B: OperandRef
    b: OperandRef
    fronts: OperandRef | None
    seal: OperandRef

    @property
    def decimal(self):
        return self.fronts is not None

    def verify(self):
        a = self.assembly
        a.verify()
        refs = (self.kr, self.fr, self.kp, self.fp, self.scale, self.B, self.b, self.fronts)
        require(a.store.bytes(self.seal) == _links(a, self.affine, self.order, refs), "Changed reduction")
        for r in refs:
            if r is not None:
                if not self.decimal and len(r.shape) == 2:
                    a.store.unpack(r)
                else:
                    a.store.bytes(r)


def _links(a, aff, order, refs):
    return _canonical(
        dict(
            assembly=asdict(a.seal), affine=asdict(aff), order=order, operands=[asdict(x) if x else None for x in refs]
        )
    )


def reduce_system(a: Assembly) -> Reduction:
    a.verify()
    aff, order = _kinematics(a)
    if a.plate and a.plate.p0:
        with localcontext(P0_CONTEXT):
            refs = _decimal_reduction(a, aff, order)
    else:
        refs = _binary_reduction(a, aff, order)
    seal = a.store.capture("reduction", _links(a, aff, order, refs), (), "i4/json", "SI")
    result = Reduction(a, aff, order, *refs, seal)
    result.verify()
    return result


def lift(reduction, raw):
    """Undo congruence, then permutation, then the affine substitution once."""
    r = reduction
    s = r.assembly.store
    require(len(raw) == len(r.order), "Wrong solution length")
    if r.decimal:
        with localcontext(P0_CONTEXT):
            scale = read_decimal(s, r.scale)
            yp = [d * x for d, x in zip(scale, raw, strict=True)]
            y = [None] * len(raw)
            for i, j in enumerate(r.order):
                y[j] = yp[i]
            full = [
                decimal(c) + sum((decimal(v) * y[j] for j, v in row), Decimal(0))
                for c, row in zip(r.affine.lift, r.affine.rows, strict=True)
            ]
            decimal_vector(s, "u/working", full, "m,1")
            u = np.array(list(map(float, full)))
    else:
        yp = s.values(r.scale) * raw
        y = np.empty_like(yp)
        y[list(r.order)] = yp
        u = np.zeros(len(r.affine.rows))
        u[list(r.affine.free)] = y
    require(np.isfinite(u).all(), "Nonfinite displacement")
    C = row_matrix(r.affine.equations, len(u))
    error = float(np.max(abs(C @ u - np.array(r.affine.lift)[list(r.affine.pivots)])))
    require(error <= 1e-8 * np.max(abs(u)), "Lifted state violates constraints")
    return yp, y, u
