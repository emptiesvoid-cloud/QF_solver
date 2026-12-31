"""Markdown and convergence-curve output for controlled V&V studies."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from solveur.verification.vnv_types import VnvStudyRun


def write_vnv_report(run: VnvStudyRun, path: str | Path) -> Path | None:
    """Write the mandatory Markdown study report and optional convergence plot."""
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    convergence_plot = _plot_convergence(run.convergence, target.parent / "convergence.png")
    target.write_text(_markdown(run, convergence_plot), encoding="utf-8")
    return convergence_plot


def _markdown(run: VnvStudyRun, convergence_plot: Path | None) -> str:
    study = run.study
    validation = study.validation
    validator = validation["validator"]
    lines = [
        "---",
        f"study_id: {study.identifier}",
        f"scope: {study.scope}",
        f"automated_verdict: {run.automated_verdict}",
        f"owner_decision: {run.owner_decision}",
        f"status: {run.status}",
        "---",
        "",
        f"# {study.title}",
        "",
        "## Identification",
        "",
        "| Champ | Valeur |",
        "| --- | --- |",
        f"| Etude | `{study.identifier}` |",
        f"| Perimetre | `{study.scope}` |",
        f"| Sujet | {_cell(study.subject['kind'])} `{_cell(study.subject['name'])}` |",
        f"| Maturite annoncee | `{_cell(study.subject['maturity'])}` |",
        f"| Systeme d'unites | `{_cell(study.units_system)}` |",
        f"| Auteur | {_cell(study.author['name'])} - {_cell(study.author['role'])} |",
        f"| Validateur mecanique | {_cell(validator['name'])} - {_cell(validator['role'])} |",
        f"| Mode de revue | `{validation['mode']}` ({validation['independence']}) |",
        f"| Verdict automatique | **{run.automated_verdict}** |",
        f"| Decision Owner | **{run.owner_decision}** |",
        f"| Statut combine | **{run.status}** |",
        "",
        "## Reference",
        "",
        "| Champ | Valeur |",
        "| --- | --- |",
        f"| Type | `{_cell(study.reference['kind'])}` |",
        f"| Solveur/reference | {_cell(study.reference['solver'])} {_cell(study.reference['version'])} |",
        f"| Cas | {_cell(study.reference['case'])} |",
        f"| Citation | {_cell(study.reference['manual_citation'])} |",
        "",
        f"Portee de la comparaison : `{run.oracle.get('scope', 'non renseignee')}`.",
        f"Empreinte du protocole et des references : `{run.oracle.get('sha256', '-')}`.",
        "Cette empreinte ne certifie ni la validite physique ni l'independance de l'oracle.",
        "Les informations de revue sont declaratives. Aucune qualification officielle.",
        "",
        "## Comparaison quantitative",
        "",
        "### Definitions d'extraction",
        "",
        "| Grandeur | Localisation | Composante | Reduction | Metrique |",
        "| --- | --- | --- | --- | --- |",
    ]
    for quantity in study.quantities:
        lines.append(
            f"| `{quantity.identifier}` | {_cell(quantity.extraction['location'])} | "
            f"{_cell(quantity.extraction['component'])} | {_cell(quantity.extraction['reduction'])} | "
            f"`{quantity.metric}` |"
        )
    lines.extend(
        [
        "",
        "### Resultats",
        "",
        "| Maillage | h | Grandeur | QF_solver | Reference | Unite | Erreur absolue | Erreur relative brute | "
        "Metrique appliquee | Denominateur | Erreur comparee | Limite | Verdict |",
        "| --- | ---: | --- | ---: | ---: | --- | ---: | ---: | --- | ---: | ---: | ---: | --- |",
        ]
    )
    for row in run.comparisons:
        lines.append(
            f"| {row['level']} | {row['h']:.6e} | {_cell(row['label'])} | {row['qf']:.9e} | "
            f"{row['reference']:.9e} | {_cell(row['unit'])} | {_number(row['absolute_error'])} | "
            f"{_number(row['relative_error'])} | {row['metric_reason']} | {_number(row['normalization'])} | "
            f"{_number(row['metric_value'])} | {row['limit']:.6e} | {row['status']} |"
        )
    lines.extend([
        "",
        "Le tiret indique une valeur non applicable, indefinie ou hors domaine numerique. "
        "Une erreur relative normalisee par un plancher est distincte de l'erreur relative brute.",
    ])
    lines.extend(["", "## Etude de convergence", ""])
    if run.convergence:
        lines.extend(
            [
                "| Grandeur | Erreur la plus fine | Ordre observe | Monotone | Verdict |",
                "| --- | ---: | ---: | :---: | --- |",
            ]
        )
        for row in run.convergence:
            order = _number(row["observed_order"])
            trend = {True: "oui", False: "non", None: "-"}[row["monotonic"]]
            lines.append(
                f"| `{row['quantity']}` | {_number(row['finest_error'])} | {order} "
                f"({row['order_reason']}, {row['resolved_count']}/{row['sample_count']} niveaux resolus, "
                f"resolution {_number(row['error_resolution'])}) | {trend} | {row['status']} |"
            )
        lines.extend([
            "",
            "Une erreur numeriquement nulle ne demontre ni un ordre ni une solution analytique. "
            "Les points nuls ou sans mesure sont exclus du trace logarithmique et coupent la courbe.",
        ])
        if convergence_plot is not None:
            lines.extend(["", "![Courbes de convergence](convergence.png)"])
    else:
        lines.append("Aucun critere de convergence n'est declare pour cette etude.")
    lines.extend(["", "## Deformees et champs", ""])
    _append_deformations(lines, run)
    lines.extend(
        [
            "",
            "## Criteres automatiques",
            "",
            "| ID | Valeur | Limite/attendu | Verdict | Detail |",
            "| --- | ---: | --- | --- | --- |",
        ]
    )
    for check in run.checks:
        value = _number(check.get("value")) if check["id"] != "OBSERVATIONS" else str(len(check["value"]))
        expected = _cell(str(check.get("limit", check.get("expected", ""))))
        lines.append(
            f"| `{check['id']}` | {value} | {expected} | {check['status']} | {_cell(check.get('detail', ''))} |"
        )
    lines.extend(
        [
            "",
            f"Controles obligatoires absents : {_cell(run.evidence.get('missing', []))}",
            f"Controles non conclusifs : {_cell(run.evidence.get('unresolved', []))}",
            "",
            "## Owner review",
            "",
            f"- Validateur : **{validator['name']}**, {validator['role']}",
            f"- Mode : `{validation['mode']}`",
            f"- Independence : `{validation['independence']}`",
            f"- Decision : `{validation['decision']}`",
            f"- Date : `{validation.get('date') or 'a renseigner'}`",
            f"- Commentaires : {_cell(validation.get('comments') or 'a renseigner')}",
            "",
        ]
    )
    if validation["mode"] == "self_review":
        lines.extend(
            [
                "> Cette revue est une auto-revue : l'auteur et le validateur sont la meme personne. "
                "Elle formalise une decision engineering mais ne constitue pas une revue independante.",
                "",
            ]
        )
    lines.extend(
        [
            "Checklist de validation :",
            "",
            "- [ ] Geometrie, maillage, orientations et conditions aux limites relus.",
            "- [ ] Unites, signes et points d'extraction verifies.",
            "- [ ] Deformees QF_solver/reference comparees visuellement.",
            "- [ ] Courbes de convergence et grandeurs energie/deplacement/contrainte relues.",
            "- [ ] Ecarts hors tolerance traites dans le registre d'anomalies.",
            f"- [{'x' if validation['decision'] != 'pending' and validation.get('date') else ' '}] "
            "Decision, date et commentaires renseignes dans `study.json`.",
            "",
            "## Fichiers de preuve",
            "",
            "| Role | Fichier | SHA-256 |",
            "| --- | --- | --- |",
        ]
    )
    for item in run.artifacts:
        lines.append(f"| {item['role']} | [{item['path']}]({item['path']}) | `{item['sha256']}` |")
    return "\n".join(lines) + "\n"


def _append_deformations(lines: list[str], run: VnvStudyRun) -> None:
    by_level: dict[str, dict[tuple[str, str], str]] = {}
    for item in run.artifacts:
        if item["artifact_key"] in {"deformation_png", "deformation_vtu"}:
            by_level.setdefault(item["level"], {})[(item["producer_role"], item["artifact_key"])] = item["path"]
    if not by_level:
        lines.append("Aucun artefact graphique n'a ete fourni.")
        return
    for level in run.study.levels:
        files = by_level.get(level.identifier, {})
        qf_png = files.get(("qf", "deformation_png"))
        ref_png = files.get(("reference", "deformation_png"))
        qf_vtu = files.get(("qf", "deformation_vtu"))
        ref_vtu = files.get(("reference", "deformation_vtu"))
        if not any((qf_png, ref_png, qf_vtu, ref_vtu)):
            continue
        lines.extend([f"### {level.identifier} - h = {level.characteristic_size:.6e}", ""])
        metadata: dict[str, Any] = next(
            (item.get("visualization", {}) for item in run.artifacts if item["level"] == level.identifier), {}
        )
        if metadata:
            lines.append(
                f"Amplification : `{metadata['deformation_scale']:.6g}`; champ : `{metadata['field']}`; "
                f"vue : `{metadata['view']}`."
            )
            lines.append("")
        if qf_png or ref_png:
            lines.extend(["| QF_solver | Reference |", "| --- | --- |"])
            lines.append(f"| {_image(qf_png, 'Deformee QF_solver')} | {_image(ref_png, 'Deformee reference')} |")
        links = []
        if qf_vtu:
            links.append(f"[VTU QF_solver]({qf_vtu})")
        if ref_vtu:
            links.append(f"[VTU reference]({ref_vtu})")
        if links:
            lines.extend(["", " - ".join(links)])
        lines.append("")


def _plot_convergence(rows: list[dict[str, Any]], output: Path) -> Path | None:
    if not rows:
        return None
    figure, axis = plt.subplots(figsize=(8.4, 5.2))
    plotted = False
    for row in rows:
        if row.get("order_reason") == "unverified_observations":
            continue
        series = row["series"]
        sizes = [item["h"] for item in series]
        errors = [item["error"] if item["error"] else float("nan") for item in series]
        if any(value > 0 for value in errors):
            axis.loglog(sizes, errors, marker="o", linewidth=1.5, label=str(row["quantity"]))
            plotted = True
    if not plotted:
        plt.close(figure)
        return None
    axis.invert_xaxis()
    axis.set_xlabel("Taille caracteristique h")
    axis.set_ylabel("Erreur par rapport a la reference")
    axis.set_title("Convergence en h")
    axis.grid(True, which="both", linewidth=0.6, color="#d5dadd")
    axis.legend()
    figure.tight_layout()
    figure.savefig(output, dpi=180, bbox_inches="tight")
    plt.close(figure)
    return output


def _image(path: str | None, label: str) -> str:
    return f"![{label}]({path})" if path else "Non fourni"


def _cell(value: Any) -> str:
    return str(value).replace("|", "\\|").replace("\n", " ")


def _number(value: Any) -> str:
    if isinstance(value, (float, int)):
        return f"{float(value):.6e}"
    return _cell(value if value is not None else "-")
