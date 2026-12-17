"""Direct virtual work by parent and mechanism, on the four stored Gauss sites."""

from __future__ import annotations

import math
import numpy as np

from ..assembly import require
from .operators import BLOCKS


def direct_action(a, u):
    """Contract strains first, retaining the fifth channel separately."""
    store = a.store
    sums = [[] for _ in u]
    diagnostics = []
    energies = []
    for block in a.blocks:
        cell = a.plan.cells[block.parent]
        chart = store.json(cell.reference_coordinates)
        name, columns = BLOCKS[block.sequence]
        require(name == block.mechanism, "Changed mechanism")
        weights = [s.weight_physical for s in cell.sites if s.kind == "INTEGRATION_POINT"]
        law = np.asarray(chart["law_SI"])[columns, columns]
        op = store.values(block.operator)
        k = store.values(block.stiffness)
        q = u[list(cell.indices)]
        strains = np.einsum("i,gij->gj", q, op)
        efforts = strains @ law
        direct = np.einsum("gij,gj,g->gi", op, efforts, weights)
        action = np.array([math.fsum(row) for row in direct.T])
        energy = math.fsum(np.einsum("gi,gi,g->g", strains, efforts, weights)) * 0.5
        raw = k @ q
        work = 0.5 * float(q @ raw)
        # Componentwise backward checks per mechanism, including cancellation.
        # Keep the physical energy comparison independent of these arithmetic checks.
        scale = float(np.max(abs(k) @ abs(q)))
        work_scale = 0.5 * float(abs(q) @ (abs(k) @ abs(q)))
        gap = float(max(abs(action - raw)))
        difference = abs(energy - work)
        require(gap <= 1e-10 * scale and difference <= 1e-10 * work_scale, "Block work or action mismatch")
        diagnostics.append(
            dict(
                parent=block.parent,
                name=name,
                direct_J=energy,
                matrix_J=work,
                action_gap=gap,
                action_scale=scale,
                work_gap_J=difference,
                work_scale_J=work_scale,
                mixed_relative=difference / abs(energy) if energy else None,
                strains=strains.tolist(),
                efforts=efforts.tolist(),
                direct=action.tolist(),
                raw=raw.tolist(),
            )
        )
        energies.append(energy)
        for i, x in zip(cell.indices, action, strict=True):
            sums[i].append(x)
    return np.array([math.fsum(row) for row in sums]), math.fsum(energies), diagnostics
