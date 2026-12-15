"""Common-point traces, rigid/deforming fits, and drilling work on fixed displacements."""

import numpy as np
from mechanics import (
    L,
    B,
    names,
    loads,
    conn,
    idx,
    dofs,
    peak,
    table,
    smooth_frame,
    edges,
    regions,
    neighborhoods,
    normed_rigid,
    evaluate_energy,
    nodal_actions,
    fields,
)


def unit(x):
    return x / np.linalg.norm(x)


def tensor(y, engineering):
    a, b, c = y
    return np.array([[a, c / (2 if engineering else 1)], [c / (2 if engineering else 1), b]])


def traces(out, elements, X, R, xy, T, d, U, D):
    corners = np.array([[-1, -1], [1, -1], [1, 1], [-1, 1]])
    raw = []
    geometry = []
    stats = {}
    pairs = edges()
    probes = (0.0, 0.5 - 0.5 / np.sqrt(3), 0.5, 0.5 + 0.5 / np.sqrt(3), 1.0)
    for number, (a, b, e, g, sign) in enumerate(pairs):
        chord = X[b] - X[a]
        h = np.linalg.norm(chord)
        t = chord / h
        normal = R[e, 2] + R[g, 2]
        n = unit(normal - t * (t @ normal))
        co = np.cross(n, t)
        ds = []
        local = []
        probes_B = []
        for j in (e, g):
            i, k = [list(conn[j]).index(v) for v in (a, b)]
            local.append([i, k])
            ds.append(d[j, [i, k]])
            el = elements[1]
            tying = el.shear_tying_vectors(xy[j])
            Bmat = []
            for s in probes:
                xi, eta = (1 - s) * corners[i] + s * corners[k]
                layer = el.strain_matrices_local(xy[j], xi, eta, tying)
                Bmat.append(np.vstack([layer.Bm, layer.Bb, layer.Bs, layer.Bd]))
            probes_B.append(np.array(Bmat))
        ds = np.array(ds)
        angle = np.arctan2(np.linalg.norm(np.cross(R[e, 2], R[g, 2])), R[e, 2] @ R[g, 2])
        frame = dict(
            edge=number,
            a=a,
            b=b,
            e=e,
            g=g,
            orientation_e=sign,
            orientation_g=-sign,
            family="transverse" if b - a == 1 else "longitudinal",
            angle_deg=np.degrees(angle),
            length_m=h,
        )
        for tag, v in (
            ("t", t),
            ("co", co),
            ("n", n),
            ("ne", R[e, 2]),
            ("ng", R[g, 2]),
            ("dea", ds[0, 0]),
            ("deb", ds[0, 1]),
            ("dga", ds[1, 0]),
            ("dgb", ds[1, 1]),
        ):
            frame.update({tag + axis: value for axis, value in zip("xyz", v)})
        geometry.append(frame)
        for (case, aidx), u in U.items():
            state = u[dofs]
            v = state[[a, b], :3]
            rot = state[[a, b], 3:]
            rv = rot[1] - rot[0]
            scale = max(np.linalg.norm(state[:, :3], axis=1).max(), L * np.linalg.norm(state[:, 3:], axis=1).max())
            elong = (v[1] - v[0]) @ t / h
            for op in range(2):
                result = stats.setdefault(
                    case + str(aidx) + str(op),
                    dict(
                        physical=0.0,
                        rotation=0.0,
                        identity=0.0,
                        nodal=0.0,
                        raw=0.0,
                        lift=0.0,
                        lift_m=0.0,
                        lift_count=0,
                        elongation=0.0,
                        rotation_gradient=0.0,
                    ),
                )
                planes = []
                strains = []
                rotation = []
                for side, j in enumerate((e, g)):
                    q = T[op, j] @ u[idx[j]]
                    vq = q.reshape(4, 6)[local[side]]
                    planes.append(vq[:, :3] @ R[j])
                    rotation.append(vq[:, 3:] @ R[j])
                    strains.append(probes_B[side] @ q)
                planes = np.array(planes)
                rotation = np.array(rotation)
                direct = planes - op * np.cross(rotation, ds)
                err = peak(direct - v) / scale
                result["nodal"] = max(result["nodal"], err)
                delta = ds[0] - ds[1]
                for ix, s in enumerate(probes):
                    w = np.array([1 - s, s])
                    vp = w @ planes
                    theta = w @ rotation
                    offset = w @ ds
                    physical = w @ direct
                    lifted = vp - np.cross(theta, offset)
                    raw_jump = vp[0] - vp[1]
                    jump = lifted[0] - lifted[1]
                    predicted = (op - 1) * np.cross(w @ rot, w @ delta) + op * s * (1 - s) * np.cross(
                        rv, delta[1] - delta[0]
                    )
                    lift_deriv = (
                        planes[:, 1] - planes[:, 0] - np.cross(rv, offset) - np.cross(w @ rot, ds[:, 1] - ds[:, 0])
                    )
                    phys_gap = np.linalg.norm(physical[0] - physical[1])
                    rot_gap = np.linalg.norm(theta[0] - theta[1])
                    ident = np.linalg.norm(jump - predicted)
                    result["physical"] = max(result["physical"], phys_gap / scale)
                    result["rotation"] = max(result["rotation"], rot_gap * L / scale)
                    result["identity"] = max(result["identity"], ident / scale)
                    result["raw"] = max(result["raw"], np.linalg.norm(raw_jump) / scale)
                    result["lift"] = max(result["lift"], np.linalg.norm(jump) / scale)
                    result["lift_m"] = max(result["lift_m"], np.linalg.norm(jump))
                    result["lift_count"] += int(s == 0.5 and np.linalg.norm(jump) / scale > 1e-6)
                    indicators = []
                    for side, j in enumerate((e, g)):
                        y = strains[side][ix]
                        projected_t = unit(R[j, :2] @ t)
                        z = R[j, :2] @ t
                        membrane = tensor(y[:3], True)
                        nn = tensor(D[0] @ y[:3], False)
                        q = D[2] @ y[6:8]
                        indicators.append(
                            [
                                z @ membrane @ z,
                                projected_t @ membrane @ projected_t,
                                z @ nn @ z,
                                (R[j, :2] @ co) @ nn @ z,
                                z @ y[6:8],
                                z @ q,
                                y[8],
                                theta[side] @ n,
                                theta[side] @ R[j, 2],
                                lift_deriv[side] @ t / h,
                            ]
                        )
                    a0, a1 = indicators
                    result["elongation"] = max(result["elongation"], abs(a0[9] - a1[9]))
                    result["rotation_gradient"] = max(result["rotation_gradient"], np.linalg.norm(rv) / h)
                    record = dict(
                        edge=number,
                        load=case,
                        u=aidx,
                        K=op,
                        s=s,
                        physical_m=phys_gap,
                        rotation_rad=rot_gap,
                        projected_gap_m=np.linalg.norm(raw_jump),
                        position_gap_m=np.linalg.norm(offset[0] - offset[1]),
                        lift_gap_m=np.linalg.norm(jump),
                        lift_gap_U=np.linalg.norm(jump) / scale,
                        identity_m=ident,
                        du_t_ds=elong,
                        dtheta_ds=np.linalg.norm(rv) / h,
                        relative_spin=rv @ n,
                        jump_t=jump @ t,
                        jump_co=jump @ co,
                        jump_n=jump @ n,
                    )
                    for key, x0, x1 in zip(
                        (
                            "eps_tt",
                            "eps_proj",
                            "Ntt_Npm",
                            "Nct_Npm",
                            "gamma_t",
                            "Qt_Npm",
                            "drill",
                            "normal_common",
                            "normal_own",
                            "lift_elong",
                        ),
                        a0,
                        a1,
                    ):
                        record[key + "_e"] = x0
                        record[key + "_g"] = x1
                    raw.append(record)
    assert all(max(v[k] for k in ("physical", "rotation", "identity", "nodal")) < 1e-10 for v in stats.values())
    table(out / "EDGE_GEOMETRY.csv", geometry)
    table(out / "EDGE_COMPATIBILITY.csv", raw)
    return stats


def patches(out, X, K, U, G, w, D):
    totals = {(case, a): 0.5 * evaluate_energy(u[idx], K[a], u[idx]).sum() for (case, a), u in U.items()}
    rows = []
    section = []
    stats = {}
    ref = []
    for case in loads:
        for i in range(49):
            ids = np.arange(5 * i, 5 * i + 5)
            grid = X[ids]
            center = grid.mean(0)
            h = np.linalg.norm(grid[-1] - grid[0])
            fit = normed_rigid(grid, h)
            dd = np.tile([1, 1, 1, h, h, h], 5)
            C = smooth_frame(center[0])
            for a in range(2):
                v = U[case, a][dofs[ids]].ravel()
                y = np.linalg.lstsq(dd[:, None] * fit, v * dd, rcond=None)[0]
                z = np.r_[C @ y[:3], C @ y[3:] / h]
                section.append(
                    dict(
                        load=case,
                        u=a,
                        station=i,
                        x_m=center[0],
                        h=h,
                        **dict(zip("ut ug un rt rg rn".split(), z)),
                        residual_m=np.linalg.norm((v - fit @ y) * dd),
                    )
                )
    for kind, key, elist in neighborhoods():
        es = np.asarray(elist)
        nodes, inverse = np.unique(conn[es].ravel(), return_inverse=True)
        grid = X[nodes]
        h = np.linalg.norm(grid[:, None] - grid[None, :], axis=2).max()
        M = normed_rigid(grid, h)
        dd = np.tile([1.0, 1.0, 1.0, h, h, h], len(nodes))
        Me = M.reshape(-1, 6, 6)[inverse].reshape(len(es), 24, 6)
        loc = K[:, :, es]
        flat = np.tile([1.0, 1.0, 1.0, 1 / h, 1 / h, 1 / h], 4)
        # Scatter by node to form the action on all six probes, never a dense patch stiffness.
        rg = np.zeros((2, len(nodes), 6, 6))
        val = loc.sum(1) @ Me
        for o in range(2):
            np.add.at(rg[o], inverse, val[o].reshape(-1, 6, 6))
        denom = np.linalg.norm(loc.sum(1) * np.outer(flat, flat), axis=(2, 3)).sum(1)
        ratio = (
            np.linalg.norm(rg.reshape(2, -1, 6) / dd[None, :, None], axis=1)
            / denom[:, None]
            / np.linalg.norm(dd[:, None] * M, axis=0)
        )
        ref.append(
            dict(
                kind=kind,
                id=key,
                first=int(es[0]),
                elements=len(es),
                nodes=len(nodes),
                h=h,
                **{
                    f"K{o}_{name}": ratio[o, n]
                    for o in range(2)
                    for n, name in enumerate(("TX", "TY", "TZ", "RX", "RY", "RZ"))
                },
            )
        )
        assert peak(ratio[1]) <= 1e-10
        for (case, a), u in U.items():
            v = u[dofs[nodes]].ravel()
            y = np.linalg.lstsq(dd[:, None] * M, v * dd, rcond=None)[0]
            r = (Me @ y).reshape(len(es), 24)
            x = u[idx[es]]
            z = x - r
            E = 0.5 * evaluate_energy(x, loc, x).sum(2)
            Er = 0.5 * evaluate_energy(r, loc, r).sum(2)
            Ed = 0.5 * evaluate_energy(z, loc, z).sum(2)
            Ec = evaluate_energy(r, loc, z).sum(2)
            baseline = max(E.sum(1))
            direct_gap = peak(E - Er - Ed - Ec)
            raw = np.stack([E, Er, Ed, Ec])
            # Avoid cancellation in weak fields by evaluating the same four bilinear forms at Gauss points.
            # Keep every original quadratic contraction, including any local tolerance exceedance.
            for o in range(2):
                full, rig, dev = [(G[o, es] @ vect[:, None, :, None])[..., 0] for vect in (x, r, z)]
                for j, sl in enumerate(fields):

                    def bilinear(left, right):
                        return np.sum(w[es] * np.sum((left[:, :, sl] @ D[j]) * right[:, :, sl], axis=2))

                    E[o, j] = 0.5 * bilinear(full, full)
                    Er[o, j] = 0.5 * bilinear(rig, rig)
                    Ed[o, j] = 0.5 * bilinear(dev, dev)
                    Ec[o, j] = bilinear(rig, dev)
            gap = peak(E - Er - Ed - Ec)
            assert gap <= 1e-8 * baseline, (case, a, kind, key, gap, baseline)
            assert peak(raw - np.stack([E, Er, Ed, Ec])) <= 1e-8 * abs(totals[case, a]), (case, a, kind, key)
            for o in range(2):
                fld = (G[o, es] @ z[:, None, :, None])[..., 0]
                row = dict(
                    load=case,
                    u=a,
                    kind=kind,
                    id=key,
                    K=o,
                    h_m=h,
                    rigid_action=peak(ratio[o]),
                    fit_norm_m=np.linalg.norm(v * dd),
                    remainder_norm_m=np.linalg.norm((v - M @ y) * dd),
                    **dict(zip("tx ty tz rx ry rz".split(), np.r_[y[:3], y[3:] / h])),
                    gap_J=gap,
                    local_scale_J=baseline,
                    gap_local_ratio=gap / baseline,
                    matrix_gap_J=direct_gap,
                    matrix_gap_local_ratio=direct_gap / baseline,
                    direct_local_exceeded=bool(direct_gap > 1e-8 * baseline),
                    gap_global_ratio=gap / totals[case, a],
                    matrix_gap_global_ratio=direct_gap / totals[case, a],
                    direct_integral_difference_J=peak(raw[:, o] - np.stack([E, Er, Ed, Ec])[:, o]),
                    **{
                        f"matrix_{tag}_{name}_J": raw[t, o, k]
                        for t, tag in enumerate(("all", "rig", "dev", "cross"))
                        for k, name in enumerate(names)
                    },
                )
                for j, k in enumerate(names):
                    row.update(
                        {
                            k + "_J": E[o, j],
                            k + "_rigid_J": Er[o, j],
                            k + "_deforming_J": Ed[o, j],
                            k + "_cross_J": Ec[o, j],
                            k + "_rms": np.sqrt(np.sum((fld[:, :, fields[j]] ** 2) * w[es, :, None]) / w[es].sum()),
                        }
                    )
                rows.append(row)
            target = stats.setdefault(case + str(a) + "_" + kind, np.zeros(7))
            vals = (E[0, 0] - E[1, 0], Er[0, 0] - Er[1, 0], Ed[0, 0] - Ed[1, 0], Ec[0, 0] - Ec[1, 0])
            target += np.r_[vals, abs(vals[0]), abs(vals[2]), abs(vals[3])]
    table(out / "RIGID_DEFORMING_DECOMPOSITION.csv", rows)
    table(out / "RIGID_ACTION.csv", ref)
    table(out / "SECTION_ROTATIONS.csv", section)
    return stats


def drilling(out, X, R, G, T, w, N, U, D, K, states):
    rows = []
    regions_csv = []
    work = []
    parts = []
    summary = {}
    raw = {}
    kd = D[-1][0, 0]
    for (case, a), u in U.items():
        v = u[idx]
        for op in (0, 1):
            q = (T[op] @ v[..., None]).reshape(192, 4, 6)
            gamma = (G[op] @ v[:, None, :, None])[..., 0]
            rz = np.einsum("egi,ei->eg", N, q[:, :, 5])
            z = gamma[:, :, 8]
            omega = rz - z
            action = nodal_actions(v, K[op, 3])
            integrated = np.einsum("eg,eg,egi->ei", w, z, G[op, :, :, 8, :]) * kd
            energy = 0.5 * kd * w * z * z
            total = 0.5 * evaluate_energy(v, K[op], v).sum()
            assert peak((integrated - action) * np.tile([1, 1, 1, 1 / L, 1 / L, 1 / L], 4)) < 1e-8 * 4.4482216152605
            assert abs(energy.sum() - 0.5 * np.sum(v * action)) / total < 1e-8
            raw[case + str(a) + str(op)] = action
            mean = (z * w).sum(1) / w.sum(1)
            variation = 0.5 * kd * w * (z - mean[:, None]) ** 2
            # Rotate into the analytical longitudinal / transverse axes via the closest proper in-plane rotation.
            material = gamma.copy()
            for e in range(192):
                x = X[conn[e]]
                for g in range(4):
                    point = N[e, g] @ x
                    y = N[e, g] @ ((conn[e] % 5 / 4 - 0.5) * B)
                    basis = smooth_frame(point[0], y)
                    M = basis[:2] @ R[e, :2].T
                    angle = np.arctan2(M[1, 0] - M[0, 1], np.trace(M))
                    H = np.array([[np.cos(angle), -np.sin(angle)], [np.sin(angle), np.cos(angle)]])
                    for j in (0, 1):
                        mat = H @ tensor(gamma[e, g, fields[j]], True) @ H.T
                        material[e, g, fields[j]] = (mat[0, 0], mat[1, 1], 2 * mat[0, 1])
                    material[e, g, 6:8] = H @ gamma[e, g, 6:8]
                    theta = N[e, g] @ v[e].reshape(4, 6)[:, 3:]
                    rows.append(
                        dict(
                            load=case,
                            u=a,
                            K=op,
                            e=e,
                            band=e // 4,
                            lane=e % 4,
                            gauss=g,
                            x_m=point[0],
                            w_m2=w[e, g],
                            r=rz[e, g],
                            spin=omega[e, g],
                            gap=z[e, g],
                            r_smooth=theta @ basis[2],
                            mean_gap=mean[e],
                            fluct_gap=z[e, g] - mean[e],
                            r2=rz[e, g] ** 2,
                            spin2=omega[e, g] ** 2,
                            cross=-2 * rz[e, g] * omega[e, g],
                            J=energy[e, g],
                            fluct_J=variation[e, g],
                        )
                    )
            for name, ids in [("all", np.arange(192)), *regions()]:
                W = w[ids]
                fac = 0.5 * kd * W
                regions_csv.append(
                    dict(
                        load=case,
                        u=a,
                        K=op,
                        region=name,
                        energy_J=energy[ids].sum(),
                        fraction=energy[ids].sum() / energy.sum(),
                        mean_facet_J=0.5 * kd * np.sum(W.sum(1) * mean[ids] ** 2),
                        fluct_facet_J=variation[ids].sum(),
                        r2_J=np.sum(fac * rz[ids] ** 2),
                        spin2_J=np.sum(fac * omega[ids] ** 2),
                        cross_J=-2 * np.sum(fac * rz[ids] * omega[ids]),
                        gap_rms=np.sqrt(np.sum(W * z[ids] ** 2) / W.sum()),
                    )
                )
                for j, k in enumerate(names):
                    values = material[ids, :, fields[j]]
                    avg = np.sum(W[..., None] * values, axis=(0, 1)) / W.sum()
                    dev = values - avg
                    mean_E = 0.5 * W.sum() * avg @ D[j] @ avg
                    fluct_E = 0.5 * np.einsum("eg,egi,ij,egj->", W, dev, D[j], dev)
                    reference = 0.5 * evaluate_energy(v[ids], K[op, j, ids], v[ids]).sum()
                    assert abs(mean_E + fluct_E - reference) <= 1e-8 * total
                    parts.append(
                        dict(
                            load=case,
                            u=a,
                            K=op,
                            region=name,
                            block=k,
                            area_m2=W.sum(),
                            mean_J=mean_E,
                            fluctuation_J=fluct_E,
                            integrated_J=reference,
                            **{f"mean_{q}": a0 for q, a0 in enumerate(avg)},
                        )
                    )
            for other in loads:
                test = U[other, op][idx]
                lhs = np.sum(test * action)
                rhs = np.sum(kd * w * z * (G[op, :, :, 8, :] @ test[..., None])[:, :, 0])
                assert abs(lhs - rhs) <= 1e-8 * total
                work.append(
                    dict(
                        load=case,
                        u=a,
                        K=op,
                        variation=other,
                        operator_of_variation=op,
                        nodal_drill_J=lhs,
                        gauss_drill_J=rhs,
                        absolute_gap_J=abs(lhs - rhs),
                    )
                )
            summary[case + str(a) + str(op)] = dict(
                total_J=total,
                drill_J=energy.sum(),
                share=energy.sum() / total,
                Q1=energy[:48].sum() / energy.sum(),
                mean_share=1 - variation.sum() / energy.sum(),
                sensitivity_J=-2 * energy.sum() if op == a else None,
                compliance_J=states[case, a]["f"] @ u if op == a else None,
            )
    table(out / "DRILLING_DISTRIBUTION.csv", rows)
    table(out / "DRILLING_REGIONS.csv", regions_csv)
    table(out / "VIRTUAL_WORK.csv", work)
    table(out / "MEAN_FLUCTUATION.csv", parts)
    np.savez_compressed(out / "drill_actions.npz", **raw)
    return summary
