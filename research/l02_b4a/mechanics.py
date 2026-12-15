"""Local maps and tests. The only stiffness inputs are 24 by 24."""

import numpy as np
from numpy.linalg import norm
from common import L, P, MODES


def transport(d):
    H = np.eye(24)
    for i, (a, b, c) in enumerate(d):
        j = 6 * i
        H[j : j + 3, j + 3 : j + 6] = [[0, c, -b], [-c, 0, a], [b, -a, 0]]
    return H


def scaling(h):
    return np.tile([1.0, 1.0, 1.0, 1 / h, 1 / h, 1 / h], 4)


def scaled(K, D):
    return K * np.outer(D, D)


def wrench(g, x, o):
    a = g.reshape(4, 6)
    return np.r_[a[:, :3].sum(0), (np.cross(x - o, a[:, :3]) + a[:, 3:]).sum(0)]


def spectrum(K, D):
    S = scaled(K, D)
    eig, Q = np.linalg.eigh((S + S.T) / 2)
    s = max(abs(eig))
    null = abs(eig) <= s * 1e-10
    pos = eig[eig > s * 1e-10]
    return (
        S,
        s,
        Q[:, null],
        dict(
            eigenvalues=eig,
            rank=int(sum(~null)),
            negative=int(sum(eig < -s * 1e-10)),
            zero=int(sum(null)),
            symmetry=norm(S - S.T, 2) / s,
            condition_positive=pos[-1] / pos[0],
        ),
    )


def rigid(K, D, S, s, Z, w, kind, label, part, store, rows):
    # Axes of the action array: points, origins, modes, nodal components.
    vectors = np.stack([w["physical"], w["projected"]])
    action = vectors @ K.T
    q = vectors / D
    a = q @ S.T
    qn = norm(q, axis=-1)
    ratio = norm(a, axis=-1) / (s * qn)
    dist = norm(q - (q @ Z) @ Z.T, axis=-1) / qn
    energy = 0.5 * np.sum(vectors * action, axis=-1)
    en = 2 * energy / (s * qn**2)
    virtual = action @ w["probes"].T
    # All actions read back with both sets of lever arms.
    wr = np.array(
        [
            [
                [[wrench(g, points, o) for g in group] for o, group in zip(w["origins"], family)]
                for family in action
            ]
            for points in (w["x"], w["xp"])
        ]
    )
    origin = norm((action - action[:, :1]) * D, axis=-1) / (s * qn[:, :1])
    target = 0 if kind == "C" else 1
    key = kind + "_" + part
    for name, val in dict(
        action=action, ratio=ratio, distance=dist, energy=energy, wrench=wr, work=virtual, origin=origin
    ).items():
        store[key + "_" + name] = val
    if part == "total":
        for i, points in enumerate(("physical", "projected")):
            for j in range(3):
                for m, mode in enumerate(MODES):
                    v = wr[i, i, j, m]
                    rows.append(
                        [
                            label,
                            kind,
                            points,
                            j,
                            mode,
                            ratio[i, j, m],
                            dist[i, j, m],
                            energy[i, j, m],
                            norm(v[:3]) / P,
                            norm(v[3:]) / (P * L),
                            virtual[i, j, m, 0],
                            origin[i, j, m],
                        ]
                    )
    # Compare physical action excess to the action of the nodal displacement error.
    extra = np.zeros_like(vectors[0])
    for m, axis in enumerate(np.vstack((np.eye(3), w["frame"][2])), 3):
        extra[:, m].reshape(3, 4, 6)[:, :, :3] = np.cross(axis, w["x"] - w["xp"])
    identity = norm((action[0] - action[1] - extra @ K.T) * D, axis=-1) / (s * qn[0])
    return dict(
        physical_max=ratio[0].max(),
        projected_max=ratio[1].max(),
        RN_max=ratio[:, :, 6].max(),
        center_physical=ratio[0, 0],
        center_projected=ratio[1, 0],
        null_distance=dist[target].max(),
        origin_change=origin.max(),
        excess_identity=identity.max(),
        min_normalized_energy=en.min(),
        target_max=ratio[target].max(),
    )


def virtual(K, K0, D, s, T, w, kind, part, store):
    B = w["probes"]
    Y = B @ T.T
    lf = Y @ K0.T
    g = B @ K.T
    dual = lf @ T
    qnorm = norm(B / D, axis=1)
    bound = s * np.outer(qnorm, qnorm)
    work = B @ g.T
    work0 = Y @ lf.T
    gap = np.max(abs(work - work0) / bound)
    dualgap = max(norm((dual - g) * D, axis=1) / (s * qnorm))
    rel = max(
        abs(a - b) / max(abs(a), abs(b)) if a or b else 0.0 for a, b in zip(work.diagonal(), work0.diagonal())
    )
    wp = np.array([[wrench(v, w["x"], o) for v in g] for o in w["origins"]])
    wq = np.array([[wrench(v, w["xp"], o) for v in g] for o in w["origins"]])
    R = w["frame"]
    projected_global = (lf.reshape(-1, 8, 3) @ R).reshape(-1, 24)
    plane = np.array([[wrench(v, w["xp"], o) for v in projected_global] for o in w["origins"]])
    target = wp if kind == "C" else wq
    shift = wp[:, :, 3:] - wp[:1, :, 3:] + np.cross((w["origins"] - w["origins"][0])[:, None, :], wp[:, :, :3])
    name = kind + "_" + part
    for suffix, data in dict(
        f=g,
        local_f=lf,
        dual=dual,
        work_matrix=work,
        local_work=work0,
        physical_wrench=wp,
        projected_wrench=wq,
        plane_wrench=plane,
    ).items():
        store[name + "_" + suffix] = data
    return dict(
        energy_J=0.5 * work.diagonal(),
        work_gap=gap,
        dual_gap=dualgap,
        energy_relative=rel,
        minimum_2U_scaled=min(work.diagonal() / bound.diagonal()),
        force_P=norm(target[:, :, :3], axis=-1).max() / P,
        moment_PL=norm(target[:, :, 3:], axis=-1).max() / (P * L),
        physical_moment_PL=norm(wp[:, :, 3:], axis=-1).max() / (P * L),
        transfer_PL=norm((target - plane)[:, :, 3:], axis=-1).max() / (P * L),
        shift_PL=norm(shift, axis=-1).max() / (P * L),
    )


def arbitrary(w, D, A, T, store):
    f = w["dual"]
    B = w["probes"]
    gp = T.T @ f
    gq = A.T @ f
    projected = np.array([wrench(gq, w["xp"], o) for o in w["origins"]])
    physical = np.array([wrench(gp, w["x"], o) for o in w["origins"]])
    omitted = np.array([wrench(gq, w["x"], o) for o in w["origins"]])
    work = B @ gp
    local = (B @ T.T) @ f
    den = norm(D * gp) * norm(B / D, axis=1)
    store.update(arbitrary_physical=gp, arbitrary_projected=gq)
    return dict(
        physical=physical,
        projected=projected,
        without_couple=omitted,
        physical_work=work,
        plane_work=local,
        work=max(abs(work - local) / den),
        force_P=max(norm((physical - projected)[:, :3], axis=1)) / P,
        moment_PL=max(norm((physical - projected)[:, 3:], axis=1)) / (P * L),
        omitted_couple_PL=max(norm((omitted - projected)[:, 3:], axis=1)) / (P * L),
        omitted_work=max(abs(B @ gq - local) / den),
    )


def test_operator(K, K0, T, D, w, kind, label, part, store, rows):
    S, s, Z, spec = spectrum(K, D)
    rb = rigid(K, D, S, s, Z, w, kind, label, part, store, rows)
    vw = virtual(K, K0, D, s, T, w, kind, part, store)
    total = part == "total"
    passed = bool(
        spec["negative"] == 0
        and spec["symmetry"] <= 1e-10
        and max(rb["target_max"], rb["origin_change"], rb["excess_identity"], vw["dual_gap"], vw["work_gap"])
        <= 1e-10
        and min(rb["min_normalized_energy"], vw["minimum_2U_scaled"]) >= -1e-10
        and max(vw["moment_PL"], vw["force_P"], vw["transfer_PL"], vw["shift_PL"]) <= 1e-8
        and (not total or (spec["rank"] == 18 and max(rb["null_distance"], vw["energy_relative"]) <= 1e-8))
    )
    return dict(spectral=spec, rigid=rb, probes=vw, passed=passed)


def operator_gap(K, Kref, D):
    return norm(scaled(K - Kref, D), 2) / norm(scaled(Kref, D), 2)


def negative(w, A, H, blocks, D):
    wrong = A @ (2 * np.eye(24) - H)
    T = A @ H
    trials = {
        "wrong_sign": wrong.T @ blocks["total"] @ wrong,
        "native_drilling": T.T @ (blocks["total"] - blocks["drilling"]) @ T + A.T @ blocks["drilling"] @ A,
    }
    q = w["physical"][0, 3:6] / D
    result = {}
    for name, K in trials.items():
        S, s, _, _ = spectrum(K, D)
        result[name] = norm(q @ S.T, axis=1) / (s * norm(q, axis=1))
    return result
