"""Rebuild the C48 aggregate and localize the terminal Cauchy discrepancy offline."""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
import sys

import numpy as np

# Also work under python -I -B without registering a package in the solver.
sys.path.insert(0, str(Path(__file__).resolve().parent))
from archive import (
    CAPTURE,
    EVIDENCE,
    NAMES,
    PROJECT,
    STEPS,
    V6,
    arrays,
    crosswalk,
    geometry,
    midpoint_audit,
    previous_reports,
    read_step,
    require,
    same_bits,
    verify_files,
)
from reconstruction import YOUNG, binary64, p2_derivatives, push, rational_fields, recover_local, transpose

AXES = "xyz"


def maximum(a):
    return float(np.max(np.abs(a)))


def compare(value, ref, spec):
    delta = np.abs(np.asarray(value) - ref)
    limit = spec["atol"] + spec["rtol"] * np.abs(ref)
    ref_norm = np.linalg.norm(np.ravel(ref))
    relative = float(np.linalg.norm(delta.ravel()) / ref_norm) if ref_norm else None
    return dict(
        max_abs=float(delta.max()),
        count=int(delta.size),
        relative_L2=relative,
        outside=int((delta > limit).sum()),
        max_ratio=float(np.max(delta / limit)),
        verdict="FAIL" if np.any(delta > limit) else "PASS",
    )


def stress_stats(value, ref, limit):
    delta = value - ref
    bad = np.abs(delta) > limit
    return dict(
        components=int(delta.size),
        outside_components=int(bad.sum()),
        outside_points=int(bad.any(axis=(-2, -1)).sum()),
        max_abs_difference_Pa=maximum(delta),
        max_ratio=maximum(delta / limit),
        relative_L2=float(np.linalg.norm(delta) / np.linalg.norm(ref)),
        within_original_component_limits=not bad.any(),
    )


def weak_reduction(x, cells, points, data):
    """Reproduce the original serial reduction from exported tensors, not a solver residual.

    The historical reduction uses straight corner geometry for grad(N).
    The independent stress reconstruction instead uses all ten X nodes.
    """
    bary = np.column_stack((1.0 - points.sum(axis=1), points))
    partial = p2_derivatives(bary)
    loads = np.zeros_like(x)
    f, _, _, det, stress = (data[key] for key in NAMES)
    for e, ids in enumerate(cells):
        inv = np.linalg.inv((x[ids[1:4]] - x[ids[0]]).T)
        gl = np.vstack((-inv.sum(axis=0), inv))
        local = np.zeros((10, 3))
        for q, dn in enumerate(partial):
            first = det[e, q] * stress[e, q] @ np.linalg.inv(f[e, q]).T
            local += (first @ (dn @ gl).T).T * data["physical_weight_m3"][e, q]
        np.add.at(loads, ids, local)
    return loads


def reduce_step(k, data, receipt, journal, x, cells, clamp, external, points):
    load = external * (journal["p"] / 1.5)
    free = ~clamp
    if k == 471:
        residual = weak_reduction(x, cells, points, data) - load
        old = arrays(V6 / "c48_public_gauss_sites_v6.npz")
        origin = "reintegrated_from_sites"
    else:
        z = arrays(CAPTURE / f"imposed-state-{k:04d}.npz")
        residual = z["residual_N"]
        require(
            int(z["increment"]) == k
            and float(z["p"]) == journal["p"]
            and same_bits(z["u"], data["u"])
            and np.array_equal(z["free_dof_mask"], np.repeat(free[:, None], 3, axis=1))
            and np.array_equal(residual, z["f_internal_N"] - z["f_external_N"])
            and maximum(load - z["f_external_N"]) < 1e-12,
            f"saved vectors {k}",
        )
        old = arrays(EVIDENCE / f"c48-offterminal-luna-retry1/offterminal-step-{k:04d}.npz")
        origin = "saved_vector"
    norm = float(np.linalg.norm(residual[free]))
    tol = journal["tol_N"]
    require(np.isclose(np.linalg.norm(load[free]), journal["load_norm_N"], rtol=2e-14, atol=1e-15), "free load norm")
    summary = dict(
        step=k,
        p=journal["p"],
        sites=receipt["sites"],
        state_sha256=journal["sha256"],
        site_sha256=receipt["site_npz_sha256"],
        u_bitwise_equal=True,
        residual_source=origin,
        free_residual_l2_N=norm,
        historical_tolerance_N=tol,
        historical_threshold_ratio=norm / tol,
        historical_threshold_pass=norm <= tol,
        archive_residual_N=journal["residual_N"],
        external_resultant_N=load.sum(axis=0).tolist(),
        internal_resultant_N=(residual + load).sum(axis=0).tolist(),
        field_max_abs_delta_vs_v6={key: maximum(data[key] - old[key]) for key in NAMES},
    )
    if k != 471:
        prev = arrays(EVIDENCE / f"c48-offterminal-vectors-luna/offterminal-vectors-step-{k:04d}.npz")
        summary.update(
            delta_free_residual_l2_N_vs_v6=float(np.linalg.norm((residual - prev["residual_N"])[free])),
            external_max_abs_delta_N_vs_v6=maximum(load - prev["f_external_N"]),
        )
    return summary, old


def locations(delta, limit, x, cells, sites, rows, qidx):
    error = np.abs(delta)
    bad = error > limit
    hit = bad.any(axis=(-2, -1))
    ratio = error / limit
    group = np.floor(8 * x[cells[:, :4], 0].mean(axis=1)).astype(int)
    by_zone = []
    for z in range(8):
        mask = group == z
        by_zone.append(
            dict(
                x0_m=z / 8,
                x1_m=(z + 1) / 8,
                points=int(hit[mask].size),
                failed_sites=int(hit[mask].sum()),
                failed_entries=int(bad[mask].sum()),
                counts=bad[mask].sum(axis=(0, 1)).tolist(),
                maxima_Pa=error[mask].max(axis=(0, 1)).tolist(),
                max_abs_Pa=maximum(error[mask]),
                max_ratio=maximum(ratio[mask]),
            )
        )
    e, q, i, j = map(int, np.unravel_index(ratio.argmax(), ratio.shape))
    return dict(
        cells=int(hit.any(axis=1).sum()),
        sites=int(hit.sum()),
        entries=int(bad.sum()),
        distinct_upper_triangle=int(np.triu(bad).sum()),
        counts=bad.sum(axis=(0, 1)).tolist(),
        max_abs_Pa=error.max(axis=(0, 1)).tolist(),
        max_excess_Pa=np.maximum(error - limit, 0).max(axis=(0, 1)).tolist(),
        max_ratio=ratio.max(axis=(0, 1)).tolist(),
        failures_per_q=bad.sum(axis=(0, 2, 3)).tolist(),
        x_range_m=[float(sites[hit, 0].min()), float(sites[hit, 0].max())],
        axial_zones_by_cell_centroid=by_zone,
        worst=dict(
            cell=e,
            q=q,
            ij=AXES[i] + AXES[j],
            row=int(rows[e]),
            ref_q=int(qidx[e, q]),
            X_m=sites[e, q].tolist(),
            delta_Pa=float(delta[e, q, i, j]),
            limit_Pa=float(limit[e, q, i, j]),
            ratio=float(ratio[e, q, i, j]),
        ),
    )


def terminal(data, ref, prev, journal, mesh, contract, limits):
    x, cells, _, load, tip, areas, points, bary, xyz, weights = mesh
    sites = data["q_coordinates_m"]
    rows, qi = crosswalk(ref, sites)
    require(
        np.array_equal(ref["q_coordinates"], ref["C48_native_q_coordinates_m"])
        and np.array_equal(rows, prev["archive_row_for_cell"])
        and np.array_equal(qi, prev["archive_q_index_for_site"]),
        "v6 map disagreement",
    )
    mapped = (rows[:, None], qi)
    er, sr, jr, qr = (ref[k][mapped] for k in ("E_GL", "sigma", "det", "q_coordinates"))
    f, green, second, j, sigma = (data[key] for key in NAMES)
    u, w = ref["u"], data["physical_weight_m3"]
    lim = limits["cauchy_stress_Pa"]
    limit = lim["atol"] + lim["rtol"] * np.abs(sr)
    delta = sigma - sr
    bad = np.abs(delta) > limit
    energy = float(0.5 * np.einsum("eqij,eqij,eq->", green, second, w))
    eref = journal["energy_J"]
    current = np.cross(x + u, load).sum(axis=0)
    initial = np.cross(x, load).sum(axis=0)
    checks = {
        "coordinates_m": compare(sites, qr, limits["coordinate_m"]),
        "green_lagrange": compare(green, er, limits["green_lagrange"]),
        "det_F": compare(j, jr, limits["det_F"]),
        "cauchy_Pa": compare(sigma, sr, lim),
        "energy_J": compare(energy, eref, limits["energy_J"]),
        "nodal_load_N": compare(load, ref["external"], limits["external_nodal_force_N"]),
        "resultant_N": compare(load.sum(axis=0), journal["external_resultant_N"], limits["resultant_N"]),
        "initial_moment_Nm": compare(
            initial, contract["model"]["load"]["reference_moment_about_origin_at_p_1_5_Nm"], limits["moment_Nm"]
        ),
        "current_moment_Nm": compare(current, journal["external_moment_Nm"], limits["moment_Nm"]),
    }
    energy_info = dict(
        v8=energy,
        archive=eref,
        delta_J=energy - eref,
        original_limit_J=limits["energy_J"]["atol"] + limits["energy_J"]["rtol"] * abs(eref),
        from_reference_strain_J=float(0.5 * np.einsum("eqij,eqij,eq->", er, YOUNG * er, w)),
    )
    # Full-field numerical closure of the actual v8 path and an independent exact P2 oracle.
    native = binary64(x, u, cells, bary)
    exact_f, exact_e, exact_j, exact_s = rational_fields(x, u, cells, points)
    local = recover_local(x, u, cells, points)
    hybrid = np.einsum("eqik,eqkl,eqjl->eqij", f, YOUNG * er, f) / j[..., None, None]
    classic = push(f, YOUNG * ((transpose(f) @ f - np.eye(3)) / 2), j)
    v6 = binary64(x, u, cells, bary, center_x=False)[-1]
    require(same_bits(v6, prev["cauchy_stress_Pa"]), "uncentered X did not reproduce v6")
    substitution = {}
    for pair in ("zz", "yz", "yz+zz"):
        g = green.copy()
        for ij in pair.split("+"):
            i, k = map(AXES.index, ij)
            g[..., i, k], g[..., k, i] = er[..., i, k], er[..., k, i]
        substitution[pair] = stress_stats(push(f, YOUNG * g, j), sr, limit)["outside_components"]
    exact_bad = np.abs(exact_s - sr) > limit
    local_bad = np.abs(local - sr) > limit
    moved = np.argwhere(bad != exact_bad)
    crossings = [
        dict(
            cell=int(e),
            q=int(q),
            ij=AXES[i] + AXES[k],
            native_outside=bool(bad[e, q, i, k]),
            native_ratio=float(abs(delta[e, q, i, k]) / limit[e, q, i, k]),
            rational_ratio=float(abs(exact_s[e, q, i, k] - sr[e, q, i, k]) / limit[e, q, i, k]),
        )
        for e, q, i, k in moved
    ]
    where = locations(delta, limit, x, cells, sites, rows, qi)
    worst = np.unravel_index(np.argmax(abs(delta) / limit), delta.shape)
    where["worst"].update(
        native_Pa=float(sigma[worst]),
        reference_Pa=float(sr[worst]),
        rational_Pa=float(exact_s[worst]),
        local_Pa=float(local[worst]),
        native_E=float(green[worst]),
        reference_E=float(er[worst]),
        rational_E=float(exact_e[worst]),
    )
    centered = dict(
        native_replay_bit_equal={key: same_bits(v, data[key]) for key, v in zip(NAMES, native)},
        native_replay_max_abs={key: maximum(v - data[key]) for key, v in zip(NAMES, native)},
        rational_vs_native=stress_stats(exact_s, sigma, limit),
        rational_vs_reference=stress_stats(exact_s, sr, limit),
        rational_vs_native_F_E_J=[maximum(exact_f - f), maximum(exact_e - green), maximum(exact_j - j)],
        rational_vs_reference_E_J=[maximum(exact_e - er), maximum(exact_j - jr)],
        common_failures=int((bad & exact_bad).sum()),
        threshold_crossings=crossings,
        local_common_failures=int((bad & local_bad).sum()),
        native_F_rational_E_vs_reference=stress_stats(push(f, YOUNG * exact_e, j), sr, limit),
        rational_F_reference_E_vs_reference=stress_stats(push(exact_f, YOUNG * er, exact_j), sr, limit),
        max_native_error_fraction_on_failures=maximum((sigma - exact_s)[bad] / delta[bad]),
        max_native_error_Pa_on_failures=maximum((sigma - exact_s)[bad]),
        classic_vs_native=stress_stats(classic, sigma, limit),
        classic_vs_reference=stress_stats(classic, sr, limit),
        identical_classic_mask=bool(np.array_equal(bad, np.abs(classic - sr) > limit)),
        substituted_E_outside=substitution,
        hybrid_residual_norm_fraction=float(np.linalg.norm(hybrid - sr) / np.linalg.norm(delta)),
        ref_det_consistency=maximum(np.sqrt(np.linalg.det(2 * er + np.eye(3))) - jr),
        local_vs_rational=stress_stats(local, exact_s, limit),
        local_vs_native=stress_stats(local, sigma, limit),
        local_vs_reference=stress_stats(local, sr, limit),
        v6_vs_reference=stress_stats(v6, sr, limit),
        v6_common_failures=int((bad & (np.abs(v6 - sr) > limit)).sum()),
    )
    result = dict(
        checks=checks,
        energy_J=energy_info,
        cauchy_pointwise=stress_stats(sigma, sr, limit),
        hybrid_comparator=stress_stats(hybrid, sr, limit),
        reconstruction=centered,
        locations=where,
        cell_rows_permuted=int(np.sum(rows != np.arange(len(cells)))),
        site_indices_permuted=int(np.sum(qi != np.arange(len(points)))),
        max_rule_coordinate_error_m=maximum(sites - xyz),
        max_weight_error_m3=maximum(w - weights),
        volume_m3=float(w.sum()),
        minimum_det_F=[float(j.min()), float(jr.min())],
        symmetry_error_Pa=[maximum(sigma - transpose(sigma)), maximum(sr - transpose(sr))],
        tip_average_UZ_m=float(areas @ u[tip[:, 3:], 2].sum(axis=1) / (3 * areas.sum())),
        initial_moment_Nm=initial.tolist(),
        current_moment_Nm=current.tolist(),
        only_abs_outside=int((np.abs(delta) > lim["atol"]).sum()),
        only_rel_outside=int((np.abs(delta) > lim["rtol"] * np.abs(sr)).sum()),
        weighted_relative_L2=float(np.sqrt(np.sum(w[..., None, None] * delta**2) / np.sum(w[..., None, None] * sr**2))),
    )
    table = []
    for e, q, i, k in np.argwhere(bad):
        idx = e, q, i, k
        table.append(
            (
                e,
                q,
                rows[e],
                qi[e, q],
                AXES[i] + AXES[k],
                *sites[e, q],
                sigma[idx],
                sr[idx],
                exact_s[idx],
                local[idx],
                hybrid[idx],
                delta[idx],
                limit[idx],
                abs(delta[idx]) / limit[idx],
            )
        )
    fields = dict(
        cell_qf_id=np.arange(len(cells)),
        archive_row=rows,
        archive_q=qi,
        q_coordinates_m=sites,
        rational_sigma_Pa=exact_s,
        local_sigma_Pa=local,
        native_outside=bad,
        rational_outside=exact_bad,
        state_sha256=journal["sha256"],
        increment=journal["increment"],
        p=journal["p"],
    )
    return result, table, fields


def replay():
    contract, model, journals, audit = verify_files()
    prior, limits = previous_reports()
    mesh = geometry(contract, model)
    x, cells, clamp, load, _, _, points, bary, xyz, weights = mesh
    audit["midpoints"] = midpoint_audit(x, cells)
    states = []
    for k in STEPS:
        data, ref, receipt = read_step(k, journals[k], bary, xyz, weights, clamp)
        summary, prev = reduce_step(k, data, receipt, journals[k], x, cells, clamp, load, points)
        states.append(summary)
    comparison, table, fields = terminal(data, ref, prev, journals[471], mesh, contract, limits)
    states[-1]["terminal_comparators"] = comparison
    return (
        dict(
            schema="c48-offline-aggregate-v1",
            qualification="NONE",
            solver_calls=0,
            initial_writer="EXIT_1_KEYERROR_FIELD_DIFFERENCES_NO_RETRY",
            provenance=audit,
            thresholds=limits,
            prior_comparators=prior,
            states=states,
        ),
        table,
        fields,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True, help="new directory outside archives")
    out = parser.parse_args().out.resolve()
    require(
        not out.exists() and not any(out.is_relative_to(p.resolve()) for p in (CAPTURE, EVIDENCE, PROJECT)),
        "unsafe or existing output",
    )
    result, table, fields = replay()
    encoded = json.dumps(result, indent=2, allow_nan=False, sort_keys=True) + "\n"
    out.mkdir(parents=True, exist_ok=False)
    with (out / "diagnostic-fields.npz").open("xb") as stream:
        np.savez_compressed(stream, **fields)
    with (out / "exceedances.csv").open("x", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(
            "cell,q,row_ref,q_ref,ij,X_m,Y_m,Z_m,native_Pa,ref_Pa,rational_Pa,local_Pa,"
            "hybrid_Pa,delta_Pa,limit_Pa,ratio".split(",")
        )
        writer.writerows(table)
    with (out / "aggregate.json").open("x", encoding="utf-8", newline="\n") as stream:
        stream.write(encoded)
    print(out, result["states"][-1]["terminal_comparators"]["checks"]["cauchy_Pa"])


if __name__ == "__main__":
    main()
