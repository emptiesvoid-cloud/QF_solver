"""Read native states without importing QF. Sparse matrix actions only."""

from pathlib import Path
import sys
import numpy as np
from scipy import sparse

sys.path.insert(0, str(Path(__file__).resolve().parent))
from evidence import NAMES, load, save, inf

FIELDS = ("membrane_strain", "curvature", "shear_strain", "shell_top_von_mises", "shell_bottom_von_mises")


def physical(vector, xyz):
    f = vector[:, :3]
    return np.r_[f.sum(axis=0), (np.cross(xyz, f) + vector[:, 3:]).sum(axis=0)]


def fields(raw, a, p, folder):
    rows = raw["nodal_results"]
    elements = raw["element_results"]
    parents = [[] for _ in p["xyz"]]
    errors = []
    for e, face in enumerate(p["conn"]):
        item = elements[e]
        frame = np.asarray(item["local_frame"])
        if (
            item["element"] != e
            or inf(frame[2] - a["normals"][e]) > 1e-10
            or inf(frame @ frame.T - np.eye(3)) > 1e-10
            or np.linalg.det(frame) <= 0
        ):
            errors.append(["element_frame", e])
        local = {r["node"]: r for r in item["nodal_results"]}
        if set(local) != set(face) or not all(
            k in item for k in ("membrane_force", "bending_moment", "shear_force", "shell_faces")
        ):
            errors.append(["element_fields", e])
        for k in face:
            parents[k].append((e, frame, local[k]))
    maxima = {k: 0.0 for k in FIELDS}
    scales = maxima.copy()
    counts = {}
    for k, row in enumerate(rows):
        meta = row.get("shell_recovery", {})
        status = meta.get("status")
        counts[str(status)] = counts.get(str(status), 0) + 1
        if row["node"] != k or meta.get("contributing_element_count") != len(parents[k]):
            errors.append(["incidence", k])
        if not a["defined"][k]:
            if (
                status != "non_coplanar"
                or any(key in row for key in FIELDS)
                or "axes" in meta
                or meta.get("element_indices") != [e for e, _, _ in parents[k]]
            ):
                errors.append(["undefined", k])
            continue
        if status != "defined" or not all(key in row for key in FIELDS):
            errors.append(["defined", k])
            continue
        # The free edge is parallel to global Z. Build the target directly from the facet.
        normal = a["normals"][parents[k][0][0]]
        target = np.array([[0.0, 0.0, 1.0], np.cross(normal, [0.0, 0.0, 1.0]), normal])
        if inf(target - np.array(meta["axes"])) > 1e-10:
            errors.append(["axes", k])
        for key in FIELDS:
            samples = []
            for _, F, local in parents[k]:
                v = local[key]
                if key in FIELDS[:2]:
                    xx, yy, g = v
                    i, j = F[:2]
                    tensor = xx * np.outer(i, i) + yy * np.outer(j, j) + 0.5 * g * (np.outer(i, j) + np.outer(j, i))
                    tx, ty = target[:2]
                    v = [tx @ tensor @ tx, ty @ tensor @ ty, 2 * tx @ tensor @ ty]
                elif key == "shear_strain":
                    v = target[:2] @ (F[0] * v[0] + F[1] * v[1])
                samples.append(v)
            scales[key] = max(scales[key], inf(samples))
            maxima[key] = max(maxima[key], inf(np.mean(samples, axis=0) - np.array(row[key])))
    relative = {k: maxima[k] / s if s else None for k, s in scales.items()}
    for k, s in scales.items():
        if maxima[k] > 1e-10 * s:
            errors.append(["field", k])
    export = load(folder / "export.json")
    trace = load(folder / "observation.json")["post"]
    unchanged = (
        len(trace) == 1
        and trace[0]["before"] == trace[0]["after"] == export["element_digest"]
        and export["element_equal"]
    )
    serialized = raw["displacements"]
    u = np.array([[r["dofs"][d] for d in NAMES] for r in serialized])
    accessible = all(r["node"] == i for i, r in enumerate(serialized)) and np.array_equal(u, p["u"][p["dofs"]])
    ok = (
        len(rows) == len(parents)
        and len(elements) == len(p["conn"])
        and not errors
        and accessible
        and unchanged
        and export["nodal_equal"]
    )
    return dict(
        counts=counts,
        elements=len(elements),
        local_contributions=sum(map(len, parents)),
        displacements_identical=accessible,
        elements_unchanged=unchanged,
        errors=errors,
        absolute=maxima,
        scales=scales,
        relative=relative,
        passed=ok,
        distributed_Q12="NOT_VERIFIED_NATIVE_POST",
    )


