"""Arithmetic on a single saved primary state. No QF import or global solve."""

from pathlib import Path
import sys
import time
import numpy as np
from scipy.sparse import load_npz

sys.path.insert(0, str(Path(__file__).resolve().parent))
import oracle as ref
from evidence import save, load, inf, rel, sha
from reconstruction import Recovery

HERE = Path(__file__).resolve().parent


def squared(v, key):
    if v.ndim == 1:
        return v * v
    return (v * v) @ ref.TENSOR if key in ("N", "M") else np.sum(v * v, axis=1)


def relative(a, b):
    return rel(a - b, b)


def integrate(rec, c, degree):
    plate = c["kind"] == "plate"
    keys = ("w", "rot", "N", "M", "Q") if plate else ("uv", "rz", "N", "M", "Q")
    sqerr = dict.fromkeys(keys, 0.0)
    sqref = dict.fromkeys(keys, 0.0)
    energy = np.zeros((len(rec.xy), 4))
    work = area = 0.0
    sample_count = 0
    patch = ref.patch(c["t"])
    for r, s, weight in ref.rule(rec.tri, degree):
        point = rec.evaluate(r, s)
        wt = weight * point["det"]
        sample_count += len(wt)
        area += wt.sum()
        energy += wt[:, None] * point["energy"]
        if degree == "operator":
            continue
        if plate:
            targets = ref.wave(point["xy"], c["t"])
            work += wt @ (ref.surface(point["xy"]) * point["w"])
        else:
            targets = dict(
                uv=ref.patch_u(point["xy"]),
                rz=np.full_like(point["rz"], patch["RZ"]),
                N=np.broadcast_to(patch["N"], point["N"].shape),
                M=np.zeros_like(point["M"]),
                Q=np.zeros_like(point["Q"]),
            )
        for key in keys:
            sqerr[key] += wt @ squared(point[key] - targets[key], key)
            sqref[key] += wt @ squared(targets[key], key)
    total = energy.sum(0)
    out = dict(
        integration_samples=sample_count,
        area=area,
        energies=dict(zip(("Um", "Ub", "Us", "Ud"), total)),
        energy_total=total.sum(),
        energy_physical=total[:3].sum(),
    )
    if degree != "operator":
        out.update(
            sqerr=sqerr,
            sqref=sqref,
            absolute={k: np.sqrt(v) for k, v in sqerr.items()},
            relative={k: rel(np.sqrt(sqerr[k]), np.sqrt(sqref[k])) for k in keys},
            surface_work=work if plate else None,
        )
        if plate:
            out["N_scaled"] = np.sqrt(sqerr["N"]) / (abs(ref.FZ) * np.sqrt(ref.A * ref.B) / ref.A)
    return out, energy


def check_quadrature(coarse, fine, exact, plate):
    # Compare nonzero integral values and also give raw error-integral ratios.
    norm = dict(
        area=relative(coarse["area"], fine["area"]), energy=relative(coarse["energy_total"], fine["energy_total"])
    )
    raw = {}
    for key in fine["energies"]:
        a, b = coarse["energies"][key], fine["energies"][key]
        raw[key] = relative(a, b)
        norm[key] = abs(a - b) / exact["U"]
    if plate:
        norm["work"] = abs(coarse["surface_work"] - fine["surface_work"]) / exact["work"]
    for field in fine["sqerr"]:
        a, b = coarse["sqerr"][field], fine["sqerr"][field]
        denominator = fine["sqref"][field]
        raw["sqerr_" + field] = relative(a, b)
        if denominator:
            norm["sqref_" + field] = relative(coarse["sqref"][field], denominator)
            norm["sqerr_" + field] = abs(a - b) / denominator
        elif plate and field == "N":
            norm["sqerr_N"] = abs(a - b) / (ref.FZ**2 * ref.B / ref.A)
        else:
            # Patch M,Q vanish identically because w,RX,RY are constrained.
            norm["sqerr_" + field] = 0.0 if a == b == 0.0 else float(a != b)
    return dict(scaled=norm, maximum=max(norm.values()), raw_relative=raw)


def tensor_to_global(a, rot):
    v = np.empty((len(a), 2, 2))
    v[:, 0, 0] = a[:, 0]
    v[:, 1, 1] = a[:, 1]
    v[:, 1, 0] = v[:, 0, 1] = a[:, 2]
    tensor = rot.transpose(0, 2, 1) @ v @ rot
    return tensor[:, [0, 1, 0], [0, 1, 1]]


def samples(rec, c, folder, arrays):
    r = s = 1 / 3 if rec.tri else 0.0
    eval0 = rec.evaluate(r, s)
    wt = eval0["det"] * (0.5 if rec.tri else 4.0)
    arrays.update(sample_xy=eval0["xy"], sample_area=wt)
    missing = "NOT_VERIFIED_NATIVE_POST"
    answer = {key: missing for key in ("N", "M", "Q", "distributed_Q12", "nodal_smoothing", "VTU", "faces")}
    for k in ("N", "M", "Q", "rot", "w", "eps", "kappa", "gamma", "drilling"):
        arrays["independent_" + k] = eval0[k]
    if not (folder / "native-fields.npz").is_file():
        return answer
    native = dict(np.load(folder / "native-fields.npz", allow_pickle=False))
    rotation = native["frame"][:, :2, :2]
    assert np.array_equal(native["indices"], np.arange(len(wt)))
    positions = inf(native["points"][:, :2] - eval0["xy"])
    assert positions < 1e-12 and inf(native["natural"] - np.array([r, s])) < 1e-12
    assert inf(native["frame"][:, 2] - np.array([0.0, 0.0, 1.0])) < 1e-12
    assert inf(rotation.transpose(0, 2, 1) @ rotation - np.eye(2)) < 1e-12
    answer.update(
        position_max_abs=positions,
        export=load(folder / "export.json"),
        count=len(wt),
        point="centroid" if rec.tri else "center",
    )
    if c["kind"] == "plate":
        ref_fields = ref.wave(eval0["xy"], c["t"])
    else:
        ref_fields = dict(
            N=np.broadcast_to(ref.patch(c["t"])["N"], eval0["N"].shape),
            M=np.zeros_like(eval0["M"]),
            Q=np.zeros_like(eval0["Q"]),
        )
    for key in ("N", "M", "Q"):
        if key not in native:
            continue
        raw = native[key]
        val = tensor_to_global(raw, rotation) if key in ("N", "M") else np.einsum("ei,eij->ej", raw, rotation)
        arrays["native_global_" + key] = val
        oracle = ref_fields[key]
        recovered = eval0[key]

        def norm(v):
            return np.sqrt(wt @ squared(v, key))

        answer[key] = dict(
            native_to_oracle_abs=norm(val - oracle),
            native_to_oracle_rel=rel(norm(val - oracle), norm(oracle)),
            native_to_independent_abs=norm(val - recovered),
            native_to_independent_rel=rel(norm(val - recovered), norm(recovered)),
            native_to_independent_inf=inf(val - recovered),
            oracle_norm=norm(oracle),
            independent_to_oracle_abs=norm(recovered - oracle),
            independent_to_oracle_rel=rel(norm(recovered - oracle), norm(oracle)),
        )
    faces = {}
    for side, sign in (("top", 1.0), ("bottom", -1.0)):
        if side + "_stress" not in native:
            continue
        t = c["t"]
        z = sign * t / 2
        assert inf(native[side + "_z"] - z) < 1.0e-14
        actual = tensor_to_global(native[side + "_stress"], rotation)
        field = eval0["N"] / t + sign * 6 * eval0["M"] / t**2
        exact = ref_fields["N"] / t + sign * 6 * ref_fields["M"] / t**2

        def magnitude(v):
            return np.sqrt(wt @ squared(v, "M"))

        equivalent = np.sqrt(field[:, 0] ** 2 + field[:, 1] ** 2 - field[:, 0] * field[:, 1] + 3 * field[:, 2] ** 2)
        faces[side] = dict(
            z=z,
            absolute=magnitude(actual - field),
            relative=rel(magnitude(actual - field), magnitude(field)),
            to_oracle=rel(magnitude(actual - exact), magnitude(exact)),
            vm_inf=inf(equivalent - native[side + "_vm"]),
        )
        arrays[side + "_independent_stress"] = field
    if faces:
        answer["faces"] = faces
    if "node_ids" in native:
        conn = rec.conn
        ids = native["node_ids"]
        counts = np.bincount(conn.ravel())
        assert np.all(counts > 0) and np.array_equal(np.sort(ids), np.arange(len(counts)))

        def average(v):
            values = np.zeros((len(counts), v.shape[1]))
            for offset in range(conn.shape[1]):
                np.add.at(values, conn[:, offset], v)
            return (values / counts[:, None])[ids]

        fields = {}
        for key in ("eps", "kappa", "gamma"):
            raw = native["node_" + key]
            local = average(native[key])
            global_avg = average(eval0[key])
            arrays["common_xy_average_" + key] = global_avg
            fields[key] = dict(
                raw_component_average_gap=inf(raw - local),
                xy_average_gap=inf(raw - global_avg),
                xy_average_relative=rel(inf(raw - global_avg), inf(global_avg)),
            )
            if key == "eps" and c["kind"] == "patch":
                fields[key].update(
                    raw_as_xy_patch_relative=inf(raw - ref.EPS) / inf(ref.EPS),
                    common_xy_patch_relative=inf(global_avg - ref.EPS) / inf(ref.EPS),
                )
        answer["nodal_smoothing"] = fields
    return answer


def algebra(p, k, scale):
    xyz, dofs, f, u, rc, fixed, free = [p[x] for x in ("xyz", "dofs", "f", "u", "reactions", "fixed", "free")]
    ku = k @ u
    residual = ku - f
    mult = np.ones_like(u)
    mult[dofs[:, 3:].ravel()] = 1 / ref.LC
    rr = inf((residual * mult)[free])
    denominator = max(inf((ku * mult)[free]), inf((f * mult)[free]))
    assert denominator > 0 and scale > 0
    load = ref.wrench(xyz, f[dofs])
    reactions = ref.wrench(xyz, rc[dofs])
    gap = load + reactions
    work = f @ u
    quad = u @ ku
    ratios = dict(
        residual=rr / denominator,
        force=inf(gap[:3]) / scale,
        moment=inf(gap[3:]) / (scale * ref.LC),
        work_identity=rel(work - quad, max(abs(work), abs(quad))),
    )
    return dict(
        ratios=ratios,
        applied=load,
        reactions=reactions,
        total=gap,
        free_numerator=rr,
        free_denominator=denominator,
        force_scale=scale,
        moment_scale=scale * ref.LC,
        work=work,
        uKu=quad,
        U=0.5 * quad,
        work_numerator=abs(work - quad),
        work_denominator=max(abs(work), abs(quad)),
        fixed_u_inf=inf(u[fixed]),
        reaction_fixed_gap=inf(rc[fixed] - residual[fixed]),
        free_reaction_inf=inf(rc[free]),
        native_action_gap=inf(ku - p["native_internal"]),
        native_residual_gap=inf(residual - p["native_residual"]),
        symmetry=inf((k - k.T).data) / inf(k.data),
    )


def process(root, c, folder, output):
    started = time.perf_counter()
    limits = load(HERE / "contract.json")["limits"]
    plate = c["kind"] == "plate"
    t = c["t"]
    exact = ref.constants(t) if plate else ref.patch(t)
    state = dict(np.load(folder / "primary.npz", allow_pickle=False))
    k = load_npz(folder / "K.npz")
    red = load_npz(folder / "reduced.npz")
    xyz, conn, dofs, u = [state[k] for k in ("xyz", "conn", "dofs", "u")]
    assert k.shape == (c["total"],) * 2 and red.shape == (c["free"],) * 2
    with np.load(root / "models" / c["id"] / "preflight.npz") as orig:
        assert all(np.array_equal(state[key], orig[key]) for key in ("xyz", "conn", "dofs", "fixed"))
        assert inf(state["f"][dofs] - orig["f"]) / inf(orig["f"]) <= 1e-12
    nodal = u[dofs]
    alg = algebra(state, k, c["force_scale"])
    alg["reduced_relative_l2"] = np.linalg.norm(red @ u[state["free"]] - state["rhs"]) / np.linalg.norm(state["rhs"])
    rec = Recovery(xyz, conn, nodal, t)
    arrays = {}
    if rec.tri:
        arrays.update(
            delta=rec.delta, internal_rotation=rec.internals, stationarity=rec.stationarity, condition=rec.cond
        )
    integrations = {}
    for degree in ("operator", 8, 12):
        data, en = integrate(rec, c, degree)
        integrations[str(degree)] = data
        arrays["element_energy_" + str(degree)] = en
    op, q8, q12 = [integrations[key] for key in ("operator", "8", "12")]
    native = samples(rec, c, folder, arrays)
    agreement = check_quadrature(q8, q12, exact, plate)
    operator_gap = relative(op["energy_total"], alg["U"])
    mech = {k: v is not None and v <= limits["balance"] for k, v in alg["ratios"].items()}
    mech.update(fixed=alg["fixed_u_inf"] == 0, reaction=alg["reaction_fixed_gap"] == alg["free_reaction_inf"] == 0)
    checks = dict(
        mechanics=mech,
        loads=max(c["loads"].values()) <= limits["loads"],
        quadrature=agreement["maximum"] <= limits["post"],
        energy_reconstruction=operator_gap is not None and operator_gap <= limits["balance"],
    )
    diagnostics = dict(
        relative_U=relative(alg["U"], exact["U"]),
        relative_work=relative(alg["work"], exact["work"]),
        relative_energy_operator=operator_gap,
        relative_energy_fine=relative(q12["energy_total"], alg["U"]),
        fine_minus_operator=q12["energy_total"] - op["energy_total"],
        shares={k: v / q12["energy_total"] for k, v in q12["energies"].items()},
    )
    if plate:
        choices = rec.center((ref.A / 2, ref.B / 2))
        value = choices[0]["value"]
        error = dict(
            center=relative(value, exact["W"]),
            w=q12["relative"]["w"],
            rot=q12["relative"]["rot"],
            work=diagnostics["relative_work"],
            M=q12["relative"]["M"],
            Q=q12["relative"]["Q"],
            N_scaled=q12["N_scaled"],
            Ub=relative(q12["energies"]["Ub"], exact["Ub"]),
            Us=relative(q12["energies"]["Us"], exact["Us"]),
        )
        diagnostics.update(
            center=value,
            center_locations=choices,
            absolute_center=abs(value - exact["W"]),
            absolute_work=abs(alg["work"] - exact["work"]),
            surface_vs_nodal=relative(q12["surface_work"], alg["work"]),
        )
        checks["precision"] = (
            {k: error[k] <= lim for k, lim in limits["n3"].items()}
            if (c["level"] == 3 and not c["distorted"])
            else None
        )
    else:
        target = ref.patch_u(xyz[:, :2])
        error = dict(
            displacement=inf(nodal[:, :2] - target) / inf(target),
            N=q12["relative"]["N"],
            energy=diagnostics["relative_U"],
            RZ=inf(nodal[:, 5] - exact["RZ"]) / abs(exact["RZ"]),
            work=diagnostics["relative_work"],
        )
        diagnostics.update(
            rz_range=[nodal[:, 5].min(), nodal[:, 5].max()],
            blocked_w_rx_ry=inf(nodal[:, 2:5]),
            max_reaction=inf(state["reactions"]),
            relative_max_reaction=inf(state["reactions"]) / c["force_scale"],
        )
        checks["precision"] = {k: error[k] <= limits["patch"] for k in ("displacement", "N", "energy")}
    np.savez_compressed(output / "recovered.npz", **arrays)
    results = dict(
        id=c["id"],
        algebra=alg,
        exact=exact,
        integrations=integrations,
        agreement=agreement,
        errors=error,
        diagnostics=diagnostics,
        native_samples=native,
        checks=checks,
        state_sha256=sha(folder / "primary.npz"),
        K_sha256=sha(folder / "K.npz"),
        post_seconds=time.perf_counter() - started,
    )
    save(output / "metrics.json", results)
    print(c["id"], error, checks, flush=True)
    return results


if __name__ == "__main__":
    root = Path(sys.argv[1])
    cell = sys.argv[2]
    case = next(x for x in load(root / "manifest.json")["cases"] if x["id"] == cell)
    process(root, case, root / cell, Path(sys.argv[3]) if len(sys.argv) > 3 else root / cell)
