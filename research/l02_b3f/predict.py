"""Frozen Taylor and trigonometric predictions for stored means only. No FE reconstruction."""

import sys
import math
from pathlib import Path
import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
from fcore import (
    H,
    C,
    IN,
    OUT,
    CASES,
    S,
    AL,
    BE,
    B,
    G,
    W,
    QR,
    entry,
    load,
    save,
    sha,
    read,
    inf,
    factors,
    csvout,
    vectors,
)
from basis import guard


def model(n, sigma, X, Y):
    h = 1 / n
    _, _, fd, fn, f, k = factors(h)

    def F(a):
        return f * a + k * sigma[:, None] * a[:, ::-1]

    def iy(r):
        return fd / 3 * (r[:, ::-1] + sigma[:, None] * r)

    phase = np.c_[np.cos(AL * X) * np.sin(BE * Y), np.sin(AL * X) * np.cos(BE * Y)]
    u = phase * [AL, BE]
    a = -u * [AL**2, BE**2]
    b = -u * [BE**2, AL**2]
    c = b[:, ::-1]
    p0 = G * u
    r = -B * h**2 * c / 4
    pk = -B * h**2 * a / 12
    pg = G * h**2 * (a / 24 + b / 8)
    mean0 = S * (F(p0) - p0)
    compatible = S * (F(pk) + iy(r))
    physical2 = S * (F(pg) - G * h * h * (a + b) / 24)
    p = p0 + pk + pg
    ref = S * G * (u + h * h * (a + b) / 24)
    even = S * (f * p + fd * r[:, ::-1] / 3) - ref
    odd = S * sigma[:, None] * (k * p[:, ::-1] + fd * r / 3)
    predicted = mean0 + compatible + physical2
    assert inf(predicted - even - odd) / QR < 1e-10
    A, Y0 = AL * h / 2, BE * h / 2
    sa, sy, ca, cy = math.sin(A), math.sin(Y0), math.cos(A), math.cos(Y0)
    exact_p = phase * [(2 * W * sa / h - B * AL * ca) * cy, (2 * W * sy / h - B * BE * cy) * ca]
    exact_r = phase[:, ::-1] * [B * AL, B * BE] * sa * sy
    exact_ref = S * G * u * (sa / A) * (sy / Y0)
    trig = S * (F(exact_p) + iy(exact_r)) - exact_ref
    return dict(
        order0=mean0,
        cubic_K=compatible,
        physical2=physical2,
        even=even,
        odd=odd,
        pred=predicted,
        trig=trig,
        ref=exact_ref,
    )


def norm(y):
    return float(np.sqrt(np.sum(y * y)))


def product(a, b):
    return float(np.sum(a * b))


def quality(y, v):
    significant = abs(v) > 0.01 * QR
    miss = significant & (np.sign(y) != np.sign(v))
    ratio = norm(y) / norm(v)
    cos = product(y, v) / (norm(y) * norm(v))
    gap = norm(y - v) / norm(v)
    return dict(
        n=len(y),
        significant=int(significant.sum()),
        wrong_sign=int(miss.sum()),
        cosine=cos,
        measured_rms_Npm=norm(v) / math.sqrt(len(y)),
        predicted_rms_Npm=norm(y) / math.sqrt(len(y)),
        amplitude_ratio=ratio,
        amplitude_error=abs(ratio - 1),
        remainder_ratio=gap,
        max_component_gap_Npm=inf(y - v),
        strong=bool(not miss.any() and cos >= 0.99 and abs(ratio - 1) <= 0.1 and gap <= 0.1),
    )


def taylor():
    rows = []
    for c in CASES:
        for i in [0, 1]:
            z = read(OUT / "samples" / (c["name"] + f"-{i}.npz"))
            q = S * z["gamma"]
            idx = list(z["order"])
            da = z["dA"] / np.sum(z["dA"])

            def rms(y):
                return np.sqrt(da @ np.sum(y * y, axis=-1))

            for d in range(4):
                k = idx.index("sum" + str(d))
                l0 = idx.index("order" + str(d))
                err = q[3] - q[0]
                row = dict(
                    name=c["name"],
                    tri=i,
                    shear_order=d,
                    w_degree=d + 1,
                    v_degree=d,
                    full_error=rms(err[-1]),
                    order_error=rms(err[l0]),
                    truncated_error=rms(err[k]),
                    remainder_error=rms(err[k] - err[-1]),
                    relative_remainder=rms(err[k] - err[-1]) / rms(err[-1]),
                )
                for j in [0, 1, 2, 3, 4]:
                    row.update(
                        {
                            f"D{j}_remainder": rms(q[j, k] - q[j, -1]),
                            f"D{j}_trig": rms(q[j, -1]),
                            f"D{j}_partial": rms(q[j, k]),
                        }
                    )
                row.update(vectors("mean_error_order", da @ err[l0]))
                rows.append(row)
    csvout("TAYLOR_REMAINDERS.csv", rows)
    for d in range(4):
        print("order", d, max(r["relative_remainder"] for r in rows if r["shear_order"] == d))


def main():
    entry()
    guard()
    frozen = load(C / "PREDICTION_MANIFEST.json")
    correction = load(C / "ERRATUM.json")
    assert set(correction["new"]) == {"basis.py", "predict.py"}
    for f, h in frozen["sources"].items():
        if f in correction["new"]:
            assert h == correction["original"][f] == sha(H / "incidents" / f)
            assert sha(C / f) == correction["new"][f]
        else:
            assert sha(C / f) == h, f
    import csv

    with (OUT / "ORIENTATION_TERMS.csv").open() as fp:
        sample = {(r["name"], r["id"]): r for r in csv.DictReader(fp)}
    preds, rows, totals, context, scales, hold = [], [], [], [], [], []
    measurements = {}
    for n in (40, 80):
        arr = {}
        ix, iy = np.indices((n, 4 * n // 5)).reshape(2, -1)
        X, Y = (ix + 0.5) / n, (iy + 0.5) / n
        edge = (ix == 0) | (ix == n - 1) | (iy == 0) | (iy == 4 * n // 5 - 1)
        saved = [r for r in CASES if r["nx"] == n and r["sigma"] == 1]
        valid = ~np.isin(np.arange(len(X)), [t["position"] for t in saved])
        for kind in ("AC", "DAM"):
            tag = kind + str(n)
            z = read(IN / (tag + "-mean.npz"))
            sig = np.ones(len(X)) if kind == "AC" else (-1.0) ** (ix + iy)
            assert np.array_equal(sig, z["I_sigma"])
            assert inf(z["I_area"] - 1 / n**2) < 1e-14
            m = model(n, sig, X, Y)
            v = z["I_cell_error"]
            arr[kind] = (m["pred"], v)
            assert inf(m["ref"] - z["I_Qref_mean"]) / QR < 1e-8
            for label, mask in [
                ("validation", valid),
                ("rim", valid & edge),
                ("inner", valid & ~edge),
                ("selected", ~valid),
                ("full", np.ones_like(valid)),
            ]:
                for what in ("pred", "cubic_K", "order0", "trig"):
                    rows.append(dict(tag=tag, zone=label, prediction=what, **quality(m[what][mask], v[mask])))
            for item in CASES:
                if item["tag"] != tag:
                    continue
                pos = item["position"]
                for eid in ["order0", "order2", "sum2", "sum3", "B1"]:
                    a = sample[(item["name"], eid)]
                    act = np.array([float(a["Q3_" + axis]) - float(a["Q0_" + axis]) for axis in "xy"])
                    x = {
                        "order0": m["order0"],
                        "order2": m["physical2"] + m["cubic_K"],
                        "sum2": m["pred"],
                        "sum3": m["pred"],
                        "B1": m["trig"],
                    }[eid][pos]
                    gap = norm(x - act) / QR
                    hold.append(
                        dict(
                            name=item["name"],
                            block=eid,
                            **vectors("formula", x),
                            **vectors("direct", act),
                            gap_over_Qr=gap,
                            **quality(x[None], act[None]),
                        )
                    )
                measurements[(kind, n, item["zone"])] = (m["pred"][pos], v[pos])
            area = 1 / n**2
            E = z["I_cell_total2"].sum()
            base = m["order0"]
            pk = m["cubic_K"]
            pg = m["physical2"]

            def pair(a, b):
                return product(a, b) * area / E

            terms = dict(
                e0=pair(base, base),
                eK=pair(pk, pk),
                eG=pair(pg, pg),
                cross_0K=2 * pair(base, pk),
                cross_0G=2 * pair(base, pg),
                cross_KG=2 * pair(pk, pg),
            )
            check = abs(sum(terms.values()) - pair(m["pred"], m["pred"]))
            totals.append(
                dict(
                    tag=tag,
                    total_N2=E,
                    mean_observed=z["I_cell_mean2"].sum() / E,
                    mean_predicted=pair(m["pred"], m["pred"]),
                    even=pair(m["even"], m["even"]),
                    odd=pair(m["odd"], m["odd"]),
                    cross_eo=2 * pair(m["even"], m["odd"]),
                    **terms,
                    closure=check,
                    observed_Q=math.sqrt(E / 0.8) / QR,
                    trig_gap=norm(m["trig"] - v) / norm(v),
                )
            )
            for key in ("I", "M", "T"):
                b = z[key + "_cell_error"]
                E0 = z[key + "_cell_total2"]
                context.append(
                    dict(
                        tag=tag,
                        state=key,
                        rim_E=E0[edge].sum() / E0.sum(),
                        rim_area=edge.mean(),
                        mean_fraction=z[key + "_cell_mean2"].sum() / E0.sum(),
                        rim_density_ratio=E0[edge].mean() / E0[~edge].mean(),
                        cosine_to_prediction=quality(m["pred"], b)["cosine"],
                    )
                )
            for i in range(len(X)):
                r = dict(
                    tag=tag,
                    row=i,
                    i=ix[i],
                    j=iy[i],
                    x=X[i],
                    y=Y[i],
                    sigma=int(sig[i]),
                    validation=bool(valid[i]),
                    rim=bool(edge[i]),
                )
                for key, val in dict(**m, observed=v, remainder=v - m["pred"]).items():
                    r.update(vectors(key, val[i]))
                preds.append(r)
        mask = valid & (sig < 0)
        rows.append(
            dict(
                tag="BD-AC" + str(n),
                zone="orientation",
                prediction="pred",
                **quality((arr["DAM"][0] - arr["AC"][0])[mask], (arr["DAM"][1] - arr["AC"][1])[mask]),
            )
        )
    for kind in ("AC", "DAM"):
        for zone in ("south", "inner"):
            y0, x0 = measurements[kind, 40, zone]
            y1, x1 = measurements[kind, 80, zone]
            scales.append(
                dict(
                    kind=kind,
                    zone=zone,
                    observed_ratio=norm(x1) / norm(x0),
                    predicted_ratio=norm(y1) / norm(y0),
                    **vectors("pred_change", y1 - y0),
                    **vectors("obs_change", x1 - x0),
                )
            )
        v = [r for r in rows if r["tag"].startswith(kind) and r["zone"] == "validation" and r["prediction"] == "pred"]
        scales.append(
            dict(
                kind=kind,
                zone="validation",
                observed_ratio=v[1]["measured_rms_Npm"] / v[0]["measured_rms_Npm"],
                predicted_ratio=v[1]["predicted_rms_Npm"] / v[0]["predicted_rms_Npm"],
            )
        )
    for name, lst in [
        ("PREDICTIONS", preds),
        ("VALIDATION", rows),
        ("HISTORICAL_SHARES", totals),
        ("EQUILIBRIUM_CONTEXT", context),
        ("CHANGE_H", scales),
        ("LOCAL_PREDICTIONS", hold),
    ]:
        csvout(name + ".csv", lst)
    taylor()
    chosen = [r for r in rows if r["prediction"] == "pred" and r["zone"] in ("validation", "orientation")]
    for r in chosen:
        print(r["tag"], r["significant"], r["wrong_sign"], r["cosine"], r["amplitude_error"], r["remainder_ratio"])
    print("sample closure", max(r["gap_over_Qr"] for r in hold))
    save(
        OUT / "primary.json",
        dict(
            primary=[r for r in chosen if r["zone"] == "validation"],
            orientation=[row for row in chosen if row["zone"] == "orientation"],
            aggregate=totals,
            scaling=scales,
        ),
    )
    assert len(preds) == 12800 and max(r["gap_over_Qr"] for r in hold) < 1e-8
    assert max(r["closure"] for r in totals) < 1e-10


if __name__ == "__main__":
    main()
