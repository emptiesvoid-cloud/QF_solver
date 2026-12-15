"""Phase C. Continuous weak actions, full 18-column elemental probes and sparse scatter."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from bench import H, NAMES, Recovery, T, TAGS, common, dg, get, inf, load, norm, np, ref, residuals, save, sq
from compare import compare, measure, field
from scipy.sparse import coo_matrix
from evidence import verify_product


def weak(p):
    # Virtual work of the continuous stress resultants against unmodified P1 test functions.
    x = p["xyz"][p["conn"], :2]
    dN = np.array([[-1, -1], [1, 0], [0, 1]])
    J = dN.T @ x
    D = np.linalg.inv(J) @ dN.T
    det = np.linalg.det(J)
    tx, ty = D[:, 0], D[:, 1]
    weak = np.zeros((len(x), 3, 3))
    for r, s, w in ref.rule(True, 12):
        n = np.array([1 - r - s, r, s])
        z = ref.wave(n @ x, T)
        xx, yy, xy = z["M"].T[:, :, None]
        qx, qy = z["Q"].T[:, :, None]
        weak += (
            w
            * det[:, None, None]
            * np.stack((qx * tx + qy * ty, -xy * tx - yy * ty - qy * n, xx * tx + xy * ty + qx * n), -1)
        )
    result = np.zeros_like(p["u"])
    np.add.at(result, p["dofs"][p["conn"], 2:5], weak)
    return result, weak


def blocks(p):
    # The affine geometry in global XY is fully determined by two directed edges.
    tri = p["xyz"][p["conn"]]
    local = tri - tri[:, :1]
    unique, idx = np.unique(local, axis=0, return_inverse=True)
    idx = idx.ravel()
    n = len(unique)
    xyz = np.repeat(unique, 18, axis=0).reshape(-1, 3)
    c = np.arange(len(xyz)).reshape(-1, 3)
    v = np.tile(np.eye(18), (n, 1)).reshape(-1, 6)
    rec = Recovery(xyz, c, v, T)
    parts = np.zeros((4, n, 18, 18))
    for r, s, w in ref.rule(True, "operator"):
        y = rec.evaluate(r, s)
        jac = (w * y["det"].reshape(n, 18)[:, 0])[:, None, None]
        for j, (a, b) in enumerate((("N", "eps"), ("M", "kappa"), ("Q", "gamma"))):
            left, k = [y[key].reshape(n, 18, -1) for key in (a, b)]
            parts[j] += jac * (left @ k.swapaxes(1, 2))
        d = y["drilling"].reshape(n, 18, 1)
        parts[3] += jac * rec.cd * (d @ d.swapaxes(1, 2))
    return parts, idx, rec.internals.reshape(n, 18, 2)


def test_assembly(p, K, prior, m, folder):
    ed = p["dofs"][p["conn"]].reshape(-1, 18)
    where, native = residuals.local_matrices(p, folder, prior)
    components, idx, back = blocks(p)
    independent = components.sum(axis=0)

    # Check every column, including membrane, RZ and both bending rotations.
    def scatter(B, g):
        coord = (np.repeat(ed, 18, axis=1).ravel(), np.tile(ed, (1, 18)).ravel())
        S = coo_matrix((B[g].ravel(), coord), shape=K.shape).tocsr()
        return inf((S - K).data) / inf(K.data)

    checks = dict(
        groups=len(independent),
        native_groups=len(native),
        elements=len(ed),
        native_scatter=scatter(native, where),
        independent_scatter=scatter(independent, idx),
        element_relative=inf(native[where] - independent[idx]) / inf(native),
        symmetry=inf((K - K.T).data) / inf(K.data),
    )
    arrays = dict(edofs=ed, components=components, group=idx, condensation=back)
    for label, u in (("I", m["interpolant"]), ("MIXTE", p["u"])):
        internal = np.einsum("ni,nij->nj", u[ed], back[idx])
        rec = field(p, u)
        checks[label + "_internal"] = norm(internal - np.c_[-rec.internal[:, 1], rec.internal[:, 0]]) / norm(internal)
        for key, B, g in (("archive", native, where), ("independent", independent, idx)):
            a = np.einsum("nij,nj->ni", B[g], u[ed])
            assembled = np.zeros_like(u)
            np.add.at(assembled, ed, a)
            gap = inf(assembled - K @ u)
            scale = inf(abs(K) @ abs(u))
            checks[label + "_" + key + "_abs"] = gap
            checks[label + "_" + key + "_scaled"] = gap / scale
            checks[label + "_" + key + "_over_load"] = gap / inf(p["f"])
            arrays[label + "_" + key] = a
            arrays[label + "_" + key + "_sum"] = assembled
    W, e = weak(p)
    arrays.update(weak=W, weak_element=e)
    checks["weak_over_load"] = inf(W - p["f"] - m["continuous_reactions"]) / inf(p["f"])
    for k, v in checks.items():
        if k.endswith(("_scatter", "_relative", "_scaled", "_internal")):
            assert v < 1e-10, (k, v)
    assert checks["weak_over_load"] < 1e-9, checks
    np.savez_compressed(folder / "blocks.npz", **arrays)
    save(folder / "assembly.json", checks)
    return checks


def native_probe(p, interpolant, F, out):
    from solveur.elements.shell.mitc3 import Mitc3ShellElement
    from solveur.elements.shell.mitc4.material import ShellMaterial

    mat = ShellMaterial(E=70e9, nu=0.3, t=T, density=1.0)
    el = Mitc3ShellElement(mat)
    ids = p["dofs"][p["conn"]]
    pts = el.gauss_points
    u = interpolant[ids].reshape(-1, 18)
    qi = np.zeros((len(u), len(pts), 2))
    ri = np.zeros((len(u), 2))
    cache = {}
    station = 0
    for i, coords in enumerate(p["xyz"][p["conn"]]):
        R, xy = el.project_to_local_midplane(coords)
        assert inf(R[2] - [0, 0, 1]) < 1e-13
        key = xy.tobytes()
        if key not in cache:
            _, P = el._condensed_local_data(xy, mat)
            A = sum(el._expanded_stiffness_components(xy, mat).values())
            B = np.stack([mat.shear_matrix @ el.strain_matrices_local(xy, r, s).shear for r, s, _ in pts])
            cache[key] = P, A, B
        P, A, B = cache[key]
        full = P @ (el.transform_dofs(R) @ u[i])
        ri[i] = R[:2, :2].T @ full[18:]
        qi[i] = (B @ full) @ R[:2, :2]
        station = max(station, inf(A[18:] @ full) / inf(abs(A[18:]) @ abs(full)))
    edge = np.stack([F.shear(r, s)[0] for r, s, _ in pts], axis=1)
    weights = F.area[:, None] * np.array([2 * w for _, _, w in pts])
    delta = ri - np.c_[-F.internal[:, 1], F.internal[:, 0]]
    checks = dict(
        internal_relative=norm(delta) / norm(ri),
        shear_over_exact=np.sqrt((weights * sq(qi - edge)).sum() / dg.EXACT2),
        station=station,
    )
    assert max(checks.values()) < 1e-9, checks
    np.savez_compressed(out / "probe.npz", internal=ri, Q=qi, weights=weights)
    save(out / "probe.json", checks)
    return checks


def consistency(p, K, m, out):
    uI = m["interpolant"]
    R = m["continuous_reactions"]
    raw = p["f"] - K @ uI
    comp = raw + R
    state, nodes, component, zone, _ = residuals.classify(p)
    extra = np.isin(np.arange(len(raw)), m["extra"])
    rows = []
    for family, con in (("MIXTE", state), ("TRACE", state | extra)):
        for name, part in (("free", ~con), ("prescribed", con), ("complement", extra), ("fixed_B1", state)):
            for typ, mask in (
                ("all", np.ones_like(state)),
                ("interior", zone == "interior"),
                ("border", zone != "interior"),
                *[(v, zone == v) for v in ("left", "right", "bottom", "top", "corner")],
            ):
                for i, key in enumerate(NAMES):
                    sel = part & mask & (component == i)
                    if sel.any():
                        rows.append(
                            dict(
                                family=family,
                                partition=name,
                                zone=typ,
                                dof=key,
                                n=sel.sum(),
                                raw_inf=inf(raw[sel]),
                                raw_L2=norm(raw[sel]),
                                continuous_inf=inf(R[sel]),
                                continuous_L2=norm(R[sel]),
                                defect_inf=inf(comp[sel]),
                                defect_L2=norm(comp[sel]),
                                defect_sum=comp[sel].sum(),
                            )
                        )
    assert inf(R[~state]) == 0
    save(out / "consistency.json", rows)
    np.savez_compressed(out / "consistency.npz", raw=raw, continuous=R, imbalance=comp, I=uI)
    return {f: inf(raw[sel]) / inf(p["f"][sel]) for f, sel in (("MIXTE", p["free"]), ("TRACE", m["free"]))}


def main(tag, folder):
    p, K, old, prior = get(tag)
    dest = H / folder / tag
    info = load(H / "preflight01/models" / tag / "checks.json")
    m = common.read(H / "preflight01/models" / tag / "prescription.npz")
    verify_product(H / "preflight01")
    uI = m["interpolant"]
    F, tests = measure(tag, p, uI, dest)
    op = native_probe(p, uI, F, dest)
    ass = test_assembly(p, K, prior, m, dest)
    resid = consistency(p, K, m, dest)
    pair = compare(tag, p, uI, p["u"], "I_MIXTE", dest)
    old = load(prior / "review.json")["metrics"]
    assert abs(old["err_Q"] - pair[0]["final"]) < 1e-9
    result = dict(
        tag=tag,
        model=info["model"],
        native=op,
        assembly=ass,
        consistency=resid,
        pair=pair[0],
        errors=tests["errors"],
        max_closure=max(q["closure"] for q in pair),
    )
    save(dest / "phaseC.json", result)
    print(tag, result, flush=True)


if __name__ == "__main__":
    for key in TAGS:
        main(key, sys.argv[1])
