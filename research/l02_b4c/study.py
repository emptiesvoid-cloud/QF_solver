"""A–C and discrete section transfer. No global solve, inversion or change of archived arrays."""

from pathlib import Path
import sys
import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
from mechanics import (
    L,
    B,
    P,
    axes,
    loads,
    names,
    scale,
    dofs,
    idx,
    free,
    conn,
    read,
    save,
    table,
    peak,
    info,
    cube,
    sparse_norm,
    scaled,
    assemble,
    wrench,
    physical_geometry,
    archived_elements,
    gauss_map,
    evaluate_energy,
    nodal_actions,
    reading,
    authenticate,
    regions,
)
from traces import traces, patches, drilling

home, out = map(Path, sys.argv[1:3])
root = home / "inputs"
authenticate(root)
summary = dict(environment=info(), states={}, directions={}, operators={}, closure={})
cfg = read(root / "provenance.json")
model = read(root / "FY/model.json")
elements = archived_elements(root, model["materials"]["shell"])
spec = elements[0].material
D = (spec.membrane_matrix, spec.bending_matrix, spec.shear_matrix, np.array([[spec.drilling_stiffness]]))
assert spec.drilling_scale == 1e-4 and spec.shear_factor == 5 / 6
summary["material"] = dict(E=spec.E, nu=spec.nu, t=spec.t, kd=spec.drilling_stiffness)
X = np.asarray(model["nodes"])
assert peak(X - physical_geometry()) <= 1e-14
frames = []
plane = []
maps = []
planar = []
weights = []
shape = []
local_B = []
matrix = []
rank = []
old = cube(root / "FY/K0/elements.npz")
new = cube(root / "FY/K1/elements.npz")["K"]
historical = cube(root / "FY/B4a.npz")
reference = cube(root / "FY/local.npz")
assert np.array_equal(old["indices"], idx) and np.array_equal(historical["x"], X[conn])
assert len(new) % 192 == 0
for e, face in enumerate(conn):
    points = X[face]
    R, xy, T = elements[1].calculation_map(points)
    R0, x0 = elements[0].project_to_local_midplane(points)
    A = elements[0].transform_dofs(R)
    assert np.array_equal(R, R0) and np.array_equal(xy, x0) and np.array_equal(T, reference["T"][e])
    assert np.array_equal(points.mean(0) + xy @ R[:2], historical["xp"][e])
    assert peak(historical["xp"][e] - points - reference["arms"][e]) <= 1e-14
    block = elements[0].stiffness_local_components(xy)
    block1 = elements[1].stiffness_local_components(xy)
    for k in names:
        assert np.array_equal(block[k], block1[k]) and np.array_equal(block[k], old[k][e])
    assert np.array_equal(sum(block.values()), reference["local_K"][e])
    b, w, n = gauss_map(elements[1], xy)
    assert np.min(w) > 0
    frames.append(R)
    plane.append(xy)
    maps.append([A, T])
    planar.append([block[k] for k in names])
    weights.append(w)
    shape.append(n)
    local_B.append(b)
    length = np.linalg.norm(points - np.roll(points, 1, axis=0), axis=1).max()
    de = np.tile([1, 1, 1, 1 / length, 1 / length, 1 / length], 4)
    operators = []
    for op, (element, g) in enumerate(zip(elements, (A, T))):
        ke = element.stiffness(points)
        assert np.array_equal(ke, old["Ke"][e]) if op == 0 else all(np.array_equal(ke, v) for v in new[e::192])
        z = np.linalg.eigvalsh(0.5 * (ke + ke.T) * np.outer(de, de))
        positive = z > z[-1] * 1e-10
        assert positive.sum() == 18 and z[0] >= -z[-1] * 1e-10
        rank.append(
            dict(
                element=e,
                operator=op,
                smallest=z[0],
                lowest_positive=z[positive][0],
                largest=z[-1],
                nullity=6,
                positive=18,
                condition=z[-1] / z[positive][0],
            )
        )
        operators.append([g.T @ block[k] @ g for k in names])
    matrix.append(operators)
table(out / "LOCAL_RANK.csv", rank)
R, xy, weights, N, Bp = map(np.asarray, (frames, plane, weights, shape, local_B))
T = np.array(maps).transpose(1, 0, 2, 3)
K = np.array(matrix).transpose(1, 2, 0, 3, 4)
xp = historical["xp"]
d = xp - X[conn]
G = np.einsum("egij,nejk->negik", Bp, T, optimize=True)
summary["geometry"] = dict(
    elements=len(X[conn]),
    arms_nonzero=int(np.count_nonzero(np.linalg.norm(d, axis=2))),
    arm_m=[np.linalg.norm(d, axis=2).min(), np.linalg.norm(d, axis=2).max()],
    min_detJ=weights.min(),
    max_detJ=weights.max(),
    matches_K=[192, 192],
    blocks_per_map=768,
)
print("Local maps, operators, historical blocks and projected positions reproduced", flush=True)
SS = [[assemble(part) for part in ops] for ops in K]
OS = [sum(parts[1:], parts[0]) for parts in SS]
matrices = []
ops = []
cross = []
attrib = []
balance = []
transfer = []
actions = {}
states = {}
F = {}
U = {}
for j, case in enumerate(loads):
    m = read(root / case / "model.json")
    pre = cube(root / case / "preflight.npz")
    previous = cube(root / case / "B4a.npz")
    local = cube(root / case / "local.npz")
    assert np.array_equal(m["nodes"], X) and np.array_equal([el["nodes"] for el in m["elements"]], conn)
    assert m["materials"] == model["materials"] and m["fixed_dofs"] == [dict(node=n, dofs=axes) for n in range(5)]
    assert np.array_equal(pre["native_frames"], R)
    assert np.array_equal(previous["xp"], xp) and np.array_equal(local["T"], T[1])
    assert np.array_equal(local["local_K"], reference["local_K"])
    assert np.array_equal(old["Ke"], cube(root / case / "K0/elements.npz")["Ke"])
    assert np.array_equal(new, cube(root / case / "K1/elements.npz")["K"])
    tractions = m["distributed_loads"]
    assert len(tractions) == 4 and not m["loads"]
    for number, traction in enumerate(tractions):
        assert traction["coordinate_system"] == "global" and traction["type"] == "edge_traction"
        assert traction["element"] == 188 + number and traction["edge"] == 1
        assert peak(np.array(traction["value"]) - np.eye(3)[j + 1] * P / B) < 1e-10
    target = np.zeros((245, 6))
    target[-5:, j + 1] = P * np.array([1, 2, 2, 2, 1]) / 8
    for op in range(2):
        folder = root / case / ("K" + str(op))
        p, A, red = reading(root, case, op)
        X0 = p["xyz"]
        u, f, r = p["u"], p["f"], p["reactions"]
        assert all(
            np.array_equal(p[k], arr) and np.array_equal(pre[k], arr)
            for k, arr in (("xyz", X), ("conn", conn), ("dofs", dofs), ("fixed", np.arange(30)))
        )
        assert np.array_equal(free, p["free"]) and np.array_equal(f, p["audit_f"])
        assert peak(f - target.ravel()) / P < 1e-10 and np.array_equal(f[free], p["rhs"])
        assert not peak(u[:30]) and not peak(r[free]) and not peak(p["offset"])
        assert np.array_equal(p["native_internal"] - f, p["native_residual"])
        assert np.array_equal(r[:30], p["native_residual"][:30])
        assert np.array_equal(f, F.setdefault(case, f))
        U[case, op] = u
        if not j:
            matrices.append(A)
        else:
            assert sparse_norm(A - matrices[op]) == 0
        restriction = A[free][:, free]
        raw_restriction_gap = sparse_norm(restriction - red) / sparse_norm(red)
        assert sparse_norm(0.5 * (restriction + restriction.T) - red) == 0
        assert raw_restriction_gap <= 1e-10
        q = scaled(A, np.arange(1470))
        err = sparse_norm(scaled(OS[op] - A, np.arange(1470))) / sparse_norm(q)
        sym = sparse_norm(q - q.T) / sparse_norm(q)
        assert err <= 1e-10 and sym <= 1e-10
        imp = read(folder / "imports.json")["wheel"]
        assert (imp if op else imp["sha256"]) == cfg["archives"]["new" if op else "old"]["sha256"]
        api = read(folder / "api.json")
        raw = read(folder / "native_extract.json")
        assert np.array_equal(raw["frames"], R)
        assert np.array_equal([[row["dofs"][k] for k in axes] for row in raw["displacements"]], u[dofs])
        failures = [row["name"] for row in raw["checks"] if row["status"] == "FAIL"]
        assert api["state"] == ("RETURNED" if op else "REFUSED_OR_ERROR")
        assert raw["verdict"] == ("WARNING" if op else "FAIL")
        assert failures == ([] if op else ["equilibrium:global_moment_balance"])
        if not op:
            assert api["exception"] == "QualificationGateError"
        ku = A @ u
        res = ku - f
        rf = red @ u[free] - f[free]
        retained = res.copy()
        retained[:30] = 0
        residual = peak(rf * scale[free]) / max(peak((ku * scale)[free]), peak((f * scale)[free]))
        reaction = peak(((res - r) * scale)[:30]) / P
        action = peak((ku - p["native_internal"]) * scale) / P
        ext = wrench(X, f + r)
        free_wrench = wrench(X, retained)
        force = np.linalg.norm(ext[:3]) / P
        moment = np.linalg.norm(ext[3:]) / (P * L)
        work = f @ u
        identity = abs(work - u @ ku) / abs(work)
        mom0 = next(row for row in raw["checks"] if row["name"] == "equilibrium:global_moment_balance")
        g = nodal_actions(u[idx], K[op])
        actions[case, op] = g
        ref_g = previous["action"] if not op else local["physical_forces"]
        action_diff = peak((g.sum(0) - ref_g.reshape(192, 24)) * scale[:24]) / P
        mg = wrench(X[conn], g.sum(0))
        closure = np.linalg.norm((mg - ext - free_wrench)[3:]) / (P * L)
        target_m = read(root / "history.json")["MITC4-M2-" + case]["native_ratio"] if not op else 0
        assert max(residual, reaction, identity, force, abs(moment - target_m), action, closure, action_diff) < 1e-8
        rec = dict(
            load=case,
            operator=op,
            api=api["state"],
            policy=raw["verdict"],
            archived_moment_status=mom0["status"],
            residual=residual,
            free_peak_N=peak(rf * scale[free]),
            reaction_over_P=reaction,
            internal_over_P=action,
            element_action_over_P=action_diff,
            force_over_P=force,
            moment_over_PL=moment,
            free_moment_over_PL=np.linalg.norm(free_wrench[3:]) / (P * L),
            wrench_closure_PL=closure,
            W_J=work,
            energy_identity=identity,
            reassembly=err,
            raw_free_gap=raw_restriction_gap,
            symmetry=sym,
            mean_um=work / P * 1e6,
            tip_um=u[dofs[242, j + 1]] * 1e6,
        )
        assert abs(work / P - target[-5:, j + 1] @ u[dofs[-5:, j + 1]] / P) < 1e-14
        summary["states"][case + str(op)] = rec
        balance.append(rec)
        states[case, op] = p
        for i in range(1, 49):
            # Cut at station i. Left subdomain includes bands 0..i-1. Read internal actions at its right edge.
            subset = np.arange(4 * i - 4, 4 * i)
            mask = conn[subset] // 5 == i
            origin = X[5 * i + 2]
            fields = [(k, g[n]) for n, k in enumerate(names)] + [("total", g.sum(0))]
            for k, values in fields:
                v = values[subset].reshape(4, 4, 6)[mask]
                pts = X[conn[subset][mask]]
                tau = wrench(pts - origin, v)
                ref = wrench(X - origin, f)
                imbalance = ref - tau
                virtual = np.sum(u[dofs[conn[subset][mask]]] * v)
                transfer.append(
                    dict(
                        load=case,
                        op=op,
                        station=i,
                        block=k,
                        **dict(zip("Fx Fy Fz Mx My Mz".split(), tau)),
                        work_J=virtual,
                        force_gap_P=np.linalg.norm(imbalance[:3]) / P if k == "total" else "",
                        moment_gap_PL=np.linalg.norm(imbalance[3:]) / (P * L) if k == "total" else "",
                    )
                )
    u0, u1 = [U[case, o] for o in (0, 1)]
    f = F[case]
    C0, C1 = f @ u0, f @ u1
    change = C1 - C0
    energy = np.empty((2, 2, 4, 192))
    for a, u in enumerate((u0, u1)):
        for b, A in enumerate(matrices):
            total = 0.5 * u @ (A @ u)
            parts = 0.5 * evaluate_energy(u[idx], K[b], u[idx])
            energy[a, b] = parts
            mismatch = abs(total - parts.sum()) / abs(total)
            localref = (
                (previous["parts_J"] if a == 0 else local["energy"])
                if a == b
                else (local["energy_A_fixed_u"] if a == 1 else None)
            )
            gap = peak(parts.T - localref) / abs(total) if localref is not None else 0
            assert max(mismatch, gap) < 1e-8
            cross.append(
                dict(
                    load=case,
                    combination=f"E{a}{b}",
                    displacement=a,
                    operator=b,
                    status=("B4_REFUSED_DIAGNOSTIC" if a == 0 else "B4b_RETURNED_WARNING")
                    if a == b
                    else "OFF_EQUILIBRIUM",
                    **dict(zip(names, parts.sum(axis=1))),
                    total_J=total,
                    partition_gap=mismatch,
                    record_gap=gap if localref is not None else "",
                )
            )
    contributions = evaluate_energy(u1[idx], K[0] - K[1], u0[idx])
    r0 = matrices[0] @ u0 - f
    r1 = matrices[1] @ u1 - f
    correction = np.array([-u1 @ r0, u0 @ r1, u1 @ ((matrices[1] - matrices[1].T) @ u0)])
    direct = u1 @ ((matrices[0] - matrices[1]) @ u0)
    assert change != 0
    # In addition to the unrounded assembled operators, check the exact archived symmetric reductions.
    from scipy.sparse import load_npz

    M0, M1 = [load_npz(root / case / ("K" + str(i)) / "reduced.npz") for i in range(2)]
    y0, y1 = u0[free], u1[free]
    reduced_cross = y1 @ ((M0 - M1) @ y0)
    reduced_correction = np.array([-y1 @ (M0 @ y0 - f[free]), y0 @ (M1 @ y1 - f[free])])
    reduced_closure = abs(change - reduced_cross - reduced_correction.sum()) / abs(change)
    assert reduced_closure <= 1e-8
    closure = max(abs(change - value - correction.sum()) for value in (direct, contributions.sum())) / abs(change)
    assert closure <= 1e-8
    summary["directions"][case] = dict(
        C0=C0,
        C1=C1,
        change_J=change,
        ratio=C1 / C0,
        raw_J=direct,
        reduced_J=reduced_cross,
        reduced_corrections_J=reduced_correction,
        reduced_closure=reduced_closure,
        corrections_J=correction,
        closure=closure,
        blocks_J=contributions.sum(1),
        signed=contributions.sum(1) / change,
        abs_share=np.abs(contributions.sum(1)) / np.abs(contributions.sum(1)).sum(),
        abs_local_share=np.abs(contributions).sum(1) / np.abs(contributions).sum(),
        free_residual_work_bound_J=np.linalg.norm(u1[free] / scale[free]) * np.linalg.norm((r0 * scale)[free])
        + np.linalg.norm(u0[free] / scale[free]) * np.linalg.norm((r1 * scale)[free]),
        gradient_direct_at_u0=energy[0, 1, 3].sum() - energy[0, 0, 3].sum(),
        gradient_direct_at_u1=energy[1, 1, 3].sum() - energy[1, 0, 3].sum(),
        drilling_net=energy[1, 1, 3].sum() - energy[0, 0, 3].sum(),
    )
    for name, ids in [("all", np.arange(192)), *regions(), *((f"e{i:03}", [i]) for i in range(192))]:
        part = contributions[:, ids].sum(axis=1)
        attrib.append(
            dict(
                load=case,
                region=name,
                n=len(ids),
                **dict(zip(names, part)),
                sum_J=part.sum(),
                fraction=part.sum() / change,
                membrane_abs_sum_J=np.abs(contributions[0, ids]).sum(),
                membrane_loss_u0_J=(energy[0, 0, 0, ids] - energy[0, 1, 0, ids]).sum(),
                membrane_loss_u1_J=(energy[1, 0, 0, ids] - energy[1, 1, 0, ids]).sum(),
            )
        )
    np.savez_compressed(
        out / (case + ".npz"),
        energy=energy,
        attribution=contributions,
        internal0=actions[case, 0],
        internal1=actions[case, 1],
    )
print("Four reduced equations and moment records verified", flush=True)
for extent, ids in (("global", np.arange(1470)), ("free", free)):

    def extract(A):
        return scaled(A[ids][:, ids], ids)

    baseline = sparse_norm(extract(matrices[0]))
    delta = extract(matrices[1] - matrices[0])
    gap = sparse_norm(delta - extract(OS[1] - OS[0])) / sparse_norm(delta)
    summary["closure"][extent] = gap
    assert gap < 1e-10
    kinds = ids % 6 < 3
    for j, k in enumerate((*names, "total")):
        m0, m1 = [extract(SS[o][j] if j < 4 else matrices[o]) for o in (0, 1)]
        diff = m1 - m0
        for sub, mask1, mask2 in (
            ("all", None, None),
            ("TT", kinds, kinds),
            ("TR", kinds, ~kinds),
            ("RT", ~kinds, kinds),
            ("RR", ~kinds, ~kinds),
        ):
            v0, v1, dd = [sparse_norm(m if mask1 is None else m[mask1][:, mask2]) for m in (m0, m1, diff)]
            ops.append(
                dict(
                    extent=extent,
                    block=k,
                    submatrix=sub,
                    norm0=v0,
                    norm1=v1,
                    delta_norm=dd,
                    over_block0=dd / sparse_norm(m0),
                    over_total0=dd / baseline,
                )
            )
            if k in ("bending", "shear") or sub == "TT":
                assert dd / sparse_norm(m0) <= 1e-10
table(out / "OPERATOR_COMPARISON.csv", ops)
table(out / "STATES.csv", balance)
table(out / "CROSS_ENERGY_MATRIX.csv", cross)
table(out / "COMPLIANCE_ATTRIBUTION.csv", attrib)
table(out / "SECTION_TRANSFER.csv", transfer)
np.savez_compressed(out / "geometry.npz", X=X, R=R, xy=xy, d=d, T=T, B=Bp, w=weights, N=N, planar=np.array(planar))
summary["edges"] = traces(out, elements, X, R, xy, T, d, U, D)
summary["patches"] = patches(out, X, K, U, G, weights, D)
summary["drilling"] = drilling(out, X, R, G, T, weights, N, U, D, K, states)
save(out / "results.json", summary)
print("Primary read complete")
