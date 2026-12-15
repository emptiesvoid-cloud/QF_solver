"""Post-process each native TRACE state against its untouched MIXTE and interpolant."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from bench import H, DATA, TAGS, C, common, dg, get, inf, load, load_npz, norm, np, save, sha, sq, dot, zones
from compare import measure, actions, compare
from evidence import verify_product


def spatial(a, b):
    mask = zones()
    results = []
    for name, m in mask.items():
        w = a["area"][m]
        old, new = [p["cell_error"][m] for p in (a, b)]
        left, right = [p["cell_total2"][m] for p in (a, b)]
        row = dict(
            zone=name,
            share_distance=np.sum(abs(left / left.sum() - right / right.sum())),
            correlation=(w @ dot(old, new)) / np.sqrt((w @ sq(old)) * (w @ sq(new))),
        )
        for k in ("p", "r", "slope", "vbar", "internal", "delta", "g"):
            i = m if len(a[k]) == len(m) else m.repeat(2)
            v = b[k][i] - a[k][i]
            row[k + "_change_rms"] = np.sqrt(sq(v).mean())
        results.append(row)
    return results


def run(tag, target):
    p, K, old, prior = get(tag)
    src = DATA / tag
    receipt = load(src / "receipt.json")
    assert receipt["invocations"] == 1 and receipt["job"] and receipt["junit"]
    for k, h in receipt["files"].items():
        assert sha(src / k) == h, k
    q = common.read(src / "primary.npz")
    A = load_npz(src / "K.npz")
    T = load_npz(src / "transform.npz")
    red = load_npz(src / "reduced.npz")
    assert (K != A).nnz == 0
    assert all(np.array_equal(p[k], q[k]) for k in ("xyz", "conn", "dofs", "fixed", "f"))
    assert np.array_equal(q["f"], q["audit_f"])
    m = common.read(H / "preflight01/models" / tag / "prescription.npz")
    u, d, free, offset = q["u"], q["dofs"], q["free"], q["offset"]
    assert np.array_equal(free, m["free"]) and np.array_equal(offset, m["offset"])
    assert (
        np.array_equal(T.nonzero()[0], free) and np.array_equal(T.indices, np.arange(len(free))) and np.all(T.data == 1)
    )
    assert np.array_equal(T @ u[free] + offset, u)
    assert np.array_equal(q["rhs"], (q["f"] - K @ offset)[free])
    sub = K[free, :][:, free]
    assert (red != 0.5 * (sub + sub.T)).nnz == 0
    src_doc = load(src / "product.json")
    ex = src_doc["solver"]["execution"]
    status = src_doc["status"]
    api = load(src / "api.json")
    assert api["status"] == status
    model_ok = bool(
        status == "PASS"
        and ex["used_method"] == "direct"
        and ex["backend_used"] == "scipy"
        and not ex["fallback_used"]
        and ex["residual_failure_tolerance"] == 1e-7
        and not src_doc["qualification"]["blocking_errors"]
    )
    dest = target / tag
    F, tests = measure(tag, q, u, dest, src)
    fixed = q["fixed"]
    d0 = p["u"]
    extra = m["extra"]
    W = m["continuous_reactions"]
    act, arr = actions(tag, q, A, u, free, W)
    before, _ = actions(tag, p, K, d0, p["free"], W)
    assert np.array_equal(q["native_internal"], arr["internal"]) and np.array_equal(
        q["native_residual"], arr["residual"]
    )
    assert np.array_equal(q["reactions"][fixed], arr["reaction"][fixed]) and inf(q["reactions"][extra]) == 0
    assert inf(u[fixed]) == inf(u[extra] - offset[extra]) == 0
    assert act["reaction_work"] == u @ arr["reaction"]
    np.savez_compressed(dest / "actions.npz", **arr)
    # Continuous normal-moment action is zero on newly imposed rotations.
    force = arr["reaction"][extra]
    residual = q["native_residual"]
    work = offset[extra] * force
    case = dict(
        tag=tag,
        k_identical=True,
        f_identical=True,
        prescribed_gap=inf(u[extra] - offset[extra]),
        trace_peak=inf(offset),
        original_gap=inf(d0[extra] - offset[extra]),
        original_gap_rms=np.sqrt(np.mean((d0[extra] - offset[extra]) ** 2)),
        trace_reaction_peak=inf(force),
        trace_reaction_rms=np.sqrt(np.mean(force**2)),
        trace_work_sum=work.sum(),
        trace_work_abs_sum=abs(work).sum(),
        trace_work_over_exact=act["reaction_work"] / C["work"],
        delta_w=norm((u - d0)[d[:, 2]]) / norm(d0[d[:, 2]]),
        delta_R=norm((u - d0)[d[:, 3:5]]) / norm(d0[d[:, 3:5]]),
        independent_R_inf=inf(residual[free]),
        MIXTE=before,
        TRACE=act,
        native_status=status,
        policy=src_doc["qualification"]["run_verdict"],
        native_relative=src_doc["solver"]["relative_residual_norm"],
        method=ex["used_method"],
        assembly_s=ex["assembly_seconds"],
        linear_s=ex["linear_solve_seconds"],
        api_s=api["elapsed_s"],
        energy_reconstruction=abs(tests["integrations"]["operator"]["energy_total"] / act["U"] - 1),
        reduced_l2=norm(red @ u[free] - q["rhs"]) / norm(q["rhs"]),
    )
    net = common.read(H / "imposed01" / tag / "blocks.npz")
    ed = net["edofs"]
    independent = net["components"].sum(0)[net["group"]]
    ar = np.einsum("nij,nj->ni", independent, u[ed])
    summed = np.zeros_like(u)
    np.add.at(summed, ed, ar)
    case.update(
        action_absolute=inf(summed - K @ u),
        action_over_load=inf(summed - K @ u) / inf(q["f"]),
        action_scaled=inf(summed - K @ u) / inf(abs(K) @ abs(u)),
    )
    assert case["action_scaled"] <= 1e-10
    pair = compare(tag, p, d0, u, "MIXTE_TRACE", dest)
    direct = compare(tag, p, m["interpolant"], u, "I_TRACE", dest)
    case["max_closure"] = max(row["closure"] for row in pair + direct)
    case["max_linear"] = max(row["linear"] for row in pair + direct)
    case["max_vector"] = max(row["vector"] for row in pair + direct)
    for row in (pair[0], direct[0]):
        assert abs(row["final"] - tests["errors"]["Q"]) <= 1e-9
    table = spatial(common.read(H / "history" / tag / "fields.npz"), common.read(dest / "fields.npz"))
    save(dest / "spatial.json", table)
    case["structure"] = table[0]
    case["precision"] = {k: bool(tests["errors"][k] <= v) for k, v in dg.PLAN["criteria"].items()}
    case["precision"]["total_work"] = bool(act["total_error"] <= 0.02)
    case["mechanics"] = {k: bool(act[k] <= 1e-8) for k in ("residual", "force", "moment", "identity")}
    case["mechanics"].update(
        route=model_ok, prescribed=bool(case["prescribed_gap"] == 0), energy=bool(case["energy_reconstruction"] <= 1e-8)
    )
    save(dest / "summary.json", case)
    print(tag, act["residual"], tests["errors"]["Q"], case["mechanics"], case["precision"], flush=True)


if __name__ == "__main__":
    verify_product(H / "preflight01")
    for tag in TAGS:
        run(tag, H / sys.argv[1])
