"""Direct native recovery by parent and subtriangle, with no cross-edge smoothing."""

from __future__ import annotations

import numpy as np

from ..contracts import NativeField, Site
from .basis import jets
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


def fields(tri, t, p0, state, k, L):
    """The input is gathered in canonical order, including canonical normal means."""
    state = np.asarray(state, float)
    if state.shape != (27,) or not np.isfinite(state).all():
        raise ValueError("Invalid local displacement")
    L = np.asarray(L, float)
    if L.ndim != 2 or L.shape[1] != 3 or np.any(L < 0) or np.any(abs(L.sum(axis=1) - 1) > 1e-14):
        raise ValueError("Invalid trace site")
    w, p, B = jets(tri).sample(k, L)
    ext, D, S = constants(t, p0)
    macro = L @ np.vstack((np.eye(3)[k], np.eye(3)[(k + 1) % 3], np.ones(3) / 3))
    # The interpolants reproduce constants, but rounded derivative rows need
    # not sum to zero. Remove the three translations before applying the rows
    # and restore them only in the displacement values (TER observables).
    relative = state.copy()
    relative[:9].reshape(3, 3)[:, :2] -= state[:2]
    relative[9:18:3] -= state[9]
    planar = macro @ relative[:9].reshape(3, 3)
    slopes = p @ relative[9:21]
    strains = B[:, 3:] @ relative
    g, eps, spin = strains[:, :2], strains[:, 2:5], strains[:, 5]
    # Affine g contributes only through its differences to chi. Remove its
    # constant part before differentiating, leaving the physical shear intact.
    # This identity follows from sum(grad N_i)=0 and changes no stiffness.
    relative[21:].reshape(3, 2)[:] -= state[21:23]
    chi = B[:, :3] @ relative
    v = g - slopes
    N = ext * (eps @ ELASTIC)
    M = D * (chi @ ELASTIC)
    Q = S * g
    energy = 0.5 * ((eps * N).sum(axis=1) + (chi * M).sum(axis=1) + (g * Q).sum(axis=1) + 1e-4 * 70e9 * t * spin**2)
    return dict(
        U=planar[:, :2] + state[:2],
        RZ=planar[:, 2],
        w=w @ relative[9:21] + state[9],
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
