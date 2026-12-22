"""Fixed-state regressions for the two HCT3 stiffness representations."""

from dataclasses import asdict, replace
from types import SimpleNamespace

import numpy as np
import pytest
from scipy import sparse

from solveur.experimental.shells import assembly
from solveur.experimental.shells.contracts import Scope
from solveur.experimental.shells.hct3 import attestation, dofs, geometry, operators
from solveur.experimental.shells.validation import ComparisonStore
from test_experimental_shell_native import plate


def test_resealed_transverse_energy_cannot_detach_from_triplets():
    """One local template, unchanged COO, consistent but doubled K and canonical."""
    model = plate()
    geom = geometry.certify(model)
    scope = Scope(model.request.selection, model.semantic_sha256, dofs.KERNEL_REVISION,
                  assembly.STORAGE, dofs.RECOVERY_REVISION)
    store = assembly.EvidenceStore(scope)
    port = dofs.Port(scope, store.write, store)
    plan = dofs.make_plan(model, geom, port)
    for n in (3, 8, 12):
        nodes, weights = geometry.gauss(n)
        port.array(f"line/{n}/abscissae", nodes, "1")
        port.array(f"line/{n}/weights", weights, "1")
    geo, cell = geom.cells[0], plan.cells[0]
    blocks = operators.construct(geo.triangle, model.request.material.t, False)
    substituted = replace(blocks, raw=(blocks.raw[0], 2 * blocks.raw[1]))
    parts = tuple(operators.emit(port, 0, cell, geo, substituted, k, k) for k in range(2))
    i, j = np.nonzero(blocks.raw[0])
    ids = np.asarray(cell.indices[:9], dtype=np.int64)
    triplets = [store.array("coo/row", ids[i], "index"), store.array("coo/column", ids[j], "index"),
                store.array("coo/values", blocks.raw[0][i, j], assembly.STIFFNESS)]
    stream = store.record("stream", dict(triplets=[asdict(v) for v in triplets]))
    a = SimpleNamespace(model=model, plate=replace(geom, cells=(geo,)), blocks=parts,
                        plan=replace(plan, cells=(cell,)), stream=stream)
    check = ComparisonStore(store)
    with pytest.raises(ValueError, match="HCT3 producer binding .*/transverse/K"):
        attestation.verify_projection(a, check, check.roles)


def test_duplicate_slots_and_invisible_stiffness_are_verified():
    a = SimpleNamespace(plan=SimpleNamespace(addresses=(0, 1)),
                        plate=SimpleNamespace(p0=False), pair_order=None)
    row = np.array([0, 0, 1, 0, 1])
    col = np.array([1, 0, 1, 1, 0])
    values = np.array([1., 4., 7., 2., 3.])
    raw = sparse.csr_matrix([[4., 3.], [3., 7.]])
    stored = raw.copy()
    assert attestation._check_rows(a, row, col, values, raw, stored) == (4, 0.)
    stored.data[0] += 1
    with pytest.raises(ValueError, match="HCT3 symmetric slots"):
        attestation._check_rows(a, row, col, values, raw, stored)
    raw.data[0] += 1
    with pytest.raises(ValueError, match="HCT3 raw sums"):
        attestation._check_rows(a, row, col, values, raw, stored)
