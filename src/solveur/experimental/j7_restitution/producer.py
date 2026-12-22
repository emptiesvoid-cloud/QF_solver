"""Assembly and algebraic correction for the single regular HEX8-SRI case."""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
import hashlib
import math

import numpy as np
from scipy.sparse import coo_matrix, csr_matrix
from scipy.sparse.linalg import splu

from solveur.core.constraints import ConstraintReduction
from solveur.core.dofs import DofManager
from solveur.core.errors import NumericalConvergenceError
from solveur.core.solvers.linear import LinearSystemSolver
from solveur.elements.solid.hex8_sri import Hex8SRIElement
from solveur.materials.solid import SolidMaterial
from .mechanics import AXES, NDOF, Mechanics, regular_coordinates, regular_load_and_supports
from .result import RegularJ7Result


def word_hash(x):
    return hashlib.sha256(np.asarray(x, dtype="<f8").tobytes()).hexdigest()


class RejectedCandidate(NumericalConvergenceError):
    """The original rejection, with the inputs observed immediately before the guard."""

    def __init__(self, cause, captured):
        super().__init__(str(cause), reason=cause.reason, diagnostics=cause.diagnostics)
        self.matrix, self.rhs, self.candidate, self.method, self.parameters = captured


class ObservedDirect(LinearSystemSolver):
    def _validated_residual_metrics(self, matrix, rhs, solution, method, parameters):
        captured = matrix.copy(), rhs.copy(), solution.copy(), method, dict(parameters)
        try:
            return super()._validated_residual_metrics(matrix, rhs, solution, method, parameters)
        except NumericalConvergenceError as exc:
            raise RejectedCandidate(exc, captured) from exc


@dataclass
class RegularSystem:
    mechanics: Mechanics
    legacy_reduction: ConstraintReduction
    direct_matrix: csr_matrix
    symmetric_rows: list

    def residual(self, high, low=None):
        x = [Fraction(float(v)) for v in high]
        if low is not None:
            x = [a + Fraction(float(b)) for a, b in zip(x, low)]
        rhs = self.legacy_reduction.rhs
        return [Fraction(float(b)) - sum(a * x[j] for j, a in row) for b, row in zip(rhs, self.symmetric_rows)]

    def _corrected_result(self, candidate, *, origin):
        """Correct the admitted candidate on the split operator, retaining the low word."""
        candidate = np.asarray(candidate, dtype=np.float64)
        if candidate.shape != (432,) or not np.isfinite(candidate).all():
            raise ValueError("invalid regular J7 reduced displacement")
        correction_rhs = np.asarray(self.residual(candidate), dtype=float)
        factor = splu(self.legacy_reduction.matrix.tocsc())
        delta = factor.solve(correction_rhs)
        # Knuth TwoSum. Retain the roundoff of the addition as the second word.
        high = candidate + delta
        virtual_delta = high - candidate
        low = (candidate - (high - virtual_delta)) + (delta - virtual_delta)
        if not np.isfinite(high).all() or not np.isfinite(low).all():
            raise NumericalConvergenceError("nonfinite two-word regular J7 correction")
        residual = self.residual(high, low)
        b = [Fraction(float(v)) for v in self.legacy_reduction.rhs]
        reference2 = max(sum(v * v for v in b), sum((v - r) ** 2 for v, r in zip(b, residual)))
        if sum(r * r for r in residual) > Fraction(1e-7) ** 2 * reference2:
            raise NumericalConvergenceError("corrected candidate failed the exact reduced residual check")
        return RegularJ7Result.from_words(
            self.mechanics,
            self.legacy_reduction.expand(high),
            self.legacy_reduction.expand(low),
            origin,
            word_hash(candidate),
        )


def prepare_regular_system():
    """Assemble the fixed regular J7 case with the two operators used by the witness."""
    coords = regular_coordinates()
    loads, fixed = regular_load_and_supports(coords)
    cells = np.array(
        [
            [s, s + 1, s + 18, s + 17, s + 51, s + 52, s + 69, s + 68]
            for k in range(2)
            for j in range(2)
            for i in range(16)
            for s in [51 * k + 17 * j + i]
        ]
    )
    elem = Hex8SRIElement(SolidMaterial(E=1e6, nu=0.4999))
    ids = [(3 * nodes[:, None] + np.arange(3)).ravel() for nodes in cells]
    rows = np.concatenate([np.repeat(ix, 24) for ix in ids])
    cols = np.concatenate([np.tile(ix, 24) for ix in ids])
    dev = np.concatenate([elem.deviatoric_stiffness(coords[n]).ravel() for n in cells])
    vol = np.concatenate([elem.volumetric_stiffness(coords[n]).ravel() for n in cells])

    def scatter(values):
        return coo_matrix((values, (rows, cols)), shape=(NDOF, NDOF)).tocsr()

    legacy_stiffness = scatter(dev + vol)
    d = scatter(dev)
    groups = {}
    for i, j, v in zip(rows, cols, vol):
        groups.setdefault((i, j), []).append(v)
    vh, vl = [], []
    for i, (start, end) in enumerate(zip(d.indptr[:-1], d.indptr[1:])):
        for j in d.indices[start:end]:
            terms = groups[i, j]
            high = math.fsum(terms)
            vh.append(high)
            vl.append(math.fsum([*terms, -high]))
    mechanics = Mechanics(coords, loads, fixed, d.indptr, d.indices, d.data, np.array(vh), np.array(vl))
    dofs = DofManager.from_node_requirements({i: set(AXES) for i in range(NDOF // 3)})
    reduction = ConstraintReduction.from_system(dofs, legacy_stiffness, mechanics.load_n, [], mechanics.fixed)
    if not np.array_equal(reduction.independent, mechanics.free) or np.any(reduction.offset):
        raise ValueError("unexpected regular J7 constraint reduction")

    # Symmetrize only the free restriction used by the direct solver and correction.
    # Both reactions and the J7 free residual use the full, unsymmetrized channels above.
    coefficients = {}
    for i, (start, end) in enumerate(zip(d.indptr[:-1], d.indptr[1:])):
        for p in range(start, end):
            coefficients[i, int(d.indices[p])] = sum(Fraction(float(channel[p])) for channel in mechanics.channels)
    free = reduction.independent
    free_index = {int(g): j for j, g in enumerate(free)}
    symmetric_rows, data, columns, ptr = [], [], [], [0]
    for g in free:
        row = []
        for j in d.indices[d.indptr[g] : d.indptr[g + 1]]:
            if j in free_index:
                value = (coefficients[g, j] + coefficients[j, g]) / 2
                if value:
                    col = free_index[j]
                    row.append((col, value))
                    columns.append(col)
                    data.append(float(value))
        symmetric_rows.append(row)
        ptr.append(len(data))
    direct = csr_matrix((data, columns, ptr), shape=(len(free), len(free)))
    return RegularSystem(mechanics, reduction, direct, symmetric_rows)
