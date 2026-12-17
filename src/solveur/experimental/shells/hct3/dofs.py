"""Signed addresses, work-conjugate constraints and local evidence transport."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from fractions import Fraction
import hashlib
import json
from typing import Callable

import numpy as np

from ..catalog import PLATE_DOFS, DOMAIN_REVISION
from ..contracts import CellMap, ConstraintSet, KinematicPlan, OperandRef, OperandStore, Scope, Site
from ..model import Address
from .geometry import CUBIC, QUADRATIC, EDGES, forward

KERNEL_REVISION = "hct3-ter-q8/1"
RECOVERY_REVISION = "hct3-native/1"


def pack(data):
    return json.dumps(data, sort_keys=True, allow_nan=False, separators=(",", ":")).encode("utf-8")


class Port:
    """Transport only. The caller owns persistence and grants access to specific roles."""

    def __init__(self, scope: Scope, write: Callable[[OperandRef, bytes], None], store: OperandStore):
        if (
            not scope.selection.plate
            or scope.domain_revision != DOMAIN_REVISION
            or scope.kernel_revision != KERNEL_REVISION
            or scope.recovery_revision != RECOVERY_REVISION
        ):
            raise ValueError("Invalid HCT3 scope")
        self.scope = scope
        self.write = write
        self.store = store
        self.prefix = hashlib.sha256(pack(asdict(scope))).hexdigest() + "/"

    def send(self, name, raw, shape, codec, unit, frame="plate"):
        ref = OperandRef(self.prefix + name, hashlib.sha256(raw).hexdigest(), shape, codec, unit, frame)
        self.write(ref, raw)
        return ref

    def record(self, name, data, unit="SI", shape=()):
        return self.send(name, pack(data), shape, "json/1", unit)

    def array(self, name, values, unit, frame="plate"):
        arr = np.asarray(values, dtype="<f8", order="C")
        if not np.isfinite(arr).all():
            raise ArithmeticError("Non-finite operand")
        return self.send(name, arr.tobytes(), arr.shape, "<f8/C", unit, frame)

    def read(self, ref, name, shape, codec, unit, frame="plate"):
        if (ref.role, ref.shape, ref.representation, ref.unit, ref.frame) != (
            self.prefix + name,
            shape,
            codec,
            unit,
            frame,
        ):
            raise ValueError("Operand provenance or type mismatch")
        raw = b"".join(self.store.read(ref))
        if hashlib.sha256(raw).hexdigest() != ref.sha256:
            raise ValueError("Operand digest mismatch")
        return raw

    def vector(self, ref, name, shape, unit):
        raw = self.read(ref, name, shape, "<f8/C", unit)
        v = np.frombuffer(raw, dtype="<f8").reshape(shape)
        if not np.isfinite(v).all():
            raise ArithmeticError("Non-finite operand")
        return v


def addresses(req):
    edges = sorted({tuple(sorted((cell.nodes[i], cell.nodes[j]))) for cell in req.elements for i, j in EDGES})
    return tuple(Address(d, node=i) for i in range(len(req.nodes)) for d in PLATE_DOFS) + tuple(
        Address("m", edge=e) for e in edges
    )


def local_map(nodes, index):
    cols = [index[Address(d, node=i)] for group in (PLATE_DOFS[:3], PLATE_DOFS[3:6]) for i in nodes for d in group]
    cols.extend(index[Address("m", edge=tuple(sorted((nodes[i], nodes[j]))))] for i, j in EDGES)
    cols.extend(index[Address(d, node=i)] for i in nodes for d in PLATE_DOFS[6:])
    return tuple(cols)


def make_plan(model, plate, port):
    req = model.request
    keys = addresses(req)
    index = {k: i for i, k in enumerate(keys)}
    frame = port.record(
        "source-frame",
        dict(
            origin=req.geometry.origin,
            axes=req.geometry.axes,
            local=plate.xy,
            supplied=req.nodes,
            returned=forward(req.geometry, plate.xy).tolist(),
            lattice=plate.lattice,
        ),
    )
    cells = []
    for parent, (elem, geo) in enumerate(zip(req.elements, plate.cells, strict=True)):
        tri = geo.triangle
        ids = local_map(elem.nodes, index)
        signs = tuple(map(int, tri.dual))
        ref = port.record(
            f"cell/{parent}",
            dict(
                template=tri.xy,
                origin=geo.offset,
                category=geo.category,
                indices=ids,
                signs=signs,
                vertices=elem.nodes,
                frame=asdict(frame),
                boundary=geo.boundary,
            ),
        )
        sites = []
        # A centroid has three one-sided curvatures. Never average those traces.
        for k in range(3):
            for kind, L in (
                ("EDGE_TRACE", (0.5, 0.5, 0.0)),
                ("ELEMENT_CENTER", (0.0, 0.0, 1.0)),
                ("ELEMENT_CORNER", (1.0, 0.0, 0.0)),
                ("ELEMENT_CORNER", (0.0, 1.0, 0.0)),
            ):
                xy = np.asarray(L) @ tri.vertices(k) + geo.offset
                point = tuple(map(float, forward(req.geometry, xy)))
                sites.append(Site(parent, kind, len(sites), (float(k), *L), point, frame, face=f"piece-{k}"))
        cells.append(CellMap(parent, ids, signs, ref, tuple(sites)))
    # Unit scales in SI are metadata, separate from local rank scaling and solver scaling.
    plan = KinematicPlan(port.scope, keys, (1.0,) * len(keys), tuple(cells))
    plan.require_model(model)
    return plan


def check_plan(model, plan, port):
    plan.require_model(model)
    if plan.scope != port.scope or addresses(model.request) != plan.addresses:
        raise ValueError("Wrong scope or global address order")
    if plan.scales != (1.0,) * len(plan.addresses):
        raise ValueError("Unexpected kinematic scales")


@dataclass(frozen=True)
class Affine:
    """x_i = lift_i + sum(T_ij*y_j). Rows of C have identity pivot columns."""

    pivots: tuple[int, ...]
    free: tuple[int, ...]
    lift: tuple[float, ...]
    rows: tuple[tuple[tuple[int, float], ...], ...]
    equations: tuple[tuple[tuple[int, float], ...], ...]

    @classmethod
    def from_rows(cls, n, prescriptions):
        piv = tuple(sorted(prescriptions))
        free = tuple(i for i in range(n) if i not in prescriptions)
        position = {k: i for i, k in enumerate(free)}
        if not free or any(i < 0 or i >= n for i in piv):
            raise ValueError("Invalid pivot set")
        lift = [0.0] * n
        rows = []
        equations = []
        for i in range(n):
            if i in position:
                rows.append(((position[i], 1.0),))
                continue
            value, terms = prescriptions[i]
            if any(k not in position for k in terms) or not np.isfinite([value, *terms.values()]).all():
                raise ValueError("Dependent pivot or invalid coefficient")
            lift[i] = value
            rows.append(tuple((position[k], v) for k, v in terms.items()))
            equations.append(((i, 1.0), *((k, -v) for k, v in terms.items())))
        return cls(piv, free, tuple(lift), tuple(rows), tuple(equations))

    def project(self, vector):
        if len(vector) != len(self.rows):
            raise ValueError("Wrong physical vector length")
        out = [0] * len(self.free)
        for q, row in zip(vector, self.rows):
            for k, v in row:
                out[k] += q * Fraction(v)
        return out

    def reactions(self, residual):
        if len(residual) != len(self.rows):
            raise ValueError("Wrong reaction vector length")
        r = [0] * len(self.rows)
        for p, row in zip(self.pivots, self.equations):
            for i, v in row:
                r[i] += Fraction(v) * residual[p]
        return r

    @property
    def projection_norm(self):
        return max(_column_sums(self.rows, len(self.free)))


def _column_sums(rows, n):
    sums = [Fraction() for _ in range(n)]
    for row in rows:
        for i, v in row:
            sums[i] += abs(Fraction(v))
    return sums


def prescribed(plate, keys):
    """Essential supports defined by the certified lattice, never by file name."""
    index = {key: i for i, key in enumerate(keys)}
    nodes = {ij: i for i, ij in enumerate(plate.lattice)}

    def at(i, j, d):
        return index[Address(d, node=nodes[i, j])]

    end = plate.nx
    rows = {at(0, 0, "UX"): (0.0, {}), at(0, 0, "UY"): (0.0, {}), at(end, 0, "UY"): (0.0, {})}
    if plate.law == QUADRATIC:
        rows[at(end, 0, "UY")] = (-0.2 * 1e-4, {})
        for i, j in ((0, 0), (end, 0), (0, plate.ny)):
            x, y = plate.xy[nodes[i, j]]
            rows[at(i, j, "w")] = (1e-4 * (x * x + 0.4 * x * y - 0.7 * y * y), {})
    elif plate.law == CUBIC:
        for j in range(plate.ny + 1):
            for d in ("w", "py", "gy"):
                rows[at(0, j, d)] = (0.0, {})
            rows[at(0, j, "px")] = (0.0, {at(0, j, "gx"): 1.0})
            if j:
                a, b = nodes[0, j - 1], nodes[0, j]
                coeff = -0.5 if a < b else 0.5
                pivot = index[Address("m", edge=tuple(sorted((a, b))))]
                rows[pivot] = (0.0, {at(0, j - 1, "gx"): coeff, at(0, j, "gx"): coeff})
    else:
        for i, j in plate.lattice:
            if i in (0, end):
                for d in ("w", "py", "gy"):
                    rows[at(i, j, d)] = (0.0, {})
            if j in (0, plate.ny):
                for d in ("w", "px", "gx"):
                    rows[at(i, j, d)] = (0.0, {})
    return rows


def _normalized(terms, value):
    lead = Fraction(terms[min(terms)])
    return tuple((i, Fraction(a) / lead) for i, a in sorted(terms.items())), Fraction(value) / lead


def constraints(req, plate, keys):
    idx = {a: i for i, a in enumerate(keys)}
    actual = [_normalized({idx[Address(d, node=r.node)]: 1}, 0) for r in req.fixed_dofs for d in r.dofs]
    actual.extend(_normalized({idx[a]: v for a, v in eq.terms}, eq.value) for eq in req.trace_constraints)
    result = Affine.from_rows(len(keys), prescribed(plate, keys))
    expected = {_normalized(dict(row), result.lift[p]) for p, row in zip(result.pivots, result.equations)}
    if len(actual) != len(expected) or set(actual) != expected:
        raise ValueError("Essential traces differ from the documented physical support")
    return result


def check_free_order(plate, strategy):
    """The alternative applies only to the geometric pressure route."""
    if strategy not in (None, "geometric_reverse_v1"):
        raise ValueError("Unsupported HCT3 free-DOF ordering")
    if strategy is not None and plate.p0:
        raise ValueError("Geometric free-DOF ordering requires the pressure route")


def permutation(plan, plate, affine, strategy=None):
    check_free_order(plate, strategy)
    if plate.p0:
        graph = {i: set() for i in range(len(affine.free))}
        for cell in plan.cells:
            for block in (cell.indices[:9], cell.indices[9:]):
                group = {k for i in block for k, _ in affine.rows[i]}
                for i in group:
                    graph[i].update(group - {i})
        ordered = []
        while graph:
            pivot = min(graph, key=lambda i: (len(graph[i]), i))
            front = graph.pop(pivot)
            ordered.append(pivot)
            for i in sorted(front):
                graph[i].update(front)
                graph[i].difference_update((pivot, i))
        return ordered
    lat = plate.lattice
    xy = [
        tuple(2 * x for x in lat[a.node])
        if a.node is not None
        else tuple(x + y for x, y in zip(lat[a.edge[0]], lat[a.edge[1]]))
        for a in plan.addresses
    ]

    def split(q):
        if len(q) < 96:
            return q[::-1] if strategy else q
        axes = list(zip(*(xy[affine.free[i]] for i in q)))
        axis = max(axes, key=lambda a: max(a) - min(a))
        if max(axis) - min(axis) < 4:
            return q[::-1] if strategy else q
        mid = 2 * round((min(axis) + max(axis)) / 4)
        if strategy:
            return (
                split([j for j, x in zip(q, axis) if x > mid])
                + split([j for j, x in zip(q, axis) if x < mid])
                + split([j for j, x in zip(q, axis) if x == mid])
            )
        return (
            split([j for j, x in zip(q, axis) if x < mid])
            + split([j for j, x in zip(q, axis) if x > mid])
            + split([j for j, x in zip(q, axis) if x == mid])
        )

    return [
        j
        for group in (True, False)
        for j in split([i for i, k in enumerate(affine.free) if (plan.addresses[k].dof in PLATE_DOFS[:3]) == group])
    ]


def constraint_set(plan, plate, affine, port, strategy=None):
    order = permutation(plan, plate, affine, strategy)
    if sorted(order) != list(range(len(affine.free))):
        raise ValueError("Invalid free permutation")
    boundary = []
    for i, cell in enumerate(plate.cells):
        for k, on_edge in enumerate(cell.boundary):
            if not on_edge:
                continue
            u, v = EDGES[k]
            blocked = plate.law == CUBIC and all(cell.triangle.xy[j][0] == 0 for j in (u, v))
            boundary.append((i, k, "excluded" if blocked else ("natural" if plate.p0 else "Mnn")))
    return ConstraintSet(
        plan.scope,
        port.record("C", affine.equations),
        port.record("prescribed", [(i, affine.lift[i]) for i in affine.pivots]),
        port.array("u0", affine.lift, "m,1"),
        port.record("T", dict(free=affine.free, rows=affine.rows)),
        port.record("permutation/free", order, "index"),
        port.record("dual", dict(pivots=affine.pivots, rows=affine.equations, operator="C.T")),
        (port.record("boundary", boundary),),
    )
