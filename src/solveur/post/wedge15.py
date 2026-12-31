"""Affine WEDGE15 raw samples, volume averages and direct element-side traces."""
from __future__ import annotations

from typing import Any, cast

import numpy as np

from solveur.core.errors import InputValidationError
from solveur.elements.solid.common import von_mises_3d
from solveur.elements.solid.wedge15 import Wedge15Element
from solveur.elements.solid.wedge15_reference import NODES
from solveur.materials.solid import SolidMaterial
from solveur.post.solid_results import average_solid_points, solid_result


def wedge15_result(
    index: int, nodes: tuple[int, ...], material: SolidMaterial, coords: np.ndarray, local_u: np.ndarray,
) -> dict[str, Any]:
    element = Wedge15Element(material)
    points: list[dict[str, Any]] = element.integration_point_results(coords, local_u)
    if len(points) != 18:
        raise InputValidationError("WEDGE15_RECOVERY: expected all 18 samples.")
    energy = 0.0
    for point in points:
        strain = np.asarray(point["strain"])
        stress = np.asarray(point["stress"])
        point.update(solid_result(strain, stress))
        energy += 0.5 * float(strain @ stress) * float(point["weight"])
    average = average_solid_points(points)
    nodal = []
    for local, (node, natural) in enumerate(zip(nodes, NODES)):
        natural = cast(tuple[float, float, float], natural)  # reference node triplet
        strain = element.strain_at(coords, local_u, natural)
        stress = element.stress_at(coords, local_u, natural)
        nodal.append({
            "node": int(node), "local_node": local, "coordinates": coords[local].tolist(),
            "method": "direct_element_side", "natural_coordinates": list(natural),
            **solid_result(strain, stress), "von_mises": float(von_mises_3d(stress)),
        })
    if not np.isfinite(energy):
        raise InputValidationError("WEDGE15_RECOVERY: nonfinite energy.")
    return {
        "element": index, "type": "WEDGE15", "location": "integration_average",
        "scope": "affine_isotropic_linear_static", "quadrature": "TRI6_DEG4_X_GAUSS3",
        "qualified": False, "strain_energy": energy, **average,
        "von_mises": float(von_mises_3d(np.asarray(average["stress"]))),
        "integration_points": points, "nodal_results": nodal,
    }
