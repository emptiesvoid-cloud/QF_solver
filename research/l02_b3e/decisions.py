"""Evaluate prospective signatures separately from mechanical and API acceptance."""

import csv
import json
from pathlib import Path

H = Path.cwd()
CODE = Path(__file__).resolve().parent


def load(p):
    return json.loads(p.read_bytes())


def main():
    c = load(CODE / "contract.json")
    s = load(H / "tables/summary.json")
    eff = {r["tag"]: r for r in s["TRACE_EFFECT"]}
    g = {r["tag"]: r for r in s["GLOBAL_RESULTS"] if r["family"] == "TRACE"}
    cut = c["signatures"]
    a = ["AC40", "AC80"]
    d = ["DAM40", "DAM80"]
    fail = [k for k in g if not g[k]["mechanical_balance"]]
    records = {}

    def decision(n, test, proof, comment):
        records[n] = dict(
            signature=bool(test),
            status="ÉTAYÉE DANS LE PÉRIMÈTRE OBSERVÉ" if test else "RÉFUTÉE DANS LE PÉRIMÈTRE OBSERVÉ",
            observations=proof,
            interpretation=comment,
        )

    decision(
        "H1",
        all(
            eff[t]["gain_bord"] >= cut["H1"]["gain2_min"]
            and eff[t]["transfer"] <= cut["H1"]["transfer_max"]
            and g[t]["mechanical_balance"]
            for t in a
        ),
        {k: eff[k]["gain_bord"] for k in a},
        "Les deux bandes AC augmentent légèrement en erreur quadratique. L’objectif de réduction de 75 % échoue dès AC40.",
    )
    decision(
        "H2",
        all(
            abs(eff[t]["gain_bord"]) <= cut["H2"]["change2_max"]
            and eff[t]["share_distance"] <= cut["H2"]["spatial_l1_max"]
            for t in a
        ),
        {t: dict(gain=eff[t]["gain_bord"], map_L1=eff[t]["share_distance"]) for t in a},
        "Faible variation nette de la bande AC à l’équilibre. La compensation des contributions empêche de conclure à une insensibilité directe de l’opérateur.",
    )
    decision(
        "H3",
        all(
            g[t]["checker_fraction"] >= cut["H3"]["checker_min"]
            and eff[t]["correlation"] >= cut["H3"]["correlation_min"]
            for t in d
        ),
        {t: dict(share=g[t]["checker_fraction"], cosine=eff[t]["correlation"]) for t in d},
        "Le damier reste dominant. Sa part décroît quand la bande se charge en erreur.",
    )
    decision(
        "H4",
        all(v["err_Q"] >= cut["H4"]["Q_I_min"] for v in s["INTERPOLATION_ERRORS"]),
        {v["tag"]: v["err_Q"] for v in s["INTERPOLATION_ERRORS"]},
        "Difficulté commune de représentation de la solution continûment imposée aux coins, avec condensation stationnaire.",
    )
    with (H / "tables/ERROR_DECOMPOSITION.csv").open() as f:
        p = [v for v in csv.DictReader(f) if v["pair"].startswith("I_") and v["zone"] == "plate"]
    assert len(p) == 8
    decision(
        "H5",
        all(float(v["increment"]) / float(v["initial"]) >= cut["H5"]["increment_over_initial_min"] for v in p),
        {
            v["tag"] + "_" + v["pair"]: dict(
                cosine=float(v["cosine"]),
                ratio=float(v["increment"]) / float(v["initial"]),
                net_compensation=float(v["twice_inner"]) + float(v["increment2"]) < 0,
            )
            for v in p
        },
        "Les huit adaptations réduisent l’erreur quadratique globale. La compensation est spatialement inégale.",
    )
    asm = s["ASSEMBLY_CHECKS"]
    mx = max(max(r["element_relative"], r["independent_scatter"], r["native_scatter"]) for r in asm)
    ax = max(max(v for k, v in r.items() if k.endswith("_scaled")) for r in asm)
    weak = max(r["weak_over_load"] for r in asm)
    decision(
        "H6",
        all(v["k_identical"] and v["f_identical"] for v in asm)
        and mx <= cut["H6"]["matrix_scaled_max"]
        and ax <= cut["H6"]["action_scaled_max"]
        and weak <= cut["H6"]["weak_load_scaled_max"],
        dict(matrix=mx, action=ax, weak=weak),
        "Accord sur les quatre assemblages examinés. La conformité mécanique générale de MITC3 reste ouverte.",
    )
    report = dict(
        study="L02-B3e",
        criteria=cut,
        decisions=records,
        free_residual_trace_fail=fail,
        prior_fine_fail_preserved=True,
        trace_shear_fail=[t for t in g if not g[t]["pass_Q"]],
        caveat="Réserve B1 sur les deux TRACE fins. Aucune borne algébrique du champ TRACE. Aucune qualification.",
    )
    out = H / "tables/HYPOTHESES.json"
    with out.open("x", encoding="utf-8", newline="\n") as f:
        json.dump(report, f, indent=2, ensure_ascii=False, allow_nan=False)
        f.write("\n")
    print("TRACE free residual above B1", fail, mx, ax, weak)


if __name__ == "__main__":
    main()
