"""Independent sample locations for the two affine WEDGE15 evidence fixtures."""
from math import isfinite, sqrt, ulp


def points(rank):
    """Fixed six-point triangle times three-point line, in the recorded order."""
    if type(rank) is not int or rank not in (4, 5):
        raise ValueError("unsupported field")
    for a, weight in ((0.4459484909159649, 0.11169079483900573),
                      (0.09157621350977074, 0.05497587182766093)):
        for r, s in ((a, a), (1-2*a, a), (a, 1-2*a)):
            for t, w in ((-sqrt(0.6), 5/9), (0.0, 8/9), (sqrt(0.6), 5/9)):
                local = [r, s, t]
                # The two corner maps have constant determinants 2 and 1.
                physical = [2+2*r+s+t, -4+s, 8+t] if rank == 4 else local.copy()
                yield local, physical, weight*w*(2 if rank == 4 else 1)


def vector(value):
    return (type(value) is list and len(value) == 3
            and all(type(v) in (float, int) and isfinite(v) for v in value))


def check_points(rows, rank):
    """Bind the physical sample, natural abscissa and volume weight to each index."""
    if type(rows) is not list or len(rows) != 18:
        raise ValueError("field sample count")
    for i, (row, (local, position, weight)) in enumerate(zip(rows, points(rank), strict=True)):
        xyz = row.get("coordinates")
        natural = row.get("natural_coordinates")
        # Abscissas are copied verbatim. Position is interpolated from 15 nodes.
        # Allow roundoff in the affine map only, in the fixtures' mm units.
        if not (type(row.get("index")) is int and row["index"] == i and row.get("location") == "gauss"
                and vector(natural) and natural == local and vector(xyz)
                and all(abs(v-x) <= 64*ulp(max(1., abs(x))) for v, x in zip(xyz, position, strict=True))
                and type(row.get("weight")) is float and row["weight"] == weight):
            raise ValueError("field sample support")
