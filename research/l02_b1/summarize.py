"""Post-only aggregate, comparison with a separately authored audit, and figures."""

import csv
import math
from pathlib import Path
import sys
import numpy as np
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.ticker import FixedLocator, FuncFormatter, NullFormatter

sys.path.insert(0, str(Path(__file__).resolve().parent))
from evidence import load, save, rel, sha

HERE = Path(__file__).resolve().parent

FIELDS = ("center", "w", "work", "M", "Q", "rot", "Ub", "Us")
LABELS = dict(
    center="Flèche centrale",
    w="Déplacement w",
    work="Travail des charges",
    M="Moments M",
    Q="Cisaillement Q",
    rot="Rotations",
    Ub="Énergie de flexion",
    Us="Énergie de cisaillement",
)
FAMILIES = ("MITC3", "MITC4")
COLORS = {"MITC3": "#993d18", "MITC4": "#005f72"}
MARKERS = {2: "o", 20: "s", 200: "^"}
DASH = {2: "-", 20: "--", 200: ":"}


def opt(p):
    return load(p) if p.is_file() else {}


def csv_out(path, rows):
    headers = list(dict.fromkeys(k for row in rows for k in row))
    with path.open("x", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=headers, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def review(case, x, other):
    name = case["id"]
    row = dict(id=name, status=other.get("status", "MISSING"))
    if not x or row["status"] != "CHECKED":
        return row
    ratios = x["algebra"]["ratios"]
    q = x["integrations"]["12"]
    y = other["fields"]
    row.update(
        support_match=other["support_match"],
        load_independent_inf=other["load_relative_inf"],
        reaction_gap=other["reaction_relative"],
        rz_fixed=other["rz_fixed_count"],
        residual_abs_delta=abs(ratios["residual"] - other["free_residual_relative"]),
        force_abs_delta=abs(ratios["force"] - other["force_balance_relative"]),
        moment_abs_delta=abs(ratios["moment"] - other["moment_balance_relative"]),
        work_relative_delta=rel(x["algebra"]["work"] - other["work"], other["work"]),
        energy_relative_delta=rel(q["energy_total"] - y["total_energy"], y["total_energy"]),
    )
    for key in ("w", "rot", "N", "M", "Q"):
        if key in q["relative"] and q["relative"][key] is not None and y["relative_L2"][key] is not None:
            row[key + "_error_abs_delta"] = abs(q["relative"][key] - y["relative_L2"][key])
        if key in q["absolute"]:
            row[key + "_abs_norm_delta"] = abs(q["absolute"][key] - y["absolute_L2"][key])
    for key, val in zip(("Um", "Ub", "Us", "Ud"), y["energies"]):
        row[key + "_gap_over_total"] = rel(q["energies"][key] - val, y["total_energy"])
    if case["kind"] == "plate":
        row["center_error_abs_delta"] = abs(x["errors"]["center"] - other["center_relative"])
        row["work_error_abs_delta"] = abs(x["errors"]["work"] - other["work_relative"])
    else:
        row["patch_u_error_abs_delta"] = abs(x["errors"]["displacement"] - other["patch_u_relative"])
        row["patch_rz_error_abs_delta"] = abs(x["errors"]["RZ"] - other["patch_rz_relative"])
        row["exact_patch_energy_delta"] = abs(x["exact"]["U"] - other["patch_exact_energy"])
    return row


def flatten(root, c, metrics):
    name = c["id"]
    folder = root / name
    native = opt(root / "jobs" / name / "receipt.json")
    post = opt(root / "jobs" / ("post-" + name) / "receipt.json")
    api = opt(folder / "api.json")
    receipt = opt(folder / "receipt.json")
    product = opt(folder / "product.json")
    solver = product.get("solver", {})
    timing = solver.get("execution", {})
    correction = solver.get("mitc4_lot07_free_residual", {})
    attempts = int((folder / "started.json").is_file())
    row = {
        k: c[k]
        for k in (
            "id",
            "family",
            "kind",
            "level",
            "t",
            "nx",
            "ny",
            "distorted",
            "total",
            "fixed",
            "free",
            "route",
            "scope",
            "model_sha256",
            "loaded_sha256",
        )
    }
    row.update(
        nodes=c["geometry"]["nodes"],
        elements=c["geometry"]["elements"],
        condensed=c["geometry"]["internal_condensed"],
        attempts=attempts,
        state=api.get("state", "INTERRUPTED" if attempts else "NOT_EXECUTED"),
        api_status=api.get("status"),
        policy=product.get("qualification", {}).get("run_verdict"),
        method=timing.get("used_method"),
        backend=timing.get("backend_used"),
        fallback=timing.get("fallback_used"),
        guard=timing.get("residual_failure_tolerance"),
        lot07_eligible=c["lot07_eligible"],
        corrections=correction.get("corrections"),
        native_s=api.get("elapsed_s"),
        native_job_s=native.get("elapsed_seconds"),
        assembly_s=timing.get("assembly_seconds"),
        linear_s=timing.get("linear_solve_seconds"),
        native_relative_l2=solver.get("relative_residual_norm"),
        native_direct_refinements=solver.get("direct_refinement_iterations"),
        spd=solver.get("selection", {}).get("matrix_contract", {}).get("positive_definite_evidence"),
        recommendation=solver.get("selection", {}).get("recommended_method"),
        post_job_s=post.get("elapsed_seconds"),
        peak_commit_bytes=max(j.get("peak_job_commit_bytes", 0) for j in (native, post)),
        peak_rss_bytes=max(j.get("peak_sampled_rss_bytes", 0) for j in (native, post)),
        junit=receipt.get("native_junit_ok"),
        loads_max=max(c["loads"].values()),
    )
    if metrics:
        x = metrics
        a = x["algebra"]
        q = x["integrations"]["12"]
        d = x["diagnostics"]
        ch = x["checks"]
        row.update(
            mechanics=all(ch["mechanics"].values()),
            post_check=ch["quadrature"],
            operator_check=ch["energy_reconstruction"],
            energy_gap_operator=d["relative_energy_operator"],
            energy_gap_Q12=d["relative_energy_fine"],
            quadrature_gap=x["agreement"]["maximum"],
            raw_q8_q12_max=max((v for v in x["agreement"]["raw_relative"].values() if v is not None), default=None),
            center_value=d.get("center"),
            center_abs=d.get("absolute_center"),
            work_abs=d.get("absolute_work"),
            work_Nm=a["work"],
            energy_J=a["U"],
            energy_rel=d["relative_U"],
            post_s=x["post_seconds"],
            fixed_u_inf=a["fixed_u_inf"],
            native_reaction_gap=a["reaction_fixed_gap"],
            **a["ratios"],
        )
        row.update({"err_" + k: v for k, v in x["errors"].items()})
        row.update({"L2_abs_" + k: v for k, v in q["absolute"].items()})
        row.update({"goal_" + k: v for k, v in (ch["precision"] or {}).items()})
        row.update({"share_" + k: v for k, v in d["shares"].items()})
        for degree in ("operator", "12"):
            row.update({degree + "_" + k: v for k, v in x["integrations"][degree]["energies"].items()})
        for key in ("M", "N", "Q"):
            data = x["native_samples"][key]
            if isinstance(data, dict):
                row.update({key + "_" + k: v for k, v in data.items()})
            else:
                row[key + "_native"] = data
        faces = x["native_samples"]["faces"]
        if isinstance(faces, dict):
            for side, data in faces.items():
                row[side + "_stress_native_independent"] = data["relative"]
                row[side + "_stress_oracle"] = data["to_oracle"]
        smoothing = x["native_samples"]["nodal_smoothing"]
        if isinstance(smoothing, dict):
            for k, fields in smoothing.items():
                row.update({"nodal_" + k + "_" + field: v for field, v in fields.items()})
    return row


def comparisons(rows):
    by_id = {x["id"]: x for x in rows}
    pairs = []
    dist = []
    for fam in FAMILIES:
        for t in (2, 20, 200):
            for i in (1, 2):
                a, b = [by_id[f"{fam}-T{t}-N{n}"] for n in (i, i + 1)]
                row = dict(family=fam, mm=t, coarse=a["id"], fine=b["id"])
                for key in FIELDS:
                    e, f = a.get("err_" + key), b.get("err_" + key)
                    row["p_" + key] = math.log2(e / f) if e and f and e > 0 and f > 0 else None
                    row["increase_" + key] = f > e if e is not None and f is not None else None
                pairs.append(row)
        a, b = [by_id[f"{fam}-T20-{level}"] for level in ("N2", "D")]
        for key in FIELDS:
            e, f = a.get("err_" + key), b.get("err_" + key)
            dist.append(
                dict(family=fam, field=key, regular=e, distorted=f, ratio=rel(f, e) if e and f is not None else None)
            )
    return pairs, dist


def legend_handles():
    return [Line2D([], [], c=COLORS[f], lw=2.4, label=f) for f in FAMILIES] + [
        Line2D([], [], c="#394c61", marker=MARKERS[t], ls=DASH[t], label=f"{t} mm") for t in MARKERS
    ]


def figure_style():
    plt.rcParams.update(
        {
            "figure.facecolor": "#f8fafc",
            "axes.facecolor": "white",
            "font.size": 10.2,
            "axes.spines.right": False,
            "axes.spines.top": False,
            "axes.edgecolor": "#aec0cd",
            "text.color": "#152c40",
            "axes.titleweight": "bold",
            "axes.titlelocation": "left",
            "axes.labelcolor": "#243a50",
            "xtick.color": "#3e5365",
            "ytick.color": "#3e5365",
            "axes.grid": True,
            "grid.color": "#e0e8ef",
            "grid.linewidth": 0.75,
            "axes.axisbelow": True,
            "axes.formatter.use_locale": False,
            "savefig.dpi": 165,
            "font.family": "DejaVu Sans",
        }
    )


def plot_errors(rows, output, dof, limits):
    fig, axes = plt.subplots(2, 3, figsize=(14, 8))
    fig.subplots_adjust(left=0.075, bottom=0.115, right=0.97, top=0.81, hspace=0.48, wspace=0.31)
    names = {"total": "DDL totaux", "free": "DDL libres"}
    fig.text(0.055, 0.939, "Plaques régulières    /    " + names[dof], fontsize=19, weight="bold")
    fig.text(
        0.055,
        0.894,
        "Erreur relative en % sur deux axes logarithmiques. Les marques grises indiquent les objectifs au seul niveau N3.",
        fontsize=11,
    )
    fig.legend(handles=legend_handles(), loc="upper right", bbox_to_anchor=(0.975, 0.983), ncol=5, frameon=False)
    ticks = sorted({x[dof] for x in rows if x["kind"] == "plate"})
    for ax, key in zip(axes.flat, FIELDS[:6]):
        for fam in FAMILIES:
            for t in MARKERS:
                data = sorted(
                    (
                        x
                        for x in rows
                        if x["family"] == fam and x["kind"] == "plate" and not x["distorted"] and x["t"] == t / 1000
                    ),
                    key=lambda x: x["level"],
                )
                ax.loglog(
                    [x[dof] for x in data],
                    [100 * x["err_" + key] if x.get("err_" + key) else np.nan for x in data],
                    marker=MARKERS[t],
                    ls=DASH[t],
                    color=COLORS[fam],
                    lw=1.9,
                    markersize=6,
                    markerfacecolor="white" if fam == "MITC4" else COLORS[fam],
                )
        if key in limits:
            ax.scatter([ticks[-1]], [100 * limits[key]], marker="_", s=440, lw=2.6, c="#52677a", zorder=1)
        ax.set_title(LABELS[key], pad=9)
        ax.set_xlim(0.79 * ticks[0], 1.28 * ticks[-1])
        ax.xaxis.set_major_locator(FixedLocator(ticks))
        ax.xaxis.set_major_formatter(FuncFormatter(lambda x, _: f"{x:,.0f}".replace(",", " ")))
        ax.xaxis.set_minor_formatter(NullFormatter())
        ax.yaxis.set_major_formatter(FuncFormatter(lambda y, _: f"{y:g}"))
        ax.set_xlabel(names[dof])
        ax.set_ylabel("Erreur (%)")
    fig.text(
        0.055,
        0.027,
        "L02-B1   •   Q12, champs reconstruits depuis les déplacements natifs   •   Deux transitions observées par série",
        fontsize=9,
    )
    fig.savefig(output / ("errors-" + dof + ".png"))
    plt.close(fig)


def plot_sensitivity(rows, dist, output):
    fig, axes = plt.subplots(1, 2, figsize=(13.6, 5.3))
    fig.subplots_adjust(left=0.072, bottom=0.23, right=0.965, top=0.765, wspace=0.30)
    fig.text(0.05, 0.918, "Cisaillement et distorsion plane", fontsize=18, weight="bold")
    fig.legend(handles=legend_handles()[:2], ncol=2, frameon=False, loc="upper right", bbox_to_anchor=(0.975, 0.967))
    ax = axes[0]
    for j, fam in enumerate(FAMILIES):
        data = sorted(
            (x for x in rows if x["family"] == fam and x["kind"] == "plate" and not x["distorted"]),
            key=lambda x: (x["t"], x["level"]),
        )
        ax.scatter(
            np.arange(len(data)) + (j - 0.5) * 0.15,
            [100 * x.get("share_Us", np.nan) for x in data],
            s=35,
            color=COLORS[fam],
            marker=("o", "s")[j],
        )
    for j, t in enumerate((2, 20, 200)):
        from oracle import constants

        exact = 100 * constants(t / 1000)["shear_share"]
        ax.hlines(exact, 3 * j - 0.35, 3 * j + 2.35, color="#42515c", lw=1.6, ls="--")
    ax.set_yscale("log")
    ax.set_xticks(range(9), [f"N{n}\n{t} mm" if n == 2 else f"N{n}" for t in (2, 20, 200) for n in (1, 2, 3)])
    ax.set_ylabel("Us / U intégrée (%)")
    ax.set_title("Part de cisaillement   ·   plaques régulières", pad=12)
    ax = axes[1]
    ax.axhline(1.0, color="#42515c", ls="--")
    for j, fam in enumerate(FAMILIES):
        series = [v for v in dist if v["family"] == fam and v["field"] in FIELDS[:6]]
        ax.scatter(
            np.arange(len(series)) + (j - 0.5) * 0.18,
            [s["ratio"] or np.nan for s in series],
            marker=("o", "s")[j],
            s=45,
            color=COLORS[fam],
        )
    ax.set_yscale("log")
    ax.set_xticks(range(6), ["Centre", "w", "Travail", "M", "Q", "Rot."])
    ax.set_title("Sensibilité   ·   20 mm, N2", pad=12)
    ax.set_ylabel("Erreur distordue / erreur régulière")
    fig.text(
        0.05,
        0.038,
        "Les tirets indiquent la part analytique à gauche et le rapport unité à droite. Les ordonnées sont logarithmiques.",
        fontsize=9.8,
    )
    fig.savefig(output / "sensitivity.png")
    plt.close(fig)


def main(root, out):
    manifest = load(root / "manifest.json")
    audit = load(root / "crosscheck.json")
    allrows = []
    review_rows = []
    for c in manifest["cases"]:
        metrics = opt(root / c["id"] / "metrics.json")
        allrows.append(flatten(root, c, metrics))
        review_rows.append(review(c, metrics, audit["cases"].get(c["id"], {})))
    order, dist = comparisons(allrows)
    checks = load(root / "micro.json")["summary"]
    cases = [x for x in allrows if x["state"] == "RETURNED"]
    counts = dict(
        cells=len(allrows),
        attempts=sum(x["attempts"] for x in allrows),
        returned=len(cases),
        refused_or_error=sum(x["state"] == "REFUSED_OR_ERROR" for x in allrows),
        not_executed=sum(x["state"] == "NOT_EXECUTED" for x in allrows),
        reviewed=sum(x["status"] == "CHECKED" for x in review_rows),
    )
    resources = [load(p) for p in sorted((root / "jobs").glob("*/receipt.json"))]
    from tables import publish

    publish(out, allrows, order, dist, review_rows, resources)
    for name, data in (
        ("cells", allrows),
        ("orders", order),
        ("distortion", dist),
        ("review", review_rows),
        ("jobs_before_summary", resources),
    ):
        csv_out(out / (name + ".csv"), data)
    save(
        out / "results.json",
        dict(
            cells=allrows,
            orders=order,
            sensitivity=dist,
            review=review_rows,
            counts=counts,
            micro=checks,
            manifest=sha(root / "manifest.json"),
            crosscheck=sha(root / "crosscheck.json"),
        ),
    )
    figure_style()
    limits = load(HERE / "contract.json")["limits"]["n3"]
    for axis in ("free", "total"):
        plot_errors(allrows, out, axis, limits)
    plot_sensitivity(allrows, dist, out)
    print(counts)


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
