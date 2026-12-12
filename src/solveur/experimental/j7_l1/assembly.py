"""Paired assembly on the frozen J7 coordinates. No input stiffness or solution."""

from dataclasses import dataclass
from decimal import Decimal as D
from fractions import Fraction as F

import numpy as np

from solveur.core.errors import InputValidationError, NumericalConvergenceError
from . import pair
from .scope import matches_witness
from .stability import certify_positive

CELLS = ([0, 4, 5, 1, 2, 6, 7, 3], [4, 8, 9, 5, 6, 10, 11, 7])
TIP = tuple(range(50, 459, 51))


def exact(a):
    return np.array([D.from_float(float(v)) for v in a.flat], dtype=object).reshape(a.shape)


@dataclass
class System:
    """One local record per disjoint pair, with the same ordering for recovery."""

    coordinates: np.ndarray
    force: np.ndarray
    fixed: np.ndarray
    free: np.ndarray
    pairs: list
    stiffness: np.ndarray
    reduced: np.ndarray
    witness: np.ndarray
    stability: dict


def partition(cells):
    """Order the four corners of each section by y, then thickness."""
    if len(cells) != 64:
        raise InputValidationError("L1 requires 64 bricks.")
    for i in range(0, 64, 2):
        a, b = cells[i : i + 2]
        nodes = [a[0], a[3], a[4], a[7], a[1], a[2], a[5], a[6], b[1], b[2], b[5], b[6]]
        if len(set(nodes)) != 12 or any(
            [nodes[j] for j in c] != list(brick) for c, brick in zip(CELLS, (a, b), strict=True)
        ):
            raise InputValidationError("Invalid shared L1 section or element order.")
        yield nodes


def assemble(model, assembler, dofs):
    """Require the reference loaded model, including its material, constraints and loads."""
    if not matches_witness(model):
        raise InputValidationError("L1 is restricted to the J7 16x2x2 witness.")
    coords = model.nodes
    if [dofs.index(i, d) for i in range(153) for d in ("UX", "UY", "UZ")] != list(range(459)):
        raise InputValidationError("Incorrect L1 degree-of-freedom ordering.")
    force = assembler.assemble_loads(model, dofs)
    fixed = np.sort(assembler.fixed_indices(model, dofs))
    free = np.setdiff1d(np.arange(coords.size), fixed)
    if (
        len(free) != 432
        or np.count_nonzero(force) != 9
        or not np.all(force[list(TIP)] == -1 / 9)
        or not np.array_equal(fixed, np.flatnonzero(np.repeat(coords[:, 0] == 0, 3)))
    ):
        raise InputValidationError("Incorrect L1 loads or clamp.")
    material = model.materials["solid"]
    elastic = pair.elastic(D.from_float(float(material["E"])), D.from_float(float(material["nu"])))
    # Exact design sections determine only the axes and curvature functional.
    # Gradients, transverse directions and determinants use the actual vertices.
    nominal = pair.matrix(
        [
            [F(5 * i, 4), F(j, 2), F(k, 50) + F(3, 10000) * F(5 * i, 4) * (F(j, 2) - F(1, 2))]
            for k in range(3)
            for j in range(3)
            for i in range(17)
        ]
    )
    xyz = exact(coords)
    if np.max(np.abs(nominal - xyz)) >= D("4e-18"):
        raise InputValidationError("Geometry no longer matches the J7 design.")
    stiffness = pair.zeros(coords.size, coords.size)
    pairs = []
    for nodes in partition([e.nodes for e in model.elements]):
        frame = pair.frame_and_curvature(nominal[nodes])
        if not np.array_equal(frame["frame"], np.eye(3)):
            raise InputValidationError("Unexpected L1 material axes.")
        frame["material"] = elastic
        frame["raw"] = [pair.points(xyz[nodes], cell) for cell in CELLS]
        op = pair.pair(frame)
        block = (op["K"] + op["K"].T) / D(2)
        ix = (3 * np.asarray(nodes)[:, None] + np.arange(3)).ravel()
        stiffness[np.ix_(ix, ix)] += block
        pairs.append((ix, frame, op, block))
    if not np.array_equal(stiffness, stiffness.T):
        raise NumericalConvergenceError("Nonsymmetric L1 assembly.")
    reduced = stiffness[np.ix_(free, free)]
    witness, stability = certify_positive(reduced)
    return System(coords, force, fixed, free, pairs, stiffness, reduced, witness, stability)
