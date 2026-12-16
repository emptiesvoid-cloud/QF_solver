"""Equivalent continuous and assumed-strain virtual work on the same nine physical tests."""

import sys
from pathlib import Path
import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
from fcore import CASES, OUT, TH, D, S, CB, entry, inf, make, csvout, identity, quad
from basis import guard, MODES, NM, data, field, evaluate

DOF = np.array([2, 3, 4, 8, 9, 10, 14, 15, 16])
AXES = ["UZ", "RX", "RY"]
LETTERS = "ABCD"


def tests(op, p):
    N = op["N"]
    shape = np.zeros((len(N), 3, 9))
    shape[:, 0, ::3] = N
    t = p[:, DOF]
    shape[:, 1:] = op["raw"] @ t
    shape[:, 1:, ::3] -= op["grad"][None]
    return op["bending"] @ t, op["shear"] @ t, op["raw"] @ t, shape


def boundary_values(c, mat, xyz, p, u, j):
    x = xyz[:, :2]
    s, w = np.polynomial.legendre.leggauss(8)
    s, w = (s + 1) / 2, w / 2
    for start in range(3):
        end = (start + 1) % 3
        N = np.zeros((len(s), 3))
        N[:, start] = 1 - s
        N[:, end] = s
        vec = x[end] - x[start]
        length = np.linalg.norm(vec)
        nx, ny = [vec[1] / length, -vec[0] / length]
        cont = evaluate(c, mat, N @ x)
        op = make(xyz, N[:, 1:])
        v = u @ p.T
        field_q = S * field(op["shear"], v)
        field_m = field(op["bending"], v) @ CB

        def loads(q, m):
            xx, yy, xy = m.transpose(2, 0, 1)
            loads = np.stack([q[:, :, 0] * nx + q[:, :, 1] * ny, -nx * xy - ny * yy, nx * xx + ny * xy], axis=-1)
            return np.einsum("q,mqi,qn->mni", w * length, loads, N)

        ends = [c["order"][j][i] for i in [start, end]]
        yield (
            "".join(sorted(LETTERS[i] for i in ends)),
            (start, end),
            loads(cont["Q"], cont["M"]),
            loads(field_q, field_m),
        )


def divergence(op, delta):
    b2 = np.zeros((len(op["N"]), 2, 2))
    for k in range(3):
        i, j = (k + 1) % 3, (k + 2) % 3
        z = np.outer(op["grad"][:, i], op["grad"][:, j])
        b2 += 27 * op["N"][:, k, None, None] * (z + z.T)

    def der(k):
        x, y = b2[:, k, 0], b2[:, k, 1]
        a, b = delta[:, 0, None], delta[:, 1, None]
        return np.stack((a * x, b * y, a * y + b * x), axis=-1) @ CB

    mx, my = der(0), der(1)
    return np.stack([mx[:, :, 0] + my[:, :, 2], mx[:, :, 2] + my[:, :, 1]], axis=-1)


def main():
    entry()
    guard()
    N, w = quad()
    work_rows, edge_rows, summary, balanced = [], [], [], []
    all_actions = []
    for c in CASES:
        h = c["h"]
        common = identity(c)
        inc = np.array([TH * h, TH, TH])
        scale = np.array([S * TH * h, TH * (S * h * h + D), TH * (S * h * h + D)])
        units = np.tile(scale, 3)
        pair = np.zeros((2, 2, NM, 4, 3))
        diag_sum = np.zeros_like(pair)
        for j in [0, 1]:
            z, n, xyz, p, mat, u = data(c, j)
            op = make(xyz, N[:, 1:])
            a = op["area"]
            exact = evaluate(c, mat, N @ xyz[:, :2])
            ext = u @ p.T
            d = ext @ op["dv"].T
            q = S * field(op["shear"], ext)
            m = field(op["bending"], ext) @ CB
            # The derivative of the linked affine shear is skew. Its divergence vanishes.
            body = np.concatenate((np.zeros((NM, len(N), 1)), q - divergence(op, d)), axis=2)
            vk, vl, vr, vs = tests(op, p)

            def force(stress, operator):
                return np.einsum("q,mqi,qid->md", a * w, stress, operator, optimize=True)

            wc = force(exact["M"], vk) + force(exact["Q"], vr)
            wd = force(m, vk) + force(q, vl)
            vol_c = force(exact["volume"], vs)
            vol_d = force(body, vs)
            tie = force(q, vl - vr)
            p0 = np.eye(20)[:, :18]
            p0[18, 3::6] = p0[19, 4::6] = 1 / 3
            k0, _, r0, _ = tests(op, p0)
            wc0 = force(exact["M"], k0) + force(exact["Q"], r0)
            archived = u @ z["K"][j].T
            edges = np.zeros((2, NM, 3, 3))
            for key, local, ec, ed in boundary_values(c, mat, xyz, p, u, j):
                edges += np.stack([ec, ed])
                isdiag = key == c["diagonal"]
                for i in local:
                    corner = c["order"][j][i]
                    if isdiag:
                        diag_sum[j, :, :, corner] = np.stack([ec[:, i], ed[:, i]])
                    for k, mode in enumerate(MODES):
                        edge_rows.append(
                            dict(
                                name=c["name"],
                                tri=j,
                                id=mode["id"],
                                edge=key,
                                kind="diagonal" if isdiag else "external",
                                node=LETTERS[corner],
                                **{
                                    label + "_" + unit: arr[k, i, col]
                                    for label, arr in [("C", ec), ("h", ed)]
                                    for col, unit in enumerate(["Fz_N", "Mx_Nm", "My_Nm"])
                                },
                            )
                        )
            wc_edge, wd_edge = edges.reshape(2, NM, 9)
            gapC = wc - vol_c - wc_edge
            gapD = wd - vol_d - wd_edge - tie
            gapK = wd - archived[:, DOF]
            pair_here = np.stack((wc, wd)).reshape(2, NM, 3, 3)
            for i, corner in enumerate(c["order"][j]):
                pair[j, :, :, corner] = pair_here[:, :, i]
            weak = wc0[-1] - z["weakI"][j].reshape(-1)
            all_actions.append(dict(c=wc, d=wd, vc=vol_c, vd=vol_d, bc=wc_edge, bd=wd_edge, tie=tie))
            summary.append(
                dict(
                    **common,
                    tri=j,
                    C=inf(gapC / units),
                    D3=inf(gapD / units),
                    K=inf(gapK / units),
                    weak_B3e=inf(weak / units),
                    max_force_gap_N=inf(gapK[:, 0::3]),
                    max_moment_gap_Nm=inf(gapK.reshape(-1, 3)[:, 1:]),
                    max_continuous_gap_J=inf(gapC * np.tile(inc, 3)),
                    max_discrete_gap_J=inf(gapD * np.tile(inc, 3)),
                )
            )
            for k, mode in enumerate(MODES):
                for col in range(9):
                    val = inc[col % 3]
                    work_rows.append(
                        dict(
                            name=c["name"],
                            tri=j,
                            id=mode["id"],
                            node=LETTERS[c["order"][j][col // 3]],
                            dof=AXES[col % 3],
                            unit="N" if col % 3 == 0 else "Nm",
                            test=val,
                            continuous=wc[k, col],
                            discrete=wd[k, col],
                            defect=wd[k, col] - wc[k, col],
                            scaled=(wd[k, col] - wc[k, col]) / units[col],
                            continuous_work_J=wc[k, col] * val,
                            discrete_work_J=wd[k, col] * val,
                            continuous_body=vol_c[k, col],
                            continuous_edges=wc_edge[k, col],
                            discrete_body=vol_d[k, col],
                            discrete_edges=wd_edge[k, col],
                            assumed_work_J=tie[k, col] * val,
                            archive=archived[k, DOF[col]],
                            continuous_P1=wc0[k, col],
                            C_gap_J=gapC[k, col] * val,
                            h_gap_J=gapD[k, col] * val,
                        )
                    )
        net = pair.sum(0)
        diag = diag_sum.sum(0)
        summary[-1]["diagonal_continuous"] = inf(diag[0] / scale)
        for k, mode in enumerate(MODES):
            for i in range(4):
                for d in range(3):
                    balanced.append(
                        dict(
                            name=c["name"],
                            id=mode["id"],
                            node=LETTERS[i],
                            dof=AXES[d],
                            on_diagonal=LETTERS[i] in c["diagonal"],
                            continuous=net[0, k, i, d],
                            discrete=net[1, k, i, d],
                            defect=net[1, k, i, d] - net[0, k, i, d],
                            action_t1=pair[0, 1, k, i, d],
                            action_t2=pair[1, 1, k, i, d],
                            C_interface=diag[0, k, i, d],
                            h_interface=diag[1, k, i, d],
                            work_defect_J=(net[1, k, i, d] - net[0, k, i, d]) * inc[d],
                        )
                    )
    for name, lst in [
        ("INTERFACE_VIRTUAL_WORK", work_rows),
        ("EDGE_ACTIONS", edge_rows),
        ("NODAL_TRANSFER", balanced),
        ("WORK_CHECKS", summary),
    ]:
        csvout(name + ".csv", lst)
    np.savez_compressed(OUT / "work.npz", **{k: np.stack([v[k] for v in all_actions]) for k in all_actions[0]})
    for key in ("C", "D3", "K", "weak_B3e", "diagonal_continuous"):
        b = max(r.get(key, 0) for r in summary)
        print(key, b)
        assert b < 1e-8
    print(len(work_rows), len(edge_rows), len(balanced))


if __name__ == "__main__":
    main()
