"""Recheck the linked working arrays. No engine call, factorization or substitution."""

from __future__ import annotations

from dataclasses import asdict
from decimal import Decimal, localcontext

import numpy as np
from scipy import sparse

from . import constraints, solver
from .assembly import reference, require, sparse_digest
from .constraints import P0_CONTEXT, read_decimal
from .hct3 import dofs
from .model_io import _canonical


def _binary_plate(solution, matrix):
    """HCT3 pressure route. Undo the explicit free order exactly once."""
    r, t = solution.reduction, solution.trace
    a = r.assembly
    s = a.store
    h, f = s.unpack(a.stored), s.values(a.load)
    free = np.asarray(r.affine.free)
    ordered = free[list(r.order)]
    for ids, k, load in ((free, r.kr, r.fr), (ordered, r.kp, r.fp)):
        restricted = h[ids, :][:, ids].tocsc()
        restricted.sort_indices()
        require(sparse_digest(restricted) == sparse_digest(s.unpack(k)), "Plate restriction")
        require(np.array_equal(f[ids], s.values(load)), "Plate load order")
    scale = 1.0 / np.sqrt(restricted.diagonal())
    require(np.array_equal(scale, s.values(r.scale)), "Plate scaling")
    restricted.data *= scale[restricted.indices] * np.repeat(scale, np.diff(restricted.indptr))
    require(sparse_digest(matrix) == sparse_digest(restricted), "Plate engine congruence")
    require(np.array_equal(s.values(t.engine_rhs), f[ordered] * scale), "Plate engine load")
    yp = scale * s.values(t.raw_solution)
    u = np.zeros(len(f))
    u[ordered] = yp
    require(
        np.array_equal(yp, s.values(solution.permuted))
        and np.array_equal(u[free], s.values(solution.free))
        and np.array_equal(u, s.values(t.lifted_solution)),
        "Plate state order",
    )


def _binary(solution, options, pivots):
    r, t = solution.reduction, solution.trace
    a = r.assembly
    s = a.store
    n = len(r.order)
    _, left, right, rows, cols, _ = t.factor_checks
    matrix = s.unpack(t.engine_matrix)
    version = options.get("version")
    require(isinstance(version, str) and version, "Missing engine version")
    expected = dict(
        engine="scipy._superlu.gstrf",
        version=version,
        ilu=False,
        n=n,
        nnz=matrix.nnz,
        nrhs=1,
        transpose="N",
        options=dict(
            DiagPivotThresh=0.0, ColPerm="NATURAL", PanelSize=None, Relax=None,
            Equil=False, SymmetricMode=True, IterRefine="NOREFINE",
        ),
    )
    require(_canonical(options) == _canonical(expected), "Binary factor options")
    for perm in (rows, cols):
        require(
            perm.shape == (n,) and perm.representation == "<i4" and perm.unit == "index"
            and np.array_equal(s.values(perm), np.arange(n)),
            "Hidden factor permutation",
        )
    lower, upper = s.unpack(left), s.unpack(right)
    for ref, m in ((t.engine_matrix, matrix), (left, lower), (right, upper)):
        # Inspect the source buffers too. Sparse constructors may cast their indices.
        meta = s.json(ref)
        for key in ("data", "indices", "indptr"):
            part = reference(meta[key])
            codec = "binary64-le-C" if key == "data" else "<i4"
            require(
                part.representation == codec and part.frame == ref.frame
                and s.bytes(part) == getattr(m, key).tobytes(),
                "Factor CSC buffer",
            )
        require(meta["explicit_zeros"] == int((m.data == 0).sum()), "Factor CSC zero count")
        require(
            m.format == "csc" and m.shape == (n, n) and m.dtype == np.float64 and m.has_canonical_format
            and np.isfinite(m.data).all(),
            "Invalid factor CSC",
        )
    require(
        not sparse.triu(lower, 1).count_nonzero() and not sparse.tril(upper, -1).count_nonzero()
        and (lower.diagonal() == 1).all(),
        "Factor triangular structure",
    )
    p = s.values(pivots)
    require(np.all(p > 0) and np.array_equal(p, upper.diagonal()), "Factor pivot disagreement")
    if a.plate is not None:
        _binary_plate(solution, matrix)
    return solver._binary_quality(lower, upper, p, matrix, a.plate is not None)


def _decimal(solution, options, pivots):
    r, t = solution.reduction, solution.trace
    s = r.assembly.store
    n = len(r.order)
    expected = dict(engine="P0 LDLt", context=str(P0_CONTEXT), fronts=asdict(r.fronts), nrhs=1)
    require(_canonical(options) == _canonical(expected), "Decimal factor options")
    with localcontext(P0_CONTEXT):
        kr, fr, kp, fp, d, upper, rhs, fronts = constraints._decimal_projection(r.assembly, r.affine, r.order)
        for ref, matrix in ((r.kr, kr), (r.kp, kp), (t.engine_matrix, upper)):
            require(ref.shape == (n, n) and read_decimal(s, ref) == matrix, "Decimal matrix projection")
        for ref, values in ((r.fr, fr), (r.fp, fp), (r.scale, d), (t.engine_rhs, rhs)):
            require(read_decimal(s, ref) == tuple(values), "Decimal vector projection")
        require(_canonical(s.json(r.fronts)) == _canonical(fronts), "Decimal elimination fronts")
        p = read_decimal(s, pivots)
        require(all(x > 0 for x in p), "Nonpositive decimal pivot")
        # A P0 column stores every front entry, including explicitly captured zeros.
        columns = [{} for _ in range(n)]
        for (i, k), x in read_decimal(s, t.factor_checks[1]).items():
            require(i > k, "Decimal triangular structure")
            columns[k][i] = x
        for k, front in enumerate(fronts):
            require(columns[k].keys() == set(front), "Decimal factor pattern")
            columns[k] = {i: columns[k][i] for i in front}
        yp = [v * x for v, x in zip(d, read_decimal(s, t.raw_solution), strict=True)]
        y = [None] * n
        for i, j in enumerate(r.order):
            y[j] = yp[i]
        u = [
            constraints.decimal(c) + sum((constraints.decimal(v) * y[j] for j, v in row), Decimal(0))
            for c, row in zip(r.affine.lift, r.affine.rows, strict=True)
        ]
        require(
            tuple(yp) == read_decimal(s, solution.permuted) and tuple(y) == read_decimal(s, solution.free)
            and np.array_equal(np.array(list(map(float, u))), s.values(t.lifted_solution)),
            "Decimal state order",
        )
        return solver._decimal_quality(upper, columns, p)


def measured_quality(solution):
    """Return measurements computed from the actual factors, never from their summary."""
    r, t = solution.reduction, solution.trace
    a = r.assembly
    s = a.store
    n = len(r.order)
    require(
        n > 0 and r.decimal == bool(a.plate and a.plate.p0)
        and (t.raw, t.stored, t.load, t.reduced, t.reduced_load, t.scaling)
        == (a.raw, a.stored, a.load, r.kr, r.fr, r.scale),
        "Factor trace identity",
    )
    if a.plate is not None:
        req = a.model.request
        aff = dofs.constraints(req, a.plate, a.plan.addresses)
        order = tuple(dofs.permutation(a.plan, a.plate, aff, req.hct3_free_order))
        require(r.affine == aff and r.order == order, "Plate factor order")
    frame = "plate" if a.plate is not None else "global"
    codec = "i4/json" if r.decimal else "binary64-le-C"
    for ref, role, shape, representation, unit in (
        (t.engine_options, "engine/options", (), "i4/json", "SI"),
        (t.engine_matrix, "engine/B", (n, n), "i4/json", "1"),
        (t.engine_rhs, "engine/b", (n,), codec, "sqrt(J)"),
        (t.raw_solution, "engine/z", (n,), codec, "sqrt(J)"),
        (t.factor_checks[0], "engine/quality", (), "i4/json", "SI"),
        (t.factor_checks[-1], "engine/pivots", (n,), codec, "1"),
    ):
        require((ref.role, ref.shape, ref.representation, ref.unit, ref.frame)
                == (role, shape, representation, unit, frame), "Factor operand metadata")
    for ref in t.factor_checks[1:-1]:
        require(ref.frame == frame, "Factor frame")
        if ref.role in ("engine/L", "engine/U"):
            require((ref.shape, ref.representation, ref.unit) == ((n, n), "i4/json", "1"), "Factor metadata")
    verify = _decimal if r.decimal else _binary
    return verify(solution, s.json(t.engine_options), t.factor_checks[-1])
