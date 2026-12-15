"""Read native states without importing QF. Sparse matrix actions only."""

from pathlib import Path
import sys
import numpy as np
from scipy import sparse

sys.path.insert(0, str(Path(__file__).resolve().parent))
from evidence import NAMES, load, save, inf
from geometry import DIRECTIONS, L, P, table

FIELDS = ("membrane_strain", "curvature", "shear_strain", "shell_top_von_mises", "shell_bottom_von_mises")


def physical(vector, xyz):
    f = vector[:, :3]
    return np.r_[f.sum(axis=0), (np.cross(xyz, f) + vector[:, 3:]).sum(axis=0)]


COMP = ("membrane", "bending", "shear", "drilling")


def energy(folder, p, a, total):
    # Component matrices copied inside the original sparse assembly, before scattering.
    efile = folder / "elements.npz"
    if not efile.exists():
        return dict(status="NOT_VERIFIED", reason="no native blocks"), []
    blocks = dict(np.load(efile))
    if not set(COMP).issubset(blocks):
        return dict(status="NOT_VERIFIED", reason="missing native components"), []
    values = []
    M = np.zeros(3)
    predicted = np.zeros(3)
    for i, face in enumerate(p["conn"]):
        idx = p["dofs"][face].ravel()
        assert np.array_equal(idx, blocks["indices"][i])
        xy = p["xyz"][face]
        frame = a["native_frames"][i]
        displacement = p["u"][idx]
        local = (displacement.reshape(-1, 3) @ frame.T).ravel()
        ke = blocks["Ke"][i]
        action = ke @ displacement
        full = 0.5 * float(displacement @ action)
        component = {name: float(0.5 * local @ (blocks[name][i] @ local)) for name in COMP}
        int_gap = None
        bubble = [None, None]
        if len(face) == 3:
            complete = blocks["recovery"][i] @ local
            expanded = blocks["expanded"][i]
            bubble = complete[18:]
            int_gap = inf((expanded @ complete)[18:]) / (inf(expanded) * inf(complete)) if inf(complete) else 0.0
        centered = xy - xy.mean(0)
        h = max(np.linalg.norm(np.roll(xy, -1, axis=0) - xy, axis=1))
        offset = (centered @ frame[2])[:, None] * frame[2]
        elemental = action.reshape(-1, 6)
        M += physical(elemental, xy)[3:]
        predicted += np.cross(offset, elemental[:, :3]).sum(axis=0)
        scale = np.tile([1.0, 1.0, 1.0, 1 / h, 1 / h, 1 / h], len(face))
        scaled = ke * np.outer(scale, scale)
        eig = np.linalg.eigvalsh((scaled + scaled.T) * 0.5)
        norm = max(abs(eig))

        def rotations(points):
            rigid = []
            for axis in np.eye(3):
                vec = np.column_stack([np.cross(axis, points), np.tile(axis, (len(face), 1))]).ravel() / scale
                rigid.append(np.linalg.norm(scaled @ vec) / (norm * np.linalg.norm(vec)))
            return max(rigid)

        values.append(
            dict(
                element=i,
                **component,
                global_J=full,
                partition_abs_J=abs(full - sum(component.values())),
                bubble_rx=bubble[0],
                bubble_ry=bubble[1],
                internal_stationarity=int_gap,
                rigid_actual=rotations(centered),
                rigid_projected=rotations(centered - offset),
                zero_count=int(sum(abs(eig) <= norm * 1e-10)),
                negative_count=int(sum(eig < -norm * 1e-10)),
                min_eig_relative=eig[0] / norm,
            )
        )
    sums = {k: float(sum(v[k] for v in values)) for k in COMP}
    partition = sum(v["partition_abs_J"] for v in values) / total
    assembled = abs(sum(v["global_J"] for v in values) - total) / total
    return dict(
        status="PASS" if max(partition, assembled) <= 1e-8 else "FAIL",
        parts_J=sums,
        fractions={k: v / total for k, v in sums.items()},
        element_count=len(values),
        partition=partition,
        assembly_gap=assembled,
        internal_moment_Nm=M,
        offset_moment_Nm=predicted,
        transport_gap=np.linalg.norm(M - predicted) / (P * L),
        max_rigid_actual=max(v["rigid_actual"] for v in values),
        max_rigid_projected=max(v["rigid_projected"] for v in values),
        null_counts=sorted({v["zero_count"] for v in values}),
        negative_count=sum(v["negative_count"] for v in values),
        local_stationarity=max(
            (v["internal_stationarity"] for v in values if v["internal_stationarity"] is not None), default=None
        ),
    ), values


def point(c, nodal):
    ref = load(Path(__file__).with_name("references.json"))
    direction = c["load"]
    j = DIRECTIONS[direction] - 1
    tip = c["tip"]
    observed = float(nodal[tip, j + 1])
    refs = {k: float(v[j]) * 0.0254 for k, v in ref["table10"].items()}
    refs["MacNeal_Harder"] = float(ref["historical_in"][j]) * 0.0254
    lo, hi = sorted([refs["S3"], refs["S4"]])
    gap = max(lo - observed, observed - hi, 0.0)
    distance = gap / ((hi + lo) / 2)
    return dict(
        index=tip,
        tip_state=nodal[tip],
        value_m=observed,
        positive=observed > 0,
        interval_m=[lo, hi],
        distance_m=gap,
        distance=distance,
        accuracy=("PASS" if distance <= 0.01 else "FAIL") if c["mesh"] == "M2" else "DIAGNOSTIC",
        vs={k: dict(delta_m=observed - v, relative=(observed - v) / v) for k, v in refs.items()},
    )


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
            or inf(frame - a["frames"][e]) > 1e-10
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
        normal = min((a["normals"][i] for i, _, _ in parents[k]), key=tuple)
        axis = np.eye(3)[np.flatnonzero(abs(normal) <= min(abs(normal)) + 1e-10)[0]]
        axis = axis - normal * (axis @ normal)
        axis /= np.linalg.norm(axis)
        target = np.array([axis, np.cross(normal, axis), normal])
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


def analyze(root, key, write_tables=False):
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
    factors = np.ones(len(u))
    factors[idx[:, 3:].ravel()] = 1 / L
    peak = max(inf((ku * factors)[free]), inf((f * factors)[free]))
    force = physical(f[idx], xyz)
    reactions = physical(r[idx], xyz)
    target = np.asarray(c["geometry"]["wrench_target"])
    scale = P
    load_peak = inf(a["consistent"])
    checks = dict(
        nodal=inf(f[idx] - a["consistent"]) / load_peak,
        force=np.linalg.norm((force - target)[:3]) / scale,
        moment=np.linalg.norm((force - target)[3:]) / (L * scale),
    )
    closure = force + reactions
    work = float(f @ u)
    quadratic = float(u @ ku)
    mech = dict(
        residual=inf((residual * factors)[free]) / peak,
        force=np.linalg.norm(closure[:3]) / scale,
        moment=np.linalg.norm(closure[3:]) / (L * scale),
        work=abs(work - quadratic) / max(abs(work), abs(quadratic)),
        reaction=inf(((r - residual) * factors)[fixed]) / P,
    )
    data = dict(
        applied_wrench=force,
        reaction_wrench=reactions,
        closure=closure,
        force_scale_N=scale,
        moment_scale_Nm=L * scale,
        nodal_load_peak_N=load_peak,
        free_peak_N=peak,
        free_residual_N=inf((residual * factors)[free]),
        work_J=work,
        quadratic_J=quadratic,
        energy_J=quadratic / 2,
        free_reaction=inf(r[free]),
        prescribed=inf(u[fixed]),
        reaction_peak_N=inf((r * factors)[fixed]),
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
    point_data = point(c, nodal)
    components, values = energy(folder, p, a, quadratic / 2)
    if write_tables and values:
        table(folder / "energy.csv", values)
    if write_tables:
        table(
            folder / "support.csv",
            [
                dict(node=k, **dict(zip(["FX_N", "FY_N", "FZ_N", "MX_Nm", "MY_Nm", "MZ_Nm"], r[row])))
                for k, row in enumerate(idx)
                if xyz[k, 0] == 0
            ],
        )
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
        point=point_data,
        energy=components,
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
        recovery=fields(raw, a, p, folder),
        native=route,
    )


if __name__ == "__main__":
    root, key = Path(sys.argv[1]), sys.argv[2]
    result = analyze(root, key, write_tables=True)
    save(root / key / "metrics.json", result)
    print(key, result["point"]["value_m"], result["balances"], result["recovery"]["counts"])
