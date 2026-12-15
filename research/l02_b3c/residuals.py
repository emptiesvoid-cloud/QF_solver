"""Dyadic readback of native CSR and element actions. No factorization or structural solve."""

import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import diagnostic as dg
import numpy as np
from evidence import NAMES, inf, save, sha
from oracle import plate_loads
from scipy.sparse import coo_matrix, load_npz

SHIFT = 384
ONE = 1 << SHIFT
DEN = ONE * ONE


def integer(x):
    a, d = float(x).as_integer_ratio()
    bits = SHIFT + 1 - d.bit_length()
    if bits < 0:
        raise ArithmeticError("operand outside the exact dyadic grid")
    return a << bits


def real(v):
    return np.array([a / DEN for a in v])


def exact_csr(K, u):
    encoded = list(map(integer, u))
    col = K.indices.tolist()
    ptr = K.indptr.tolist()
    return [
        sum(integer(x) * encoded[j] for x, j in zip(K.data[a:b], col[a:b]) if x and encoded[j])
        for a, b in zip(ptr, ptr[1:])
    ]


def precision():
    e = 2.0**-100
    proof = integer(1.0) * integer(1.0) + integer(e) * integer(1.0) - integer(1.0) * integer(1.0)
    assert (1.0 + e) - 1.0 == 0 and proof / DEN == e
    z = (integer(1 + 2.0**-40) * integer(1 - 2.0**-40) - DEN) / DEN
    assert (1 + 2.0**-40) * (1 - 2.0**-40) - 1 == 0 and z == -(2.0**-80)
    return dict(binary64=0, exact_sum=proof / DEN, exact_product=z, scale_bits=SHIFT)


def local_matrices(p, folder, archived=None):
    if archived:
        with np.load(archived / "element_matrices.npz") as f:
            return f["which"], f["blocks"]
    from solveur.elements.shell.mitc3 import Mitc3ShellElement
    from solveur.elements.shell.mitc4.material import ShellMaterial

    el = Mitc3ShellElement(ShellMaterial(E=70e9, nu=0.3, t=0.002, density=1.0))
    blocks = []
    which = []
    groups = {}
    for xyz in p["xyz"][p["conn"]]:
        frame, xy = el.project_to_local_midplane(xyz)
        key = (frame.tobytes(), xy.tobytes())
        if key not in groups:
            groups[key] = len(blocks)
            blocks.append(el.stiffness(xyz))
        which.append(groups[key])
    which, blocks = np.array(which), np.array(blocks)
    assert blocks.shape[1:] == (18, 18)
    np.savez_compressed(folder / "element_matrices.npz", which=which, blocks=blocks)
    return which, blocks


def classify(p):
    xyz, ids = p["xyz"], p["dofs"]
    state = np.zeros_like(p["u"], dtype=bool)
    state[p["fixed"]] = True
    assert np.array_equal(np.flatnonzero(~state), p["free"])
    assert np.array_equal(np.sort(ids.ravel()), np.arange(ids.size))
    x, y = xyz[:, :2].T
    X, Y = (x == 0) | (x == 1), (y == 0) | (y == 0.8)
    expected = np.zeros_like(ids, dtype=bool)
    expected[0, :2] = True
    expected[(x == 1) & (y == 0), 1] = True
    expected[:, 2] = X | Y
    expected[:, 3] = X
    expected[:, 4] = Y
    assert np.array_equal(state[ids], expected)
    nodes = np.empty(ids.size, dtype=int)
    nodes[ids] = np.arange(len(ids))[:, None]
    dof = np.empty_like(nodes)
    dof[ids] = np.arange(6)
    zone = np.full(len(xyz), "interior", dtype="U10")
    zone[x == 0] = "left"
    zone[x == 1] = "right"
    zone[y == 0] = "bottom"
    zone[y == 0.8] = "top"
    zone[X & Y] = "corner"
    return state, nodes, dof, zone[nodes], ["+".join(np.array(NAMES)[mask]) for mask in expected]


def element_readback(p, K, folder, archive):
    which, blocks = local_matrices(p, folder, archive)
    ed = p["dofs"][p["conn"]].reshape(-1, 18)
    assert len(ed) == len(which)
    # This is only a sparse re-scatter of individual blocks for comparison.
    row = np.repeat(ed, 18, axis=1).ravel()
    col = np.tile(ed, (1, 18)).ravel()
    mat = coo_matrix((blocks[which].ravel(), (row, col)), shape=K.shape).tocsr()
    gap = inf((mat - K).data) / inf(K.data)
    assert gap < 1e-12
    del row, col, mat
    f, e = plate_loads(p["xyz"], p["conn"], 12)
    load_gap = inf(f - p["f"][p["dofs"]]) / inf(f)
    assert load_gap <= 1e-12
    exact_u = list(map(integer, p["u"]))
    integer_blocks = [[[(j, integer(k)) for j, k in enumerate(r) if k] for r in block] for block in blocks]
    exact_force = [0] * K.shape[0]
    exact_load = [0] * K.shape[0]
    abssum = [0] * K.shape[0]
    actions = np.zeros_like(ed, dtype=float)
    for t, (indices, g) in enumerate(zip(ed.tolist(), which)):
        values = [exact_u[j] for j in indices]
        for k, (i, entries) in enumerate(zip(indices, integer_blocks[g])):
            acc = sum(x * values[j] for j, x in entries if values[j])
            exact_force[i] += acc
            abssum[i] += abs(acc)
            if k % 6 == 2:
                exact_load[i] += integer(e[t, k // 6]) * ONE
            actions[t, k] = acc / DEN
    local_r = real([a - b for a, b in zip(exact_force, exact_load)])
    np.savez_compressed(
        folder / "actions.npz",
        edofs=ed,
        internal=actions,
        consistent_UZ=e,
        assembled=real(exact_force),
        absolute_sum=real(abssum),
        residual=local_r,
    )
    return (
        dict(
            matrix_gap=gap,
            load_gap=load_gap,
            groups=len(blocks),
            actions=actions.shape[0],
            exact_load_gap=inf(real(exact_load) - p["f"]) / inf(p["f"]),
        ),
        real(exact_force),
        real(abssum),
        local_r,
    )


def read_state(source):
    p = dict(np.load(source / "primary.npz", allow_pickle=False))
    K, red, T = [load_npz(source / (n + ".npz")).tocsr() for n in ("K", "reduced", "transform")]
    assert np.isfinite(K.data).all() and np.isfinite(p["u"]).all()
    assert inf(p["u"][p["fixed"]]) == inf(p["offset"]) == inf(p["f"] - p["audit_f"]) == 0
    assert T.nnz == len(p["free"]) and np.all(T.data == 1)
    assert np.array_equal(T @ p["u"][p["free"]], p["u"])
    assert np.array_equal((T @ np.arange(1, T.shape[1] + 1))[p["free"]], np.arange(1, T.shape[1] + 1))
    assert np.array_equal(p["f"][p["free"]], p["rhs"])
    a = T.T @ K @ T
    assert inf((red - 0.5 * (a + a.T)).data) == 0
    return p, K


def zones(p, res, exact, den, action=None, abssum=None, local_r=None):
    fixed, nodes, dofs, zone, _ = classify(p)
    masks = {
        "free": ~fixed,
        "free_boundary": (~fixed) & (zone != "interior"),
        "free_interior": (~fixed) & (zone == "interior"),
        "fixed": fixed,
    }
    for side in ["left", "right", "bottom", "top", "corner"]:
        for status, select in [("free", ~fixed), ("fixed", fixed)]:
            masks[status + "_" + side] = (zone == side) & select
    results = []
    for group, mask in masks.items():
        labels = [("all", mask)] + [(s, mask & (dofs == j)) for j, s in enumerate(NAMES)]
        for dof, m in labels:
            if not np.any(m):
                continue
            row = dict(
                group=group,
                dof=dof,
                count=int(m.sum()),
                native_inf=inf(res[m]),
                dyadic_inf=inf(exact[m]),
                dyadic_l2=np.linalg.norm(exact[m]),
                native_relative=inf(res[m]) / den,
                dyadic_relative=inf(exact[m]) / den,
                delta_inf=inf(res[m] - exact[m]),
                signed_sum=math.fsum(exact[m]),
            )
            if action is not None:
                mag = math.fsum(abssum[m])
                net = math.fsum(abs(action[m]))
                assert net <= mag * (1 + 1e-14)
                row.update(
                    abs_before=mag,
                    abs_after=net,
                    retained=net / mag if mag > 0 else None,
                    local_residual_inf=inf(local_r[m]),
                    assembly_gap_inf=inf(exact[m] - local_r[m]),
                )
            results.append(row)
    summary = {r["group"]: r for r in results if r["dof"] == "all"}

    def norm(k):
        return summary[k]["dyadic_l2"] ** 2

    assert abs(norm("free") - norm("free_boundary") - norm("free_interior")) / norm("free") <= 1e-10
    return results, summary


def check(tag, source, folder, archive=None):
    p, K = read_state(source)
    fixed, node, dof, loc, types = classify(p)
    free = ~fixed
    ku = K @ p["u"]
    res = ku - p["f"]
    den = max(inf(ku[free]), inf(p["f"][free]))
    assert inf(res - p["native_residual"]) == 0 and inf(ku - p["native_internal"]) == 0
    assert inf(res[fixed] - p["reactions"][fixed]) == inf(p["reactions"][free]) == 0
    ext = exact_csr(K, p["u"])
    exact = real([v - integer(f) * ONE for v, f in zip(ext, p["f"])])
    el, action, abssum, local_r = element_readback(p, K, folder, archive)
    rows, summary = zones(p, res, exact, den, action, abssum, local_r)
    dg.csvout(folder / "residual_zones.csv", rows)
    np.savez_compressed(
        folder / "residual.npz",
        native=res,
        dyadic=exact,
        fixed=fixed,
        zone=loc,
        node=node,
        dof=dof,
        contribution_l1=abssum,
        local_action=action,
        local_r=local_r,
    )
    dg.csvout(
        folder / "support.csv",
        [
            dict(
                node=node[i],
                x=p["xyz"][node[i], 0],
                y=p["xyz"][node[i], 1],
                side=loc[i],
                dof=NAMES[dof[i]],
                blocked=types[node[i]],
                kind="reaction" if fixed[i] else "free",
                native=res[i],
                dyadic=exact[i],
                before=abssum[i],
                internal=action[i],
                load=p["f"][i],
                element_residual=local_r[i],
            )
            for i in np.flatnonzero(loc != "interior")
        ],
    )
    data = dict(
        id=tag,
        proof=precision(),
        shas={k: sha(source / k) for k in ["primary.npz", "K.npz", "reduced.npz", "transform.npz"]},
        denominator=den,
        nnz=K.nnz,
        free=summary["free"],
        boundary=summary["free_boundary"],
        inside=summary["free_interior"],
        reactions=summary["fixed"],
        blocks=el,
        assembly_action_inf=inf(action - real(ext)),
        free_element_gap=inf((local_r - exact)[free]),
        energy_from_dyadic=math.fsum(p["u"] * real(ext)) / 2,
    )
    save(folder / "residual.json", data)
    return data


def cross(dam, ac, out):
    base = {"DAM": read_state(dam), "AC": read_state(ac)}
    a, k0 = base["DAM"]
    b, k1 = base["AC"]
    assert all(np.array_equal(a[n], b[n]) for n in ("dofs", "fixed", "free", "xyz"))
    result = {}
    forces = {}
    counts = {}
    for op, (p, K) in base.items():
        for label, (q, _) in base.items():
            name = op + "_u" + label
            forces[op, label] = exact_csr(K, q["u"])
            loads = [integer(f) * ONE for f in p["f"]]
            exact = real([a - b for a, b in zip(forces[op, label], loads)])
            ku = K @ q["u"]
            free = p["free"]
            den = max(inf(ku[free]), inf(p["f"][free]))
            rows, stats = zones(p, ku - p["f"], exact, den)
            result[name] = dict(
                kind="equilibrium" if op == label else "crossed_not_in_equilibrium",
                free_force_scale=inf(p["f"][free]),
                relative_to_force=inf(exact[free]) / inf(p["f"][free]),
                B1_denominator=den,
                zones=stats,
            )
            counts[name] = exact
            dg.csvout(out / (name + ".csv"), rows)
    fixed = a["fixed"]
    dfi = [(integer(z) - integer(x)) * ONE for x, z in zip(a["f"], b["f"])]
    dk_u0 = [y - x for x, y in zip(forces["DAM", "DAM"], forces["AC", "DAM"])]
    dk_u1 = [y - x for x, y in zip(forces["DAM", "AC"], forces["AC", "AC"])]
    response = [y - x for x, y in zip(forces["AC", "DAM"], forces["AC", "AC"])]
    dr = [y - x - f for x, y, f in zip(forces["DAM", "DAM"], forces["AC", "AC"], dfi)]
    assert all(v == f - k + r for v, f, k, r in zip(response, dfi, dk_u0, dr))
    values = dict(df=real(dfi), dK_u0=real(dk_u0), dK_u1=real(dk_u1), K1_du=real(response), dr=real(dr))
    np.savez_compressed(out / "cross.npz", **counts, **values, fixed=fixed)
    result["difference"] = dict(
        dK_nnz=(k1 - k0).nnz,
        rel_F=np.linalg.norm((k1 - k0).data) / np.linalg.norm(k0.data),
        exact_identity=True,
        free_inf={k: inf(y[a["free"]]) for k, y in values.items()},
    )
    save(out / "cross.json", result)


if __name__ == "__main__":
    d, h, prior, out = map(Path, sys.argv[1:])
    out.mkdir(parents=True)
    cross(h / dg.REF, prior / "AC", out)
