"""Supervised post-processing or arithmetic replay with no solver import on the replay path."""

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
sys.path.insert(1, str(Path(__file__).parent.parent / "l02_b1"))
import crosscheck
import post
from crossed import compare
from diagnostic import PLAN, REF, csvout, decomposition, inf, pool, state
from evidence import load, save, sha
from matrix_points import operator_check


def one(key, root, case, folder, job, output, live):
    output.mkdir()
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
    if key == "DAM":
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
    row["gaps"] = gap
    row["decisions"] = dict(
        route=route_ok,
        job=completed,
        mechanics=all(checks["mechanics"].values()) and checks["energy_reconstruction"],
        loads=checks["loads"] and audit["support_match"] and audit["load_relative_inf"] <= 1e-12,
        integration=checks["quadrature"],
        precision=checks["precision"],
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
        id=key,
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
    return tab, row


def run(data, history, output, live):
    assert not output.exists()
    output.mkdir(parents=True)
    if live:
        from evidence import verify_product

        save(output / "imports.json", verify_product(data))
    original = history / REF
    cases = {"DAM": load(history / "models" / REF / "checks.json")}
    paths = {"DAM": original}
    new = load(data / "manifest.json")
    for case in new["cases"]:
        k = case["id"]
        p = data / k
        if (
            (p / "api.json").is_file()
            and load(p / "api.json")["state"] == "RETURNED"
            and (p / "product.json").is_file()
        ):
            cases[k] = case
            paths[k] = p
    summary = []
    diag = {}
    for key, folder in paths.items():
        historic = key == "DAM"
        root = history if historic else data
        j = history / "jobs" / REF if historic else data.parent / "jobs" / key
        tab, detail = one(key, root, cases[key], folder, j, output / key, live)
        summary.append(tab)
        diag[key] = detail
        print(key, detail["decisions"], detail["phases"], flush=True)
    table, contrasts = compare(original, paths, output)
    at_fixed = load(data / "preflight.json")["predictions"]
    assert all(abs(table[k + "_DAM"]["Q"] - at_fixed[k]["Q"]) < 1e-9 for k in at_fixed)
    for k in contrasts:
        folder = output / k
        with np.load(output / "DAM/fields.npz") as before, np.load(folder / "fields.npz") as after:
            assert np.array_equal(before["corners"].shape, after["corners"].shape)
            assert inf(before["Qref_mean"] - after["Qref_mean"]) < 1e-12
    csvout(output / "states.csv", summary)
    csvout(
        output / "projections.csv",
        [
            dict(
                field=key,
                kind=row["kind"],
                Q=row["Q"],
                cell_mean=row["cell_mean"],
                between=row["between"],
                within=row["within"],
                phase=name,
                **proj,
            )
            for key, row in table.items()
            for name, proj in row["phases"].items()
        ],
    )
    csvout(
        output / "rotation_terms.csv",
        [dict(field=key, term=name, **term) for key, row in table.items() for name, term in row["terms"].items()],
    )
    reference = load(history / PLAN["witness"] / "metrics.json")
    save(
        output / "summary.json",
        dict(
            states=summary,
            details=diag,
            effects=contrasts,
            blas=pool(),
            archived_MITC4=reference["errors"],
            archived_MITC4_sha256=sha(history / PLAN["witness"] / "metrics.json"),
            source_manifest=sha(data / "manifest.json"),
        ),
    )
    from maps import plot

    plot(output, summary)


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:4]), live=sys.argv[4:] == ["--wheel-points"])
