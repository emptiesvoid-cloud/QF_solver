"""Directional contributions on recorded differences. No additional boundary problem."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from bench import H, DATA, TAGS, common, dg, get, np, save, zones, sq, dot, inf
from compare import field


def run(tag, source):
    p, K, old, prior = get(tag)
    dest = source / tag
    m = common.read(H / "preflight01/models" / tag / "prescription.npz")
    q = common.read(DATA / tag / "primary.npz")
    extra = m["extra"]
    corners = p["dofs"][:, 3:5]
    start = p["u"]
    final = q["u"]
    diff = final - start
    U = diff @ (K @ diff)
    # Exact on the stored KU actions up to residuals and evaluation round-off.
    edge_work = diff[extra] @ q["native_residual"][extra]
    remaining = (
        diff[q["free"]] @ (q["native_residual"] - p["native_residual"])[q["free"]]
        - diff[extra] @ p["native_residual"][extra]
    )
    identity = dict(
        increment_ku=U,
        trace_increment_work=edge_work,
        free_difference=remaining,
        relative_gap=abs(U - edge_work - remaining) / abs(U),
        relative_residual_work=abs(remaining / U),
    )
    rows = []
    for label, du in (
        ("I_MIXTE", start - m["interpolant"]),
        ("I_TRACE", final - m["interpolant"]),
        ("MIXTE_TRACE", diff),
    ):
        # Evaluate columns of the linear field operator in three disjoint sets.
        direct = np.zeros_like(du)
        direct[extra] = du[extra]
        rot = np.zeros_like(du)
        rot[corners] = du[corners]
        assert inf((du - rot)[p["dofs"][:, [0, 1, 5]]]) < 1e-18
        total, e, r, w = [field(p, t) for t in (du, direct, rot - direct, du - rot)]
        vecs = dict(direct=e, other=r, slope=w)
        accum = {
            name: np.zeros((len(total.x), 2))
            for name in (*vecs, "free_response", "gradient_raw", "corner_raw", "internal_raw")
        }
        den = np.zeros(len(total.x))
        gap = den.copy()
        for a, b, wt in zip(*dg.rule(True)):
            Q, grad, corner, delta = total.shear(a, b)
            parts = {name: y.shear(a, b)[0] for name, y in vecs.items()}
            parts.update(
                free_response=parts["slope"] + parts["other"],
                gradient_raw=grad * total.S,
                corner_raw=corner * total.S,
                internal_raw=delta * total.S,
            )
            den += wt * total.area * sq(Q)
            gap += wt * total.area * sq(Q - parts["direct"] - parts["free_response"])
            for name, y in parts.items():
                accum[name] += wt * total.area[:, None] * np.column_stack((sq(y), dot(y, Q)))
        assert np.sqrt(gap.sum() / dg.EXACT2) < 1e-10
        for key, z in zones().items():
            mask = z.repeat(2)
            norm2 = den[mask].sum()
            row = dict(tag=tag, pair=label, zone=key, Q2=norm2, closure_over_exact=np.sqrt(gap[mask].sum() / dg.EXACT2))
            for name, part in accum.items():
                v, pr = part[mask].sum(0)
                row[name + "_L2"] = np.sqrt(v)
                row[name + "_signed"] = pr / norm2
            row["coupling_twice"] = norm2 - row["direct_L2"] ** 2 - row["free_response_L2"] ** 2
            rows.append(row)
    save(dest / "channels.json", dict(identity=identity, rows=rows))
    print(tag, identity, flush=True)


if __name__ == "__main__":
    common.no_product()
    for tag in TAGS:
        run(tag, H / sys.argv[1])
