"""D0–D5 on fixed fixtures. Write signed fields and bilinear products, without native imports."""

import sys
import csv
from pathlib import Path
import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
from fcore import (
    CASES,
    H,
    OUT,
    TH,
    D,
    S,
    CB,
    TIES,
    R7,
    entry,
    inf,
    make,
    csvout,
    identity,
    quad,
    factors,
    stationary,
    vectors,
)
from basis import guard, MODES, NC, NM, data, field, rms, average, dot, evaluate


def comparisons():
    entry()
    guard()
    assert (H / "operator-seal.json").exists()
    save_pts = OUT / "samples"
    save_pts.mkdir()
    with (OUT / "RIGID.csv").open() as f:
        assert all(r["PASS"] == "True" for r in csv.DictReader(f))
    N, w = quad()
    rows, comp, cond, tie, closure, orient, tests = [], [], [], [], [], [], []
    for c in CASES:
        h = c["h"]
        sig = c["sigma"]
        hd, hn, fd, fn, iso, cross = factors(h)
        qsum = np.zeros((5, NM, 2))
        dsum = np.zeros((5, NM))
        for j in range(2):
            z, n, xyz, p, mat, u = data(c, j)
            op = make(xyz, N[:, 1:])
            a = op["area"]
            raw = op["raw"]
            exact = evaluate(c, mat, N @ xyz[:, :2])
            p0 = np.eye(20)[:, :18]
            p0[18, 3::6] = 1 / 3
            p0[19:, 4::6] = 1 / 3
            y0 = u @ p0.T
            y = u @ p.T
            yn = (u @ n["T"][:18, :18].T) @ n["P"].T
            delta = y @ op["dv"].T
            g = u @ op["g"][:, :18].T
            pa, hk = stationary(op)
            imax = np.max(abs(u @ (pa - p).T)[:, 18:], axis=1) / TH
            stat = yn @ n["expanded"].sum(0)[18:].T
            analytic = delta @ (hk + S / 4 * np.eye(2)) + S * g / 2
            station = np.linalg.norm(stat, axis=1) / (TH * (D + S * h**2))
            law = np.linalg.norm(analytic, axis=1) / (TH * (S + D / h**2))
            ds = [exact["gamma"], field(raw, y0), field(op["shear"], y0), field(op["shear"], y), field(raw, y)]
            k0, k3 = field(op["bending"], y0), field(op["bending"], y)
            kappas = [exact["k"], k0, k0, k3, k3]
            gw = (u[:, 2::6] @ op["grad"].T)[:, None, :]
            wg = gw - exact["gw"]
            vr = ds[1] - gw - exact["values"][:, :, 1:]
            q7 = field(n["strains"][:, 6:8], yn) @ n["frame"][:2, :2]
            tied_err = rms(q7 - field(make(xyz, R7[:, :2])["shear"], y), R7[:, 2]) / TH
            tv = np.stack([field(n["ties"], Y @ n["T"].T) for Y in (y0, y)])
            sample = make(xyz, TIES)
            direct = np.stack([field(op["J"] @ sample["raw"], Y) for Y in (y0, y)])
            exact_cov = evaluate(c, mat, sample["N"] @ xyz[:, :2])["gamma"] @ op["J"].T
            qs = np.stack(ds)
            diff = qs - qs[:1]
            err = np.stack([rms(d, w) for d in diff])
            mu = np.stack([average(q, w) for q in ds])
            qsum += S * mu * a / h**2
            dsum += err**2 * a / h**2
            tie_gap = np.max(abs(direct - tv), axis=(0, 2, 3)) / (h * TH)
            net = np.max(abs(ds[3] - ds[2] - 0.5 * delta[:, None, :]), axis=(1, 2)) / TH
            checks = dict(
                max_station=max(station),
                condensation_law=max(law),
                internal=max(imax),
                seven_point=max(tied_err),
                tie=max(tie_gap),
                bubble=max(net),
            )
            tests.append(dict(**identity(c), tri=j, **checks))
            np.savez_compressed(
                save_pts / (c["name"] + f"-{j}.npz"),
                coordinates=N @ xyz[:, :2],
                dA=a * w,
                corner=u,
                extended=y,
                gamma=qs,
                kappa=kappas,
                delta=delta,
                exact_ties=exact_cov,
                sampled=tv,
                order=[e["id"] for e in MODES],
            )
            all_g = [rms(d, w) for d in ds]
            means = [average(k, w) for k in kappas]
            ub = [0.5 * a * dot(k @ CB, k, w) for k in kappas]
            parts = {
                "w_P1": wg,
                "v_P1": vr,
                "tie_zero": ds[2] - ds[1],
                "condense_linked": ds[3] - ds[2],
                "raw_bubble": ds[4] - ds[1],
                "tie_same_bubble": ds[3] - ds[4],
            }
            shifts = {k: (rms(d, w), average(d, w)) for k, d in parts.items()}
            for label, d, inc, target in [
                ("P1", wg, vr, diff[1]),
                ("D1_D2", diff[1], parts["tie_zero"], diff[2]),
                ("D2_D3", diff[2], parts["condense_linked"], diff[3]),
                ("D1_D4", diff[1], parts["raw_bubble"], diff[4]),
                ("D4_D3", diff[4], parts["tie_same_bubble"], diff[3]),
            ]:
                aa = dot(d, d, w)
                bb = dot(inc, inc, w)
                cc = 2 * dot(d, inc, w)
                ee = dot(target, target, w)
                den = np.maximum(aa + bb + np.abs(cc) + ee, 1e-20 * TH**2)
                for k, mode in enumerate(MODES):
                    closure.append(
                        dict(
                            name=c["name"],
                            tri=j,
                            id=mode["id"],
                            step=label,
                            start2=aa[k],
                            increment2=bb[k],
                            twice_inner=cc[k],
                            end2=ee[k],
                            gap=abs(aa[k] + bb[k] + cc[k] - ee[k]) / den[k],
                            vector_gap=inf(d[k] + inc[k] - target[k]) / TH,
                        )
                    )
            for k, mode in enumerate(MODES):
                ident = {**identity(c), "tri": j, **mode}
                hrow = dict(ident)
                for d in range(5):
                    pref = "D" + str(d)
                    md = means[d][k] @ CB
                    hrow.update(vectors(pref, mu[d, k]) | vectors(pref + "_Q", S * mu[d, k]))
                    hrow.update(
                        {
                            pref + "_rms": all_g[d][k],
                            pref + "_error": err[d, k],
                            pref + "_scaled": err[d, k] / TH,
                            pref + "_mean_error_scaled": np.linalg.norm(mu[d, k] - mu[0, k]) / TH,
                            pref + "_Us_J": 0.5 * a * S * all_g[d][k] ** 2,
                            pref + "_Ub_J": ub[d][k],
                            pref + "_Mxx_N": md[0],
                            pref + "_Myy_N": md[1],
                            pref + "_Mxy_N": md[2],
                            pref + "_reproduced": err[d, k] / TH <= 1e-8,
                        }
                    )
                rows.append(hrow)
                b0 = dict(ident)
                for key, (am, mean) in shifts.items():
                    b0.update(vectors(key, mean[k]))
                    b0[key + "_rms"] = am[k]
                    b0[key + "_scaled"] = am[k] / TH
                comp.append(b0)
                c0 = dict(
                    ident,
                    hd=hd,
                    hn=hn,
                    fd=fd,
                    fn=fn,
                    f=iso,
                    k=cross,
                    station=station[k],
                    station_abs_Nm=inf(stat[k]),
                    station_law=law[k],
                    twist_covariant=3e-4 * (op["t"] @ y[k]),
                    shear_change=err[3, k] - err[2, k],
                    field_change=all_g[3][k] - all_g[2][k],
                )
                for name, pair in [
                    ("g", g[k]),
                    ("delta", delta[k]),
                    ("internal_v", [y[k, 19], -y[k, 18]]),
                    ("D3", mu[3, k]),
                    ("delta_half", 0.5 * delta[k]),
                ]:
                    c0.update(vectors(name, pair))
                cond.append(c0)
                for ii, pt in enumerate("ABCDEF"):
                    tie.append(
                        dict(
                            name=c["name"],
                            tri=j,
                            id=mode["id"],
                            pt=pt,
                            r=TIES[ii, 0],
                            s=TIES[ii, 1],
                            exact_r=exact_cov[k, ii, 0],
                            exact_s=exact_cov[k, ii, 1],
                            p1_r=tv[0, k, ii, 0],
                            p1_s=tv[0, k, ii, 1],
                            enriched_r=tv[1, k, ii, 0],
                            enriched_s=tv[1, k, ii, 1],
                            sample_scaled=inf(direct[:, k, ii] - tv[:, k, ii]) / (TH * h),
                        )
                    )
        corners = evaluate(c, mat, np.array(c["vertices"]))["values"]
        va, vb, vc, vd = corners[:, :, 1:].transpose(1, 0, 2)
        wa, wb, wc, wd = corners[:, :, 0].T
        slope = np.stack([(wb - wa) + (wc - wd), (wd - wa) + (wc - wb)], 1) / (2 * h)
        pc = slope + (va + vb + vc + vd) / 4
        rc = (va - vb + vc - vd) / 4
        parts = dict(
            p_even=S * iso * pc,
            p_signed=S * cross * sig * pc[:, ::-1],
            r_even=S * fd / 3 * rc[:, ::-1],
            r_signed=S * fd / 3 * sig * rc,
        )
        predicted = sum(parts.values())
        for k, m in enumerate(MODES):
            row = dict(**identity(c), **m, fd=fd, fn=fn, k=cross, gap_scaled=inf(predicted[k] - qsum[3, k]) / (S * TH))
            for key, vals in dict(
                p=pc,
                r=rc,
                slope=slope,
                **parts,
                even=parts["p_even"] + parts["r_even"],
                odd=parts["p_signed"] + parts["r_signed"],
                mean_formula=predicted,
            ).items():
                row.update(vectors(key, vals[k]))
            for d in range(5):
                row.update(vectors("Q" + str(d), qsum[d, k]))
                row[f"rms{d}"] = np.sqrt(dsum[d, k])
            orient.append(row)
    for name, lst in [
        ("POLYNOMIAL_REPRODUCTION", [r for r in rows if r["a"] >= 0]),
        ("KIRCHHOFF_COMPATIBILITY", [r for r in rows if r["family"] == "K"]),
        ("TAYLOR_FIELDS", [r for r in rows if r["a"] < 0]),
        ("MITC_OPERATOR_COMPARISON", comp),
        ("CONDENSATION_TERMS", cond),
        ("D5_PRODUCTS", closure),
        ("TYING_POINTS", tie),
        ("ORIENTATION_TERMS", orient),
        ("POINT_CHECKS", tests),
    ]:
        csvout(name + ".csv", lst)
    print("Maximum independent checks", {k: max(r[k] for r in tests) for k in checks})
    print(
        "mean law",
        max(r["gap_scaled"] for r in orient),
        "bilinear",
        max(r["gap"] for r in closure),
        "vector",
        max(r["vector_gap"] for r in closure),
    )
    print("highest closure rows", sorted(closure, key=lambda r: -r["gap"])[:2])
    assert max(max(r[k] for r in tests) for k in checks) <= 1.0e-8
    assert max(r["gap_scaled"] for r in orient) < 1e-8
    assert max(r["gap"] for r in closure) <= 1e-10
    for f in ("w", "vx", "vy", "combined", "K", "Gx", "Gy", "Gxy"):
        print(
            f,
            [
                [
                    m["id"]
                    for m in MODES[:NC]
                    if m["family"] == f
                    and any(r["id"] == m["id"] and not r["D" + str(d) + "_reproduced"] for r in rows)
                ]
                for d in (1, 2, 3)
            ],
        )


if __name__ == "__main__":
    comparisons()
