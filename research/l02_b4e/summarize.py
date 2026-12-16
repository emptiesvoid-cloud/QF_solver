"""Reduce signed works without clipping. Apply the decision tree in PROTOCOL.md."""

import sys
import json
import csv
from pathlib import Path
import numpy as np
from threadpoolctl import threadpool_info

assert all(x["num_threads"] == 1 for x in threadpool_info())
home, out = map(Path, sys.argv[1:])


def read(f):
    return json.loads((home / f).read_bytes())


def rows(f):
    return list(csv.DictReader((home / f).read_text().splitlines()))


def table(name, records):
    with (out / (name + ".csv")).open("x", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=records[0].keys(), lineterminator="\n")
        w.writeheader()
        w.writerows(records)


def save(name, doc):
    (out / name).write_text(
        json.dumps(doc, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8", newline="\n"
    )


for f in ["measure/checks.json", "precise/precision.json", "independent/review.json", "gate/gate.json"]:
    assert read(f)["passed"]
g = read("gate/gate.json")
a0, a1 = [g["blocks"][o + "_difference2"]["membrane"] for o in ["K0", "K1"]]
delta = a0 - a1
maps = dict(np.load(home / "measure/facets.npz"))
primary = rows("measure/CONTROLS.csv")
second = {r["tag"]: r for r in rows("independent/SECOND_READING.csv")}
work_names = ["DD", "MM", "DM", "plus", "minus"]


def cls(r):
    if abs(r) <= 0.1:
        return "NEAR_K1"
    if abs(r - 1) <= 0.1:
        return "NEAR_K0"
    if 0.1 < r < 0.9:
        return "INTERMEDIATE"
    return "OUTSIDE"


polar = []
comparisons = []
sensitivity = []
facets = []
areas = []
signed = []
Q = {}
historical = rows("data/figures-doublet/DOUBLET_FACETS.csv")
for i in [0, 1]:
    for j, field in enumerate(["difference2", "bisector2"]):
        native = np.array(
            [float(r["membrane"]) for r in historical if r["direction"] == field and r["operator"] == str(i)]
        )
        gap = abs(native - maps[f"K{i}_2"][:, j])
        assert gap.max() / abs(native.sum()) < 1e-8
        areas.append(
            dict(
                operator=i,
                field=field,
                B4d_N_m=native.sum(),
                direct_N_m=maps[f"K{i}_2"][:, j].sum(),
                peak_abs=gap.max(),
                max_scaled=gap.max() / abs(native.sum()),
            )
        )
table("B4D_MAP_CHECK", areas)
for rec in primary:
    name = rec["reference"]
    m = int(rec["order"])
    tag = f"{name}_{m}"
    raw = name.endswith("_RAW")
    native = name in ["K0", "K1"]
    a = maps[tag]
    v = a[:, :5].sum(0)
    for reg, mat in [("all", a), *[(f"Q{j + 1}", part) for j, part in enumerate(np.split(a, 4))]]:
        vv = mat[:, :5].sum(0)
        dd, mm, dm, plus, minus = vv
        polar.append(
            dict(
                reference=name,
                order=m,
                region=reg,
                **dict(zip(work_names, vv)),
                polarized=(plus - minus) / 4,
                gap=dm - (plus - minus) / 4,
                correlation=dm / np.sqrt(dd * mm),
                contrast=2 * dm / (dd + mm),
                internal_DD_at_1m_J=dd / 2,
            )
        )
    if not native:
        sensitivity.append(
            dict(
                reference=name,
                order=m,
                role="raw_interpolation_control" if raw else "objective",
                DD=v[0],
                MM=v[1],
                DM=v[2],
                r=(v[0] - a1) / delta,
                DD_minus_Q12=v[0] - maps[name + "_12"][:, 0].sum(),
                gap_direct_reader=second[tag]["gap_DD"],
                DD_minus_PHYS=v[0] - maps[f"PHYS_{m}"][:, 0].sum(),
                area_m2=rec["area_m2"],
                min_det_g=rec["min_det_g"],
                normal_cos_min=rec["orientation"],
                node_rel=rec["node_rel"],
                interpolation_geometry_max_m=rec["X_interp_m"],
                rigid_RX=rec["RX"],
                rigid_RY=rec["RY"],
                rigid_RZ=rec["RZ"],
            )
        )
    if m not in (2, 12):
        continue
    Q[name] = a
    val = {"K0": a0, "K1": a1}.get(name, v[0])
    r = (val - a1) / delta
    r6 = (val - 12.800103) / (63.417463 - 12.800103)
    unc = (
        0 if native else (abs(val - maps[name + "_8"][:, 0].sum()) + float(second[tag]["gap_DD"])) / delta + abs(r - r6)
    )
    comparisons.append(
        dict(
            reference=name,
            role="operator" if native else "raw_interpolation_control" if raw else "objective",
            DD_N_m=val,
            minus_K0_N_m=val - a0,
            minus_K1_N_m=val - a1,
            r=r,
            one_minus_r=1 - r,
            r_rounded_anchors=r6,
            numeric_envelope_r=unc,
            diagnostic=cls(r),
            stable_numeric=cls(r - unc) == cls(r + unc) == cls(r),
            rho_DM=v[2] / np.sqrt(v[0] * v[1]),
            absolute_cell_difference_vs_K1_N_m=abs(a[:, 0] - maps["K1_2"][:, 0]).sum(),
            last_strip_DD_share=a[-4:, 0].sum() / v[0],
            positive_vs_K1=int((a[:, 0] > maps["K1_2"][:, 0]).sum()),
        )
    )
    for e, row in enumerate(a):
        facets.append(
            dict(
                reference=name,
                order=m,
                element=e,
                i=e // 4,
                j=e % 4,
                quarter=e // 48 + 1,
                **dict(
                    zip(
                        work_names
                        + [
                            "area_m2",
                            "D_11",
                            "D_22",
                            "D_gamma",
                            "BIS_11",
                            "BIS_22",
                            "BIS_gamma",
                            "D_rms_per_m",
                            "BIS_rms_per_m",
                        ],
                        row,
                    )
                ),
                DD_minus_K0=row[0] - maps["K0_2"][e, 0],
                DD_minus_K1=row[0] - maps["K1_2"][e, 0],
                DM_minus_K1=row[2] - maps["K1_2"][e, 2],
            )
        )
table("FACET_MAPS", facets)
table("POLARIZED_WORK", polar)
table("RECONSTRUCTION_SENSITIVITY", sensitivity)
comp = {r["reference"]: r for r in comparisons}
credible = [r for r in comparisons if r["role"] == "objective"]
assert len(credible) == 7
raw = [r for r in comparisons if r["role"] == "raw_interpolation_control"]
comparisons = [comp["K0"], comp["K1"], *credible, *raw]
table("MEMBRANE_COMPARISON", comparisons)
old = rows("data/study/COMPLIANCE_ATTRIBUTION.csv")
for region in ["all", "quarter1", "quarter2", "quarter3", "quarter4", "foot", "tip"]:
    beg, end = {"all": (0, 192), "foot": (0, 4), "tip": (188, 192)}.get(region, (0, 0))
    if region.startswith("quarter"):
        end = 48 * int(region[-1])
        beg = end - 48
    result = dict(region=region)
    for name, q in Q.items():
        result[name + "_DD"] = q[beg:end, 0].sum()
    result["loss_N_m"] = result["K0_DD"] - result["K1_DD"]
    result["loss_share"] = result["loss_N_m"] / delta
    for case in ("FY", "FZ"):
        archive = {z["region"]: z for z in old if z["load"] == case}
        for label, col in [("cross", "membrane"), ("fixed_u1", "membrane_loss_u1_J")]:
            result[case + "_" + label + "_J"] = val = float(archive[region][col])
            result[case + "_" + label + "_share"] = val / float(archive["all"][col])
    signed.append(result)
table("SIGNED_COMPARISON", signed)
lower = min(x["r"] - x["numeric_envelope_r"] for x in credible)
upper = max(x["r"] + x["numeric_envelope_r"] for x in credible)
anchored = all(x["stable_numeric"] for x in credible) and len({x["diagnostic"] for x in credible}) == 1


def status(full, partial):
    return "CONFIRMED_IN_SCOPE" if full else "PARTIALLY_SUPPORTED" if partial else "NOT_SUPPORTED_IN_SCOPE"


def rr(n):
    return comp[n]["r"]


ref = rr("PHYS")
lin = rr("LIN_RAW")
contrasts = [rr(n) - ref for n in ("LIN_RAW", "LIN_SEC", "LIN_FIT")]
sensitive = not anchored
signal = [r["diagnostic"] == "NEAR_K1" for r in credible]
failure = float(next(r for r in primary if r["reference"] == "K0")["superposition_rel"]) > 1e-8
co = [abs(x["rho_DM"]) for x in credible]
hyp = [
    (
        "H1",
        "Résistance parasite historique",
        status(all(signal) and failure, any(signal) and failure),
        f"{sum(signal)} références objectives sur sept dans la classe K₁. La superposition rigide échoue sur K₀.",
    ),
    (
        "H2",
        "Perte substantielle sur D₂",
        status(lower > 0.1, any(x["r"] - x["numeric_envelope_r"] > 0.1 for x in credible)),
        f"Borne haute de r sur les sept lectures objectives {upper:.7f}.",
    ),
    (
        "H3",
        "Rôle déterminant du support géométrique",
        status(
            abs(lin - ref) > 0.1
            and all(cls(ref) != cls(r) and cls(r) == cls(lin) for r in [lin, rr("LIN_SEC"), rr("LIN_FIT")]),
            max(map(abs, contrasts)) > 0.1,
        ),
        f"Le passage de PHYS à LIN_RAW déplace r de {lin - ref:+.7f}.",
    ),
    (
        "H4",
        "Couplage énergétique",
        status(min(co) >= 0.1, any(abs(x["rho_DM"]) >= 0.1 for x in comparisons)),
        f"Le module du couplage normalisé varie de {min(co):.4f} à {max(co):.4f}. Le signe dépend de la reconstruction.",
    ),
    (
        "H5",
        "Attribution sensible au choix de reconstruction",
        status(sensitive, upper - lower > 0.1),
        f"Étendue de r avec enveloppes numériques {upper - lower:.7f}.",
    ),
]
if not anchored or lower < -0.1:
    verdict = "REFERENCE_SENSITIVE_INCONCLUSIVE"
elif all(signal) and failure:
    verdict = "EVIDENCE_SUPPORTS_HISTORICAL_PARASITIC_STIFFNESS_REMOVAL"
elif lower >= 0.9:
    verdict = "EVIDENCE_SUPPORTS_LOSS_OF_PHYSICAL_MEMBRANE_STIFFNESS"
else:
    verdict = "MIXED_MECHANISM"
envelope = dict(
    lower_r=lower,
    upper_r=upper,
    low_N_m=min(r["DD_N_m"] for r in credible),
    high_N_m=max(r["DD_N_m"] for r in credible),
    max_numeric_r=max(r["numeric_envelope_r"] for r in credible),
    max_SEC_FIT=max(abs(rr(k + "_SEC") - rr(k + "_FIT")) for k in ("LIN", "NAK", "NAT")),
    classification_robust=bool(anchored),
    K0_K1_N_m=delta,
)
save(
    "HYPOTHESES.json",
    dict(
        verdict=verdict,
        envelope=envelope,
        hypotheses=[dict(id=i, name=n, status=s, observation=t0) for i, n, s, t0 in hyp],
        B4b="KEEP_EXPERIMENTAL_CANDIDATE",
        qualification="UNCHANGED",
    ),
)
print(verdict, envelope)
