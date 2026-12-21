"""Direct native recovery by parent and subtriangle, with no cross-edge smoothing."""

from __future__ import annotations

from decimal import Decimal, localcontext
from fractions import Fraction
from functools import lru_cache

import numpy as np

from ..contracts import NativeField, Site
from .basis import CORNERS, CENTER, MONOMIALS, jets
from .dofs import check_plan
from .geometry import forward
from .operators import constants, ELASTIC

UNITS = {
    "U": "m",
    "RZ": "rad",
    "w": "m",
    "p": "1",
    "g": "1",
    "v": "rad",
    "RX_RY": "rad",
    "eps": "1",
    "chi": "1/m",
    "spin": "rad",
    "N": "N/m",
    "M": "N",
    "Q": "N/m",
    "energy_density": "J/m2",
}


def _decimal(value):
    return Decimal(value.numerator) / Decimal(value.denominator)


@lru_cache(maxsize=1024)
def _root(value, precision):
    with localcontext() as context:
        context.prec = precision
        return _decimal(value).sqrt()


def _action(coefficients, values, roots):
    """Evaluate exact rational terms before rounding the represented result."""
    rational = sum((c * v for c, v, r in zip(coefficients, values, roots) if r is None), Fraction())
    edges = [(c * v, r) for c, v, r in zip(coefficients, values, roots) if r is not None and c and v]
    if not edges:
        return float(rational)
    # Bound each intermediate in powers of two, then retain enough decimal
    # digits to resolve below binary64's least subnormal. This adapts to both
    # data magnitudes and geometric conditioning, without clipping any term.
    def upper_exponent(value):
        return abs(value.numerator).bit_length() - value.denominator.bit_length() + 1
    magnitude = max([0, upper_exponent(rational)] + [
        upper_exponent(term) - ((rad.numerator.bit_length() - rad.denominator.bit_length() - 1) // 2)
        for term, rad in edges
    ])
    precision = ((magnitude + 1100) * 302 + 999) // 1000 + 20
    with localcontext() as context:
        context.prec = precision
        return float(_decimal(rational) + sum((_decimal(a) / _root(r, precision) for a, r in edges), Decimal(0)))


@lru_cache(maxsize=128)
def _prepare_recovery(tri, k, state):
    """Contract exact coefficients once for a triangle, piece and represented state."""
    shape = jets(tri)
    values = tuple(Fraction(x) for x in state)

    def contract(row, offset):
        # Keep each edge radical separate, exactly as in _action. All other
        # products and their sums are rational and can be associated exactly.
        rational = sum((c * values[i + offset] for i, c in enumerate(row)
                        if i + offset not in (18, 19, 20) and c and values[i + offset]), Fraction())
        edge = tuple(row[18 + j - offset] * values[18 + j] for j in range(3))
        return (rational, *edge)

    polynomial = tuple(contract(shape.polynomial[k, i], 9) for i in range(10))
    strain = tuple(tuple(contract(shape.strain[k, i, j], 0) for i in range(3)) for j in range(9))
    return values, shape.inverse, tuple(shape.rad[18:21]), polynomial, strain


def _represented_kinematics(tri, k, L, state):
    """Apply the existing exact HCT polynomial and strain data at represented sites."""
    values, inverse, roots, polynomial, strain_coeff = _prepare_recovery(
        tri, k, tuple(float(x) for x in state)
    )
    unit = (Fraction(1),) * 4
    grouped_roots = (None, *roots)

    def apply(group):
        return _action(group, unit, grouped_roots)

    def polynomial_terms(terms):
        return tuple(sum((v * polynomial[i][g] for i, v in enumerate(terms) if v and polynomial[i][g]),
                         Fraction()) for g in range(4))

    displacement, transverse, slopes, strain = [], [], [], []
    for location in L:
        bary = tuple(Fraction(float(x)) for x in location)
        total = sum(bary)
        bary = tuple(x / total for x in bary)
        x, y = (bary[0] * CORNERS[k] + bary[1] * CORNERS[(k + 1) % 3] + bary[2] * CENTER)
        powers = tuple(x**i * y**j for i, j in MONOMIALS)
        dx = tuple(i * x**(i-1) * y**j if i else Fraction() for i, j in MONOMIALS)
        dy = tuple(j * x**i * y**(j-1) if j else Fraction() for i, j in MONOMIALS)
        wrow, first, second = map(polynomial_terms, (powers, dx, dy))
        prow = [tuple(first[i] * inverse[0, j] + second[i] * inverse[1, j]
                      for i in range(4)) for j in range(2)]
        macro = [bary[2] / 3] * 3
        macro[k] += bary[0]
        macro[(k + 1) % 3] += bary[1]
        displacement.append([float(sum((macro[i] * values[3*i+j] for i in range(3)), Fraction()))
                             for j in range(3)])
        transverse.append(apply(wrow))
        slopes.append([apply(row) for row in prow])
        strain.append([apply(tuple(sum((bary[i] * strain_coeff[j][i][g] for i in range(3)), Fraction())
                                   for g in range(4))) for j in range(9)])
    return (np.asarray(displacement, float).reshape(-1, 3), np.asarray(transverse, float),
            np.asarray(slopes, float).reshape(-1, 2), np.asarray(strain, float).reshape(-1, 9))


def fields(tri, t, p0, state, k, L):
    """The input is gathered in canonical order, including canonical normal means."""
    state = np.asarray(state, float)
    if state.shape != (27,) or not np.isfinite(state).all():
        raise ValueError("Invalid local displacement")
    L = np.asarray(L, float)
    if L.ndim != 2 or L.shape[1] != 3 or np.any(L < 0) or np.any(abs(L.sum(axis=1) - 1) > 1e-14):
        raise ValueError("Invalid trace site")
    if k not in range(3) or not np.isfinite(L).all():
        raise ValueError("Invalid piece coordinates")
    ext, D, S = constants(t, p0)
    planar, transverse, slopes, all_strains = _represented_kinematics(tri, k, L, state)
    strains = all_strains[:, 3:]
    g, eps, spin = strains[:, :2], strains[:, 2:5], strains[:, 5]
    chi = all_strains[:, :3]
    v = g - slopes
    N = ext * (eps @ ELASTIC)
    M = D * (chi @ ELASTIC)
    Q = S * g
    energy = 0.5 * ((eps * N).sum(axis=1) + (chi * M).sum(axis=1) + (g * Q).sum(axis=1) + 1e-4 * 70e9 * t * spin**2)
    return dict(
        U=planar[:, :2],
        RZ=planar[:, 2],
        w=transverse,
        p=slopes,
        g=g,
        v=v,
        RX_RY=np.column_stack((-v[:, 1], v[:, 0])),
        eps=eps,
        chi=chi,
        spin=spin,
        N=N,
        M=M,
        Q=Q,
        energy_density=energy,
    )


def physical_site(model, plan, plate, parent, index, k, L, kind="PHYSICAL_POINT", weights=(None, None)):
    """Create one side of a site. At a knot callers retain every incident piece."""
    if type(k) is not int or k not in range(3) or type(parent) is not int or not 0 <= parent < len(plan.cells):
        raise ValueError("Unknown plate site")
    if len(L) != 3 or min(L) < 0 or not np.isfinite(L).all() or abs(sum(L) - 1) > 1e-14:
        raise ValueError("Invalid barycentric coordinates")
    if (
        type(index) is not int
        or index < 0
        or kind not in ("INTEGRATION_POINT", "PHYSICAL_POINT", "EDGE_TRACE", "ELEMENT_CENTER", "ELEMENT_CORNER")
    ):
        raise ValueError("Invalid site identity")
    if kind == "INTEGRATION_POINT":
        if any(v is None or not np.isfinite(v) or v <= 0 for v in weights):
            raise ValueError("Integration site requires both weights")
    elif weights != (None, None):
        raise ValueError("Only a quadrature point has weights")
    if (
        (kind == "EDGE_TRACE" and L[2] != 0)
        or (kind == "ELEMENT_CENTER" and L[2] != 1)
        or (kind == "ELEMENT_CORNER" and max(L[:2]) != 1)
    ):
        raise ValueError("Wrong trace location")
    cell = plate.cells[parent]
    xy = np.asarray(L) @ cell.triangle.vertices(k) + cell.offset
    position = tuple(map(float, forward(model.request.geometry, xy)))
    frame = plan.cells[parent].sites[0].frame
    return Site(
        parent,
        kind,
        index,
        (float(k), *map(float, L)),
        position,
        frame,
        face=f"piece-{k}",
        weight_reference=weights[0],
        weight_physical=weights[1],
    )


class Recovery:
    def __init__(self, port, plate):
        self.port = port
        self.plate = plate

    def sample(self, model, plan, lifted_solution, sites):
        check_plan(model, plan, self.port)
        state = self.port.vector(lifted_solution, "lifted", (len(plan.addresses),), "m,1")
        seen = set()
        for site in sites:
            k, *L = site.natural
            key = (site.parent, site.kind, site.index)
            if key in seen or site != physical_site(
                model,
                plan,
                self.plate,
                site.parent,
                site.index,
                int(k),
                L,
                site.kind,
                (site.weight_reference, site.weight_physical),
            ):
                raise ValueError("Duplicate or displaced trace")
            seen.add(key)
            cell = plan.cells[site.parent]
            tri = self.plate.cells[site.parent].triangle
            values = fields(tri, model.request.material.t, self.plate.p0, state[list(cell.indices)], int(k), [L])
            for name, array in values.items():
                ref = self.port.array(f"native/{site.parent}/{site.kind}/{site.index}/{name}", array[0], UNITS[name])
                yield NativeField(
                    plan.scope, name, site, ref, None, site.kind in ("ELEMENT_CORNER", "INTEGRATION_POINT")
                )
