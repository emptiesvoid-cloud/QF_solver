"""Direct parent fields only. I5 owns compatibility, aggregation and exports."""

from __future__ import annotations

import numpy as np

from ..contracts import NativeField, Site
from .geometry import SITES, require
from .operators import BLOCKS, Element

# The site index is local to its kind. No point is obtained by extrapolation.
LOCATIONS = (
    ("ELEMENT_CENTER", 0),
    *(("ELEMENT_CORNER", i) for i in range(4)),
    *(("INTEGRATION_POINT", i) for i in range(4)),
)


def _site(element, j, parent, sector, record, face=None, z=0.0):
    kind, index = LOCATIONS[j]
    integration = kind == "INTEGRATION_POINT"
    d = element.d[j]
    label = f"{parent}/{kind}/{index}/{face or 'mid'}"
    frame = record(
        "frame/" + label,
        {
            "axes": np.vstack((element.axes[j], element.n[j])).tolist(),
            "director": d.tolist(),
            "sector": sector,
            "positive_face": "+d",
            "face": face,
            "z_m": z,
            "rule": "Gauss 2x2" if integration else "direct",
            "blocks": [b for b, _ in BLOCKS],
        },
    )
    return Site(
        parent,
        kind,
        index,
        tuple(map(float, SITES[j])),
        tuple(map(float, element.X[j] + z * d)),
        frame,
        sector,
        face,
        1.0 if integration else None,
        float(element.W[j]) if integration else None,
    )


def sites(element, parent, sector, record):
    require(np.array_equal(element.sites, SITES), "SITE")
    return tuple(_site(element, j, parent, sector, record) for j in range(len(SITES)))


def von_mises(stress):
    a, b, c = stress
    return np.sqrt(a * a - a * b + b * b + 3 * c * c)


def sample(model, plan, solution, requested, directors, array, record):
    """Sample an identified lifted vector on requested sites of the verified plan."""
    req = model.request
    section = req.material
    positions = {site: (cell.parent, j) for cell in plan.cells for j, site in enumerate(cell.sites)}
    require(len(set(requested)) == len(requested) and all(site in positions for site in requested), "SITE")
    parents: dict[int, list[int]] = {}
    for site in requested:
        parent, j = positions[site]
        parents.setdefault(parent, []).append(j)
    for parent, indices in parents.items():
        cell = req.elements[parent]
        element = Element([req.nodes[i] for i in cell.nodes], directors[parent], SITES)
        mapping = plan.cells[parent]
        values = element.stresses(
            solution[list(mapping.indices)], req.selection.stabilization, section.t, section.E, section.nu
        )
        for j in indices:
            mid = mapping.sites[j]
            diagnostic = mid.kind != "ELEMENT_CENTER"
            strain = values["S"][j]
            fields = (
                ("membrane_strain", strain[:3], "1", False),
                ("curvature", strain[3:6], "1/m", False),
                ("shear_strain", strain[6:8], "1", False),
                ("membrane_force", values["N"][j], "N/m", False),
                ("bending_moment", values["M"][j], "N*m/m", False),
                ("shear_force", values["Q"][j], "N/m", False),
                ("raw_shear", values["raw"][j], "1", True),
                ("drilling_rotation", values["alpha"][j], "rad", True),
                ("drilling_stress", values["drill_stress"][j], "N/m", True),
            )
            for name, data, unit, extra in fields:
                ref = array(name, data, unit, mid.frame.sha256)
                yield NativeField(plan.scope, name, mid, ref, None, diagnostic or extra)
            # Spatial vectors are in global axes. vs rows follow xi then eta.
            for name, key, unit in (
                ("surface_spin", "spin", "rad"),
                ("director_variation", "v", "1"),
                ("director_variation_gradient", "vs", "1"),
            ):
                ref = array(name, values[key][j], unit, "global")
                yield NativeField(plan.scope, name, mid, ref, None, True)
            for sign, key, face in ((1, "plus", "+d"), (-1, "minus", "-d")):
                surface = _site(element, j, parent, cell.sector, record, face, sign * section.t / 2)
                stress = values[key][j]
                for name, data in (("face_stress", stress), ("face_von_mises", von_mises(stress))):
                    ref = array(name, data, "Pa", surface.frame.sha256)
                    yield NativeField(plan.scope, name, surface, ref, None, diagnostic)
