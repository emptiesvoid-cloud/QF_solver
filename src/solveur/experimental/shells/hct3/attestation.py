"""Check HCT3 evidence against the physical templates and existing sparse slots."""

from __future__ import annotations

from dataclasses import asdict
import math

import numpy as np
from scipy import sparse

from ..assembly import STIFFNESS, _expected_blocks, reference, require
from . import dofs, geometry, operators


# Archived Legendre weights for the same unit interval. The local rule
# remains the only production rule. An older reader may have different ulps.
_WEIGHT_PROFILES = {
    ("57f60bd288755ec4c464443dc7b830e50adcd323782813c7249c69cb7e1606b5",
     "60709669b29f3b6311866feba991bea9d8f57ebb70acd0e36d3453a067b3ac85"),
    ("126849b533c1507dea6b499a6e140ef3f527a2991ccb1d53ed1072a4c4097155",
     "8dc5b18b6d877a4c7fff3a915ed82aa629026dc8729953d64550f892867d7ecd"),
}


def _weights(port, inventory):
    saved = {}
    local = True
    for n in (3, 8, 12):
        nodes, weights = geometry.gauss(n)
        port.array(f"line/{n}/abscissae", nodes, "1")
        key = f"line/{n}/weights"
        ref = inventory.get(port.prefix + key)
        require(ref is not None, "Missing HCT3 line rule")
        values = port.vector(ref, key, (n,), "1")
        if n == 3:
            require(values.tobytes() == weights.tobytes(), "HCT3 plane weights")
        else:
            local &= values.tobytes() == weights.tobytes()
            saved[n] = (ref.sha256, values)
    if local:
        return None
    require((saved[8][0], saved[12][0]) in _WEIGHT_PROFILES, "Unverified HCT3 line weights")
    return tuple(saved[8][1])


def _compare_slots(matrix, i, columns, values, keep_zeros, reason):
    if not keep_zeros:
        active = values != 0
        columns, values = columns[active], values[active]
    sl = slice(matrix.indptr[i], matrix.indptr[i + 1])
    require(np.array_equal(columns, matrix.indices[sl]) and values.tobytes() == matrix.data[sl].tobytes(), reason)


def _check_rows(a, row, col, values, raw, stored):
    """Check one row at a time. P2 sorts before summing duplicate columns."""
    n = len(a.plan.addresses)
    p0 = a.plate.p0
    require(raw.format == stored.format == "csr" and raw.shape == stored.shape == (n, n),
            "HCT3 storage profile")
    require((a.pair_order is not None) == p0, "HCT3 visit profile")
    if p0:
        pairs = dict.fromkeys(zip(row, col, strict=True))
        visit = np.asarray(list(pairs), dtype=np.int64)
        require(a.pair_order.role == "P0/visit" and a.pair_order.unit == "index"
                and a.pair_order.representation == "<i8" and a.pair_order.frame == a.raw.frame
                and np.array_equal(a.store.values(a.pair_order), visit), "HCT3 visit order")
    order = np.argsort(row, kind="stable")
    offsets = np.searchsorted(row, np.arange(n + 1), sorter=order)
    transposed = raw.tocsc()
    unique = 0
    difference = 0.0
    for i in range(n):
        pos = order[offsets[i]:offsets[i + 1]]
        if p0:
            groups = {}
            for k in pos:
                groups.setdefault(int(col[k]), []).append(values[k])
            cols = np.asarray(sorted(groups), dtype=np.int64)
            data = np.asarray([math.fsum(groups[j]) for j in cols])
        else:
            # Same CSR sort as COO.tocsr(), on an isolated row of archived
            # triplets. A stable sum in emission order need not match SciPy.
            one = sparse.csr_matrix((values[pos], col[pos], [0, len(pos)]), shape=(1, n))
            one.sum_duplicates()
            cols, data = one.indices, one.data
        unique += len(cols)
        _compare_slots(raw, i, cols, data, p0, "HCT3 raw sums")
        sl = slice(transposed.indptr[i], transposed.indptr[i + 1])
        opposite = transposed.indices[sl]
        keys = np.union1d(cols, opposite)
        left, right = np.zeros((2, len(keys)))
        left[np.searchsorted(keys, cols)] = data
        right[np.searchsorted(keys, opposite)] = transposed.data[sl]
        difference = max(difference, float(np.max(abs(left - right), initial=0.0)))
        _compare_slots(stored, i, keys, (left + right) * 0.5, p0, "HCT3 symmetric slots")
    require(np.all(stored.diagonal() > 0) and raw.nnz > 0, "HCT3 diagonal")
    asymmetry = float(difference / np.max(abs(raw.data)))
    require(asymmetry <= 1e-12, "Asymmetric HCT3 assembly")
    return unique, asymmetry


def _rank_report(record, current, p0):
    """Check the dimensionless diagnostic after the independent local rank test."""
    checks = record.get("checks") if isinstance(record, dict) else None
    reported = checks.get("ratio") if isinstance(checks, dict) else None
    # Keep the P0 SVD rule. For eigvalsh allow one binary64 spacing at
    # spectral scale (lambda_max / lambda_max), not at the small eigenvalue.
    limit = 1e-11 if p0 else math.ulp(1.0)
    require(type(reported) is float and 1e-11 < reported <= 1
            and 1e-11 < current <= 1 and abs(reported - current) <= limit,
            "HCT3 reported rank ratio")
    return reported


def verify_projection(a, check, inventory):
    """Compare every coefficient before a result can be sealed or restored."""
    def verify_member(ref, payload):
        require(inventory.get(ref.role) == ref, "HCT3 producer binding " + ref.role)
        check.write(ref, payload)

    class ProjectionPort(dofs.Port):
        def record(self, name, data, unit="SI", shape=()):
            # Only the checked LAPACK diagnostic may use its archived spelling.
            # Rebuild and bind the complete record, including every coefficient.
            if name.endswith("/operator"):
                ref = inventory.get(self.prefix + name)
                require(ref is not None, "Missing HCT3 operator")
                reported = _rank_report(check.json(ref), data["checks"]["ratio"], a.plate.p0)
                data = dict(data, checks=dict(data["checks"], ratio=reported))
            return super().record(name, data, unit, shape)

    port = ProjectionPort(check.scope, verify_member, check)
    weights = _weights(port, inventory)
    stream = check.json(a.stream)
    refs = tuple(reference(x) for x in stream["triplets"])
    row, col, values = (check.values(ref) for ref in refs)
    require(row.ndim == 1 and row.shape == col.shape == values.shape, "HCT3 triplet count")
    for ref, name, data, unit in zip(refs, ("row", "column", "values"), (row, col, values),
                                      ("index", "index", STIFFNESS), strict=True):
        require(inventory.get(ref.role) == ref == check.array("coo/" + name, data, unit), "HCT3 triplet binding")
    require(row.dtype == col.dtype == np.int64 and values.dtype == np.float64, "HCT3 triplet representation")
    offset = 0
    for spec, block in zip(_expected_blocks(a.plan, a.plate), a.blocks, strict=True):
        cell, name, sequence, sl, _ = spec
        geo = a.plate.cells[cell.parent]
        which = int(name == "transverse")
        physical = operators.construct(geo.triangle, a.model.request.material.t, a.plate.p0, weights8=weights)
        expected = operators.emit(port, cell.parent, cell, geo, physical, which, sequence)
        require(block == expected, "HCT3 contribution identity")
        canonical = physical.raw[which]
        ids = np.asarray(cell.indices[sl])
        if a.plate.p0:
            ii, jj = np.indices(canonical.shape).reshape(2, -1)
        else:
            ii, jj = np.nonzero(canonical)
        span = slice(offset, offset + len(ii))
        require(np.array_equal(row[span], ids[ii]) and np.array_equal(col[span], ids[jj])
                and values[span].tobytes() == canonical[ii, jj].tobytes(), "HCT3 signed triplets")
        offset += len(ii)
    require(offset == len(values), "HCT3 extra triplets")
    raw, stored = check.unpack(a.raw), check.unpack(a.stored)
    for role, matrix, ref in (("raw", raw, a.raw), ("H", stored, a.stored)):
        require(check.matrix(role, matrix) == ref, "HCT3 sparse binding")
        for key in ("indptr", "indices", "data"):
            part = reference(check.json(ref)[key])
            require(inventory.get(part.role) == part, "HCT3 sparse inventory")
    if a.plate.p0:
        require(inventory.get("P0/visit") == a.pair_order, "HCT3 visit inventory")
    unique, asymmetry = _check_rows(a, row, col, values, raw, stored)
    profile = "P0 ordered fsum including explicit zeros" if a.plate.p0 else "P2 COO/CSR C-order"
    expected = dict(profile=profile, triplets=[asdict(ref) for ref in refs], base=0, asymmetry=asymmetry,
                    emitted=offset, unique=unique, explicit_zeros=int((values == 0).sum()), stored_nnz=stored.nnz)
    require(check.record("stream", expected) == a.stream, "HCT3 stream metadata")
