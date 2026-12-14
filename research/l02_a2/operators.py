"""Common element operators for the L02-A2 research bench.

This adapts the frozen L1 element kernel to the nominal J7 family. The public
product routing and guards are not changed. All callers must set an 80-digit
decimal context before constructing operators.
"""

from decimal import Decimal
import numpy as np

from solveur.experimental.j7_l1 import pair
from solveur.experimental.j7_l1.assembly import CELLS

D = Decimal


def decimal_fraction(value):
    return D(value.numerator) / D(value.denominator)


def pair_operator(coordinates, family, young, poisson):
    """Return the 36×36 operator and recovery data for one adjacent pair."""
    if family not in ("full", "sri", "l1"):
        raise ValueError("unsupported experimental formulation")
    xyz = pair.matrix(coordinates)
    material = pair.elastic(decimal_fraction(young), decimal_fraction(poisson))
    frame = pair.frame_and_curvature(xyz)
    frame["raw"] = [pair.points(frame["local"], cell) for cell in CELLS]
    frame["material"] = material
    if family == "l1":
        operator = pair.pair(frame)
        local = operator["K"]
    else:
        local = pair.zeros(36, 36)
        for brick in frame["raw"]:
            if family == "sri":
                local += material["bulk"] * brick["vol"] * np.outer(brick["div"], brick["div"])
            for point in brick["pts"]:
                law = material["full"] if family == "full" else material["dev"]
                local += point["w"] * (point["B"].T @ law @ point["B"])
        operator = None
    local = (local + local.T) / D(2)
    world = frame["T"].T @ local @ frame["T"]
    return (world + world.T) / D(2), frame, operator


def rigid_fields(coordinates):
    """Three translations and three infinitesimal rotations in world axes."""
    values = pair.matrix(coordinates)
    fields = pair.zeros(6, len(values) * 3)
    for node, (x, y, z) in enumerate(values):
        fields[0, 3 * node] = D(1)
        fields[1, 3 * node + 1] = D(1)
        fields[2, 3 * node + 2] = D(1)
        fields[3, 3 * node + 1 : 3 * node + 3] = [-z, y]
        fields[4, 3 * node] = z
        fields[4, 3 * node + 2] = -x
        fields[5, 3 * node : 3 * node + 2] = [-y, x]
    return fields
