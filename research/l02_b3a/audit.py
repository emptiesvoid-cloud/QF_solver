"""Identify the orientation-dependent terms of the exact square-cell identity."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import zipfile

from analyse import (
    Fields,
    csv,
    dot,
    hashlib,
    load,
    np,
    oracle,
    out,
    ref,
    root,
    save,
    sha,
    sq,
    table,
    threadpool_info,
    work,
)
from controls import adjacency, directional
from mechanics import a, b, constants, nu, s
from rows import sample_rows


def exchange(z):
    return z[:, ::-1]


def main():
    states = list(csv.DictReader((out / "states.csv").open()))
    cells = list(csv.DictReader((out / "macrocells.csv").open()))
    hp = list(csv.DictReader((out / "precision.csv").open()))
    checks = load(out / "checks.json")
    inv = load(work / "input/SHA256.json")["files"]
    for name, y in inv.items():
        assert sha(work / "input" / name) == y["sha256"]
    checks["rehashed_after_processing"] = len(inv)
    with zipfile.ZipFile(work / "input/setup/dist/qf_solver-0.3.0-py3-none-any.whl") as wh:
        files = [
            "solveur/elements/shell/" + name
            for name in ["mitc3.py", "mitc3_condensation.py", "mitc4/element.py", "mitc4/material.py"]
        ] + ["solveur/post/stress.py"]
        checks["wheel_sources"] = {}
        for name in files:
            value = wh.read(name)
            assert value.replace(b"\r\n", b"\n") == (ref / "src" / name).read_bytes().replace(
                b"\r\n", b"\n"
            )
            checks["wheel_sources"][name] = hashlib.sha256(value).hexdigest()
    assert load(root / "frozen/research/l02_b1/contract.json") == load(
        ref / "research/l02_b1/contract.json"
    )
    coeff, terms, neighbors, rows = [], [], [], []
    adj, quad = [], []
    elements = list(csv.DictReader((out / "elements.csv").open()))
    for state in states:
        key = state["id"]
        nx, ny = int(state["nx"]), int(state["ny"])
        t = int(state["t_mm"]) / 1000
        data = dict(np.load(root / key / "primary.npz"))
        u = data["u"][data["dofs"]]
        xyz, con = data["xyz"], data["conn"]
        tri = con.shape[1] == 3
        F = Fields(xyz[con, :2], u[con], t)
        nat = dict(np.load(root / key / "native-fields.npz"))
        rows.extend(sample_rows(key, nx, ny, F, u[con], nat, [r for r in hp if r["id"] == key]))
        cc = [r for r in cells if r["id"] == key]

        def col(name):
            return np.array([float(r[name]) for r in cc])

        A, sg = col("area"), col("sign")[:, None]
        Q = np.c_[col("ref_mean_x"), col("ref_mean_y")]
        mu = np.c_[col("ex"), col("ey")]
        Z = sg * exchange(Q)
        for ax in [0, 1]:
            ids = np.arange(len(A)).reshape(nx, ny)
            L = np.take(ids, range(0, (nx, ny)[ax], 2), axis=ax).ravel()
            R = np.take(ids, range(1, (nx, ny)[ax], 2), axis=ax).ravel()
            W = A[L] + A[R]
            U = (mu[L] * A[L, None] + mu[R] * A[R, None]) / W[:, None]
            neighbors.append(
                dict(
                    id=key,
                    axis="xy"[ax],
                    opposed=(dot(mu[L], mu[R]) < 0).mean(),
                    grouped_mean_share=W @ sq(U) / float(state["err2"]),
                    retained_macro_mean=W @ sq(U) / (A @ sq(mu)),
                )
            )
        quad.append(directional(F, state))
        if not tri:
            continue
        adj.extend(adjacency(key, con, xyz[:, :2], [r for r in elements if r["id"] == key]))
        h = 1 / nx
        D, S = constants(t)
        hd = 4.05 * D / h**2 * (2 * (1 - nu) + (1 + nu) / 2)
        hn = 4.05 * D / h**2 * (2 * (1 - nu) + 3 * (1 + nu) / 2)
        fd, fn = hd / (hd + S / 4), hn / (hn + S / 4)
        f, k = (fd + fn) / 2, (fd - fn) / 2
        corners = con.reshape(-1, 2, 3)[:, 0, 0]
        ids = corners[:, None] + np.array([0, ny + 1, ny + 2, 1])

        def pr(w, v):
            wa, wb, wc, wd = w[ids].T
            G = np.c_[(wb - wa + wc - wd), (wd - wa + wc - wb)] / (2 * h)
            va, vb, vc, vd = v[ids].transpose(1, 0, 2)
            return G + v[ids].mean(1), ((va - vb) + (vc - vd)) / 4

        p, r = pr(u[:, 2], np.c_[u[:, 4], -u[:, 3]])
        W, V, _, _ = oracle(xyz[:, :2], D, S)
        pe, re = pr(W, V)

        def pieces(p, r):
            return [S * f * p, S * k * sg * exchange(p), S * fd / 3 * exchange(r), S * fd / 3 * sg * r]

        labels = ["p_iso", "p_cross", "r_smooth", "r_cross"]
        parts = pieces(p, r)
        value = sum(parts)
        qnorm = float(state["Q_exact"])
        err = float(state["err2"])

        def l2(y):
            return np.sqrt(A @ sq(y)) / qnorm

        def proj(y):
            return (A[:, None] * y * Z).sum(0) / (A[:, None] * Z**2).sum(0)

        gap = l2(value - Q - mu)
        assert gap < 1e-9, (key, gap)
        # Exact projection coefficients for a plane sinusoid sampled on the corners.
        ax, ay = a * h / 2, b * h / 2
        sx, sy = np.sin(ax) / ax, np.sin(ay) / ay
        tx, ty = np.cos(ax), np.cos(ay)
        g = np.array([ty / sy, tx / sx])
        # S*p_exact = [g + S/(D*s) (g - tx*ty/(sx*sy))] Qbar
        pe_ratio = g + S / (D * s) * (g - tx * ty / (sx * sy))
        re_ratio = S / (D * s) * np.array([a / b, b / a]) * ax * ay
        trig_p = l2(S * pe - pe_ratio * Q)
        trig_r = l2(S * re - re_ratio * exchange(Q))
        assert max(trig_p, trig_r) < 1e-8
        deltaY = proj(value - Q) - proj(sum(pieces(pe, re)) - Q)
        coeff.append(
            dict(
                id=key,
                h=h,
                t_h=t / h,
                D_S_h2=D / S / h**2,
                fd=fd,
                fn=fn,
                f=f,
                k=k,
                formula_gap=gap,
                trig_p_gap=trig_p,
                trig_r_gap=trig_r,
                smooth_px=pe_ratio[0],
                smooth_py=pe_ratio[1],
                mixed_rx=re_ratio[0],
                mixed_ry=re_ratio[1],
                analytic_ax=k * pe_ratio[1] + fd * re_ratio[0] / 3,
                analytic_ay=k * pe_ratio[0] + fd * re_ratio[1] / 3,
                departure_ax=deltaY[0],
                departure_ay=deltaY[1],
                actual_ax=proj(mu)[0],
                actual_ay=proj(mu)[1],
                uncond_rel=l2(S * (p + (sg * r + exchange(r)) / 3) - Q),
                nodal_mixed_rel=l2(S * fd * r / 3),
                analytic_mixed_rel=l2(S * fd * re / 3),
            )
        )
        for series, values in [
            ("fixed", parts),
            ("analytic_part", pieces(pe, re)),
            ("departure", pieces(p - pe, r - re)),
        ]:
            for label, y in zip(
                labels + ["target", "sum"],
                values
                + [
                    -Q if series != "departure" else np.zeros_like(Q),
                    sum(values) - (Q if series != "departure" else 0),
                ],
            ):
                px, py = proj(y)
                terms.append(
                    dict(
                        id=key,
                        source=series,
                        term=label,
                        ax=px,
                        ay=py,
                        norm_rel=l2(y),
                        signed_share=A @ dot(mu, y) / err,
                    )
                )
        print(
            key,
            "ax ay",
            proj(mu),
            "parts",
            np.round([proj(z) for z in parts], 5).tolist(),
            "analytic",
            proj(sum(pieces(pe, re))),
            flush=True,
        )
    table("adjacency", adj)
    table("quadrature", quad)
    table("mechanism", coeff)
    table("terms", terms)
    table("neighbors", neighbors)
    table("operator", rows)
    checks.update(operator_points=len(rows), operator_blas=threadpool_info())
    assert all(f["num_threads"] == 1 for f in checks["operator_blas"])
    checks["maxima"] = {
        k: max(float(st[k]) for st in states if st[k])
        for k in [
            "gap",
            "other_gap",
            "defect_el",
            "defect_cell",
            "defect_nested",
            "native_gap",
            "internal_gap",
            "station",
            "cond",
            "Us_gap",
            "hp_abs",
            "hp_rms_rel",
        ]
    }
    checks["maxima"]["internal_hp_abs"] = max(float(r["abs_dRmax"]) for r in hp if r["abs_dRmax"])
    checks["maxima"].update(
        {
            k: max(row[k] for row in rows if row[k] is not None)
            for k in ("row_vs_decimal", "row_vs_native", "row_vs_edges", "row_condition")
        }
    )
    checks["maxima"]["formula"] = max(r["formula_gap"] for r in coeff)
    assert len(rows) == 648 and len(adj) == 27 and len(quad) == 18
    checks["maxima"]["perp_gap"] = max(r["abs_gap"] for r in quad)
    save("audit.json", checks)


if __name__ == "__main__":
    main()
