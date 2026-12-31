"""Reusable shell and laminate result-recovery helpers."""

from __future__ import annotations

from fractions import Fraction
from math import isfinite
from typing import SupportsFloat, SupportsInt, cast

import numpy as np

from solveur.elements.shell.mitc4 import ShellMaterial

from solveur.materials.failure import CompositeFailureEvaluator
from solveur.materials.laminate import LaminaPly, LaminateShellMaterial, PlyPointResult
from solveur.materials.orthotropic import validate_material_orientation


# Recovery rows are heterogeneous. Only the numeric fields produced by
# the face/ply evaluators are narrowed at their existing conversion sites.
def shell_nodal_results(
    nodes: tuple[int, ...],
    coords: np.ndarray,
    membrane_strain: np.ndarray,
    curvature: np.ndarray,
    shear_strain: np.ndarray,
    shell_faces: list[dict[str, object]],
) -> list[dict[str, object]]:
    top = next((face for face in shell_faces if face["face"] == "top"), {})
    bottom = next((face for face in shell_faces if face["face"] == "bottom"), {})
    rows: list[dict[str, object]] = []
    for local_index, node in enumerate(nodes):
        rows.append(
            {
                "node": int(node),
                "local_node": int(local_index),
                "method": "center_result",
                "coordinates": np.asarray(coords[local_index], dtype=float).tolist(),
                "membrane_strain": membrane_strain.tolist(),
                "curvature": curvature.tolist(),
                "shear_strain": shear_strain.tolist(),
                "shell_top_von_mises": float(cast(SupportsFloat, top.get("von_mises", 0.0))),
                "shell_bottom_von_mises": float(cast(SupportsFloat, bottom.get("von_mises", 0.0))),
            }
        )
    return rows


def average_contributions(
    node: int,
    contributions: list[dict[str, object]],
) -> dict[str, object]:
    row: dict[str, object] = {
        "node": int(node),
        "contributing_element_count": len(contributions),
        "source": "element_nodal_average",
    }
    keys = sorted(
        {
            key
            for item in contributions
            for key in item
            if key not in {"node", "local_node", "method", "coordinates"}
        }
    )
    # Orthotropic fields are expressed in the element material basis.
    # This includes cylindrical orientations evaluated at each centroid.
    # Never average rotation matrices or local tensors from different bases.
    local = {"material_orientation", "material_strain", "material_stress"}
    if local.intersection(keys):
        try:
            frames = [
                validate_material_orientation(np.asarray(item["material_orientation"], dtype=float))
                for item in contributions
            ]
            compatible = all(np.array_equal(frame, frames[0]) for frame in frames[1:])
        except (KeyError, TypeError, ValueError):
            compatible = False
        if compatible:
            row["material_orientation"] = frames[0].tolist()
            keys.remove("material_orientation")
        else:
            keys = [key for key in keys if key not in local]
            row["material_frame_status"] = "omitted_incompatible_frames"
    for key in keys:
        values = [item[key] for item in contributions if key in item]
        if key in {"stress_measure", "strain_measure"}:
            if len(values) == len(contributions) and all(value == values[0] for value in values):
                row[key] = values[0]
            continue
        averaged = _average_numeric_values(values)
        if averaged is not None:
            row[key] = averaged
    return row


def shell_face_results(
    material: ShellMaterial,
    membrane_strain: np.ndarray,
    curvature: np.ndarray,
) -> list[dict[str, object]]:
    cmat = material.E / (1.0 - material.nu**2) * material._plane_stress_matrix()
    faces: list[dict[str, object]] = []
    for name, z in (("bottom", -0.5 * material.t), ("top", 0.5 * material.t)):
        strain = membrane_strain + z * curvature
        stress = cmat @ strain
        tensor = np.array(
            [[stress[0], stress[2]], [stress[2], stress[1]]],
            dtype=float,
        )
        faces.append(
            {
                "face": name,
                "z": float(z),
                "strain": strain.tolist(),
                "stress": stress.tolist(),
                "principal_stress": np.linalg.eigvalsh(tensor).tolist(),
                "von_mises": plane_stress_von_mises(stress),
            }
        )
    return faces


def laminate_ply_results(
    material: LaminateShellMaterial,
    membrane_strain: np.ndarray,
    curvature: np.ndarray,
) -> list[dict[str, object]]:
    return [
        _laminate_point_row(material.laminate.plies[point.ply_index], point)
        for point in material.laminate.ply_results(membrane_strain, curvature)
    ]


def _laminate_point_row(ply: LaminaPly, point: PlyPointResult) -> dict[str, object]:
    stress = np.asarray(point.stress_element, dtype=float)
    stress_tensor = np.array([[stress[0], stress[2]], [stress[2], stress[1]]], dtype=float)
    row: dict[str, object] = {
        "ply_index": int(point.ply_index),
        "ply_name": point.ply_name,
        "location": point.location,
        "z": float(point.z),
        "strain": point.strain_element.tolist(),
        "stress": point.stress_element.tolist(),
        "material_strain": point.strain_material.tolist(),
        "material_stress": point.stress_material.tolist(),
        "principal_stress": np.linalg.eigvalsh(stress_tensor).tolist(),
        "von_mises": plane_stress_von_mises(point.stress_element),
    }
    if ply.strengths is not None:
        evaluated = CompositeFailureEvaluator.evaluate(
            point.stress_material, point.strain_material, ply.strengths, ply.strain_allowables
        )
        row["failure_indices"] = {item.criterion: item.to_dict() for item in evaluated}
    return row


def laminate_failure_summary(
    ply_results: list[dict[str, object]],
) -> dict[str, object] | None:
    """Keep the peak-index site and first proportional limit separate.

    The legacy ply fields locate the maximum current index. Ties use the
    first point in recovery order. A zero load has no finite reserve site.
    """
    critical: dict[str, dict[str, object]] = {}
    minima: dict[str, float] = {}
    for point in ply_results:
        indices = point.get("failure_indices")
        if not isinstance(indices, dict):
            continue
        for criterion, raw in indices.items():
            if not isinstance(raw, dict):
                continue
            index = float(raw["index"])
            if not isfinite(index):
                raise ValueError("A laminate failure index must be finite.")
            site = {
                "ply_index": int(cast(SupportsInt, point["ply_index"])),
                "ply_name": str(point["ply_name"]),
                "location": str(point["location"]),
                "z": float(cast(SupportsFloat, point["z"])),
            }
            item = critical.setdefault(criterion, {"reserve_factor": None, "reserve_location": None})
            if "index" not in item or index > float(cast(SupportsFloat, item["index"])):
                item.update(site)
                item.update(index=index, passed=bool(raw["passed"]))
            rf = raw.get("reserve_factor")
            if rf is None:
                if index != 0.0:
                    raise ValueError("A nonzero laminate failure index requires a reserve factor.")
                continue
            reserve = float(rf)
            if not isfinite(reserve) or reserve <= 0.0:
                raise ValueError("A finite reserve factor must be positive.")
            if criterion not in minima or reserve < minima[criterion]:
                minima[criterion] = reserve
                item.update(reserve_factor=reserve, reserve_location=site)
    if not critical:
        return None
    return {
        "all_passed": all(bool(item["passed"]) for item in critical.values()),
        "critical_by_criterion": critical,
        "interpretation": "non_degrading_first_ply_indicator",
    }


def laminate_outer_faces(
    ply_results: list[dict[str, object]],
) -> list[dict[str, object]]:
    bottom = next(
        item
        for item in ply_results
        if item["ply_index"] == 0 and item["location"] == "lower"
    )
    top_index = max(int(cast(SupportsInt, item["ply_index"])) for item in ply_results)
    top = next(
        item
        for item in ply_results
        if item["ply_index"] == top_index and item["location"] == "upper"
    )
    return [
        {"face": "bottom", "section_position": "shell_down", **bottom},
        {"face": "top", "section_position": "shell_up", **top},
    ]


def laminate_section_results(
    ply_results: list[dict[str, object]],
    material: LaminateShellMaterial,
    membrane_strain: np.ndarray,
    curvature: np.ndarray,
) -> dict[str, object]:
    """Expose unambiguous through-thickness shell extraction positions.

    At a laminate interface, stress is generally discontinuous.  The
    ``shell_middle`` value is therefore a list containing both material-side
    limits when the geometric mid-plane lies on an interface.
    """
    faces = laminate_outer_faces(ply_results)
    plies = material.laminate.plies
    # Compare the supplied thicknesses exactly as binary64 values. A tolerance
    # based on length could turn a nearby interface into the mid-plane.
    thicknesses = [Fraction(float(ply.thickness)) for ply in plies]
    half = sum(thicknesses, Fraction(0)) / 2
    lower = -half
    middle: list[dict[str, object]] = []
    for index, (ply, thickness) in enumerate(zip(plies, thicknesses, strict=True)):
        upper = lower + thickness
        if lower <= 0 <= upper:
            location = "lower" if lower == 0 else "upper" if upper == 0 else "midplane"
            strain = np.asarray(membrane_strain, dtype=float) + 0.0 * np.asarray(curvature, dtype=float)
            local_strain = ply.material.strain_in_material_axes(strain, ply.angle_deg)
            point = PlyPointResult(
                ply_index=index, ply_name=ply.name, location=location, z=0.0,
                strain_element=strain, stress_element=ply.transformed_stiffness @ strain,
                strain_material=local_strain, stress_material=ply.material.reduced_stiffness @ local_strain,
            )
            middle.append({"section_position": "shell_middle", **_laminate_point_row(ply, point)})
        lower = upper
    return {
        "axis": "local_e3",
        "shell_down": faces[0],
        "shell_middle": middle,
        "shell_up": faces[1],
        "middle_is_interface": len(middle) == 2,
    }


def plane_stress_von_mises(stress: np.ndarray) -> float:
    sx, sy, txy = np.asarray(stress, dtype=float)
    return float(
        np.sqrt(max(sx * sx - sx * sy + sy * sy + 3.0 * txy * txy, 0.0))
    )


def _average_numeric_values(values: list[object]) -> object | None:
    first = values[0]
    if isinstance(first, (int, float)):
        return float(np.mean([float(cast(SupportsFloat, value)) for value in values]))
    if isinstance(first, list):
        arrays = [np.asarray(value, dtype=float) for value in values]
        if not all(array.shape == arrays[0].shape for array in arrays):
            return None
        flattened = np.vstack([array.ravel() for array in arrays])
        return np.mean(flattened, axis=0).reshape(arrays[0].shape).tolist()
    return None
