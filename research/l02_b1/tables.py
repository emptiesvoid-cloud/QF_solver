"""Human-readable tables computed under the same supervised post-only job."""

from collections import Counter
import math
from evidence import save


def number(x):
    return "—" if x is None else f"{x:.4g}"


def pct(x):
    return number(x * 100) if x is not None else "—"


def bit(x):
    return "—" if x is None else "OK" if x else "FAIL"


def peak(rows, k):
    values = [(abs(row[k]), row["id"]) for row in rows if isinstance(row.get(k), (float, int))]
    return max(values) if values else None


def publish(out, rows, order, dist, review, resources):
    lines = [
        "# Données B1 par cellule",
        "",
        "P indique un patch. R et D distinguent le maillage régulier du maillage distordu. T est en mm. Les fractions et valeurs SI complètes figurent dans [le CSV](cells.csv) et [le JSON](results.json).",
        "",
    ]

    def section(title, head, content):
        lines.extend(["## " + title, "", "| " + " | ".join(head) + " |", "|" + "---|" * len(head)])
        lines.extend("| " + " | ".join(str(x) for x in line) + " |" for line in content)
        lines.append("")

    section(
        "États et dimensions",
        ["Cellule", "Éléments", "DDL", "Libres", "Internes", "Appels", "État", "API", "Politique", "Route"],
        [
            [
                x["id"],
                x["elements"],
                x["total"],
                x["free"],
                x["condensed"],
                x["attempts"],
                x["state"],
                x["api_status"] or "—",
                x["policy"] or "—",
                x["route"],
            ]
            for x in rows
        ],
    )
    patch = [x for x in rows if x["kind"] == "patch"]
    plates = [x for x in rows if x["kind"] == "plate"]
    section(
        "Patchs, erreurs relatives",
        ["Cellule", "u", "RZ", "N", "Énergie", "Travail", "ε nodal brut lu en XY", "ε moyenné en XY"],
        [
            [x["id"]]
            + [
                number(x.get(k))
                for k in (
                    "err_displacement",
                    "err_RZ",
                    "err_N",
                    "err_energy",
                    "err_work",
                    "nodal_eps_raw_as_xy_patch_relative",
                    "nodal_eps_common_xy_patch_relative",
                )
            ]
            for x in patch
        ],
    )
    section(
        "Plaques, erreurs relatives en %",
        ["Cellule", "Centre", "w", "Travail", "M", "Q", "Rotations", "Ub", "Us", "Cibles atteintes N3"],
        [
            [x["id"]]
            + [pct(x.get("err_" + k)) for k in ("center", "w", "work", "M", "Q", "rot", "Ub", "Us")]
            + [
                str(sum(bool(x.get("goal_" + k)) for k in ("center", "w", "work", "M", "Q"))) + "/5"
                if "goal_center" in x
                else "—"
            ]
            for x in plates
        ],
    )
    section(
        "Bilans normalisés",
        [
            "Cellule",
            "Résidu libre",
            "Force",
            "Moment",
            "Travail",
            "Mécanique",
            "Écart U opérateur",
            "Écart U Q12",
            "Accord Q8/Q12",
        ],
        [
            [x["id"]]
            + [number(x.get(k)) for k in ("residual", "force", "moment", "work_identity")]
            + [bit(x.get("mechanics"))]
            + [number(x.get(k)) for k in ("energy_gap_operator", "energy_gap_Q12", "quadrature_gap")]
            for x in rows
        ],
    )
    section(
        "Ordres observés sur maillages réguliers",
        ["Transition", "Centre", "w", "Travail", "M", "Q", "Rotations", "Ub", "Us"],
        [
            [x["coarse"] + " → " + x["fine"][-2:]]
            + [number(x.get("p_" + k)) for k in ("center", "w", "work", "M", "Q", "rot", "Ub", "Us")]
            for x in order
        ],
    )
    section(
        "Distorsion à 20 mm et N2",
        ["Famille", "Grandeur", "Régulier (%)", "Distordu (%)", "Rapport D/R"],
        [[x["family"], x["field"], pct(x["regular"]), pct(x["distorted"]), number(x["ratio"])] for x in dist],
    )
    section(
        "Énergies et perçage en J, quadrature fine",
        ["Cellule", "Um", "Ub", "Us", "Ud", "Us / U (%)", "Travail nodal (J)"],
        [
            [x["id"]]
            + [number(x.get("12_" + k)) for k in ("Um", "Ub", "Us", "Ud")]
            + [pct(x.get("share_Us")), number(x.get("work_Nm"))]
            for x in rows
        ],
    )
    section(
        "Échantillons natifs au centre ou barycentre",
        [
            "Cellule",
            "ΔN (abs.)",
            "ΔM (abs.)",
            "ΔQ (abs.)",
            "N / réf. (%)",
            "M / réf. (%)",
            "Q / réf. (%)",
            "σ haut / réf. (%)",
            "σ bas / réf. (%)",
        ],
        [
            [x["id"]]
            + [number(x.get(k + "_native_to_independent_abs")) for k in ("N", "M", "Q")]
            + [pct(x.get(k + "_native_to_oracle_rel")) for k in ("N", "M", "Q")]
            + [pct(x.get(k + "_stress_oracle")) for k in ("top", "bottom")]
            for x in rows
        ],
    )
    lines.extend(
        [
            "Les Δ sont les normes pondérées par les aires des différences avec la reconstruction aux mêmes points. N, M et Q ont respectivement pour unités intégrées N, N·m et N. Un tiret indique une valeur indisponible, hors domaine ou un dénominateur nul. Les écarts aux références sont relatifs. Ces échantillons ne remplacent pas une intégrale L² sur le domaine.",
            "",
        ]
    )
    section(
        "Ressources par cellule",
        [
            "Cellule",
            "API (s)",
            "Assemblage (s)",
            "Linéaire (s)",
            "Post indép. (s)",
            "Job natif (s)",
            "Job post (s)",
            "Commit (Mio)",
            "RSS observée (Mio)",
        ],
        [
            [x["id"]]
            + [number(x.get(k)) for k in ("native_s", "assembly_s", "linear_s", "post_s", "native_job_s", "post_job_s")]
            + [number(x[k] / 2**20) for k in ("peak_commit_bytes", "peak_rss_bytes")]
            for x in rows
        ],
    )
    lines.extend(
        [
            "Assemblage et résolution linéaire sont inclus dans le temps API. Les deux colonnes Job incluent le démarrage des processus. Les maxima de mémoire sont les plus élevés des deux Jobs de chaque cellule. Le second Job ne rappelle pas le solveur.",
            "",
        ]
    )
    (out / "TABLES.md").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    peaks = {
        key: peak(rows, key)
        for key in [
            "residual",
            "force",
            "moment",
            "work_identity",
            "native_relative_l2",
            "energy_gap_operator",
            "energy_gap_Q12",
            "quadrature_gap",
            "loads_max",
            "err_displacement",
            "err_RZ",
            "err_N",
            "err_energy",
            "peak_commit_bytes",
            "peak_rss_bytes",
            "native_s",
            "post_s",
            "N_native_to_independent_rel",
            "Q_native_to_independent_rel",
            "M_native_to_independent_rel",
            "top_stress_native_independent",
            "bottom_stress_native_independent",
            "nodal_kappa_xy_average_relative",
            "nodal_gamma_xy_average_relative",
            "nodal_eps_xy_average_relative",
            "nodal_eps_raw_component_average_gap",
            "nodal_kappa_raw_component_average_gap",
            "nodal_gamma_raw_component_average_gap",
            "L2_abs_N",
        ]
    }
    peak_review = {
        key: peak(review, key) for key in {k for r in review for k in r if k not in ("id", "status", "support_match")}
    }
    qualified = [x for x in plates if x["level"] == 3]
    checks = {
        k: dict(
            passed=[x["id"] for x in qualified if x.get("goal_" + k)],
            failed=[x["id"] for x in qualified if x.get("goal_" + k) is False],
        )
        for k in ("center", "w", "work", "M", "Q")
    }
    count = {
        k: dict(Counter(str(row.get(k)) for row in rows))
        for k in (
            "state",
            "api_status",
            "policy",
            "route",
            "mechanics",
            "post_check",
            "operator_check",
            "corrections",
            "backend",
            "native_direct_refinements",
            "spd",
            "junit",
        )
    }
    sums = {
        k: math.fsum(x.get(k) or 0 for x in rows)
        for k in ("native_s", "assembly_s", "linear_s", "post_s", "native_job_s", "post_job_s")
    }
    save(
        out / "overview.json",
        dict(
            maxima=peaks,
            crosscheck_abs_max=peak_review,
            goals_N3=checks,
            counts=count,
            costs=sums,
            descendants=max(x["active_processes_after"] for x in resources),
            max_observed_processes=max(x["peak_sampled_process_count"] for x in resources),
            non_decreasing=[
                (r["coarse"], k) for r in order for k, v in r.items() if k.startswith("p_") and v is not None and v <= 0
            ],
        ),
    )
