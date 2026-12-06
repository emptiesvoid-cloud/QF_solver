"""Mixed precision LU refinement for the 108 free equations."""

import numpy as np
from scipy.linalg import lu_factor, lu_solve

from .operator import assemble, element_blocks, load_and_supports
from .result import DistortedResult
from .words import Words, matvec


def corrected_displacement(k, f, fixed):
    free = ~fixed
    a = k[np.ix_(free, free)]
    rhs = Words.of(f[free])
    factor = lu_factor(a.hi)
    x = Words.of(lu_solve(factor, rhs.hi))
    residuals = []
    for step in range(5):
        defect = rhs - matvec(a, x)
        norm = float(np.linalg.norm(defect.hi))
        residuals.append(norm)
        if norm <= 1e-22:
            u = Words.of(np.zeros_like(f))
            u[free] = x
            return u, residuals
        if step == 4 or (step > 0 and norm >= residuals[-2]):
            break
        x = x + Words.of(lu_solve(factor, defect.hi))
    raise ArithmeticError(f"distorted J7 refinement stopped: {residuals}")


def solve_distorted_j7(coordinates, cells, formulation):
    """Opt in to the fixed distorted J7 model, using only mesh inputs."""
    blocks = element_blocks(coordinates, cells, formulation)
    k = assemble(cells, blocks)
    u, _ = corrected_displacement(k, *load_and_supports(coordinates))
    return DistortedResult(coordinates, cells, formulation, blocks, u)
