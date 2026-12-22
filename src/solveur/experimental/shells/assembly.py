"""Private assembly of the three BIS shell identities. No public dispatch."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import asdict, dataclass
from fractions import Fraction
import hashlib
import json
import math
from typing import Iterable

import numpy as np

from scipy import sparse

from . import hct3, mitc4d
from .catalog import ExperimentalShellError
from .contracts import (
    ConstraintSet,
    Contribution,
    GeneralizedLoad,
    KinematicPlan,
    NodalSupport,
    OperandRef,
    Scope,
    require_nodal_coverage,
)
from .hct3 import dofs, geometry
from .mitc4d.directors import ApprovedInput
from .mitc4d.operators import BLOCKS
from .model import ExperimentalShellModel
from .model_io import _canonical, verified_document
from .preflight import Availability, _inspect_experimental_model

STORAGE = "native-i4/1"
STIFFNESS = "work-conjugate SI"


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def reference(data):
    return OperandRef(**{**data, "shape": tuple(data["shape"])})


def sparse_digest(matrix):
    """F/G packed hash. The enclosing record also binds format and index base."""
    digest = hashlib.sha256()
    for part in (np.asarray(matrix.shape), matrix.indptr, matrix.indices, matrix.data):
        digest.update(str((part.shape, part.dtype.str)).encode())
        digest.update(part.tobytes())
    return digest.hexdigest()


class EvidenceStore:
    """One execution and one scope; full references, not role names, are keys.

    Staged bytes are readable to the producer for immediate verification but
    are not available through the committed view until the caller closes its
    transaction. A failed operation must be aborted by the caller.
    """

    def __init__(self, scope: Scope):
        if not isinstance(scope, Scope):
            raise TypeError("An explicit scope is required")
        self.scope = scope
        self._data: dict[OperandRef, bytes] = {}
        self._state = "OPEN"

    @staticmethod
    def _validate(ref: OperandRef, payload: bytes) -> None:
        if not isinstance(ref, OperandRef) or not isinstance(payload, bytes):
            raise TypeError("An operand reference and immutable bytes are required")
        if hashlib.sha256(payload).hexdigest() != ref.sha256:
            raise ValueError("Operand digest mismatch")
        if ref.representation in ("<f8/C", "binary64-le-C"):
            if len(payload) != 8 * math.prod(ref.shape):
                raise ValueError("Operand shape and length mismatch")
            if not np.isfinite(np.frombuffer(payload, dtype="<f8")).all():
                raise ValueError("Nonfinite operand")

    def write(self, ref: OperandRef, payload: bytes) -> None:
        if self._state != "OPEN":
            raise RuntimeError("Evidence transaction is not open")
        self._validate(ref, payload)
        previous = self._data.get(ref)
        if previous is not None and previous != payload:
            raise ValueError("Operand reference cannot be rebound")
        self._data[ref] = payload

    def read(self, ref: OperandRef) -> Iterable[bytes]:
        if self._state == "ABORTED":
            raise RuntimeError("Aborted evidence is unavailable")
        try:
            payload = self._data[ref]
        except KeyError as exc:
            raise ValueError("Unknown operand reference") from exc
        self._validate(ref, payload)
        return (payload,)

    def commit(self) -> None:
        if self._state != "OPEN":
            raise RuntimeError("Evidence transaction is not open")
        for ref, payload in self._data.items():
            self._validate(ref, payload)
        self._state = "COMMITTED"

    def committed_read(self, ref: OperandRef) -> Iterable[bytes]:
        if self._state != "COMMITTED":
            raise RuntimeError("Evidence is not committed")
        return self.read(ref)

    def abort(self) -> None:
        if self._state != "OPEN":
            raise RuntimeError("Evidence transaction is not open")
        self._data.clear()
        self._state = "ABORTED"

    def capture(self, role, payload, shape, representation, unit, frame=None):
        if frame is None:
            frame = "plate" if self.scope.selection.plate else "global"
        ref = OperandRef(role, hashlib.sha256(payload).hexdigest(), shape, representation, unit, frame)
        self.write(ref, payload)
        require(self.bytes(ref) == payload, "Capture readback mismatch")
        return ref

    def bytes(self, ref):
        return b"".join(self.read(ref))

    def json(self, ref):
        require(ref.representation in ("json/1", "json-utf8", "i4/json"), "Not a record")
        return json.loads(self.bytes(ref))

    def record(self, role, obj, shape=(), unit="SI"):
        return self.capture(role, _canonical(obj), shape, "i4/json", unit)

    def array(self, role, x, unit):
        a = np.ascontiguousarray(x)
        require(a.dtype.str in ("<f8", "<i4", "<i8"), "Unexpected buffer type")
        codec = "binary64-le-C" if a.dtype.str == "<f8" else a.dtype.str
        return self.capture(role, a.tobytes(), a.shape, codec, unit)

    def values(self, ref):
        codec = ref.representation
        require(codec in ("<f8/C", "binary64-le-C", "<i4", "<i8"), "Not a numeric buffer")
        dtype = "<f8" if codec in ("<f8/C", "binary64-le-C") else codec
        return np.frombuffer(self.bytes(ref), dtype=dtype).reshape(ref.shape)

    def matrix(self, role, matrix, unit=STIFFNESS):
        require(matrix.format in ("csr", "csc") and matrix.dtype == np.float64, "Wrong sparse format")
        require(matrix.has_canonical_format, "Unreduced sparse matrix")
        record = dict(
            format=matrix.format, base=0, sha256=sparse_digest(matrix), explicit_zeros=int((matrix.data == 0).sum())
        )
        for part in ("indptr", "indices", "data"):
            record[part] = asdict(
                self.array(role + "/" + part, getattr(matrix, part), unit if part == "data" else "index")
            )
        ref = self.record(role, record, matrix.shape, unit)
        self.unpack(ref)
        return ref

    def unpack(self, ref):
        meta = self.json(ref)
        require(meta["format"] in ("csc", "csr") and meta["base"] == 0, "Invalid sparse metadata")
        buffers = []
        for name in ("data", "indices", "indptr"):
            part = reference(meta[name])
            require(part.role == ref.role + "/" + name and len(part.shape) == 1, "Misbound sparse part")
            require(part.unit == (ref.unit if name == "data" else "index"), "Sparse units")
            buffers.append(self.values(part))
        factory = sparse.csc_matrix if meta["format"] == "csc" else sparse.csr_matrix
        matrix = factory(tuple(buffers), shape=ref.shape, copy=True)
        matrix.check_format(full_check=True)
        require(matrix.has_canonical_format and sparse_digest(matrix) == meta["sha256"], "Sparse buffer mismatch")
        return matrix

    def references(self):
        """Read-only enumeration for internal verification, including before commit."""
        require(self._state in ("OPEN", "COMMITTED"), "Unavailable evidence")
        return tuple(self._data)

    def staged(self):
        if self._state != "OPEN":
            raise RuntimeError("Not a provisional execution")
        return tuple(self._data)

    def inventory(self):
        if self._state != "COMMITTED":
            raise RuntimeError("Only complete transactions may be exported")
        return tuple(self._data)


@dataclass(frozen=True)
class SourceAuthority:
    """Trusted record provisioned independently of the submitted request.

    The caller pins a reviewed envelope, including the scope, bytes and original
    chart. There is deliberately no constructor from the model being inspected.
    """

    approved: ApprovedInput
    expected_sha256: str

    def verify(self, model):
        a = self.approved
        record = dict(scope=asdict(a.scope), binding=asdict(a.expected), local=a.local_nodes, origin=a.origin)
        require(hashlib.sha256(_canonical(record)).hexdigest() == self.expected_sha256, "Unapproved source envelope")
        require(a.scope.storage_revision == STORAGE, "Unapproved storage revision")
        a.expected.require_model(model, a.source_record)
        require(
            a.scope.semantic_sha256 == model.semantic_sha256 and a.scope.selection == model.request.selection,
            "Unapproved physical input",
        )
        verify_source_chart(model, a.source_record, a.local_nodes, a.origin)
        return record


def verify_source_chart(model, source_record, local, origin):
    """Check chart semantics separately from the external envelope approval."""
    document = verified_document(model)
    expected = dict(
        mesh={k: document[k] for k in ("units", "nodes", "elements")},
        atlas=document["geometry"],
        axes="global",
        units="SI",
        map="translation",
        local=local,
        origin=origin,
        precision="source binary64",
        seam="one smooth sector",
    )
    require(_canonical(json.loads(source_record)) == _canonical(expected), "Unauthenticated chart or seam")


@dataclass(frozen=True)
class Assembly:
    model: ExperimentalShellModel
    store: EvidenceStore
    plan: KinematicPlan
    constraints: ConstraintSet
    blocks: tuple[Contribution, ...]
    loads: tuple[GeneralizedLoad, ...]
    stream: OperandRef
    raw: OperandRef
    stored: OperandRef
    load: OperandRef
    f12: OperandRef | None
    rule: OperandRef | None
    plate: geometry.Plate | None
    pair_order: OperandRef | None
    inventory: OperandRef
    seal: OperandRef

    def verify(self):
        self.plan.require_model(self.model)
        require(self.plan.scope == self.store.scope == self.constraints.scope, "Mixed execution")
        links = _assembly_links(
            self.plan,
            self.constraints,
            self.blocks,
            self.loads,
            self.stream,
            self.raw,
            self.stored,
            self.load,
            self.f12,
            self.rule,
            self.pair_order,
            self.inventory,
        )
        require(self.store.bytes(self.seal) == _canonical(links), "Changed assembly links")
        # Re-read the original producer inventory, including every constraint
        # and nested reference. A digest of the links alone misses late mutation.
        for item in self.store.json(self.inventory):
            self.store.bytes(reference(item))
        if self.plan.scope.selection.plate:
            require(self.plate == geometry.certify(self.model), "Changed plate geometry")
        else:
            require(self.plate is None, "Changed family")
        for ref in (self.raw, self.stored):
            self.store.unpack(ref)
        for ref in (self.load, self.f12, self.rule, self.pair_order):
            if ref is not None:
                self.store.bytes(ref)
        for part in self.store.json(self.stream)["triplets"]:
            self.store.values(reference(part))
        for item in self.blocks:
            self.store.bytes(item.stiffness)
            self.store.bytes(item.operator)
        for item in self.loads:
            self.store.bytes(item.values)


def _assembly_links(plan, constraints, blocks, loads, *refs):
    return dict(
        plan=asdict(plan),
        constraints=asdict(constraints),
        blocks=[asdict(x) for x in blocks],
        loads=[asdict(x) for x in loads],
        refs=[None if x is None else asdict(x) for x in refs],
    )


def _expected_blocks(plan, plate):
    if plate is None:
        for cell in plan.cells:
            for seq, (name, columns) in enumerate(BLOCKS):
                yield cell, name, seq, slice(None), columns.stop - columns.start
    else:
        groups = defaultdict(list)
        for geo, cell in zip(plate.cells, plan.cells, strict=True):
            groups[geo.category].append(cell)
        seq = 0
        for key in sorted(groups):
            for name, sl in (("plane_drill", slice(9)), ("transverse", slice(9, 27))):
                for cell in groups[key]:
                    yield cell, name, seq, sl, None
                    seq += 1


def _read_block(store, plan, spec, block, port):
    cell, name, seq, sl, width = spec
    require(
        (block.scope, block.parent, block.mechanism, block.sequence) == (plan.scope, cell.parent, name, seq),
        "Wrong parent, mechanism, sequence or scope",
    )
    ids = np.asarray(cell.indices[sl])
    signs = np.asarray(cell.signs[sl])
    shape = (len(ids),) * 2
    if port:
        stem = f"element/{cell.parent}/{name}"
        local = port.vector(block.stiffness, stem + "/K", shape, STIFFNESS)
        detail = json.loads(port.read(block.operator, stem + "/operator", (), "json/1", "SI"))
        require(
            (detail["parent"], detail["sequence"], detail["indices"], detail["signs"])
            == (cell.parent, seq, ids.tolist(), signs.tolist()),
            "Wrong signed scatter",
        )
        require(
            reference(detail["stored"]) == block.stiffness and reference(detail["cell"]) == cell.reference_coordinates,
            "Changed local operator binding",
        )
        for key, part in detail["arrays"].items():
            ref = reference(part)
            require(ref.role == port.prefix + stem + "/" + key, "Changed operator detail")
            store.values(ref)
        canonical = port.vector(reference(detail["raw"]), stem + "/canonical", shape, STIFFNESS)
        actual = local * signs[:, None] * signs
        require(actual.tobytes() == canonical.tobytes(), "Signed block mismatch")
    else:
        label = f"{cell.parent}/{name}"
        op, k = block.operator, block.stiffness
        unit = "1/m" if name in ("bending", "torsion") else "1"
        require(
            (op.role, op.shape, op.representation, op.unit, op.frame)
            == (
                "operator/" + label,
                (4, 24, width),
                mitc4d.FLOAT64,
                unit + "/(m,rad)",
                cell.reference_coordinates.sha256,
            ),
            "Wrong operator",
        )
        require(
            (k.role, k.shape, k.representation, k.unit, k.frame)
            == ("stiffness/" + label, shape, mitc4d.FLOAT64, "(N,N*m)/(m,rad)", "global"),
            "Wrong stiffness",
        )
        actual = store.values(k)
        rows = store.values(op)
        section = np.array(store.json(cell.reference_coordinates)["law_SI"])
        columns = BLOCKS[seq][1]
        weights = np.array([s.weight_physical for s in cell.sites if s.kind == "INTEGRATION_POINT"])
        check = np.sum(((rows @ section[columns, columns]) @ rows.swapaxes(1, 2)) * weights[:, None, None], axis=0)
        require(np.max(abs(actual - check)) <= 1e-10 * np.max(abs(actual)), "Block and strain operator disagree")
    return ids, actual


def _assemble_matrix(store, plan, blocks, plate, port):
    n = len(plan.addresses)
    shape = n, n
    parts, face, asymmetry = [], [], 0.0
    for spec, block in zip(_expected_blocks(plan, plate), blocks, strict=True):
        ids, local = _read_block(store, plan, spec, block, port)
        if plate is None:
            face.append(local)
            if len(face) < 5:
                continue
            k = np.stack(face)
            face.clear()
            asymmetry = max(asymmetry, float(np.max(abs(k - k.transpose(0, 2, 1))) / np.max(abs(k))))
            local = k[:4].sum(0) + k[4]
            local = (local + local.T) * 0.5
            i, j = np.nonzero(ids[:, None] >= ids)
        elif plate.p0:
            i, j = np.indices(local.shape).reshape(2, -1)
        else:
            i, j = np.nonzero(local)
        parts.append((ids[i], ids[j], local[i, j]))
    row, col, values = (np.concatenate(v) for v in zip(*parts, strict=True))
    triplets = [
        asdict(store.array("coo/" + label, x, unit))
        for label, x, unit in (("row", row, "index"), ("column", col, "index"), ("values", values, STIFFNESS))
    ]
    pair_order = None
    if plate is None:
        require(asymmetry <= 1e-10, "Asymmetric MITC4D blocks")
        key = col.astype(np.int64) * n + row
        order = np.argsort(key, kind="stable")
        first = np.r_[0, np.flatnonzero(np.diff(key[order])) + 1]
        reduced = np.add.reduceat(values[order], first)
        raw = sparse.csc_matrix((reduced, (row[order[first]], col[order[first]])), shape)
        h = (raw + sparse.tril(raw, -1, format="csc").T).tocsc()
        h.eliminate_zeros()
        profile = "F/G lower stable reduceat then mirror"
    else:
        if plate.p0:
            groups = defaultdict(list)
            for i, j, x in zip(row, col, values, strict=True):
                groups[int(i), int(j)].append(x)
            pairs = np.array(list(groups), dtype=np.int64)
            pair_order = store.array("P0/visit", pairs, "index")
            sums = {k: math.fsum(v) for k, v in groups.items()}
            raw = sparse.csr_matrix((list(sums.values()), pairs.T), shape)
            h = sparse.csr_matrix(([(x + sums[j, i]) * 0.5 for (i, j), x in sums.items()], pairs.T), shape)
            profile = "P0 ordered fsum including explicit zeros"
        else:
            raw = sparse.coo_matrix((values, (row, col)), shape).tocsr()
            raw.sum_duplicates()
            raw.eliminate_zeros()
            h = ((raw + raw.T) * 0.5).tocsr()
            h.eliminate_zeros()
            profile = "P2 COO/CSR C-order"
        asymmetry = float(abs(raw - raw.T).max() / abs(raw).max())
        require(asymmetry <= 1e-12, "Asymmetric HCT3 assembly")
    h.sort_indices()
    require((h - h.T).nnz == 0 and np.all(h.diagonal() > 0), "Invalid stored operator")
    stream = store.record(
        "stream",
        dict(
            profile=profile,
            triplets=triplets,
            base=0,
            asymmetry=asymmetry,
            emitted=len(values),
            unique=len(np.unique(row.astype(np.int64) * n + col)),
            explicit_zeros=int((values == 0).sum()),
            stored_nnz=h.nnz,
        ),
    )
    return stream, store.matrix("raw", raw), store.matrix("H", h), pair_order


def _plate_loads(port, plan, loads, plate):
    n = len(plan.addresses)
    supports = ("volume", "natural") if plate.p0 else ("volume",)
    channels = ("primary", "independent")
    data = {(c, s): [] for c in channels for s in supports}
    expected = ((cell, c, s) for cell in plan.cells for c in channels for s in supports)
    for (cell, c, s), load in zip(expected, loads, strict=True):
        require(
            (load.scope, load.parent, load.channel, load.support) == (plan.scope, cell.parent, c, s), "Wrong plate load"
        )
        local = port.vector(load.values, f"load/{cell.parent}/{c}/{s}", (27,), "N,Nm")
        data[c, s].append(local * np.asarray(cell.signs))
    grid = np.array([cell.indices for cell in plan.cells])
    results = []
    for c in channels:
        pieces = []
        for s in supports:
            local = np.stack(data[c, s])
            if not plate.p0 and c == "primary":
                v = np.bincount(grid.ravel(), weights=local.ravel(), minlength=n)
            else:
                v = np.zeros(n)
                np.add.at(v, grid, local)
            port.array(f"assembled/{c}/{s}", v, "N,Nm")
            pieces.append(v)
        results.append(pieces[0] + pieces[1] if plate.p0 else pieces[0])
    f8, f12 = results
    require(np.max(abs(f8 - f12)) <= 1e-12 * np.max(abs(f12)), "Independent load mismatch")
    return port.array("f8", f8, "N,Nm"), port.array("f12", f12, "N,Nm")


def _shell_loads(model, store, plan, loads):
    require_nodal_coverage(model, plan.scope, loads)
    req = model.request
    force = np.zeros(len(plan.addresses))
    actions = iter(enumerate(req.distributed_loads))
    for load in loads:
        ref = load.values
        x = store.values(ref)
        require(ref.frame == "global" and ref.representation == mitc4d.FLOAT64, "Wrong load frame")
        if isinstance(load.support, NodalSupport):
            node = load.support.node
            require(ref.role == f"force/{node}", "Wrong vertex")
            expected = [
                float(
                    sum((Fraction(req.loads[i].value) for i in load.support.rows if req.loads[i].dof == d), Fraction())
                )
                for d in ("UX", "UY", "UZ")
            ]
            require(np.array_equal(x, expected), "Incorrect nodal resultant")
            force[6 * node : 6 * node + 3] += x
        else:
            index, action = next(actions, (None, None))
            require(action is not None and action.element == load.parent, "Missing or repeated traction")
            edge = action.edge
            name = f"distributed_loads/{index}/" + ("surface" if edge is None else f"edge/{edge}")
            require(
                load.support == ref.role == name and ref.shape == (24,) and ref.unit == "N,N*m", "Traction metadata"
            )
            ids = req.elements[action.element].nodes
            points = np.array([req.nodes[i] for i in ids])
            expected = np.zeros((4, 6))
            v = np.array(action.value)
            if edge is None:
                area = np.linalg.norm(np.cross(points[1] - points[0], points[3] - points[0]))
                expected[:, :3] = area * v / 4
            else:
                end = (edge + 1) % 4
                expected[[edge, end], :3] = np.linalg.norm(points[edge] - points[end]) * v / 2
            require(np.max(abs(x - expected.ravel())) <= 1e-12 * np.max(abs(expected)), "Wrong traction resultant")
            force[list(plan.cells[action.element].indices)] += x
    require(next(actions, None) is None, "Missing traction")
    return store.array("force", force, "N,N*m"), None


def _numeric_profile():
    """Probe the operations on this process without changing its rounding mode."""
    one = np.float64(1.0)
    ulp = np.float64(2.0**-52)
    half = ulp / 2
    require(
        one + half == one
        and (one + ulp) + half == one + 2 * ulp
        and -one - half == -one
        and (-one - ulp) - half == -one - 2 * ulp,
        "Expected round-to-nearest-even",
    )
    with np.errstate(under="ignore"):
        minimum = np.float64(np.finfo(np.float64).tiny)
        tiny = minimum / 2
        require(tiny > 0 and tiny + tiny == minimum, "Gradual underflow required")
    return dict(binary64="nearest-even midpoint probes", subnormal="gradual probe", numpy=np.__version__)


def preflight_native(model):
    """Apply the private research preflight before invoking a kernel or store."""
    inspection = _inspect_experimental_model(model)
    if inspection.status is not Availability.HCT_NATIVE_CANDIDATE:
        raise ExperimentalShellError(
            inspection.status.value,
            ", ".join(inspection.affected_fields),
            f"{inspection.resolved_id.value}: {inspection.reason}",
            stage="preflight",
            other_causes=tuple(c.value for c in inspection.causes[1:]),
        )
    return inspection


def assemble(model, *, authority=None, q12=None, original=None):
    """Build a provisional native system. Final verification owns commit/abort."""
    inspection = preflight_native(model)
    if model.source_sha256 is not None:
        require(
            isinstance(original, bytes) and hashlib.sha256(original).hexdigest() == model.source_sha256,
            "Original input",
        )
    if inspection.selection.plate:
        require(authority is None and isinstance(q12, bytes), "Expected sealed Q12 bytes")
        scope = Scope(
            inspection.selection, model.semantic_sha256, dofs.KERNEL_REVISION, STORAGE, dofs.RECOVERY_REVISION
        )
        plate = geometry.certify(model)
    else:
        require(isinstance(authority, SourceAuthority) and q12 is None, "Independent source required")
        from .campaign_authority import require_campaign_input
        expected_envelope = require_campaign_input(model, authority.approved)
        envelope = authority.verify(model)
        require(_canonical(envelope) == _canonical(expected_envelope), "Campaign authority record mismatch")
        scope = authority.approved.scope
        plate = None
    store = EvidenceStore(scope)
    try:
        store.record("numeric/profile", _numeric_profile())
        store.record("request", verified_document(model))
        if original is not None:
            require(model.source_sha256 is not None, "Unbound source file")
            store.capture("original", original, (), "source-bytes", "1")
        port = rule = None
        if plate:
            port = dofs.Port(scope, store.write, store)
            rule = port.send("Q12", q12, (), "npz", "1")
            kernel = hct3.HCTKernel(port, rule)
        else:
            store.record("authority", envelope)
            kernel = mitc4d.MITC4DKernel(authority.approved, store.write, store)
        plan = kernel.plan(model)
        plan.require_model(model)
        require(plan.scope == scope, "Wrong kernel scope")
        for cell in plan.cells:
            chart = store.json(cell.reference_coordinates)
            if plate:
                require(chart["indices"] == list(cell.indices) and chart["signs"] == list(cell.signs), "Wrong map")
                store.bytes(reference(chart["frame"]))
            else:
                require(
                    store.bytes(reference(chart["source_bytes"])) == authority.approved.source_record, "Changed atlas"
                )
            for site in cell.sites:
                store.bytes(site.frame)
        constraints = kernel.constraints(model, plan)
        loads = tuple(kernel.loads(model, plan))
        f, f12 = _plate_loads(port, plan, loads, plate) if plate else _shell_loads(model, store, plan, loads)
        blocks = tuple(kernel.contributions(model, plan))
        stream, raw, h, pairs = _assemble_matrix(store, plan, blocks, plate, port)
        inventory = store.record("producer/inventory", [asdict(ref) for ref in store.staged()])
        links = _assembly_links(plan, constraints, blocks, loads, stream, raw, h, f, f12, rule, pairs, inventory)
        seal = store.record("assembly", links)
        result = Assembly(
            model, store, plan, constraints, blocks, loads, stream, raw, h, f, f12, rule, plate, pairs, inventory, seal
        )
        result.verify()
        return result
    except BaseException:
        store.abort()
        raise
