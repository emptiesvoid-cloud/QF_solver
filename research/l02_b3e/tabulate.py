"""Join the native results, unchanged historical references and local checks without smoothing."""

import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from bench import H, TAGS, C, load, save, common


def csvread(p):
    with p.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def write(p, rows):
    cols = list(dict.fromkeys(k for row in rows for k in row))
    with p.open("x", encoding="utf8", newline="") as f:
        out = csv.DictWriter(f, fieldnames=cols, lineterminator="\n")
        out.writeheader()
        out.writerows(rows)


def state(tag, kind, folder, case):
    historical = kind == "MIXTE"
    src, key, prior, job = common.origin(tag)
    measured = load(folder / ("metrics.json" if historical else "measurement.json"))
    diag = load(folder / "diagnostic.json") if historical else measured["diag"]
    reg = load(folder / "regional.json")
    err = measured["errors"]
    vals = measured["integrations"]["12"]
    en = vals["energies"]
    first = reg["zones"]["A1"]["band"]
    band = reg["zones"]["B2"]
    width = {name + "_" + k: v for name, box in reg["widths"].items() for k, v in box.items()}
    row = dict(
        tag=tag,
        family=kind,
        center_m=measured["diagnostics"]["center"] if historical else measured["center"],
        **{"err_" + k: err[k] for k in ("center", "w", "rot", "M", "Q", "work")},
        **en,
        err_Us=abs(en["Us"] / C["Us"] - 1),
        err_Ub=abs(en["Ub"] / C["Ub"] - 1),
        Q2=diag["E"],
        Q_inside25=band["interior"]["relative"],
        Q_inside50=reg["zones"]["B4"]["interior"]["relative"],
        Q_core=band["core"]["relative"],
        Q_ring1=first["relative"],
        E_ring1=first["E"],
        share_ring1=first["share"],
        Q_band25=band["band"]["relative"],
        E_band25=band["band"]["E"],
        share_band25=band["band"]["share"],
        Q_corners25=band["corners"]["relative"],
        Q_sides25=band["sides"]["relative"],
        **width,
        **{
            k: diag[k]
            for k in (
                "element_mean",
                "cell_mean",
                "between",
                "within",
                "parallel",
                "perp",
                "p_rms",
                "r_rms",
                "corner_rms",
                "internal_rms",
                "delta_rms",
                "station",
                "fd",
                "fn",
                "operator_identity",
            )
        },
        **{k + "_" + s: v for k, t in diag["phases"].items() for s, v in t.items()},
        retained_pair_x=diag["groups"]["x"]["retained"],
        retained_pair_y=diag["groups"]["y"]["retained"],
        quadrature_gap=measured["agreement"]["maximum"],
        regions_gap=reg["max_gap"],
    )
    if kind == "I":
        return row
    if historical:
        api = load(prior / "review.json")["metrics"]
        meta = dict(
            status=api["api"],
            policy=api["policy"],
            native_L2=api["native_l2"],
            assembly_s=api["assembly_s"],
            linear_s=api["solve_s"],
            api_s=api["api_s"],
            job_s=api["job_s"],
            commit=api["peak_commit"],
            rss=api["peak_sampled_rss"],
            energy_reconstruction=api["energy_gap"],
        )
    else:
        jr = load(H / "jobs" / ("T-" + tag) / "receipt.json")
        meta = dict(
            status=case["native_status"],
            policy=case["policy"],
            native_L2=case["native_relative"],
            assembly_s=case["assembly_s"],
            linear_s=case["linear_s"],
            api_s=case["api_s"],
            job_s=jr["elapsed_seconds"],
            commit=jr["peak_job_commit_bytes"],
            rss=jr["peak_sampled_rss_bytes"],
            energy_reconstruction=case["energy_reconstruction"],
        )
    bal = case[kind]
    row.update(meta)
    row.update({k: v for k, v in bal.items() if not isinstance(v, list)})
    row.update({"reaction_" + n: v for n, v in zip(("Fx", "Fy", "Fz", "Mx", "My", "Mz"), bal["reactions"])})
    row["mechanical_balance"] = all(
        row[k] <= 1e-8 for k in ("residual", "force", "moment", "identity", "energy_reconstruction")
    )
    for name, val in dict(center=0.01, w=0.01, M=0.05, Q=0.10, work=0.02).items():
        row["pass_" + name] = row["err_" + name] <= val
    row["pass_total_work"] = row["total_error"] <= 0.02
    return row


def main(src, checks, out):
    out.mkdir()
    tables = {
        key: []
        for key in [
            "GLOBAL_RESULTS",
            "INTERPOLATION_ERRORS",
            "REGIONAL_METRICS",
            "ERROR_DECOMPOSITION",
            "ROTATIONS_AND_CONDENSATION",
            "CONSISTENCY_RESIDUALS",
            "ASSEMBLY_CHECKS",
            "TRACE_EFFECT",
            "CHANNELS",
            "READBACK",
            "PROFILES",
            "ROTATION_CHANGES",
            "SIGNED_TERMS",
            "SUPPORT_ACTIONS",
        ]
    }
    for tag in TAGS:
        d = src / tag
        obs = load(d / "summary.json")
        assembly = load(H / "imposed01" / tag / "assembly.json")
        tables["ASSEMBLY_CHECKS"].append(
            dict(
                tag=tag,
                **assembly,
                **{
                    k: obs[k]
                    for k in ("action_absolute", "action_over_load", "action_scaled", "k_identical", "f_identical")
                },
            )
        )
        tables["CONSISTENCY_RESIDUALS"] += [
            dict(tag=tag, **r) for r in load(H / "imposed01" / tag / "consistency.json")
        ]
        for kind, folder in (("I", H / "imposed01" / tag), ("MIXTE", H / "history" / tag), ("TRACE", d)):
            row = state(tag, kind, folder, obs)
            tables["INTERPOLATION_ERRORS" if kind == "I" else "GLOBAL_RESULTS"].append(row)
            for name, fn in [
                ("REGIONAL_METRICS", "regions"),
                ("ROTATIONS_AND_CONDENSATION", "rotation_zones"),
                ("PROFILES", "distance"),
                ("SIGNED_TERMS", "term_zones"),
            ]:
                tables[name] += [dict(tag=tag, family=kind, **r) for r in csvread(folder / (fn + ".csv"))]
        for pair in ("I_MIXTE", "I_TRACE", "MIXTE_TRACE"):
            rows = load((H / "imposed01" / tag if pair == "I_MIXTE" else d) / (pair + ".json"))
            tables["ERROR_DECOMPOSITION"] += rows
        pairs = {r["zone"]: r for r in rows}
        b = pairs["band25"]
        inside = pairs["inside25"]
        gain = b["start2"] - b["final2"]
        change = inside["final2"] - inside["start2"]
        channel = load(d / "channels.json")
        tables["CHANNELS"] += channel["rows"]
        tables["ROTATION_CHANGES"] += [dict(tag=tag, **r) for r in load(d / "spatial.json")]
        tables["TRACE_EFFECT"].append(
            dict(
                tag=tag,
                gain_global=pairs["plate"]["gain_norm"],
                gain_bord=b["gain_squared"],
                delta_relative=pairs["plate"]["increment"],
                delta_L2=pairs["plate"]["increment2"] ** 0.5,
                band_reduction=gain,
                interior_increase=change,
                transfer=max(change, 0) / gain if gain > 0 else None,
                **{k: v for k, v in obs.items() if not isinstance(v, (dict, list)) and k != "tag"},
                **obs["structure"],
                **channel["identity"],
            )
        )
        ca = load(checks / (tag + ".json"))
        tables["READBACK"].append(
            dict(
                tag=tag,
                B1=ca["B1"],
                max_closure=ca["max_closure"],
                **ca["gaps"],
                fma_exact=ca["dyadic_equals_fma"],
                **load(H / "imposed01" / tag / "probe.json"),
            )
        )
        p = common.read(H / "campaign" / tag / "primary.npz")
        a = common.read(d / "actions.npz")
        for i, pt in enumerate(p["xyz"]):
            if pt[0] not in (0.0, 1.0) and pt[1] not in (0.0, 0.8):
                continue
            for j in (2, 3, 4):
                k = p["dofs"][i, j]
                tables["SUPPORT_ACTIONS"].append(
                    dict(
                        tag=tag,
                        node=i,
                        x=pt[0],
                        y=pt[1],
                        dof=("UZ", "RX", "RY")[j - 2],
                        extra=p["offset"][k] != 0,
                        offset=p["offset"][k],
                        value=p["u"][k],
                        reaction=a["reaction"][k],
                        exact=a["exact_action"][k],
                        work=p["u"][k] * a["reaction"][k],
                    )
                )
    for key, rows in tables.items():
        write(out / (key + ".csv"), rows)
    save(
        out / "summary.json",
        {
            k: tables[k]
            for k in ("GLOBAL_RESULTS", "INTERPOLATION_ERRORS", "TRACE_EFFECT", "READBACK", "ASSEMBLY_CHECKS")
        },
    )
    print({k: len(v) for k, v in tables.items()})


if __name__ == "__main__":
    main(*(H / p for p in sys.argv[1:]))
