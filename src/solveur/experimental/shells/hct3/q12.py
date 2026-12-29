"""Independent physical polar construction, quadrature and certified virtual action.

No primary basis, stiffness, primary load or assembled residual enters this module.
All integer coefficients apply to canonical, unsigned gathers.
"""

from __future__ import annotations

from dataclasses import dataclass, asdict
from fractions import Fraction as Q
from functools import lru_cache
import hashlib
import io
import itertools
import math

import numpy as np

from ..contracts import CheckEvidence, OperandRef
from .dofs import check_plan, constraints
from .geometry import Triangle, certify

RULE_SHA = "7bce5ac7bb3b0c0d2b4ff77059070c9714d6234419ce6b901f19ae31ba246c4e"
L_SHA = "b81ea1439de14ed2175c4c92ded31383bd6418443b3f8c01fbbb0929aeb55cec"
W_SHA = "b41cbfc3b5e394147a79ef7e27387c03dec4fcacdec8fcbb7957c755024de007"
LIMIT = Q(1, 100000000)
HISTORICAL = Q.from_float(1e-8)
AC80_MARGIN = Q("4.33179297051e-12")  # warning only, rounded upward
ZERO = Q(0)


def digest(x):
    return hashlib.sha256(x).hexdigest()


def exact(arr):
    return np.array([Q(i) if isinstance(i, Q) else Q(float(i)) for i in arr.flat], object).reshape(arr.shape)


def validate_rule(L, w):
    for arr, shape, expected in ((L, (144, 3), L_SHA), (w, (144,), W_SHA)):
        if (
            arr.dtype.str != "<f8"
            or not arr.flags.c_contiguous
            or arr.shape != shape
            or not np.all(arr > 0)
            or digest(arr.tobytes()) != expected
        ):
            raise ValueError("Invalid sealed Q12 table")


@dataclass(frozen=True)
class Rule:
    L: np.ndarray
    weights: np.ndarray

    @classmethod
    def load(cls, data: bytes):
        if digest(data) != RULE_SHA:
            raise ValueError("Invalid Q12 resource")
        with np.load(io.BytesIO(data), allow_pickle=False) as archive:
            L, w = archive["L"], archive["w"]
        validate_rule(L, w)
        L.flags.writeable = w.flags.writeable = False
        return cls(L, w)

    def mapped(self, tri: Triangle):
        validate_rule(self.L, self.weights)
        X = tri.points
        vertices = []
        for i in range(3):
            corners = np.vstack((np.eye(3)[i], np.eye(3)[(i + 1) % 3], np.ones(3) / 3))
            vertices.append(corners @ X)
        points = np.array([self.L @ v for v in vertices])
        weights = np.array([self.weights * np.linalg.det(v[1:] - v[0]) for v in vertices])
        area = float(polar(tri).determinant / 6)
        if (
            not np.isfinite(points).all()
            or not np.isfinite(weights).all()
            or not np.all(weights > 0)
            or not area > 0
            or any(abs(sum(v) / area - 1) >= 1e-13 for v in weights)
        ):
            raise ArithmeticError("Invalid physical Q12 weights")
        return points, weights


def _grad(X):
    (a, b), (c, d) = X[1:] - X[0]
    det = a * d - b * c
    if not det:
        raise ValueError("Invalid polar orientation")
    return np.array([[b - d, c - a], [d, -c], [-b, a]], object) / det, det


@dataclass(frozen=True)
class Polar:
    B: np.ndarray
    rad: np.ndarray
    nets: np.ndarray
    gradients: np.ndarray
    determinant: Q

    def sample(self, k, L):
        """Bernstein value and slope by differentiation in the physical subtriangle."""
        net = np.asarray(self.nets[k], float) / np.sqrt(np.asarray(self.rad[9:21], float))
        grad = np.asarray(self.gradients[k], float)
        w = np.einsum("qi,qj,qk,ijkd->qd", L, L, L, net)
        p = 3 * np.einsum("ia,qj,qk,ijkd->qad", grad, L, L, net)
        B = np.asarray(self.B[k], float) / np.sqrt(np.asarray(self.rad, float))
        return w, p, np.einsum("qi,ijk->qjk", L, B)


@lru_cache(maxsize=128)
def polar(triangle: Triangle):
    return physical_net(exact(triangle.points), triangle.signs)


def physical_net(x, signs):
    """Exact oriented identity checks. Input admission requires a positive Triangle."""
    grad, det = _grad(x)
    vertices = np.vstack((x, x.sum(axis=0) / 3))
    rad: np.ndarray = np.full(27, Q(1), object)
    w: np.ndarray = np.full((3, 12), ZERO, object)
    for i in range(3):
        w[i, 3 * i] = Q(1)
    net: dict[tuple[int, ...], np.ndarray] = {}

    def point(*ids):
        return net[tuple(sorted(ids))]

    for i in range(3):
        for j in range(4):
            q = w[i].copy()
            q[3 * i + 1 : 3 * i + 3] = (vertices[j] - x[i]) / 3
            net[tuple(sorted((i, i, j)))] = q
    for i, sign in enumerate(signs):
        j = (i + 1) % 3
        d = x[j] - x[i]
        rad[18 + i] = d @ d
        target = (((vertices[3] - x[i]) @ d) / (d @ d)) * (w[j] - w[i])
        target[9 + i] = sign * det / 3
        net[tuple(sorted((i, j, 3)))] = (
            target + point(i, i, i) + point(i, i, j) + point(i, j, j) - point(i, i, 3) - point(j, j, 3)
        )
    for i in range(3):
        net[i, 3, 3] = sum(point(i, j, 3) for j in range(3)) / 3
    net[3, 3, 3] = sum(point(i, 3, 3) for i in range(3)) / 3
    B: np.ndarray = np.full((3, 3, 9, 27), ZERO, object)
    nets = []
    gradients = []
    for k in range(3):
        ids = [k, (k + 1) % 3, 3]
        g, subdet = _grad(vertices[ids])
        if 3 * subdet != det:
            raise ArithmeticError("Invalid subtriangle area")
        controls = np.array([point(*p) for p in itertools.product(ids, repeat=3)], object).reshape(3, 3, 3, 12)
        nets.append(controls)
        gradients.append(g)
        for t, vertex in enumerate(ids):
            op = B[k, t]
            for i, (dx, dy) in enumerate(grad):
                N = Q(1, 3) if vertex == 3 else Q(vertex == i)
                m = 3 * i
                v = 21 + 2 * i
                op[5, m] = op[7, m + 1] = op[0, v] = op[2, v + 1] = dx
                op[6, m + 1] = op[7, m] = op[1, v + 1] = op[2, v] = dy
                op[8, m : m + 3] = (dy / 2, -dx / 2, N)
                op[3, v] = op[4, v + 1] = N
            for row, (i, j) in enumerate(((0, 0), (1, 1), (0, 1))):
                op[row, 9:21] = (-6 if row < 2 else -12) * (
                    np.outer(g[:, i], g[:, j]).ravel() @ controls[t].reshape(9, 12)
                )
    nets, gradients = np.array(nets), np.array(gradients)
    for array in (nets, gradients, B, rad):
        array.flags.writeable = False
    return Polar(B, rad, nets, gradients, det)


def law(mm):
    if mm not in (2, 20, 200):
        raise ValueError("Outside documented section")
    E, nu, t = 70_000_000_000, Q(3, 10), Q(mm, 1000)
    ext = E * t / (1 - nu**2)
    C: np.ndarray = np.full((9, 9), ZERO, object)
    for i, scale in ((0, ext * t * t / 12), (5, ext)):
        C[i : i + 3, i : i + 3] = np.array([[1, nu, 0], [nu, 1, 0], [0, 0, (1 - nu) / 2]], object) * scale
    C[3, 3] = C[4, 4] = Q(5, 12) * E * t / (1 + nu)
    C[8, 8] = E * t / 10000
    return C


def integers(table):
    denominator = math.lcm(*(x.denominator for x in table.flat))
    return np.array([int(x * denominator) for x in table.flat], object).reshape(table.shape), denominator


def truncate(n, d, rad, bits=224):
    """Truncate n/(d sqrt(rad)) toward zero. Keep both integer inequalities."""
    if d <= 0 or rad <= 0:
        raise ValueError("Invalid coefficient")
    a = (abs(int(n)) << bits) ** 2 * rad.denominator
    b = int(d) ** 2 * rad.numerator
    v = math.isqrt(a // b)
    if not v * v * b <= a < (v + 1) ** 2 * b:
        raise ArithmeticError("Uncertified root")
    return -v if n < 0 else v


def moments(form, rule, physical, variant):
    if variant == "closed":
        return np.tile((np.eye(3, dtype=int).astype(object) + 1) * (abs(form.determinant) / 72), (3, 1, 1))
    L = rule.L
    if variant == "split":
        L = np.column_stack([L, np.ones(len(L))])
    elif variant != "q12":
        raise ValueError("Unknown moment diagnostic")
    nodes, dl = integers(exact(L))
    w, dw = integers(exact(physical))
    return ((nodes.T * w[:, None, :]) @ nodes) * Q(1, dl**2 * dw)


def contract(form, mm, G) -> tuple[np.ndarray, int]:
    """Exact common-denominator contraction. Diagnostics cannot replace the Q12 action."""
    B = form.B
    if G.shape == (3, 4, 4):
        B = np.concatenate((B, np.full((3, 1, 9, 27), ZERO, object)), axis=1)
        for r, c in ((slice(0, 3), slice(21, 27)), (slice(5, 8), slice(0, 9)), (8, [0, 1, 3, 4, 6, 7])):
            B[:, 3, r, c] = B[:, 0, r, c]
            B[:, :3, r, c] = ZERO
    elif G.shape != (3, 3, 3):
        raise ValueError("Invalid moments")
    b, db = integers(B)
    g, dg = integers(G)
    C, dc = integers(law(mm))
    A: np.ndarray = np.zeros((27, 27), object)
    for k in range(3):
        stress = (C @ b[k]).reshape(-1, 27)
        A += (g[k] @ b[k].reshape(len(g[k]), -1)).reshape(-1, 27).T @ stress
    if not np.array_equal(A, A.T):
        raise ArithmeticError("Inconsistent polar contraction")
    return A, db**2 * dg * dc


def encode(A, d, rad):
    matrix: np.ndarray = np.zeros((27, 27), object)
    for i, j in zip(*np.nonzero(np.triu(A))):
        matrix[i, j] = matrix[j, i] = truncate(A[i, j], d, rad[i] * rad[j])
    return matrix


def grid(x, bits):
    num, den = float(x).as_integer_ratio()
    n, rem = divmod(num << bits, den)
    if rem:
        raise ArithmeticError("Insufficient exact binary grid")
    return n


def action(matrix, u):
    if matrix.shape != (27, 27) or len(u) != 27:
        raise ValueError("Expected 27 external columns")
    coeff = [grid(x, 384) for x in u]
    direct = [sum(int(v) * x for v, x in zip(row, coeff)) for row in matrix]
    reverse = [0] * 27
    for j in reversed(range(27)):
        x = grid(u[j], 400)
        for i, v in enumerate(matrix[:, j]):
            reverse[i] += int(v) * x
    if reverse != [v << 16 for v in direct]:
        raise ArithmeticError("Reverse virtual action mismatch")
    return direct


@dataclass(frozen=True)
class Bounds:
    N: Q
    A: Q
    F: Q
    peaks: tuple[tuple[int, ...], ...]
    lower: Q | None
    upper: Q | None
    status: str

    def record(self):
        return dict(
            norms=[str(self.N), str(self.A), str(self.F)],
            peaks=self.peaks,
            lower=str(self.lower),
            upper=str(self.upper),
            status=self.status,
        )


def bound(left, right, delta=ZERO):
    if len(left) != len(right) or not len(left) or delta < 0:
        raise ValueError("Inconsistent action or uncertainty")
    a, b = list(map(Q, left)), list(map(Q, right))
    vectors = ([x - y for x, y in zip(a, b)], a, b)
    N, A, F = norms = tuple(max(map(abs, v)) for v in vectors)
    peaks = tuple(tuple(i for i, x in enumerate(v) if abs(x) == n) for v, n in zip(vectors, norms))
    lo = hi = None
    status = "INCONCLUSIVE"
    if max(A - delta, F) > 0:
        lo = max(ZERO, N - delta) / max(A + delta, F)
        hi = (N + delta) / max(A - delta, F)
        status = "PASS" if hi <= LIMIT else "FAIL" if lo > HISTORICAL else "INCONCLUSIVE"
    return Bounds(N, A, F, peaks, lo, hi, status)


def certify_action(affine, integer_action, f12, incidence, u):
    """Physical actions first. The dyadic half on CL3 needs one additional bit."""
    if incidence < 1 or len(integer_action) != len(u) or len(u) != len(f12):
        raise ValueError("Invalid action dimensions")
    left = affine.project(integer_action)
    right = affine.project([grid(x, 608) for x in f12])
    if any((Q(v) * 2).denominator != 1 for v in itertools.chain(left, right)):
        raise ArithmeticError("Projection exceeds the dyadic grid")
    delta = affine.projection_norm * 27 * incidence * max(abs(grid(x, 384)) for x in u)
    scale = 1 << 608
    return bound([Q(x, scale) for x in left], [Q(y, scale) for y in right], Q(delta, scale))


class IndependentAction:
    """Consume only I4's independently bound solution, f12 and I6's sealed rule."""

    def __init__(self, port, solution: OperandRef, external: OperandRef):
        self.port = port
        self.expected = (solution, external)

    def evaluate(self, model, plan, lifted_solution, independent_load, rule):
        port = self.port
        check_plan(model, plan, port)
        if self.expected != (lifted_solution, independent_load):
            raise ValueError("Not the authorised lifted solution and independent load")
        resource = Rule.load(port.read(rule, "Q12", (), "npz", "1"))
        n = len(plan.addresses)
        u = port.vector(lifted_solution, "lifted", (n,), "m,1")
        f = port.vector(independent_load, "f12", (n,), "N,Nm")
        plate = certify(model)
        affine = constraints(model.request, plate, plan.addresses)
        mm = round(model.request.material.t * 1000)
        cache: dict[Triangle, dict[str, np.ndarray]] = {}
        count = [0] * n
        vectors = {name: [0] * n for name in ("q12", "closed", "split")}
        proofs = []
        for geo, cell in zip(plate.cells, plan.cells, strict=True):
            tri = geo.triangle
            if tri not in cache:
                form = polar(tri)
                pts, W = resource.mapped(tri)
                seq = len(cache)
                refs = [port.array(f"virtual/{seq}/points", pts, "m"), port.array(f"virtual/{seq}/W", W, "m2")]
                proofs.append(dict(template=tri.xy, signs=tri.signs, refs=[asdict(x) for x in refs]))
                cache[tri] = {
                    name: encode(*contract(form, mm, moments(form, resource, W, name)), form.rad) for name in vectors
                }
            ids = cell.indices
            for j in ids:
                count[j] += 1
            for name, matrix in cache[tri].items():
                local = action(matrix, u[list(ids)])
                for j, q in zip(ids, local):
                    vectors[name][j] += q
        bounds = {name: certify_action(affine, v, f, max(count), u) for name, v in vectors.items()}
        result = bounds["q12"]
        evidence = port.record(
            "virtual/proof",
            dict(
                weights=proofs,
                incidence=max(count),
                exponent=608,
                actions={k: [hex(x) for x in v] for k, v in vectors.items()},
                readings={k: v.record() for k, v in bounds.items()},
                free=affine.free,
            ),
        )
        warnings: tuple[str, ...] = ()
        if result.upper is not None and 0 <= LIMIT - result.upper <= AC80_MARGIN:
            warnings += ("AC80_MARGIN_REVIEW",)
        decision = result.status
        if any(v.status != decision for v in bounds.values()):
            warnings += ("MOMENT_DIAGNOSTIC_DISAGREEMENT",)
            if decision == "PASS":
                decision = "INCONCLUSIVE"
        return CheckEvidence(
            plan.scope,
            "independent_Q12",
            (lifted_solution, independent_load, rule, evidence),
            decision,
            result.lower,
            result.upper,
            LIMIT,
            plan.addresses[affine.free[result.peaks[0][0]]],
            warnings,
        )
