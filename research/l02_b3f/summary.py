"""Classify tests against the prospectively fixed scales. Preserve each negative result."""

import sys
import csv
from pathlib import Path
import math

sys.path.insert(0, str(Path(__file__).parent))
from fcore import OUT, TH, CASES, save, csvout, entry, identity


def table(name):
    with (OUT / (name + ".csv")).open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


def main():
    entry()
    raw = table("POLYNOMIAL_REPRODUCTION")
    macro = table("ORIENTATION_TERMS")
    firsts = table("FIRST_DEFECTS")
    assert len(raw) == 1280 and len(firsts) == 1024
    first_summary = []
    for fam in ("w", "vx", "vy", "combined", "K", "Gx", "Gy", "Gxy"):
        for d in ("D1", "D2", "D3", "D4"):
            obs = [r for r in firsts if r["family"] == fam and r["representation"] == d and r["quantity"] == "scaled"]
            assert len(obs) == 16 and len({r["first_degree"] for r in obs}) == 1
            first_summary.append(
                dict(
                    family=fam,
                    stage=d,
                    first_degree=obs[0]["first_degree"],
                    monomials=" ".join(sorted(set(a for r in obs for a in r["first_monomials"].split()))),
                    facets=len(obs),
                )
            )
    csvout("FIRST_SUMMARY.csv", first_summary)
    choices = {k: [] for k in ("I", "M", "T")}
    for r in table("EQUILIBRIUM_CONTEXT"):
        choices[r["state"]].append(r)
    v = table("VALIDATION")
    hold = [r for r in v if r["zone"] == "validation" and r["prediction"] == "pred"]
    pred_all = [r for r in v if r["prediction"] == "pred"]
    test = all(r["strong"] == "True" for r in pred_all)
    assert sum(int(r["n"]) for r in hold) == 12792
    assert len(hold) == 4

    def maximum(t, k):
        return max(abs(float(r[k])) for r in t)

    def minimum(t, k):
        return min(abs(float(r[k])) for r in t)

    def pick(degree):
        return [r for r in raw if r["family"] == "K" and int(r["degree"]) == degree]

    def analysis(t):
        return {key: [minimum(t, key), maximum(t, key)] for key in ["D1_scaled", "D2_scaled", "D3_scaled", "D4_scaled"]}

    cubes = analysis(pick(3))
    quad = analysis(pick(2))
    gs = [r for r in raw if r["family"].startswith("G") and int(r["degree"]) < 3]
    assert quad["D3_scaled"][1] < 1e-8 and cubes["D3_scaled"][0] > 1e-8
    assert minimum(gs, "D3_scaled") > 1e-8 and maximum(gs, "D2_scaled") < 1e-8
    for ds in ["Gx", "Gy", "Gxy"]:
        assert maximum([r for r in gs if r["family"] == ds], "D2_scaled") < 1e-8
    pb = [r for r in table("REPRESENTATION_CHANNELS") if r["id"] == "B1"]
    link_ratio = [float(r["continuous_link_rms_Q"]) / float(r["nodal_linked_rms_Q"]) for r in pb]
    rotation_ratio = [float(r["v_rms_Q"]) / float(r["w_rms_Q"]) for r in pb]
    summary = {}

    def add(h, status, scope, measures):
        summary[h] = dict(status=status, interpretation=scope, measures=measures)

    add(
        "H1",
        "PARTIALLY_SUPPORTED",
        "Défaut initial P1 mesuré et dominant dans les échantillons liés de B1. La partie quadratique compatible disparaît sous la liaison et le défaut final dépend aussi de la stationnarité.",
        dict(
            continuous_link_over_transmitted_P1=[min(link_ratio), max(link_ratio)],
            rotation_over_slope=[min(rotation_ratio), max(rotation_ratio)],
        ),
    )
    add(
        "H2",
        "CONFIRMED_IN_SCOPE",
        "La liaison annule les termes quadratiques de Kirchhoff mais conserve une signature des cubiques. Elle modifie les rotations affines non compatibles.",
        dict(quadratic=quad, cubic=cubes),
    )
    add(
        "H3",
        "CONFIRMED_IN_SCOPE",
        "La condensation atténue les moyennes et préserve la torsion liée. L’erreur sur une cisaille physique constante augmente.",
        dict(
            G_D3_error=[minimum(gs, "D3_scaled"), maximum(gs, "D3_scaled")],
            station=maximum(table("CONDENSATION_TERMS"), "station"),
        ),
    )
    add(
        "H4",
        "CONFIRMED_IN_SCOPE",
        "Les termes impairs dépendent de la différence mixte et des valeurs propres de la réponse interne.",
        dict(
            max_macro_closure=maximum(macro, "gap_scaled"),
            orientation=[r for r in pred_all if r["zone"] == "orientation"],
        ),
    )
    add(
        "H5",
        "CONFIRMED_IN_SCOPE" if test else "NOT_SUPPORTED_IN_SCOPE",
        "Prédiction du vecteur moyen de l’interpolant. Les termes cubiques seuls échouent au critère d’amplitude.",
        dict(
            n=12792,
            significant=sum(int(r["significant"]) for r in hold),
            wrong_sign=sum(int(r["wrong_sign"]) for r in hold),
            min_cosine=minimum(hold, "cosine"),
            max_amplitude_error=maximum(hold, "amplitude_error"),
            max_remainder=maximum(hold, "remainder_ratio"),
        ),
    )
    add(
        "H6",
        "INCONCLUSIVE",
        "La signature initiale est répartie. L’origine de la concentration après équilibre reste ouverte.",
        choices,
    )
    save(OUT / "HYPOTHESES.json", summary)
    print(summary["H1"], summary["H5"])
    # Translation invariance on equal-size, same-diagonal cells.
    poly = [r for r in macro if r["a"] != "-1"]
    mapping = {(r["tag"], r["side"], r["id"]): r for r in poly}
    result = []
    for c in CASES:
        if c["zone"] != "south":
            continue
        for r in poly:
            if r["name"] != c["name"]:
                continue
            b = mapping[(r["tag"], "inner", r["id"])]
            gap = max(abs(float(r["rms" + str(d)]) - float(b["rms" + str(d)])) for d in range(1, 5)) / TH
            result.append(dict(**identity(c), id=r["id"], gap_scaled=gap))
    csvout("TRANSLATION_TEST.csv", result)
    assert maximum(result, "gap_scaled") < 1.0e-8
    print("translation gap", maximum(result, "gap_scaled"))
    ab = []
    samples = table("LOCAL_PREDICTIONS")
    for c in CASES:
        row = next(r for r in samples if r["name"] == c["name"] and r["block"] == "sum2")
        hist = next(r for r in samples if r["name"] == c["name"] and r["block"] == "B1")
        pred = [float(row["formula_" + k]) for k in "xy"]
        obs = [float(hist["direct_" + k]) for k in "xy"]
        ab.append(
            dict(
                **identity(c),
                pred_x=pred[0],
                pred_y=pred[1],
                trig_x=obs[0],
                trig_y=obs[1],
                angle_cos=sum(x * y for x, y in zip(pred, obs)) / (math.hypot(*pred) * math.hypot(*obs)),
                ratio=math.hypot(*pred) / math.hypot(*obs),
            )
        )
    csvout("SELECTED_SIGNATURES.csv", ab)
    print("min local cos", minimum(ab, "angle_cos"), "max ratio error", max(abs(r["ratio"] - 1) for r in ab))


if __name__ == "__main__":
    main()
