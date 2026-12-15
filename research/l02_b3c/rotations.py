"""Terms of the B3a identity, nodal rotations and stationary corrections. No new equilibria."""

import diagnostic as dg
import numpy as np
from evidence import save
from mechanics import dot, sq

LABELS = ["p_iso", "p_cross", "r_exchange", "r_cross", "target"]


def evaluate(tag, folder, F):
    with np.load(folder / "fields.npz") as data:
        z = dict(data)
    ix, jy = dg.IX, dg.JY
    rx, ry = np.minimum(ix, dg.NX - 1 - ix), np.minimum(jy, dg.NY - 1 - jy)
    ring = np.minimum(rx, ry)
    terms = {n: z[n] for n in LABELS}
    var = dg.sum2(z["variance2"])
    between = z["cell_between2"]
    gradients = F.grad
    corner = F.g - F.grad
    correction = F.delta / 2
    contributions = {name: z[name] for name in ("slope", "vbar", "p", "r")}
    contributions.update({n: z[n] for n in LABELS[:-1]})
    contributions.update(orient=z["p_cross"] + z["r_cross"], unoriented=z["p_iso"] + z["r_exchange"] + z["target"])
    contributions.update(
        gradT=gradients,
        cornerT=corner,
        internal=z["internal"],
        delta=z["delta"],
        g=F.g,
        condensed=F.mean / F.S,
        perturbation=correction,
    )
    assert np.max(abs(z["slope"] + z["vbar"] - z["p"])) < 1e-18
    assert np.max(abs(F.mean / F.S - F.g - correction)) < 1e-18
    regions = {"plate": np.ones_like(ring, dtype=bool), "core": (rx >= dg.NX // 4) & (ry >= dg.NY // 4)}
    for width in sorted({1, 2, 4, round(0.025 / dg.H), round(0.05 / dg.H), round(0.1 / dg.H)}):
        w = round(width * dg.H * 1000, 3)
        band = ring < width
        name = f"{w:g}mm"
        parts = {
            "band": band,
            "inside": ~band,
            "corners": (rx < width) & (ry < width),
            "left": (ix < width) & (ry >= width),
            "right": (dg.NX - 1 - ix < width) & (ry >= width),
            "bottom": (jy < width) & (rx >= width),
            "top": (dg.NY - 1 - jy < width) & (rx >= width),
        }
        regions.update({k + "_" + name: v for k, v in parts.items()})
    regions.update({"ring_" + str(k + 1): ring == k for k in range(dg.NY // 2)})
    records = []
    detail = []
    for name, m in regions.items():
        t = m.repeat(2)
        A = z["area"][m]
        T = F.area[t]
        e = z["cell_error"][m]
        E = z["cell_total2"][m].sum()
        R = z["cell_ref2"][m].sum()

        def norm(y):
            return np.sqrt((T @ sq(y[t])) if len(y) == len(t) else (A @ sq(y[m])))

        row = dict(
            id=tag,
            zone=name,
            squares=int(m.sum()),
            area=A.sum(),
            relative=np.sqrt(E / R),
            mean=z["cell_mean2"][m].sum() / E,
            between=between[m].sum() / E,
            within=var[m].sum() / E,
            parallel=z["parallel2"][t].sum() / E,
            perp=z["perp2"][t].sum() / E,
            max_condition=z["cond"][t].max(),
            station=2 * np.linalg.norm(z["station"][t]) / (F.S * np.linalg.norm(F.g[t])),
            sensitivity=(norm(gradients) + norm(corner) + norm(correction)) / norm(F.mean / F.S),
            p_sensitivity=(norm(z["slope"]) + norm(z["vbar"])) / norm(z["p"]),
        )
        assert abs(row["mean"] + row["between"] + row["within"] - 1) <= 1e-10
        assert abs(row["parallel"] + row["perp"] - 1) <= 1e-10
        for label, y in contributions.items():
            row[label + "_rms"] = norm(y) / np.sqrt(A.sum())
        for label in ("internal", "delta"):
            row[label + "_max"] = np.sqrt(sq(z[label][t]).max())
        row["signed_total"] = 0.0
        for term, y in terms.items():
            proj = dg.project(y[m], z["Qref_mean"][m], z["sigma"][m], A, E)
            signed = A @ dot(y[m], e) / E
            row["signed_total"] += signed
            detail.append(
                dict(
                    id=tag,
                    zone=name,
                    term=term,
                    norm_local=norm(y) / np.sqrt(R),
                    signed=signed,
                    ax=proj["ax"],
                    ay=proj["ay"],
                )
            )
        for phase, sign in dg.MASKS.items():
            row[phase] = dg.project(e, z["Qref_mean"][m], sign[m], A, E)["fraction"]
        records.append(row)
    dg.csvout(folder / "rotation_zones.csv", records)
    dg.csvout(folder / "term_zones.csv", detail)
    by_zone = {r["zone"]: r for r in records}
    comparison = {}
    for label in ("slope", "vbar", "p", "r", "g", "internal", "delta", "orient", "condensed"):
        k = label + "_rms"
        comparison[label] = by_zone["band_25mm"][k] / by_zone["inside_25mm"][k]
    info = dict(
        ratio_25mm=comparison,
        station=max(r["station"] for r in records),
        signed_gap=max(abs(r["mean"] - r["signed_total"]) for r in records),
        identity_normalized=np.sqrt(z["area"] @ sq(sum(terms.values()) - z["cell_error"]) / dg.EXACT2),
    )
    save(folder / "rotations.json", info)
    return info
