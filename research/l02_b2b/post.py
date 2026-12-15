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


def mirror(u, n):
    grid = u.reshape(n + 1, n + 1, 6)
    result = {}
    for axis, label in enumerate(("axial", "transverse")):
        sign = np.ones(3)
        sign[axis] = -1
        gap = grid - np.flip(grid, axis) * np.r_[sign, -sign]
        shift = float(gap[:, :, 0].mean())
        raw = inf(gap[:, :, :3])
        gap[:, :, 0] -= shift
        result[label] = dict(
            raw_peak_m=raw,
            constant_UX_m=shift,
            translations=inf(gap[:, :, :3]) / inf(u[:, :3]),
            rotations=inf(gap[:, :, 3:]) / inf(u[:, 3:]),
            UZ_peak_m=inf(gap[:, :, 2]),
        )
    return result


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
        # The free edge is parallel to global X. Build the target directly from the facet.
        normal = a["normals"][parents[k][0][0]]
        target = np.array([[1.0, 0.0, 0.0], np.cross(normal, [1.0, 0.0, 0.0]), normal])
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


def analyze(root, key):
    folder = root / key
    source = root / "models" / key
    c = load(source / "checks.json")
    a = dict(np.load(source / "preflight.npz"))
    p = dict(np.load(folder / "primary.npz"))
    assert all(np.array_equal(a[k], p[k]) for k in ("dofs", "conn", "xyz", "fixed"))
    K = sparse.load_npz(folder / "K.npz")
    red = sparse.load_npz(folder / "reduced.npz")
    f, u, r, xyz, free, fixed, idx = (p[k] for k in ("f", "u", "reactions", "xyz", "free", "fixed", "dofs"))
    assert np.array_equal(f, p["audit_f"]) and np.array_equal(p["rhs"], f[free])
    assert np.array_equal(np.sort(np.r_[free, fixed]), np.arange(len(u))) and inf(p["offset"]) == 0
    assert len(free) == c["free"] and K.shape == (len(u), len(u))
    ku = K @ u
    residual = ku - f
    # Row unit conversion M / 1 m.
    peak = max(inf(ku[free]), inf(f[free]))
    force = physical(f[idx], xyz)
    reactions = physical(r[idx], xyz)
    target = np.asarray(c["geometry"]["wrench_target"])
    scale = -target[2]
    load_peak = inf(a["consistent"])
    checks = dict(
        nodal=inf(f[idx] - a["consistent"]) / load_peak,
        force=np.linalg.norm((force - target)[:3]) / scale,
        moment=np.linalg.norm((force - target)[3:]) / (50 * scale),
    )
    support = {}
    for x in (0, 50):
        select = xyz[:, 0] == x
        support[str(x)] = physical(r[idx][select], xyz[select])
    closure = force + reactions
    work = float(f @ u)
    quadratic = float(u @ ku)
    mech = dict(
        residual=inf(residual[free]) / peak,
        force=np.linalg.norm(closure[:3]) / scale,
        moment=np.linalg.norm(closure[3:]) / (50 * scale),
        work=abs(work - quadratic) / max(abs(work), abs(quadratic)),
        reaction=inf((r - residual)[fixed]) / load_peak,
    )
    data = dict(
        pressure_wrench=force,
        reaction_wrench=reactions,
        by_end=support,
        closure=closure,
        force_scale_N=scale,
        moment_scale_Nm=50 * scale,
        nodal_load_peak_N=load_peak,
        free_peak_N=peak,
        free_residual_N=inf(residual[free]),
        work_J=work,
        quadratic_J=quadratic,
        energy_J=quadratic / 2,
        free_reaction=inf(r[free]),
        prescribed=inf(u[fixed]),
        reaction_peak_N=inf(r[fixed]),
        reduced_relative_l2=np.linalg.norm(red @ u[free] - p["rhs"]) / np.linalg.norm(p["rhs"]),
        internal_gap=inf(ku - p["native_internal"]),
        residual_gap=inf(residual - p["native_residual"]),
        symmetry_K=inf((K - K.T).data) / inf(K.data),
    )
    passed = max(mech.values()) <= 1e-8 and data["prescribed"] == data["free_reaction"] == 0 and quadratic > 0
    nodal = u[idx]
    raw = load(folder / "native.json")
    solved = raw["solver"]
    execution = solved["execution"]
    w = nodal[c["observations"], 2] * 1000
    gap = np.maximum.reduce([-302.04 - w, w + 302.00, np.zeros(2)])
    distance = gap / 302.02
    points = [
        dict(node=k, mm=val, gap_mm=g, relative=d, passed=d <= 0.01)
        for k, val, g, d in zip(c["observations"], w, gap, distance)
    ]
    policy = load(folder / "product.json")["qualification"]
    route = dict(
        api=raw["status"],
        verdict=raw["run_verdict"],
        assessment=policy.get("run_verdict"),
        route=c["route"],
        method=execution["used_method"],
        backend=execution["backend_used"],
        fallback=execution["fallback_used"],
        guard=execution["residual_failure_tolerance"],
        relative_l2=solved.get("relative_residual_norm"),
        direct_refinements=solved.get("direct_refinement_iterations"),
        lot07="mitc4_lot07_free_residual" in solved,
        factorized="factorized_mitc3_static_action" in solved,
        assembly_s=execution["assembly_seconds"],
        solve_s=execution["linear_solve_seconds"],
        total_s=execution["total_seconds"],
    )
    return dict(
        id=key,
        points=points,
        split_mm=abs(w[1] - w[0]),
        point_pass=all(x["passed"] for x in points),
        load_gaps=checks,
        load_pass=max(checks.values()) <= 1e-10,
        balances=mech,
        balance_pass=passed,
        raw=data,
        extrema=dict(
            uz_range_m=[min(nodal[:, 2]), max(nodal[:, 2])],
            max_translation_m=np.linalg.norm(nodal[:, :3], axis=1).max(),
            max_rotation_rad=np.linalg.norm(nodal[:, 3:], axis=1).max(),
        ),
        reflection=mirror(nodal, c["n"]),
        recovery=fields(raw, a, p, folder),
        native=route,
    )


if __name__ == "__main__":
    root, key = Path(sys.argv[1]), sys.argv[2]
    result = analyze(root, key)
    save(root / key / "metrics.json", result)
    print(key, result["points"], result["balances"], result["recovery"]["counts"])
