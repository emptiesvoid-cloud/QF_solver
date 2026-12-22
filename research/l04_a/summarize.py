"""Check the evidence partitions before reporting. Preserve every negative result."""

import json
import csv
import sys
from pathlib import Path
import numpy as np
from threadpoolctl import threadpool_info

home, out = map(Path, sys.argv[1:])


def read(f):
    return json.loads((home / f).read_bytes())


def rows(f):
    with (home / f).open() as fp:
        return list(csv.DictReader(fp))


def save(name, v):
    with (out / name).open("w", newline="") as fp:
        wr = csv.DictWriter(fp, fieldnames=list(v[0]), lineterminator="\n")
        wr.writeheader()
        wr.writerows(v)


metrics = {}
differences = []
for key in ("CONSTITUTIVE_TESTS", "ELEMENT_TESTS"):
    tests = rows("local/" + key + ".csv")
    req = [t for t in tests if t["decision"] == "required"]
    bad = [t for t in req if t["status"] == "FAIL"]
    assert all(t["category"] == "integration" and t["case"] == "quadratic" for t in bad)
    by = {}
    for t in req:
        tag = t["category"]
        by[tag] = max(by.get(tag, 0), float(t["normalized"]))
    metrics[key] = dict(
        total=len(tests),
        required=len(req),
        required_fail=len(bad),
        diagnostic_fail=sum(t["decision"] == "trend" and t["status"] == "FAIL" for t in tests),
        errors=by,
    )
    for kind in sorted(set(t["quantity"] for t in tests if t["category"] == "FD")):
        for h in sorted(set(float(t["h"]) for t in tests if t["category"] == "FD")):
            subset = [t for t in tests if t["quantity"] == kind and float(t["h"]) == h]
            differences.append(
                dict(
                    scope=key,
                    quantity=kind,
                    h=h,
                    max_error=max(float(t["normalized"]) for t in subset),
                    decision=subset[0]["decision"],
                    tests=len(subset),
                    above=sum(t["status"] == "FAIL" for t in subset),
                )
            )
save("DIFFERENCES.csv", differences)
summary = []
d = json.loads((Path(__file__).parent / "design.json").read_bytes())
raw = dict(np.load(home / "local/native.npz"))
for m, nu in enumerate(d["nu"]):
    for rule in d["rules"]:
        for quantity in ("energy", "f", "K", "geo", "mat"):
            k = f"e{m}_quadratic_{rule}_"
            val = raw[k + quantity]
            true = raw[k + "exact_" + quantity]
            signed = val - true if quantity == "energy" else ""
            summary.append(
                dict(
                    nu=nu,
                    rule=rule,
                    quantity=quantity,
                    native_norm=np.linalg.norm(val),
                    exact_norm=np.linalg.norm(true),
                    signed_J=signed,
                    absolute=np.linalg.norm(val - true),
                    relative=np.linalg.norm(val - true) / np.linalg.norm(true),
                )
            )
save("QUADRATURE.csv", summary)
hist = read("history/history.json")
secondary = read("review/review.json")
assert hist["passed"] == hist["agree"] == secondary["agree"] == 91 and not secondary["passed"]
assert (
    hist["fixed"]["export471_QF14"]["count"] == 0
    and hist["fixed"]["v8_ref"]["count"] == 768
    and hist["fixed"]["probe_ref"]["count"] == 772
)
assert [int(t["count"]) for t in rows("history/STRESS_PATHS.csv")] == [0, 0, 570352, 578368, 579919, 580271]
assert not any(hist["main_outside"]) and hist["strict_outside"] == [[], list(range(388, 400))]
assert read("sensitivity/sensitivity.json")["review_preserved"]
assert [x["required_fail"] for x in metrics.values()] == [0, 20] and read("second/second.json")["passed"]
peaks = max(rows("history/C48_EVIDENCE_MATRIX.csv"), key=lambda r: float(r["ratio"]))
metrics["highest_ratio"] = peaks
metrics["threads"] = threadpool_info()
assert all(x["num_threads"] == 1 for x in metrics["threads"])
(out / "METRICS.json").write_text(json.dumps(metrics, indent=2, sort_keys=True), encoding="utf-8")
verdicts = {
    "C48_provenance": [
        "PASS",
        "Sealed confirmation and primary inventories. Secondary packet R1 checked by artifact hash.",
    ],
    "transfer_current": ["NOT_DEMONSTRATED", "Historical assembly and Basix14 route absent."],
    "constitutive_objectivity": ["PASS", "StVK at two materials and imposed rotations only."],
    "energy_consistency": ["PASS", "Virtual work and first variation under the same integration rule."],
    "stress_strain_consistency": ["PASS", "Independent GL, PK2, PK1 and Cauchy comparisons."],
    "internal_force": ["PASS", "Local first variation for each native rule."],
    "tangent": ["PASS", "Local second variation and analytic split at fixed quadrature."],
    "element_quadrature": [
        "PARTIAL",
        "Affine cases pass. Both native rules fail quartic exactness on the nonaffine state.",
    ],
    "local_recovery": ["PASS", "At fixed kinematics only. QF terminal export and present local point checks."],
    "historical_global": ["PASS", "91 observations at six levels of the frozen pair only."],
    "cross_trajectory_accuracy": ["FAIL", "580271 of 580608 Cauchy components outside at step 471."],
    "product_qualification": [
        "NOT_DEMONSTRATED",
        "PENDING_OWNER for historical global observations. No eligibility change.",
    ],
    "current_global_accuracy": ["NOT_EXECUTED", "No new solve."],
    "physical_validation": ["NOT_DEMONSTRATED", "No physical experiment or general validity determination."],
    "secondary_intermediate_count_identity": [
        "FAIL",
        "Two additional symmetric components at each of 437 and 453 in the second floating-point evaluation.",
    ],
    "exact_quadrature_nonaffine": ["FAIL", "20 differences out of 20 for the nonaffine integration group."],
}
(out / "VERDICTS.json").write_text(
    json.dumps({k: dict(status=v[0], scope=v[1]) for k, v in verdicts.items()}, indent=2, sort_keys=True),
    encoding="utf-8",
)
hyp = [
    ("Objectivité de la loi", "PASS", "Deux matériaux et huit transformations imposées."),
    ("Dérivées de l’énergie", "PASS", "Les deux pas de décision satisfont la limite pour les trois directions."),
    (
        "Intégration exacte de tout le témoin",
        "FAIL",
        "Le champ quadratique sépare cohérence de la règle et intégration du polynôme de degré quatre.",
    ),
    (
        "Accord global et local simultané",
        "FAIL",
        "Les 91 contrôles globaux passent. Le désaccord local entre trajectoires persiste.",
    ),
    ("Transfert direct de C48", "NOT_DEMONSTRATED", "La version cible ne comporte pas la route historique complète."),
]
(out / "HYPOTHESES.json").write_text(
    json.dumps(
        dict(hypotheses=[dict(id="H" + str(k), name=a, status=b, observation=c) for k, (a, b, c) in enumerate(hyp, 1)]),
        indent=2,
        ensure_ascii=False,
    ),
    encoding="utf-8",
)
print({k: v for k, v in metrics.items() if k != "threads"})
