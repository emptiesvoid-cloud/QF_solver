"""Frozen hct3-ter-q8/1 construction and exact actions on represented coefficients."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from decimal import Decimal, Inexact, InvalidOperation, Overflow, Underflow, localcontext
from fractions import Fraction as Q
from functools import lru_cache

import numpy as np

from ..contracts import Contribution
from .basis import jets
from .geometry import Triangle, duffy
from .q12 import bound, contract, moments, polar

NU = 0.30
E = 70e9
ELASTIC = np.array([[1.0, NU, 0.0], [NU, 1.0, 0.0], [0.0, 0.0, (1 - NU) / 2]])
ELASTIC.flags.writeable = False


def constants(t, p0):
    ext = E * t / (1 - NU**2)
    if p0:
        return ext, E * t**3 / (12 * (1 - NU**2)), (5 / 6) * E * t / (2 * (1 + NU))
    return ext, ext * t**2 / 12, (5 / 6) * (E / (2 * (1 + NU))) * t


def samples(tri, *, weights8=None):
    basis = jets(tri)
    for k in range(3):
        vertices = tri.vertices(k)[[2, 0, 1]]
        L, Y, w = duffy(vertices, 8, weights8=weights8)
        # Bank visits (O, Xi, Xj). Jet polynomials use (Xi, Xj, O).
        local = L[:, [1, 2, 0]]
        yield Y, w, local, basis.sample(k, local)


def rigid(tri):
    R = np.zeros((27, 6))
    for i, (x, y) in enumerate(tri.xy):
        a, b = 3 * i, 9 + 3 * i
        R[a, 0] = R[a + 1, 1] = R[b, 2] = R[a + 2, 5] = 1.0
        R[a, 5] = -y
        R[a + 1, 5] = x
        R[b, 3:5] = [y, -x]
        R[b + 1, 4] = -1
        R[b + 2, 3] = 1
        nx, ny = tri.normal(i) * tri.signs[i]
        R[18 + i, 3:5] = [ny, -nx]
    return R


def planar(tri, t, D):
    X = tri.points
    inverse = np.linalg.inv(X[1:] - X[0])
    dl = np.array([[-1.0, -1.0], [1, 0], [0, 1]]) @ inverse.T
    _, points, w = duffy(X, 3)
    L = np.column_stack([1 - (points - X[0]) @ inverse @ np.ones(2), (points - X[0]) @ inverse])
    eps = np.zeros((3, 9))
    eps[0, ::3] = eps[2, 1::3] = dl[:, 0]
    eps[1, 1::3] = eps[2, ::3] = dl[:, 1]
    drill = np.zeros((len(w), 9))
    drill[:, ::3] = 0.5 * dl[:, 1]
    drill[:, 1::3] = -0.5 * dl[:, 0]
    drill[:, 2::3] = L
    membrane = w.sum() * eps.T @ ELASTIC @ eps
    drilling = 1e-4 * (1 - NU**2) * drill.T @ (w[:, None] * drill)
    raw = D * (12 / t**2 * (membrane + drilling))
    return raw, dict(points=points, weights=w, eps=eps, drill=drill, membrane=membrane, drilling=drilling)


def _max(x):
    return float(np.max(np.abs(x)))


def _guards(tri, p0, blocks, fields):
    X = tri.points
    scale = max(np.linalg.norm(X[i] - X[i - 1]) for i in range(3))
    R = rigid(tri)
    result = []
    for i, (K, n) in enumerate(zip(blocks, (6, 15))):
        if not np.isfinite(K).all() or _max(K) == 0:
            raise ArithmeticError("Invalid stiffness")
        symmetry = _max(K - K.T) / _max(K)
        if symmetry > 1e-12:
            raise ArithmeticError("Asymmetric local stiffness")
        modes = R[:9] if i == 0 else R[9:]
        residual = np.linalg.norm(K @ modes) / np.linalg.norm(K)
        if residual > 1e-10:
            raise ArithmeticError("Rigid mode leakage")
        if p0:
            if i == 0:
                J = np.zeros((6, 9))
                J[:3] = fields[0]["eps"] * scale
                J[3:] = fields[0]["drill"][0]
                J[3:, 2::3] = np.eye(3)
                J[:, ::3] *= scale
                J[:, 1::3] *= scale
            else:
                J = np.vstack(
                    [
                        q.reshape(-1, 18)
                        for h, g in zip(fields[1]["H"], fields[1]["G"])
                        for q in (h[::11] * scale, g[::11])
                    ]
                )
                J[:, [0, 3, 6]] *= scale
            sv = np.linalg.svd(J, compute_uv=False)
        else:
            d = np.tile([scale, scale, 1.0], 3) if i == 0 else np.ones(18)
            if i:
                d[[0, 3, 6]] = scale
            A = K * d[:, None] * d
            sv = np.linalg.eigvalsh((A + A.T) / 2)[::-1]
            if np.max(abs(sv[n:])) > sv[0] * 1e-11:
                raise ArithmeticError("Unexpected local null space")
        if not np.isfinite(sv).all() or np.count_nonzero(sv > sv[0] * 1e-11) != n:
            raise ArithmeticError("Incorrect HCT3 block rank")
        result.append(dict(symmetry=symmetry, rigid=float(residual), rank=n, ratio=float(sv[n - 1] / sv[0])))
    return result


@dataclass(frozen=True)
class Blocks:
    raw: tuple[np.ndarray, np.ndarray]
    data: tuple[dict, dict]
    checks: list
    gaps: dict


def _comparisons(tri, mm, blocks):
    """Report each block independently. No fit or replacement by the closed form."""
    independent = polar(tri)
    basis = jets(tri)
    if not np.array_equal(independent.B, basis.strain) or not np.array_equal(independent.rad, basis.rad):
        raise ArithmeticError("Inconsistent exact strains or edge radicals")
    A, d = contract(independent, mm, moments(independent, None, None, "closed"))
    rad = np.asarray(independent.rad, float)
    expected = np.asarray(A * Q(1, d), float) / np.sqrt(rad[:, None] * rad)
    built = np.zeros((27, 27))
    built[:9, :9], built[9:, 9:] = blocks
    groups = {
        "plane": range(9),
        "w": range(9, 18, 3),
        "p": (10, 11, 13, 14, 16, 17),
        "m": range(18, 21),
        "g": range(21, 27),
    }
    # H3 unit actions in physical columns. Retain the componentwise gaps
    # below even when the corresponding physical block vanishes identically.
    actions = []
    for j in range(27):
        norm = _max(expected[:, j])
        errors = abs(built[:, j] - expected[:, j])
        if norm == 0 or _max(errors) > 1e-10 * norm:
            raise ArithmeticError("Unit action outside the transferred identity")
        actions.append(dict(column=j, peak=int(errors.argmax()), scale=norm, absolute=_max(errors)))
    report = {"unit_actions": actions}
    for i, (name, ii) in enumerate(groups.items()):
        for other, jj in list(groups.items())[i:]:
            coords = np.ix_(ii, jj)
            diff = abs(built[coords] - expected[coords])
            peak = np.unravel_index(diff.argmax(), diff.shape)
            norm = _max(expected[coords])
            if norm and not _max(built[coords]):
                raise ArithmeticError("Lost physical coupling")
            report[name + "/" + other] = dict(
                absolute=_max(diff), norm=norm, index=[int(ii[peak[0]]), int(jj[peak[1]])]
            )
    return report


@lru_cache(maxsize=64)
def construct(tri: Triangle, t: float, p0: bool, *, weights8=None):
    if (p0 and t != 0.02) or t not in (0.002, 0.02, 0.2):
        raise ValueError("Unattested section")
    _, D, S = constants(t, p0)
    plane, meta = planar(tri, t, D)
    bending, shear, total = np.zeros((3, 18, 18))
    record = {key: [] for key in ("points", "weights", "L", "H", "G", "bending", "shear")}
    for y, w, L, (_, _, B) in samples(tri, weights8=weights8):
        H = np.ascontiguousarray(B[:, :3, 9:])
        G = np.ascontiguousarray(B[:, 3:5, 9:])
        kb = D * np.einsum("qij,qik,q->jk", H, ELASTIC @ H, w)
        ks = S * np.einsum("qij,qik,q->jk", G, G, w)
        if p0:
            total += kb + ks
        else:
            bending += kb
            shear += ks
        for key, arr in zip(record, (y, w, L, H, G, kb, ks)):
            record[key].append(arr)
    if not p0:
        total = bending + shear
    blocks = (plane, total)
    fields = (meta, {k: np.stack(v) for k, v in record.items()})
    checks = _guards(tri, p0, blocks, fields)
    gaps = _comparisons(tri, round(1000 * t), blocks)
    for a in (*blocks, *fields[0].values(), *fields[1].values()):
        a.flags.writeable = False
    return Blocks(blocks, fields, checks, gaps)


def represented_action(coefficients, u, shape, *, reverse=False):
    """Exact row actions on the supplied entries, including decimal coefficients.

    The caller of this arithmetic primitive owns the storage and its provenance.
    Entries are already in the units and ordering of the system being checked.
    """
    m, n = shape
    if n != len(u) or m <= 0 or n <= 0:
        raise ValueError("Inconsistent action shape")
    result = [Q(0)] * m
    state = [Q(v) for v in u]
    entries = reversed(coefficients) if reverse else iter(coefficients)
    for i, j, value in entries:
        if not (0 <= i < m and 0 <= j < n):
            raise ValueError("Stored index out of bounds")
        result[i] += Q(value) * state[j]
    return result


def robust_residual(entries, u, load, *, projection=None, binary64=True):
    """Exact comparison for an explicit, replayable stream. Does not assemble K."""
    shape = (len(load), len(u))
    direct = represented_action(entries, u, shape)
    other = represented_action(entries, u, shape, reverse=True)
    rhs = list(map(Q, load))
    if direct != other:
        raise ArithmeticError("Different forward and reverse actions")
    if binary64:
        with localcontext() as ctx:
            ctx.prec = 4096
            for trap in (Inexact, InvalidOperation, Overflow, Underflow):
                ctx.traps[trap] = True
            state = [Decimal.from_float(float(v)) for v in u]
            check = [Decimal(0)] * len(load)
            for i, j, value in entries:
                check[i] += Decimal.from_float(float(value)) * state[j]
            if list(map(Q, check)) != direct:
                raise ArithmeticError("Independent decimal action differs")
    if projection is not None:
        direct, rhs = projection.project(direct), projection.project(rhs)
    return bound(direct, rhs), direct, rhs


def emit(port, parent, cell, geo, blocks, which, sequence):
    """Seal the actual local matrix, reread all its coefficients and check the dual."""
    tag = ("plane_drill", "transverse")[which]
    sl = slice(0, 9) if which == 0 else slice(9, 27)
    signs = np.array(cell.signs[sl])
    if not np.array_equal(signs, geo.triangle.dual[sl]):
        raise ValueError("Mismatched signed incidence")
    raw = blocks.raw[which]
    local = raw * signs[:, None] * signs
    stem = f"element/{parent}/{tag}"
    ref = port.array(stem + "/K", local, "work-conjugate SI")
    stored = port.vector(ref, stem + "/K", raw.shape, "work-conjugate SI")
    if stored.tobytes() != local.tobytes() or (stored * signs * signs[:, None]).tobytes() != raw.tobytes():
        raise ValueError("Stored stiffness differs from the constructed block")
    arrays = {
        name: asdict(port.array(stem + "/" + name, value, {"points": "m", "weights": "m2", "L": "1"}.get(name, "SI")))
        for name, value in blocks.data[which].items()
    }
    canonical = port.array(stem + "/canonical", raw, "work-conjugate SI")
    detail = port.record(
        stem + "/operator",
        dict(
            parent=parent,
            sequence=sequence,
            signs=signs.tolist(),
            indices=cell.indices[sl],
            cell=asdict(cell.reference_coordinates),
            raw=asdict(canonical),
            stored=asdict(ref),
            arrays=arrays,
            checks=blocks.checks[which],
            closed_gaps=blocks.gaps,
            convention="canonical operators, signed local stiffness",
            category=geo.category,
        ),
    )
    return Contribution(port.scope, parent, tag, sequence, detail, ref)


@lru_cache(maxsize=24)
def local192(tri):
    """P3-BIS supplementary transverse witness, never a substitute for K or Q12.

    Uses the exact 1/80 lattice only for its four *already certified* templates.
    The integer test proves the archived 116/117 ulp bound without a float sqrt.
    """
    from .q12 import physical_net, truncate

    corners = ((0.0, 0.0), (1 / 80, 0.0), (1 / 80, 1 / 80), (0.0, 1 / 80))
    accepted = ((0, 1, 2), (0, 2, 3), (0, 1, 3), (1, 2, 3))
    if tri.xy not in {tuple(corners[i] for i in ids) for ids in accepted}:
        raise ValueError("No 192-bit witness for this template")
    x = np.array([[Q(1, 80) if v else Q(0) for v in row] for row in tri.xy], object)
    form = physical_net(x, tri.signs)
    A, d = contract(form, 2, moments(form, None, None, "closed"))
    out = np.zeros((18, 18), object)
    for i in range(9, 27):
        for j in range(i, 27):
            rad = form.rad[i] * form.rad[j]
            n = int(A[i, j])
            v = truncate(n, d, rad, bits=192)
            if Q((abs(n) << 192) ** 2, d * d * rad) > (abs(v) + Q(116, 117)) ** 2:
                raise ArithmeticError("Uncertified 192-bit coefficient")
            out[i - 9, j - 9] = out[j - 9, i - 9] = v
    out.flags.writeable = False
    return out


def transverse192(tri, u):
    """Local action on canonical transverse entries. I4 alone supplies the f8 comparison."""
    from .q12 import grid

    if len(u) != 18:
        raise ValueError("Expected 18 physical transverse entries")
    coeff = local192(tri)
    ints = [grid(x, 384) for x in u]
    direct = [sum(a * v for a, v in zip(row, ints)) for row in coeff]
    reverse = [0] * 18
    for j in range(17, -1, -1):
        for i in range(18):
            reverse[i] += coeff[i, j] * ints[j]
    if direct != reverse:
        raise ArithmeticError("Inconsistent 192-bit action")
    return [Q(v, 1 << 576) for v in direct]


def compare192(action, f8, maximum, incidence, projection_norm=1):
    if maximum < 0 or incidence < 1 or projection_norm <= 0:
        raise ValueError("Missing propagation data")
    delta = 18 * incidence * Q(maximum) * Q(projection_norm) * Q(116, 117 * (1 << 192))
    return bound(action, f8, delta)
