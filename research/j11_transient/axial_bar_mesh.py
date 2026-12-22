"""Geometry, probes and end traction of the J11 guided axial bar."""

from __future__ import annotations

import itertools
import math
from typing import Any

import numpy as np

from solveur.elements.solid.tet10 import Tet10Element


LENGTH_M, WIDTH_M, HEIGHT_M = 2.0, 0.4, 0.4
CROSS_SECTION_M2 = WIDTH_M * HEIGHT_M
FORCE_N = 1.0
MESH_LEVELS = (2, 4, 8, 16)
PROBE_POSITION_M = np.asarray((1.0, WIDTH_M / 2.0, HEIGHT_M / 2.0), dtype=np.float64)
TIP_POSITION_M = np.asarray((LENGTH_M, WIDTH_M / 2.0, HEIGHT_M / 2.0), dtype=np.float64)


def _mesh(nx: int) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Build a conforming quadratic mesh with one cell across each guided direction."""
    if nx not in MESH_LEVELS:
        raise ValueError(f"Unexpected axial mesh level: {nx}")
    coordinates: list[np.ndarray] = []
    vertex_ids: dict[tuple[int, int, int], int] = {}
    for k in range(2):
        for j in range(2):
            for i in range(nx + 1):
                vertex_ids[i, j, k] = len(coordinates)
                coordinates.append(np.asarray((LENGTH_M * i / nx, WIDTH_M * j, HEIGHT_M * k), dtype=np.float64))
    midpoint_ids: dict[tuple[int, int], int] = {}
    elements: list[list[int]] = []
    local_edges = ((0, 1), (1, 2), (2, 0), (0, 3), (1, 3), (2, 3))
    for i in range(nx):
        origin = np.asarray((i, 0, 0), dtype=int)
        for permutation in itertools.permutations((0, 1, 2)):
            p0 = origin
            p1 = origin.copy()
            p1[permutation[0]] += 1
            p2 = p1.copy()
            p2[permutation[1]] += 1
            p3 = origin + 1
            corners = [vertex_ids[tuple(point)] for point in (p0, p1, p2, p3)]
            corner_xyz = np.asarray([coordinates[node] for node in corners])
            determinant = float(np.linalg.det((corner_xyz[1:] - corner_xyz[0]).T))
            if determinant < 0.0:
                corners[1], corners[2] = corners[2], corners[1]
            elif determinant == 0.0:
                raise RuntimeError("Generated TET10 cell has a zero corner Jacobian")
            connectivity = list(corners)
            for left, right in local_edges:
                edge = tuple(sorted((corners[left], corners[right])))
                if edge not in midpoint_ids:
                    midpoint_ids[edge] = len(coordinates)
                    coordinates.append(0.5 * (coordinates[edge[0]] + coordinates[edge[1]]))
                connectivity.append(midpoint_ids[edge])
            elements.append(connectivity)
    xyz = np.asarray(coordinates, dtype=np.float64)
    conn = np.asarray(elements, dtype=np.int64)
    corner_volumes = np.asarray([Tet10Element.corner_signed_volume(xyz[row]) for row in conn], dtype=np.float64)
    if not np.all(corner_volumes > 0.0):
        raise RuntimeError("Generated TET10 mesh contains an inverted element")
    return xyz, conn, corner_volumes


def _uniform_tip_force(nx: int, coordinates: np.ndarray, connectivity: np.ndarray) -> tuple[list[dict[str, Any]], np.ndarray]:
    """Integrate uniform axial traction on six-node TET10 boundary triangles."""
    edge_local_index = {
        tuple(sorted(edge)): 4 + index
        for index, edge in enumerate(((0, 1), (1, 2), (2, 0), (0, 3), (1, 3), (2, 3)))
    }
    nodal = np.zeros(len(coordinates), dtype=np.float64)
    expected_area = CROSS_SECTION_M2
    integrated_area = 0.0
    tolerance = 1.0e-12
    for tet in connectivity:
        for opposite in range(4):
            local_corners = tuple(index for index in range(4) if index != opposite)
            corner_nodes = [int(tet[index]) for index in local_corners]
            face_xyz = coordinates[corner_nodes]
            if not np.all(np.isclose(face_xyz[:, 0], LENGTH_M, rtol=0.0, atol=tolerance)):
                continue
            area = 0.5 * float(np.linalg.norm(np.cross(face_xyz[1] - face_xyz[0], face_xyz[2] - face_xyz[0])))
            if area <= 0.0:
                raise RuntimeError("The TET10 top-face integration found a degenerate triangle")
            integrated_area += area
            for left_pos, right_pos in ((0, 1), (1, 2), (2, 0)):
                left_local = local_corners[left_pos]
                right_local = local_corners[right_pos]
                mid_local = edge_local_index[tuple(sorted((left_local, right_local)))]
                mid_node = int(tet[mid_local])
                nodal[mid_node] += FORCE_N * area / (expected_area * 3.0)
    if not math.isclose(integrated_area, expected_area, rel_tol=0.0, abs_tol=1.0e-12):
        raise RuntimeError(f"Integrated top surface area {integrated_area} differs from {expected_area}")
    if not math.isclose(math.fsum(float(value) for value in nodal), FORCE_N, rel_tol=0.0, abs_tol=1.0e-13):
        raise RuntimeError("Consistent surface load does not sum to the declared total force")
    first_moment_y = math.fsum(float(nodal[i] * coordinates[i, 1]) for i in range(len(nodal)))
    first_moment_z = math.fsum(float(nodal[i] * coordinates[i, 2]) for i in range(len(nodal)))
    if not math.isclose(first_moment_y, FORCE_N * WIDTH_M / 2.0, rel_tol=0.0, abs_tol=1.0e-13):
        raise RuntimeError("Uniform top load does not have the correct y first moment")
    if not math.isclose(first_moment_z, FORCE_N * HEIGHT_M / 2.0, rel_tol=0.0, abs_tol=1.0e-13):
        raise RuntimeError("Uniform top load does not have the correct z first moment")
    loads = [
        {"node": int(node), "dof": "UX", "value": float(value)}
        for node, value in enumerate(nodal)
        if value != 0.0
    ]
    return loads, nodal


def _exact_node(coordinates: np.ndarray, position: np.ndarray) -> int:
    distances = np.linalg.norm(coordinates - position, axis=1)
    node = int(np.argmin(distances))
    if distances[node] > 1.0e-12:
        raise RuntimeError(f"Declared physical probe {position.tolist()} is not a mesh node")
    return node
