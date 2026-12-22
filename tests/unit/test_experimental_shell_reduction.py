"""Native reductions without solving a global system and standalone arithmetic engines."""

from dataclasses import replace
from decimal import Decimal, localcontext

import numpy as np
import pytest
from scipy import sparse
from solveur.experimental.shells import assembly, constraints, solver
from solveur.experimental.shells.hct3 import geometry
from test_experimental_shell_native import fixed_patch, shell, plate, RESOURCE


def test_reduction_and_lift():
    for kind, n in ((None, 24), (geometry.PRESSURE, 931), (geometry.QUADRATIC, 656), (geometry.CUBIC, 625)):
        if kind is None:
            a = fixed_patch("N")
            with pytest.raises(ValueError, match="MITC4D_PUBLIC_EXCLUDED"):
                solver.solve_reduced(constraints.reduce_system(a))
        else:
            a = assembly.assemble(plate(kind), q12=RESOURCE)
        s = a.store
        r = constraints.reduce_system(a)
        aff = r.affine
        assert n == len(aff.free)
        C = constraints.row_matrix(aff.equations, len(aff.rows))
        T = constraints.row_matrix(aff.rows, n)
        assert not (C @ T).nnz and np.linalg.matrix_rank(C @ constraints.rigid_modes(a)) == 6
        f = s.values(a.load)
        h = s.unpack(a.stored)
        expected = (T.T @ h @ T).tocsc()
        rhs = T.T @ (f - h @ np.array(aff.lift))
        if r.decimal:
            entries = constraints.read_decimal(s, r.kr)
            checked = sparse.csc_matrix(([float(x) for x in entries.values()], np.array(list(entries)).T), shape=(n, n))
            assert abs(checked - expected).max() <= 1e-12 * abs(expected).max()
            assert np.max(abs(rhs - np.array(constraints.read_decimal(s, r.fr), float))) <= 1e-12 * np.max(abs(rhs))
            with localcontext(constraints.P0_CONTEXT):
                d = constraints.read_decimal(s, r.scale)
                assert all(
                    x == d[i] * entries[r.order[i], r.order[j]] * d[j]
                    for (i, j), x in constraints.read_decimal(s, r.B).items()
                )
                assert all(
                    x == d[i] * constraints.read_decimal(s, r.fr)[r.order[i]]
                    for i, x in enumerate(constraints.read_decimal(s, r.b))
                )
            raw = [Decimal(i % 17 - 8) / 1000 for i in range(n)]
        else:
            assert (s.unpack(r.kr) - expected).nnz == 0
            assert np.array_equal(s.values(r.fr), rhs)
            d = s.values(r.scale)
            B = s.unpack(r.B).tocoo()
            assert all(x == expected[r.order[i], r.order[j]] * (d[i] * d[j]) for i, j, x in zip(B.row, B.col, B.data))
            assert np.array_equal(s.values(r.b), d * rhs[list(r.order)])
            raw = np.sin(np.arange(n) * 0.3)
        yp, y, u = constraints.lift(r, raw)
        assert all(y[j] == yp[i] for i, j in enumerate(r.order))
        np.testing.assert_allclose(u, aff.lift + T @ np.array(y, float), rtol=1e-13, atol=1e-17)
        np.testing.assert_allclose(C @ u, np.array(aff.lift)[list(aff.pivots)], rtol=0, atol=1e-17)
        np.testing.assert_allclose(np.dot(f, u - aff.lift), np.dot(T.T @ f, np.array(y, float)), rtol=1e-12, atol=1e-14)
        if kind == geometry.CUBIC:
            assert len(aff.pivots) == 37 and sum(len(row) == 2 for row in aff.rows) == 6
        if kind == geometry.QUADRATIC:
            assert np.any(aff.lift) and not np.array_equal(rhs, f[list(aff.free)])
        with pytest.raises(ValueError, match="Changed reduction"):
            replace(r, order=r.order[::-1]).verify()
        print(kind, n, r.seal.sha256, r.kr.sha256, r.fr.sha256, r.B.sha256, r.b.sha256)
        s.commit()


def test_arithmetic_engine_capture():
    from solveur.experimental.shells.contracts import Scope

    for variant in ("N", "D"):
        _, auth = shell(variant)
        closed = assembly.EvidenceStore(auth.approved.scope)
        with pytest.raises(ValueError, match="MITC4D_PUBLIC_EXCLUDED"):
            solver.binary_engine(closed, None, None)
        with pytest.raises(ValueError, match="MITC4D_PUBLIC_EXCLUDED"):
            solver.decimal_engine(closed, None, None, None)
        assert not closed.staged()
        closed.abort()
    # Separate permitted arithmetic identity. No MITC4D operands or FE load.
    specimen = plate()
    s = assembly.EvidenceStore(Scope(specimen.request.selection, specimen.semantic_sha256,
                                     "arithmetic/1", "double/1", "none"))
    # Synthetic linear algebra only, no mesh, kinematics or FE matrices.
    B = sparse.diags(([-1.0, -1.0], [4.0, 4.0, 4.0], [-1.0, -1.0]), [-1, 0, 1], format="csc")
    B.sort_indices()
    x = np.array([1.0, -2.0, 3.0])
    b = B @ x
    matrix = s.matrix("B", B, "1")
    rhs = s.array("b", b, "sqrt(J)")
    capture = solver.binary_engine(s, matrix, rhs)
    assert assembly.sparse_digest(s.unpack(capture.matrix)) == assembly.sparse_digest(B)
    assert s.bytes(capture.rhs) == b.tobytes()
    np.testing.assert_allclose(s.values(capture.raw), x, atol=1e-12, rtol=0)
    print("BINARY64", s.json(capture.options), s.json(capture.checks[0]), s.values(capture.raw))
    v = {(i, j): Decimal.from_float(B[i, j]) for i in range(3) for j in range(i, min(i + 2, 3))}
    upper = constraints.decimal_matrix(s, "D/upper", v, 3, "1")
    digits = constraints.decimal_vector(s, "D/b", list(map(Decimal.from_float, b)), "sqrt(J)")
    fronts = s.record("D/fronts", [[1], [2], []], unit="index")
    dec = solver.decimal_engine(s, upper, digits, fronts)
    assert s.bytes(dec.matrix) == s.bytes(upper) and s.bytes(dec.rhs) == s.bytes(digits)
    z = constraints.read_decimal(s, dec.raw)
    assert max(abs(u - Decimal.from_float(y)) for u, y in zip(z, x)) <= Decimal("1e-12")
    print("DECIMAL", s.json(dec.options), s.json(dec.checks[0]), z)
    with pytest.raises(ValueError):
        solver.binary_engine(s, matrix, replace(rhs, sha256="0" * 64))
    s.commit()
    from test_experimental_shell_route import save_evidence

    save_evidence(s, "arithmetic", "Standalone arithmetic / actual SuperLU and LDLt / no FE system")
