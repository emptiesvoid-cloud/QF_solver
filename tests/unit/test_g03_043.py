"""VTU connectivity and point-data tests without a finite-element solve."""

from types import SimpleNamespace
from xml.etree import ElementTree as ET

import numpy as np
import pytest

from solveur.core.dofs import DofManager
from solveur.io.vtu_writer import VTK_CELL_TYPES, VtuResultWriter


HEX_CORNERS = np.array(
    [[0, 0, 0], [1, 0, 0], [1, 1, 0], [0, 1, 0],
     [0, 0, 1], [1, 0, 1], [1, 1, 1], [0, 1, 1]], dtype=float
)
# QF/Gmsh and VTK edge conventions given as endpoints, independent of the
# writer implementation and of the proposed permutation.
QF_HEX_EDGES = [(0, 1), (0, 3), (0, 4), (1, 2), (1, 5), (2, 3),
                (2, 6), (3, 7), (4, 5), (4, 7), (5, 6), (6, 7)]
VTK_HEX_EDGES = [(0, 1), (1, 2), (2, 3), (3, 0), (4, 5), (5, 6),
                 (6, 7), (7, 4), (0, 4), (1, 5), (2, 6), (3, 7)]


def point_array(root, path, dtype=float):
    node = root.find(path)
    assert node is not None and node.text
    return np.fromstring(node.text, sep=" ", dtype=dtype)


@pytest.mark.parametrize("scale", [0.1, 1.0])
@pytest.mark.parametrize("skew", [False, True])
@pytest.mark.parametrize("rotate", [False, True])
def test_hex20_vtu_geometry_and_mixed_hex8_roundtrip(tmp_path, scale, skew, rotate):
    corners = HEX_CORNERS.copy()
    if skew:
        corners = corners @ np.array([[1., .2, 0], [0, 1., .1], [.1, 0, 1.]])
    if rotate:
        corners = corners @ np.array([[0., -1., 0.], [1., 0., 0.], [0., 0., 1.]])
    corners *= scale
    midpoints = np.array([(corners[a] + corners[b]) / 2 for a, b in QF_HEX_EDGES])
    local = np.vstack((corners, midpoints, corners + np.array([3 * scale, 0, 0])))
    # Nontrivial global numbering prevents accidental local/global agreement.
    qf_to_global = np.random.default_rng(42).permutation(len(local))
    points = np.empty_like(local)
    points[qf_to_global] = local
    e20 = SimpleNamespace(type="HEX20", nodes=tuple(qf_to_global[:20]))
    e8 = SimpleNamespace(type="HEX8", nodes=tuple(qf_to_global[20:]))
    model = SimpleNamespace(nodes=points, node_count=len(points), elements=[e20, e8])
    dofs = DofManager.from_node_requirements({i: {"UX", "UY", "UZ"} for i in range(len(points))})
    displacement = (points @ np.array([[.2, .1, 0.], [0., -.1, .2], [.1, 0., .3]])).ravel()
    result = SimpleNamespace(displacements=displacement, dofs=dofs)
    file = tmp_path / "mixed.vtu"
    VtuResultWriter().write(result, model, file)
    root = ET.parse(file).getroot()
    xml_points = point_array(root, ".//Points/DataArray").reshape(-1, 3)
    conn = point_array(root, ".//Cells/DataArray[@Name='connectivity']", int)
    assert point_array(root, ".//Cells/DataArray[@Name='offsets']", int).tolist() == [20, 28]
    assert point_array(root, ".//Cells/DataArray[@Name='types']", int).tolist() == [25, 12]
    np.testing.assert_allclose(xml_points, points, rtol=0, atol=1e-12 * scale)
    assert conn[20:].tolist() == list(e8.nodes)
    assert conn[:8].tolist() == list(e20.nodes[:8])
    for i, (start, end) in enumerate(VTK_HEX_EDGES, 8):
        expected = (corners[start] + corners[end]) / 2
        np.testing.assert_allclose(xml_points[conn[i]], expected, rtol=0, atol=1e-12 * scale)
    actual_u = point_array(root, ".//PointData/DataArray[@Name='Displacement']")
    np.testing.assert_allclose(actual_u, displacement, rtol=0, atol=1e-12 * scale)
    # Export must not mutate solver-local ordering or source point data.
    assert e20.nodes == tuple(qf_to_global[:20])
    np.testing.assert_array_equal(model.nodes, points)


@pytest.mark.parametrize("family,count", [("HEX8", 8), ("TET10", 10), ("WEDGE6", 6)])
def test_other_existing_vtu_cells_remain_unchanged(family, count):
    nodes = tuple(reversed(range(count)))
    model = SimpleNamespace(elements=[SimpleNamespace(type=family, nodes=nodes)])
    connectivity, offsets, types = VtuResultWriter._cells(model)
    assert connectivity == list(nodes)
    assert offsets == [count]
    assert types == [VTK_CELL_TYPES[family]]


def test_wedge15_vtu_order_if_the_route_is_available():
    if "WEDGE15" not in VTK_CELL_TYPES:
        pytest.skip("WEDGE15 VTU route is not present on this base")
    from solveur.core.model import FiniteElementModel
    from solveur.elements.solid.wedge15_reference import FACES, NODES

    nodes = tuple(reversed(range(15)))
    model = FiniteElementModel.from_raw(
        nodes=[list(x) for x in reversed(NODES)],
        elements=[dict(type="WEDGE15", nodes=list(nodes), material="m")],
        materials={"m": dict(type="isotropic_3d", E=120, nu=.25)},
        fixed_dofs=[dict(node=nodes[i], dofs=["UX", "UY", "UZ"]) for i in FACES[0]],
    )
    connectivity, offsets, types = VtuResultWriter._cells(model)
    assert connectivity == list(nodes)
    assert offsets == [15]
    assert types == [26]


@pytest.mark.parametrize("count", [0, 8, 19, 21])
def test_hex20_vtu_refuses_invalid_connectivity_arity(count):
    model = SimpleNamespace(elements=[SimpleNamespace(type="HEX20", nodes=tuple(range(count)))])
    with pytest.raises(ValueError, match="(?i)HEX20.*20"):
        VtuResultWriter._cells(model)
