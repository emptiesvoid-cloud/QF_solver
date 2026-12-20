"""Direct virtual work by parent and mechanism, on the four stored Gauss sites."""

from __future__ import annotations

import math
import numpy as np

from ..assembly import reference, require
from . import work as precision
from .operators import BLOCKS, Element, material
from .geometry import GAUSS
from .projection import same


def _lows(a):
    entries = [reference(x) for x in a.store.json(a.inventory)]
    by_role = {x.role: x for x in entries}
    lows = {k: v for k, v in by_role.items() if k.startswith(precision.PREFIX)}
    require(len(entries) == len(by_role) and len(lows) == len(a.blocks) == 5 * len(a.plan.cells), "Work inventory")
    for block in a.blocks:
        for ref in (block.operator, block.stiffness):
            require(by_role.get(ref.role) == ref, "Work inventory binding")
    return lows


def _reference(a, parent, law, directors):
    """Recreate H from the approved model, never from the stored H or its low part."""
    req = a.model.request
    cell = a.plan.cells[parent]
    source = req.elements[parent]
    ids = list(source.nodes)
    require(cell.parent == parent and cell.signs == (1,) * 24, "Work signs")
    require(cell.indices == tuple(6 * i + j for i in ids for j in range(6)), "Work indices")
    chart = a.store.json(cell.reference_coordinates)
    x = np.asarray([req.nodes[i] for i in ids])
    d = np.asarray([directors[i] for i in ids])
    require(chart["nodes"] == ids and chart["sector"] == source.sector, "Work chart")
    require(np.array_equal(chart["X_m"], x) and np.array_equal(chart["D"], d), "Work geometry")
    require(np.array_equal(chart["law_SI"], law), "Work material")
    el = Element(x, d)
    sites = [s for s in cell.sites if s.kind == "INTEGRATION_POINT"]
    require(len(sites) == 4, "Work quadrature")
    for g, site in enumerate(sites):
        frame = a.store.json(site.frame)
        axes = np.vstack((el.axes[g], el.n[g]))
        require(
            site.parent == parent and site.index == g and site.sector == source.sector
            and site.weight_reference == 1 and site.weight_physical == el.W[g]
            and np.array_equal(site.natural, GAUSS[g]) and np.array_equal(site.position, el.X[g])
            and np.array_equal(frame["axes"], axes) and np.array_equal(frame["director"], el.d[g]),
            "Work integration site",
        )
    choice = req.selection.stabilization
    return el.rows(choice), el.stiffness(choice, law)


def _read_low(a, lows, block, rows, high, op, k):
    label = f"{block.parent}/{block.mechanism}"
    require(block.operator.role == "operator/" + label and block.stiffness.role == "stiffness/" + label, "Work role")
    require(block.operator.frame == a.plan.cells[block.parent].reference_coordinates.sha256, "Work chart link")
    measure = "1/m" if block.mechanism in ("bending", "torsion") else "1"
    require(
        block.operator.representation == block.stiffness.representation == "binary64-le-C"
        and block.operator.unit == measure + "/(m,rad)"
        and block.stiffness.unit == "(N,N*m)/(m,rad)"
        and block.stiffness.frame == "global",
        "Work metadata",
    )
    same(op, rows, "Work operator")
    same(k, high, "Work high")
    ref = lows.pop(precision.PREFIX + label, None)
    require(
        ref is not None and ref.frame == block.stiffness.sha256 and ref.shape == (24, 24)
        and ref.representation == "binary64-le-C" and ref.unit == block.stiffness.unit,
        "Work low link",
    )
    return ref, a.store.values(ref)


def direct_action(a, u):
    """Contract strains first, retaining the fifth channel separately."""
    store = a.store
    sums = [[] for _ in u]
    diagnostics = []
    energies = []
    lows = _lows(a)
    req = a.model.request
    section = req.material
    matrix = material(section.t, section.E, section.nu)
    directors = dict(req.geometry.sectors[0].directors)
    for index, block in enumerate(a.blocks):
        parent, seq = divmod(index, len(BLOCKS))
        require((block.parent, block.sequence, block.scope) == (parent, seq, a.plan.scope), "Work order")
        if seq == 0:
            rows, high = _reference(a, parent, matrix, directors)
        cell = a.plan.cells[block.parent]
        chart = store.json(cell.reference_coordinates)
        name, columns = BLOCKS[block.sequence]
        require(name == block.mechanism, "Changed mechanism")
        weights = [s.weight_physical for s in cell.sites if s.kind == "INTEGRATION_POINT"]
        law = np.asarray(chart["law_SI"])[columns, columns]
        op = store.values(block.operator)
        k = store.values(block.stiffness)
        ref, low = _read_low(a, lows, block, rows[..., columns], high[seq], op, k)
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
        detail = precision.evaluate(op, law, np.asarray(weights), k, low, q, energy)
        # A rounded double zero cannot certify an exact null strain work.
        require(energy or work or detail["reference_zero"], "Unverified zero work")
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
                work_precision=dict(
                    role=ref.role,
                    low_sha256=ref.sha256,
                    high_sha256=block.stiffness.sha256,
                    **detail,
                ),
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


def verify_record(a, result):
    """Check enriched evidence again when reading a sealed result, including adverse states."""
    records = [check for check in result.checks if check.check == "balance"]
    require(len(records) == 1 and len(records[0].operands) == 4, "Missing balance proof")
    lifted, load, _, record = records[0].operands
    require(lifted == result.system.lifted_solution and load == a.load and record.role == "mechanics", "Work proof")
    blocks = a.store.json(record)["blocks"]
    expanded = any(item["role"].startswith(precision.PREFIX) for item in a.store.json(a.inventory))
    if not expanded and not any("work_precision" in block for block in blocks):
        # Pre-expansion I4 results have only the original mechanical channel.
        return
    _, _, measured = direct_action(a, a.store.values(lifted))
    require(blocks == measured, "Stored work diagnostics mismatch")
