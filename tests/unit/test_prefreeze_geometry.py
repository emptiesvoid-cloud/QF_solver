import numpy as np
from solveur.elements.solid.current_geometry import require_current_geometry
from solveur.elements.solid.hex20 import Hex20Element
from solveur.elements.solid.tet10 import Tet10Element


def test_closed_cell_maps() -> None:
    corners = np.vstack((np.zeros(3), np.eye(3)))
    tet = np.vstack([corners, *[(corners[i]+corners[j])/2 for i, j, _ in Tet10Element.edge_nodes]])
    edges = np.zeros((12, 3))
    for row, (_, axes, signs) in zip(edges, Hex20Element.edge_data, strict=True):
        row[list(axes)] = signs
    cube = (Hex20Element.node_signs+1)/2
    for nodes in (tet, cube, np.vstack((cube, (edges+1)/2))):
        for scale in (1., 0.001):
            xyz = nodes * scale
            for c in (0., 0.7, 1., 1.1):
                u = np.zeros_like(xyz)
                u[:, 0] = -c * xyz[:, 0] * nodes[:, 2]
                try:
                    require_current_geometry(xyz, u)
                except ValueError as exc:
                    assert "current geometry" in str(exc) and c >= 1.
                else:
                    assert c < 1.
    for a, b in ((1/32, 3/32), (1/32, 1/32), (-1/32, -3/32)):
        current = tet.copy()
        current[:, :2] *= tet[:, 2:3] - np.array([a, b])
        try:
            require_current_geometry(tet, current-tet)
        except ValueError as exc:
            assert "current geometry" in str(exc) and a > 0
        else:
            assert a < 0
