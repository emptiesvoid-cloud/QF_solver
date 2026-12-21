"""Private I4 direct engines. No route through legacy static solvers."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import asdict, dataclass
from decimal import Decimal, getcontext, localcontext

import numpy as np
import scipy
from scipy import sparse
from scipy.sparse.linalg._dsolve import _superlu

from .assembly import require, sparse_digest
from .catalog import require_release_family
from .constraints import P0_CONTEXT, Reduction, decimal_matrix, decimal_vector, lift, read_decimal
from .contracts import OperandRef, SystemTrace
from .hct3.dofs import Port
from .model_io import _canonical


@dataclass(frozen=True)
class Capture:
    matrix: OperandRef
    rhs: OperandRef
    options: OperandRef
    checks: tuple[OperandRef, ...]
    raw: OperandRef


def _inf(matrix):
    return float(np.max(np.asarray(abs(matrix).sum(axis=1))))


def _binary_factors(s, lu, B):
    L, U = lu.L.tocsc(), lu.U.tocsc()
    L.sort_indices()
    U.sort_indices()
    piv = U.diagonal()
    identity = np.arange(B.shape[0])
    require(np.array_equal(lu.perm_r, identity) and np.array_equal(lu.perm_c, identity), "Hidden permutation")
    require(np.isfinite(piv).all() and np.all(piv > 0), "Nonpositive SuperLU pivot")
    quality = _binary_quality(L, U, piv, B, s.scope.selection.plate)
    return (
        s.record("engine/quality", quality),
        s.matrix("engine/L", L, "1"),
        s.matrix("engine/U", U, "1"),
        s.array("engine/perm_r", lu.perm_r, "index"),
        s.array("engine/perm_c", lu.perm_c, "index"),
        s.array("engine/pivots", piv, "1"),
    )


def _binary_quality(L, U, piv, B, plate):
    """Measure the supplied arrays, both at capture and on independent readback."""
    defect = _inf(L @ U - B) / _inf(B)
    symmetry = _inf(U - sparse.diags(piv) @ L.T) / _inf(U)
    require(defect <= 1e-10 and symmetry <= 1e-10, "Inconsistent SuperLU factors")
    quality = dict(
        factor_defect=defect, structure_defect=symmetry, pivot_min=float(piv.min()), pivot_max=float(piv.max())
    )
    if not plate:
        # Selected inverse in the filled band (no extra right-hand side).
        n = len(piv)
        width = int(max(L.indices - np.repeat(np.arange(n), np.diff(L.indptr))))
        bands = [np.zeros(min(width + 1, n - i)) for i in range(n)]
        for k in reversed(range(n)):
            sl = slice(L.indptr[k], L.indptr[k + 1])
            column = [(int(i), x) for i, x in zip(L.indices[sl], L.data[sl]) if i > k]
            for j in range(k + 1, min(n, k + width + 1)):
                bands[k][j - k] = -sum(x * bands[min(i, j)][abs(i - j)] for i, x in column)
            bands[k][0] = 1.0 / piv[k] - sum(x * bands[k][i - k] for i, x in column)
        inverse = np.array([v[0] for v in bands])
        require(np.isfinite(inverse).all() and min(inverse) > 0, "Invalid selected inverse")
        quality.update(
            half_band=width,
            scaled_condition_lower=float(max(B.diagonal()) * max(inverse)),
            scaled_condition_upper=float(_inf(B) * sum(inverse)),
        )
    return quality


def binary_engine(store, expected_matrix, expected_rhs):
    """Call the same compiled gstrf primitive as splu, after the final index conversion."""
    require_release_family(store.scope.selection, "engine")
    s = store
    B = s.unpack(expected_matrix)
    n = B.shape[0]
    require(
        B.format == "csc" and B.shape == (n, n) and B.dtype == np.float64 and B.has_canonical_format,
        "Expected canonical CSC binary64",
    )
    require(B.indices.dtype == B.indptr.dtype == np.dtype(np.intc), "Unexpected SuperLU index conversion")
    require(all(x.flags.c_contiguous for x in (B.data, B.indices, B.indptr)), "Noncontiguous SuperLU buffers")
    options = dict(
        DiagPivotThresh=0.0,
        ColPerm="NATURAL",
        PanelSize=None,
        Relax=None,
        Equil=False,
        SymmetricMode=True,
        IterRefine="NOREFINE",
    )
    opt = s.record(
        "engine/options",
        dict(
            engine="scipy._superlu.gstrf",
            version=scipy.__version__,
            options=options,
            ilu=False,
            n=n,
            nnz=B.nnz,
            transpose="N",
            nrhs=1,
        ),
    )
    b = s.values(expected_rhs).copy()
    require(b.shape == (n,) and b.dtype == np.float64 and b.flags.c_contiguous, "Wrong engine right-hand side")
    # These are the actual C extension call arguments, with no splu wrapper left.
    matrix = s.matrix("engine/B", B, "1")
    digest = sparse_digest(B)
    require(digest == s.json(expected_matrix)["sha256"], "Engine matrix changed")
    lu = _superlu.gstrf(
        n, B.nnz, B.data, B.indices, B.indptr, csc_construct_func=sparse.csc_array, ilu=False, options=options
    )
    require(sparse_digest(B) == digest, "Factorization changed CSC")
    factors = _binary_factors(s, lu, B)
    rhs = s.array("engine/b", b, "sqrt(J)")
    require(s.bytes(rhs) == s.bytes(expected_rhs), "Changed engine RHS")
    z = lu.solve(b, trans="N")
    require(z.dtype == np.float64 and z.shape == (n,) and s.bytes(rhs) == b.tobytes(), "Unexpected solve conversion")
    raw = s.array("engine/z", z, "sqrt(J)")
    return Capture(matrix, rhs, opt, factors, raw)


def _decimal_quality(upper, factors, pivots):
    # Reconstruct the represented triangular product on its fill pattern.
    actual = defaultdict(Decimal)
    for k, (column, pivot) in enumerate(zip(factors, pivots, strict=True)):
        for i, x in [(k, Decimal(1)), *column.items()]:
            for j, y in [(k, Decimal(1)), *column.items()]:
                if i <= j:
                    actual[i, j] += x * pivot * y
    norm = max(map(abs, upper.values()))
    defect = max(abs(actual.get(key, 0) - upper.get(key, 0)) for key in actual.keys() | upper.keys()) / norm
    require(defect <= Decimal("1e-10"), "Inconsistent LDL factors")
    return dict(factor_defect=str(defect), structure_defect="0", pivot_min=str(min(pivots)), pivot_max=str(max(pivots)))


def _decimal_factors(store, upper, factors, pivots):
    n = len(pivots)
    return (
        store.record("engine/quality", _decimal_quality(upper, factors, pivots)),
        decimal_matrix(store, "engine/L", {(i, k): x for k, col in enumerate(factors) for i, x in col.items()}, n, "1"),
        decimal_vector(store, "engine/pivots", pivots, "1"),
    )


def decimal_engine(store, expected_matrix, expected_rhs, front_ref):
    """Single upper-front LDLᵀ, indexed in the order already applied by reduction."""
    require_release_family(store.scope.selection, "engine")
    with localcontext(P0_CONTEXT):
        work = read_decimal(store, expected_matrix)
        b = list(read_decimal(store, expected_rhs))
        n = len(b)
        fronts = store.json(front_ref)
        require(
            len(fronts) == n and expected_matrix.shape == (n, n) and all(i <= j for i, j in work),
            "Invalid upper triangle",
        )
        opt = store.record(
            "engine/options", dict(engine="P0 LDLt", context=str(getcontext()), fronts=asdict(front_ref), nrhs=1)
        )
        matrix = decimal_matrix(store, "engine/B", work, n, "1")
        rhs = decimal_vector(store, "engine/b", b, "sqrt(J)")
        require(
            store.bytes(matrix) == store.bytes(expected_matrix) and store.bytes(rhs) == store.bytes(expected_rhs),
            "Changed decimal working operands",
        )
        zero = Decimal(0)
        factors, pivots = [], []
        for k, front in enumerate(fronts):
            require(len(set(front)) == len(front) and all(k < i < n for i in front), "Invalid elimination front")
            pivot = work.pop((k, k))
            require(pivot.is_finite() and pivot > 0, "Nonpositive decimal pivot")
            pivots.append(pivot)
            column = {i: work.pop((k, i), zero) for i in front}
            lower = {i: x / pivot for i, x in column.items()}
            factors.append(lower)
            for pos, i in enumerate(front):
                for j in front[pos:]:
                    key = min(i, j), max(i, j)
                    work[key] = work.get(key, zero) - lower[i] * column[j]
                b[i] -= lower[i] * b[k]
        require(not work, "Unconsumed decimal coefficients")
        z = [zero] * n
        for k in reversed(range(n)):
            z[k] = b[k] / pivots[k] - sum((v * z[i] for i, v in factors[k].items()), zero)
        raw = decimal_vector(store, "engine/z", z, "sqrt(J)")
        checks = _decimal_factors(store, read_decimal(store, matrix), factors, pivots)
        return Capture(matrix, rhs, opt, checks, raw)


@dataclass(frozen=True)
class Solution:
    reduction: Reduction
    trace: SystemTrace
    permuted: OperandRef
    free: OperandRef
    seal: OperandRef

    def verify(self):
        r = self.reduction
        r.verify()
        s = r.assembly.store
        t = self.trace
        require(s.bytes(self.seal) == _links(r, t, self.permuted, self.free), "Substituted solution")
        require(t.scope == s.scope and t.constraints == r.assembly.constraints, "Foreign system")
        for ref in (*t.factor_checks, t.engine_options, t.raw_solution, t.lifted_solution, self.free, self.permuted):
            if not r.decimal and len(ref.shape) == 2:
                s.unpack(ref)
            else:
                s.bytes(ref)
        require(s.bytes(t.engine_rhs) == s.bytes(r.b), "Wrong consumed right-hand side")
        if r.decimal:
            require(s.bytes(t.engine_matrix) == s.bytes(r.B), "Changed decimal triangle")
        else:
            require(sparse_digest(s.unpack(t.engine_matrix)) == sparse_digest(s.unpack(r.B)), "Wrong consumed CSC")


def _links(r, t, yp, y):
    return _canonical(dict(reduction=asdict(r.seal), trace=asdict(t), permuted=asdict(yp), free=asdict(y)))


def solve_reduced(r: Reduction) -> Solution:
    r.verify()
    a = r.assembly
    require_release_family(a.model.request.selection, "solver")
    s = a.store
    if r.decimal:
        capture = decimal_engine(s, r.B, r.b, r.fronts)
        raw = read_decimal(s, capture.raw)
        write = decimal_vector
    else:
        capture = binary_engine(s, r.B, r.b)
        raw = s.values(capture.raw)
        write = type(s).array
    yp, y, u = lift(r, raw)
    permuted = write(s, "y/pi", yp, "m,1" if a.plate else "m,rad")
    free = write(s, "y", y, "m,1" if a.plate else "m,rad")
    if a.plate:
        lifted = Port(s.scope, s.write, s).array("lifted", u, "m,1")
    else:
        lifted = s.array("lifted_solution", u, "m,rad")
    trace = SystemTrace(
        s.scope,
        a.raw,
        a.stored,
        a.load,
        a.constraints,
        r.kr,
        r.fr,
        r.scale,
        capture.matrix,
        capture.rhs,
        capture.options,
        capture.checks,
        capture.raw,
        lifted,
    )
    seal = s.capture("solution", _links(r, trace, permuted, free), (), "i4/json", "SI")
    solution = Solution(r, trace, permuted, free, seal)
    solution.verify()
    return solution
