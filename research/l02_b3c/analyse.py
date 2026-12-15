"""Supervised post-processing or arithmetic replay with no solver import on the replay path."""

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
sys.path.insert(1, str(Path(__file__).parent.parent / "l02_b1"))
import crosscheck
import diagnostic as dg
import post
from diagnostic import PLAN, REF, csvout, decomposition, inf, pool, state
from evidence import load, save, sha
from matrix_points import operator_check


def one(key, root, case, folder, job, output, live):
    output.mkdir(parents=True)
    dg.configure(case["nx"])
    x, c, u = state(folder)
    row, F, _ = decomposition(x, c, u, key, key, output)
    results = post.process(root, case, folder, output)
    audit = crosscheck.audit_case(folder, case)
    save(output / "crosscheck.json", audit)
    gap = {k: abs(audit["fields"]["relative_L2"][k] - results["errors"][k]) for k in ("w", "rot", "M", "Q")}
    gap.update(
        Q_edges=abs(row["Q"] - results["errors"]["Q"]),
        center=abs(audit["center_relative"] - results["errors"]["center"]),
        work=abs(audit["work_relative"] - results["errors"]["work"]),
    )
    if (folder / "metrics.json").is_file():
        history = load(folder / "metrics.json")
        gap.update(
            {
                "B1_" + k: abs(results["errors"][k] - history["errors"][k])
                for k in ("w", "rot", "M", "Q", "center", "work")
            }
        )
    with np.load(output / "recovered.npz") as prev:
        ri = np.c_[-F.internal[:, 1], F.internal[:, 0]]
        gap["internal"] = np.linalg.norm(prev["internal_rotation"] - ri) / np.linalg.norm(ri)
    residual = results["algebra"]
    checks = results["checks"]
    api = load(folder / "api.json")
    product = load(folder / "product.json")
    ex = product["solver"]["execution"]
    jr = load(job / "receipt.json")
    route_ok = bool(
        api["status"] == "PASS"
        and ex["used_method"] == "direct"
        and ex["backend_used"] == "scipy"
        and not ex["fallback_used"]
        and ex["residual_failure_tolerance"] == 1e-7
        and not product["qualification"]["blocking_errors"]
    )
    completed = bool(jr["exit_code"] == 0 and jr["active_processes_after"] == 0)
    tabid = key + str(case["nx"])
    row["id"] = tabid
    row["gaps"] = gap
    row["decisions"] = dict(
        route=route_ok,
        job=completed,
        mechanics=all(checks["mechanics"].values()) and checks["energy_reconstruction"],
        loads=checks["loads"] and audit["support_match"] and audit["load_relative_inf"] <= 1e-12,
        integration=checks["quadrature"],
        precision={k: results["errors"][k] <= v for k, v in PLAN["criteria"].items()},
        reproduction=max(gap.values()) <= 1e-9,
        closure=row["closure_ok"],
        cell_identity=row["operator_identity"] < 1e-9,
    )
    if live:
        row["operator"] = op = operator_check(x, c, u, F, folder, output)
        op["Us_relative"] = abs(op["Us"] / row["Us"] - 1)
        row["decisions"]["operator"] = (
            max(op[k] for k in ("stiffness_vs_edges", "native_vs_edges", "native_vs_stiffness", "Us_relative")) <= 1e-8
        )
    save(output / "diagnostic.json", row)
    primary = dict(np.load(folder / "primary.npz"))
    rx = primary["reactions"][primary["dofs"]]
    csvout(
        output / "nodal.csv",
        [
            dict(
                node=i,
                x=pt[0],
                y=pt[1],
                w=u[i, 2],
                RX=u[i, 3],
                RY=u[i, 4],
                load_Z=primary["f"][primary["dofs"][i, 2]],
                **dict(zip(["Fx", "Fy", "Fz", "Mx", "My", "Mz"], rx[i])),
            )
            for i, pt in enumerate(x)
        ],
    )
    tab = dict(
        id=tabid,
        api=api["status"],
        policy=product["qualification"]["run_verdict"],
        backend=ex["backend_used"],
        assembly_s=ex["assembly_seconds"],
        solve_s=ex["linear_solve_seconds"],
        api_s=api["elapsed_s"],
        job_s=jr["elapsed_seconds"],
        peak_commit=jr["peak_job_commit_bytes"],
        peak_sampled_rss=jr["peak_sampled_rss_bytes"],
        native_l2=product["solver"]["relative_residual_norm"],
        center_m=results["diagnostics"]["center"],
        work_J=residual["work"],
        reaction_z=residual["reactions"][2],
        reaction_Mx=residual["reactions"][3],
        reaction_My=residual["reactions"][4],
        **{("err_" + k): v for k, v in results["errors"].items()},
        **residual["ratios"],
        **results["integrations"]["12"]["energies"],
        energy_gap=results["diagnostics"]["relative_energy_operator"],
        Q8_Q12=results["agreement"]["maximum"],
        max_reproduction=max(gap.values()),
        max_closure=max(row["defects"].values()),
        **{
            k: row[k]
            for k in (
                "cell_mean",
                "between",
                "within",
                "parallel",
                "perp",
                "delta_rms",
                "corner_rms",
                "internal_rms",
                "r_rms",
                "p_rms",
            )
        },
        **{k: v["fraction"] for k, v in row["phases"].items()},
    )
    return tab, row, F


def run(tag, data, history, prior, out, mode):
    import regions
    import residuals
    import rotations

    key = tag[:-2]
    historic = tag.endswith("40")
    if historic:
        assert tag in PLAN["historical"]
        root, name, jobs = (history, REF, history / "jobs") if key == "DAM" else (prior, key, prior.parent / "jobs")
    else:
        assert tag in [c["id"] for c in PLAN["cases"]]
        root, name, jobs = data, tag, data.parent / "jobs"
    folder = root / name
    case = load(root / "models" / name / "checks.json")
    target = out / tag
    live = mode == "--wheel"

    if live:
        from evidence import verify_product

        product_check = verify_product(data)
    tab, diag, F = one(key, root, case, folder, jobs / name, target, live)
    if live:
        save(target / "imports.json", product_check)
    archive = None if live else data / ("phaseA" if historic else "phaseB") / tag
    residual = residuals.check(tag, folder, target, archive)
    print(tag, "residuals", residual["free"]["dyadic_relative"], flush=True)
    physical = regions.calculate(tag, F, target)
    internal = rotations.evaluate(tag, target, F)
    gaps = {}
    if historic:
        previous = prior / "results" / key
        ref = load(previous / "diagnostic.json")
        for field in (
            "Q",
            "E",
            "Us",
            "element_mean",
            "within",
            "between",
            "cell_mean",
            "parallel",
            "perp",
            "delta_rms",
            "r_rms",
            "p_rms",
        ):
            gaps[field] = abs(diag[field] - ref[field])
        for s in ("checker", "constant", "columns"):
            gaps[s] = abs(diag["phases"][s]["fraction"] - ref["phases"][s]["fraction"])
        with np.load(previous / "fields.npz") as a, np.load(target / "fields.npz") as b:
            gaps["previous_arrays"] = max(inf(a[k] - b[k]) for k in a.files)
        old = load(previous / "metrics.json")
        gaps["residual"] = abs(old["algebra"]["ratios"]["residual"] - tab["residual"])
        gaps["U"] = abs(old["algebra"]["U"] - load(target / "metrics.json")["algebra"]["U"])
        assert max(gaps.values()) <= 1e-9, gaps
    assert abs(residual["free"]["native_relative"] - tab["residual"]) < 1e-18
    assert abs(physical["plate"]["relative"] - diag["Q"]) < 1e-9
    for name in ("edge", "core", "interior"):
        loc = physical["zones"]["A1"]["band" if name == "edge" else name]
        assert abs(loc["relative"] - diag["zones"][name]["relative"]) < 1e-9
    row = dict(
        **tab,
        level=case["level"],
        station=internal["station"],
        max_regional_closure=physical["max_gap"],
        max_B3b_gap=max(gaps.values(), default=None),
        dyadic_free=residual["free"]["dyadic_relative"],
        matrix_gap=residual["blocks"]["matrix_gap"],
        Q12_gap=physical["max_quadrature_difference_over_total"],
    )
    for f in ("w50", "w80", "w90"):
        for k, v in physical["widths"][f].items():
            row[f + "_" + k] = v
    for name in ("A1", "A2", "A4", "B1", "B2", "B4", "B8", "B16"):
        for zone in ("band", "interior", "core", "sides", "corners"):
            for n in ("relative", "share", "rms"):
                row[name + "_" + zone + "_" + n] = physical["zones"][name][zone][n]
    ok = all(v for name, v in diag["decisions"].items() if name != "precision")
    save(
        target / "review.json",
        dict(
            id=tag,
            metrics=row,
            decisions=diag["decisions"],
            gaps=gaps,
            independent=ok,
            threads=pool(),
            global_calls=0,
            source_sha256=sha(folder / "primary.npz"),
        ),
    )
    print(tag, "readback", ok, row["err_Q"], row["max_regional_closure"], physical["widths"], flush=True)


if __name__ == "__main__":
    run(sys.argv[1], *map(Path, sys.argv[2:6]), sys.argv[6])
