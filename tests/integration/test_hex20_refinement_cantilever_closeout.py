"""Targeted HEX20 refinement regressions for the reconstructed MacNeal witness.

These tests cover a bounded development witness, not a qualification certificate.
"""
from fractions import Fraction
import json

import numpy as np
import pytest
from scipy import linalg as la, sparse as sp

from solveur.core.model import FiniteElementModel
from solveur.core.solvers.static import LinearStaticSolver
from solveur.elements.solid.hex20 import Hex20Element
from solveur.materials.solid import SolidMaterial

CORNERS = np.array([
    [-1, -1, -1], [1, -1, -1], [1, 1, -1], [-1, 1, -1],
    [-1, -1, 1], [1, -1, 1], [1, 1, 1], [-1, 1, 1],
], dtype=float)
EDGES = ((0, 1), (0, 3), (0, 4), (1, 2), (1, 5), (3, 2),
         (2, 6), (3, 7), (4, 5), (4, 7), (5, 6), (7, 6))
REF20 = np.vstack((CORNERS, [(CORNERS[a] + CORNERS[b]) / 2 for a, b in EDGES]))
LIMIT = 1e-8


def represented_residual(matrix, rhs, solution):
    """Accumulate the represented binary64 CSR equations with exact fractions."""
    matrix = matrix.tocsr()
    values = []
    for i, b in enumerate(rhs):
        value = -Fraction(float(b))
        for j in range(matrix.indptr[i], matrix.indptr[i + 1]):
            value += Fraction(float(matrix.data[j])) * Fraction(float(solution[matrix.indices[j]]))
        values.append(float(value))
    return np.array(values)


def witness(n, axis):
    length, height, width, young, nu = 6.0, 0.2, 0.1, 1e7, 0.3
    points, lookup, cells = [], {}, []
    for i in range(n):
        local = REF20 * [length / (2 * n), height / 2, width / 2] + [(i + .5) * length / n, 0, 0]
        cell = []
        for point in local:
            key = tuple(np.round(point, 12))
            if key not in lookup:
                lookup[key] = len(points)
                points.append(point)
            cell.append(lookup[key])
        cells.append(cell)
    xyz = np.array(points)
    ndof = 3 * len(xyz)
    stiffness = sp.lil_matrix((ndof, ndof))
    element = Hex20Element(SolidMaterial(young, nu))
    for cell in cells:
        dofs = np.array([3 * i + j for i in cell for j in range(3)])
        stiffness[np.ix_(dofs, dofs)] += element.stiffness(xyz[cell])
    stiffness = stiffness.tocsr()
    fixed_nodes = np.flatnonzero(np.isclose(xyz[:, 0], 0))
    fixed = np.array([3 * i + j for i in fixed_nodes for j in range(3)])
    free = np.setdiff1d(np.arange(ndof), fixed)
    face = np.flatnonzero(np.isclose(xyz[:, 0], length))
    weights = np.array([
        -1 / 12 if np.isclose(abs(xyz[i, 1]), height / 2)
        and np.isclose(abs(xyz[i, 2]), width / 2) else 1 / 3 for i in face
    ])
    assert weights.sum() == pytest.approx(1.0, abs=1e-14)
    force = np.zeros(ndof)
    force[3 * face + axis] = weights
    model = FiniteElementModel.from_raw(
        nodes=xyz.tolist(), elements=[dict(type="HEX20", nodes=c, material="m") for c in cells],
        materials={"m": dict(type="isotropic_3d", E=young, nu=nu)},
        fixed_dofs=[dict(node=int(i), dofs=["UX", "UY", "UZ"]) for i in fixed_nodes],
        loads=[dict(node=int(i), dof=("UY" if axis == 1 else "UZ"), value=float(v))
               for i, v in zip(face, weights)],
        analysis=dict(type="linear_static", method="direct", parameters=dict(residual_failure_tolerance=LIMIT)),
    )
    try:
        result = LinearStaticSolver().solve(model, detail_level="summary")
    except Exception as exc:
        print("QF_WITNESS=" + json.dumps(dict(elements=n, axis=axis, error=f"{type(exc).__name__}: {exc}")))
        raise
    u = np.zeros(ndof)
    for i in range(len(xyz)):
        u[3*i:3*i+3] = result.displacements[result.dofs.node_indices(i, ("UX", "UY", "UZ"))]
    residual = represented_residual(stiffness, force, u)
    relative = la.norm(residual[free]) / max(la.norm(force[free]), la.norm((stiffness @ u)[free]))
    reactions = np.zeros(ndof)
    reactions[fixed] = residual[fixed]
    applied = (force + reactions).reshape(-1, 3)
    force_balance = la.norm(applied.sum(axis=0))
    moment_balance = la.norm(np.cross(xyz, applied).sum(axis=0))
    inertia = width * height**3 / 12 if axis == 1 else height * width**3 / 12
    shear_modulus = young / (2 * (1 + nu))
    reference = length**3 / (3 * young * inertia) + length / ((5 / 6) * shear_modulus * height * width)
    tip = float(weights @ u[3 * face + axis])
    metrics = dict(elements=n, axis=axis, free_dofs=len(free), status=result.status,
                   exact_csr_relative=float(relative), force_balance_N=float(force_balance),
                   moment_balance_Nm=float(moment_balance), tip=tip, beam_reference=reference,
                   relative_to_beam=tip / reference - 1, refinement=result.solver.get("hex20_quadrature_refinement"))
    print("QF_WITNESS=" + json.dumps(metrics, default=float))
    assert result.status == "PASS"
    assert relative <= LIMIT
    assert force_balance <= 1e-6
    assert moment_balance <= 1e-5
    # The coarsest discretization is not expected to match the beam limit.
    assert abs(tip / reference - 1) < (0.05 if n == 6 else 0.32)


@pytest.mark.parametrize("n,axis", [(n, a) for n in (1, 2, 4, 6) for a in (1, 2)],
                         ids=[f"n{n}-{axis}" for n in (1, 2, 4, 6) for axis in ("y", "z")])
def test_hex20_equivalent_cantilever(n, axis):
    witness(n, axis)
