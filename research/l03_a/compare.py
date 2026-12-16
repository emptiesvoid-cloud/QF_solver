"""Public evidence replay. No QF import, integration solve or congruence fitting."""

import sys, json, math
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from common import H, C, I, check, sha, load, save, rows, table, arr, np, peak, norm
from scipy import sparse

check()
folder = H / "native"
assert sha(folder / "result.json") == load(folder / "receipt.json")["result"]
for name, fingerprint in load(H / "input-hashes.json").items():
    assert sha(I / name) == fingerprint
for name, fingerprint in load(H / "ready.json")["files"].items():
    if name in ["M.npz", "K.npz", "forces.npz"]:
        assert sha(H / name) == fingerprint
result = load(folder / "result.json")
solver = result["solver"]
audit = result["audit"]
hist = solver["time_history"]
old = arr(I / "j13_tet10_8x4x4_qf_history.npz")
reference = rows(I / "sondes-uz.csv")
witness = rows(I / "torseurs.csv")
assert len(reference) == len(hist) == len(solver["residual_history"]) == 800 and len(witness) == 100
assert solver["time_step"] == 0.0001 and solver["newmark_beta"] == 0.25 and solver["newmark_gamma"] == 0.5
assert solver["rayleigh_alpha"] == solver["rayleigh_beta"] == solver["restart_step"] == 0
assert solver["linear_execution"]["factorization_reused"] and solver["linear_method"] == "direct"
K = sparse.load_npz(H / "K.npz")
M = sparse.load_npz(H / "M.npz")
params = arr(H / "forces.npz")
f0, fix, free, times, factors = [params[k] for k in ("reference", "fixed", "free", "time", "factor")]
assert sorted(fix) == sorted(audit["boundary"]["fixed_indices"]) and np.array_equal(
    free, audit["boundary"]["free_indices"]
)
x = arr(I / "transfer.npz")["coordinates"]
assert len(free) == 3888 and len(fix) == 243
dt = solver["time_step"]
T = sparse.eye(len(free), format="csr")
mf = (T @ M[free][:, free] @ T.T).tocsr()
kf = (T @ K[free][:, free] @ T.T).tocsr()
eff = (kf + 1 / (0.25 * dt**2) * mf).tocsr()
assert eff.nnz == solver["linear_execution"]["effective_matrix_nnz"]


def l2(q):
    scale = peak(q)
    if not scale:
        return 0.0
    z = q / scale
    return float(scale * np.sqrt(z @ z))


def wrench(q):
    b = q.reshape(-1, 3)
    return np.r_[b.sum(axis=0), np.cross(x, b).sum(axis=0)]


def vec(q):
    return [float(q[n]) for n in ("qf_time_s", "aster_time_s")]


def rms(X):
    return float(np.sqrt(np.mean(np.asarray(X) ** 2)))


names = ["fx_n", "fy_n", "fz_n", "mx_nm", "my_nm", "mz_nm"]
disps = []
torques = []
budget = []
comp = []
identities = set()
cp = {}
zero = np.zeros(len(f0))
up = vp = ap = fp = zero
work = simpson = 0.0
sm = 0.0
prev_t = 0.0
labels = {p["node"]: p["label"] for p in load(H / "J23_MODEL.json")["analysis"]["history_probes"]}
force_nodes = np.flatnonzero(f0[2::3]).tolist()
support_records = []
for i, row in enumerate(hist, 1):
    p = folder / f"state.step{i:08d}.npz"
    cp[p.name] = sha(p)
    state = arr(p)
    info = json.loads(str(state["metadata_json"].item()))
    identities.add(info["model_signature"])
    assert i == info["completed_step"] == row["step"] and info["initial_energy"] == 0
    assert (info["time_step"], info["beta"], info["gamma"]) == (dt, 0.25, 0.5)
    t = row["time"]
    factor = row["load_factor"]
    assert t == info["time"] == times[i] and factors[i] == factor and row["damping_power"] == 0
    u, v, a = (state[k] for k in ("displacement", "velocity", "acceleration"))
    assert all(z.shape == (4131,) and np.all(np.isfinite(z)) and not np.any(z[fix]) for z in [u, v, a])
    for n, label in labels.items():
        pr = row["probes"][label]
        assert [pr[k] for k in ("displacement", "velocity", "acceleration")] == [y[3 * n + 2] for y in [u, v, a]]
    f = f0 * factor
    ma = M @ a
    ku = K @ u
    residual = ma + ku - f
    support = np.zeros_like(f)
    support[fix] = residual[fix]
    F = wrench(f)
    R = wrench(support)
    A = wrench(ma)
    B = wrench(ku)
    balance = F + R - A
    dynamic = balance - B
    r_free = l2(residual[free])
    native = row["dynamic_residual_norm"]
    assert native == solver["residual_history"][i - 1]
    ref = max(l2(f[free]), l2(ku[free]), l2(ma[free]))
    rhs = f[free] + mf @ (up[free] / (0.25 * dt**2) + vp[free] / (0.25 * dt) + ap[free])
    effr = l2(eff @ u[free] - rhs)
    da = a - (((u - up) / (0.25 * dt**2) - vp / (0.25 * dt)) - ap)
    dv = v - (vp + dt * (0.5 * ap + 0.5 * a))
    du = u - up - dt * vp - 0.25 * dt**2 * (ap + a)
    ddv = v - vp - 0.5 * dt * (a + ap)
    work += float(0.5 * (f + fp) @ (u - up))
    # J12/J13 integrates a product of linearly interpolated force and velocity.
    left = mid = right = 0.0
    for n in force_nodes:
        j = 3 * n + 2
        left += float(f0[j]) * sm * float(vp[j])
        mid += float(f0[j]) * (0.5 * (sm + factor)) * (0.5 * float(vp[j] + v[j]))
        right += float(f0[j]) * factor * float(v[j])
    simpson += (t - prev_t) * (left + 4.0 * mid + right) / 6.0
    ek = float(0.5 * v @ (M @ v))
    es = float(0.5 * u @ ku)
    E = ek + es
    oldidx = i - 1
    energy = dict(
        step=i,
        time_s=t,
        load_factor=factor,
        kinetic_J=ek,
        strain_J=es,
        total_J=E,
        native_kinetic_J=row["kinetic_energy"],
        native_strain_J=row["strain_energy"],
        native_total_J=row["total_energy"],
        old_kinetic_J=old["kinetic_energy_j"][oldidx],
        old_strain_J=old["strain_energy_j"][oldidx],
        old_total_J=old["total_energy_j"][oldidx],
        old_work_J=old["cumulative_external_work_j"][i],
        old_energy_gap_J=old["energy_minus_work_j"][i],
        simpson_work_J=simpson,
        simpson_gap_J=E - simpson,
        work_discrete_J=work,
        discrete_gap_J=E - work,
        native_r_N=native,
        old_r_N=old["dynamic_residual_norm_n"][oldidx],
        replay_r_N=r_free,
        replay_minus_native_N=r_free - native,
        max_r_component_N=peak(residual[free]),
        guard_scale_N=ref,
        ratio_guard=r_free / ref,
        external_audit_ratio=r_free / max(l2(f[free]), 1.0),
        effective_r_N=effr,
        effective_relative=effr / l2(rhs),
        du_max_m=peak(du),
        dv_max_m_s=peak(ddv),
        recurrence_a_max_m_s2=peak(da),
        recurrence_v_max_m_s=peak(dv),
        max_prescribed=peak(u[fix]),
        balance_F_N=norm(balance[:3]),
        balance_M_Nm=norm(balance[3:]),
        free_wrench_F_N=norm(dynamic[:3]),
        free_wrench_M_Nm=norm(dynamic[3:]),
        Ku_F_N=norm(B[:3]),
        Ku_M_Nm=norm(B[3:]),
    )
    for family, b in zip(
        ("applied", "inertial", "internal", "reaction", "balance", "free"), [F, A, B, R, balance, dynamic]
    ):
        energy.update({family + "_" + nm: value for nm, value in zip(names, b)})
    budget.append(energy)
    oldrow = reference[i - 1]
    d = dict(step=i, time_s=t, qf_time_s=float(oldrow["qf_time_s"]), aster_time_s=float(oldrow["aster_time_s"]))
    for label, n in [("midspan", 112), ("tip", 116)]:
        nm = label + "_uz_m"
        d["current_" + nm] = u[3 * n + 2]
        for tag in ["qf", "aster"]:
            d[tag + "_" + nm] = float(oldrow[tag + "_" + nm])
            d["current_minus_" + tag + "_" + nm] = d["current_" + nm] - d[tag + "_" + nm]
        d["aster_minus_qf_" + nm] = d["aster_" + nm] - d["qf_" + nm]
        for k, b, unit in [("velocity", v, "m_s"), ("acceleration", a, "m_s2")]:
            d["current_" + label + "_" + k + "_" + unit] = b[3 * n + 2]
            d["qf_" + label + "_" + k + "_" + unit] = old["qf_" + label + "_center_" + k][i - 1]
    disps.append(d)
    if i % 8 == 0:
        q = witness[i // 8 - 1]
        z = dict(step=i, time_s=t, qf_time_s=float(q["qf_time_s"]), aster_time_s=float(q["aster_time_s"]))
        for nm, val in zip(names, R):
            z["current_" + nm] = val
            for tag in ["qf", "aster"]:
                z[tag + "_" + nm] = float(q[tag + "_reaction_" + nm])
                z["current_minus_" + tag + "_" + nm] = val - z[tag + "_" + nm]
            z["aster_minus_qf_" + nm] = z["aster_" + nm] - z["qf_" + nm]
        torques.append(z)
        for node in np.flatnonzero(x[:, 0] == 0):
            support_records.append(
                dict(
                    step=i,
                    time_s=t,
                    node=node,
                    fx_N=support[3 * node],
                    fy_N=support[3 * node + 1],
                    fz_N=support[3 * node + 2],
                )
            )
    up, vp, ap, fp, sm, prev_t = u, v, a, f, factor, t
assert len(identities) == 1 and cp[p.name] == sha(folder / "state.npz")
for entry in audit["vectors"]:
    if entry["name"] in ("reactions", "final_displacement", "final_acceleration", "final_velocity"):
        vals = np.zeros_like(u)
        for item in entry["nonzero_entries"]:
            vals[item["index"]] = item["value"]
        target = dict(reactions=support, final_displacement=u, final_velocity=v, final_acceleration=a)[entry["name"]]
        assert np.array_equal(vals, target), entry["name"]


def array(series, cols, prefix):
    return np.array([[r[prefix + "_" + nm] for nm in cols] for r in series])


def summary(series, cols, quantity, unit, tol=None):
    for test, reference in [("current", "qf"), ("current", "aster"), ("aster", "qf")]:
        y = array(series, cols, test)
        ref = array(series, cols, reference)

        def magnitude(q):
            return np.abs(q[:, 0]) if len(cols) == 1 else np.linalg.norm(q, axis=1)

        err = magnitude(y - ref)
        denom = peak(magnitude(ref))
        assert denom > 0
        n = int(np.argmax(err))
        value = float(err[n] / denom)
        gap = max(
            abs(r["time_s" if test == "current" else test + "_time_s"] - r[reference + "_time_s"]) for r in series
        )
        verdict = "DESCRIPTIVE"
        if tol is not None and test == "current":
            verdict = "PASS" if value <= tol and gap <= 1e-12 else "FAIL"
        comp.append(
            dict(
                test=test,
                reference=reference,
                quantity=quantity,
                unit=unit,
                count=len(err),
                time_gap_s=gap,
                peak_test=peak(magnitude(y)),
                peak_reference=denom,
                rms_test=rms(magnitude(y)),
                rms_reference=rms(magnitude(ref)),
                max_abs=err[n],
                step=series[n]["step"],
                time_s=series[n]["time_s"],
                signed_difference_at_max=(float(y[n, 0] - ref[n, 0]) if len(cols) == 1 else ""),
                signed_vector_at_max=json.dumps((y[n] - ref[n]).tolist()),
                rms_difference=rms(err),
                relative_peak=value,
                threshold=(tol if tol is not None and test == "current" else ""),
                status=verdict,
            )
        )


for q in ("midspan_uz_m", "tip_uz_m"):
    summary(disps, [q], q, "m", 1e-6)
for q in names:
    summary(torques, [q], q, "N" if q[0] == "f" else "N m")
summary(torques, names[:3], "force", "N", 1e-5)
summary(torques, names[3:], "moment", "N m", 1e-5)
tests = [r for r in comp if r["status"] != "DESCRIPTIVE"]
assert len(tests) == 8
table(C / "J23_DISPLACEMENTS.csv", disps)
table(C / "J23_REACTION_WRENCHES.csv", torques)
table(C / "J23_ENERGY_AND_BALANCE.csv", budget)
table(C / "J23_COMPARISONS.csv", comp)
table(H / "nodal-reactions.csv", support_records)
save(H / "checkpoint-hashes.json", cp)


def values(q):
    return np.array([s[q] for s in budget])


def stats(y):
    idx = int(np.argmax(abs(y)))
    return dict(max_abs=peak(y), rms=rms(y), step=idx + 1, signed=y[idx], time_s=times[idx + 1])


peaks = {key: stats(values(key)) for key in budget[0]}
for l, r in [
    ("native_total_J", "total_J"),
    ("native_kinetic_J", "kinetic_J"),
    ("native_strain_J", "strain_J"),
    ("kinetic_J", "old_kinetic_J"),
    ("strain_J", "old_strain_J"),
    ("total_J", "old_total_J"),
    ("simpson_work_J", "old_work_J"),
    ("native_r_N", "old_r_N"),
]:
    peaks[l + "_minus_" + r] = stats(values(l) - values(r))
scale = max(peak(values("total_J")), peak(values("simpson_work_J")))
save(
    H / "statistics.json",
    dict(
        summary=peaks,
        signature=next(iter(identities)),
        factorization=solver["linear_execution"],
        status=result.get("run_verdict"),
        policy=result.get("qualification"),
        audit=audit["equilibrium"],
        checks=audit["checks"],
        simpson_relative=peak(values("simpson_gap_J")) / scale,
        discrete_relative=peak(values("discrete_gap_J"))
        / max(peak(values("work_discrete_J")), peak(values("total_J"))),
        comparison="PASS" if all(t["status"] == "PASS" for t in tests) else "FAIL",
    ),
)
print("comparison", [(t["quantity"], t["reference"], t["relative_peak"], t["status"]) for t in tests])
print("replay", peaks["replay_minus_native_N"], peaks["du_max_m"], peaks["recurrence_a_max_m_s2"])
print("terminal", result.get("run_verdict"), audit["equilibrium"])
