"""M2-E rejection causes on their original incidence inputs, not schema analogues."""

import numpy as np
import pytest

from solveur.experimental.shells.mitc4d.directors import check_incidence
from solveur.experimental.shells.mitc4d.geometry import CORNERS, DomainError, certify, transport
from solveur.experimental.shells.mitc4d.operators import Element, material


def _patch(rng, fold):
    # E/new_patches.py make(kind,2), D/maps.py mesh, reservation of the crest.
    u = np.linspace(0, 1, 3)
    uv = np.stack(np.meshgrid(u, u, indexing="ij"), axis=-1).reshape(-1, 2)
    c = np.array([[0, 3, 4, 1], [1, 4, 5, 2], [3, 6, 7, 4], [4, 7, 8, 5]])
    kick = rng.uniform(-0.12, 0.12, uv.shape) / 2
    uv[4, 1] += kick[4, 1]  # sole interior vertex, constrained to the seam abscissa
    s, y = uv.T
    z = np.zeros_like(s)
    if fold:
        a, b = np.cos(0.393), np.sin(0.393)
        x = np.c_[a * (s - 0.5), 0.61 * y, -abs(s - 0.5) * b]
        d = np.zeros((4, 4, 3))
        d[:, :, 2] = a
        d[:, :, 0] = np.array([-b, -b, b, b])[:, None]
        return dict(
            nodes=x,
            cells=c,
            directors=d,
            kind="fold",
            source="table",
            sectors=("L", "L", "R", "R"),
            fold_edges=((3, 4), (4, 5)),
        )
    return dict(
        nodes=np.c_[0.84 * s + 0.14 * y, 0.63 * y + 0.057 * s, z],
        cells=c,
        directors=np.c_[z, z, z + 1][c],
        kind="plane",
        source="table",
        sectors=("one",) * 4,
    )


def _refusal_inputs():
    # Advance exactly the pre-refusal draws from E/local.py and exercise().
    rng = np.random.default_rng(115453427352309)
    for n in (2, 3) * 4:
        size = (n + 1) ** 2
        rng.uniform(-0.12, 0.12, (size, 2))
        rng.normal(size=(2, size, 6))
        rng.normal(size=(3, 3))
    return _patch(rng, False), _patch(rng, True)


def test_original_nineteen_causes():
    plane, fold = _refusal_inputs()
    c, d, x = plane["cells"], plane["directors"], plane["nodes"]
    check_incidence(**plane)
    seen = []

    def reject(expected, fn, *args, **kwargs):
        with pytest.raises(DomainError) as caught:
            fn(*args, **kwargs)
        assert caught.value.code == expected
        seen.append(expected)

    def trial(code, **changes):
        reject(code, check_incidence, **{**plane, **changes})

    trial("UNCERTIFIED_FACE", cells=c[:, ::-1])
    trial("NOT_UNIT", directors=1.1 * d)
    trial("UNCERTIFIED_FACE", cells=c[:, [0, 2, 1, 3]])
    trial("REPEATED_NODE", cells=np.vstack((c[0, [0, 1, 1, 3]], c[1:])))
    trial("UNDECLARED_SURFACE", kind="guess")
    trial("SECTOR_REQUIRED", sectors=None)
    trial("MISSING_DIRECTOR", source="")
    trial("MISSING_DIRECTOR", directors=None)
    trial("SECTOR_LINK", sectors=("X", "X", "Y", "Y"))
    for ids in ([0], [0, 1]):
        inverted = d.copy()
        inverted[0, ids] *= -1
        trial("UNCERTIFIED_FACE", directors=inverted)
    split = d.copy()
    split[0, 2] = np.array([0.32, 0.0, 1.0]) / np.linalg.norm([0.32, 0.0, 1.0])
    trial("SPLIT_TRACE", directors=split)
    smoothed = fold["directors"].copy()
    smoothed[np.isin(fold["cells"], [3, 4, 5])] = [0.0, 0.0, 1.0]
    reject("UNRESOLVED_FOLD", check_incidence, **dict(fold, directors=smoothed))
    reject("UNDECLARED_SEAM", check_incidence, **dict(fold, fold_edges=()))
    for section in ((0, 61e9, 0.27), (0.014, -61e9, 0.27), (0.014, 61e9, 0.5)):
        reject("SECTION", material, *section)
    reject("one exclusive stabilization required", Element(x[c[0]], d[0]).drill, "both")
    reject("FRAME", transport, x, -np.eye(3))
    assert len(seen) == 19
    for i, reason in enumerate(seen, 1):
        print(f"E{i:02d} {reason}")
    reject("PHYSICAL_FOLD_NOT_ADMITTED", check_incidence, **fold)


def test_whole_chart_not_incident_corners_only():
    x = np.c_[CORNERS, 0.8 * CORNERS[:, 0] * CORNERS[:, 1]]
    sides = np.c_[-0.8 * CORNERS[:, 1], -0.8 * CORNERS[:, 0], np.ones(4)]
    sides /= np.linalg.norm(sides, axis=1)[:, None]
    # All four incident dot products are positive, opposite pairs are negative.
    with pytest.raises(DomainError, match="UNCERTIFIED_FACE"):
        certify(x, sides)
    normal = np.tile([0.0, 0.0, 1.0], (4, 1))
    size, margin = certify(x, normal)
    assert margin.shape == (4, 4) and margin.min() > 0
    np.testing.assert_allclose(margin, 1 / size**2, rtol=1e-12, atol=0)
    # Exact equality at 512 eps for an orthogonal rectangle is insufficient.
    limit = 512 * np.finfo(float).eps

    def rectangle(h):
        return np.array([[0.0, 0.0, 0.0], [1, 0, 0], [1, h, 0], [0, h, 0]])

    with pytest.raises(DomainError, match="UNCERTIFIED_FACE"):
        certify(rectangle(4 * limit), normal)
    certify(rectangle(np.nextafter(4 * limit, np.inf)), normal)
    for bad in (rectangle(0), np.full((4, 3), np.nan)):
        with pytest.raises(DomainError):
            certify(bad, normal)


def test_shared_edges_and_sites_reject_invalid_geometry():
    p, _ = _refusal_inputs()
    for mutation in (
        dict(nodes=np.vstack((p["nodes"], [5, 5, 5]))),
        dict(cells=np.vstack((p["cells"], p["cells"][0]))),
        dict(kind="plane", nodes=p["nodes"] + np.c_[np.zeros((9, 2)), np.arange(9) * 0.01]),
    ):
        with pytest.raises(DomainError):
            check_incidence(**dict(p, **mutation))
    x = p["nodes"][p["cells"][0]]
    d = p["directors"][0]
    with pytest.raises(DomainError, match="NONFINITE"):
        Element(x, d, [[np.nan, 0]])
    for sites in ([], [[1.01, 0]]):
        with pytest.raises(DomainError, match="SITE"):
            Element(x, d, sites)
    for frame in (-np.eye(3), np.diag([1, 1, 1.01])):
        with pytest.raises(DomainError, match="FRAME"):
            transport(x, frame)


def test_disjoint_interiors_or_conservative_refusal():
    from solveur.experimental.shells.mitc4d.geometry import require_disjoint_interiors

    square = np.c_[CORNERS, np.zeros(4)]
    across = np.c_[np.zeros(4), CORNERS]
    cells = np.arange(8).reshape(2, 4)
    for other in (across, square + 0.5 * np.array([1.0, 0.0, 0.0]), square + [2.0, 0.0, 0.0]):
        with pytest.raises(DomainError, match="AMBIGUOUS_CONTACT"):
            require_disjoint_interiors(np.vstack((square, other)), cells)
    # Oblique parallel disjoint faces with overlapping boxes on all axes.
    tilt = np.array([[1.0, 0.0, 0.5], [0.0, 1.0, 0.5], [0.0, 0.0, 1.0]])
    points = np.vstack((square, square + [0.0, 0.0, 0.125])) @ tilt
    require_disjoint_interiors(points, cells)
    require_disjoint_interiors(
        np.vstack((square, square[[1, 2]] + [2.0, 0.0, 0.0])) @ tilt, np.array([[0, 1, 2, 3], [1, 4, 5, 2]])
    )
