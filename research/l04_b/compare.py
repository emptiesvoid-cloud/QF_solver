"""Reproduce the L04-B tables from native evidence without importing QF."""

import csv
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import sys

import numpy as np

from prepare import A, Y, shape_gradients

FIELD_KEYS = {"F": "deformation_gradient", "J": "det_f", "E_GL": "green_lagrange_strain",
              "PK2": "second_piola_stress", "Cauchy": "cauchy_stress"}
HAMMER = np.eye(4) / np.sqrt(5) + (5 - np.sqrt(5)) / 20
AXES = ("UX", "UY", "UZ")
ACCURACY = ("displacement", "F", "J", "E_GL", "PK2", "PK1", "Cauchy", "internal",
            "reaction_nodal", "reaction_global", "energy", "trap_work", "native_work")
BALANCE = ("free_residual", "force_closure", "reference_moment_closure", "current_moment_closure",
           "internal_force_closure", "internal_reference_moment", "internal_current_moment")


def load(path):
    return json.loads(path.read_bytes())


def maximum(array):
    return float(np.max(np.abs(array)))


def force_face(traction, weights):
    force = np.zeros((27, 3))
    for node, value in weights.items():
        force[int(node), 0] = traction * float(Fraction(value))
    return force


def diagonal(value):
    return np.diag([value, 0, 0])


def csv_write(path, rows):
    with path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=rows[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def fields_at_u(coords, u, cells):
    """Reconstruct finite strain and force using barycentric P2 derivatives."""
    fields = []
    internal = np.zeros_like(u)
    energy = 0.0
    for cell in cells:
        x = coords[cell]
        jacobian = (x[1:4] - x[0]).T
        volume = np.linalg.det(jacobian) / 6
        inverse = np.linalg.inv(jacobian)
        cell_points = []
        for barycentric in HAMMER:
            gradient = np.array(shape_gradients(barycentric)) @ inverse
            f = np.eye(3) + u[cell].T @ gradient
            j = np.linalg.det(f)
            green = (f.T @ f - np.eye(3)) / 2
            second = float(Y) * green
            first = f @ second
            cauchy = first @ f.T / j
            density = float(np.sum(green * second) / 2)
            energy += volume * density / 4
            np.add.at(internal, cell, volume / 4 * (gradient @ first.T))
            cell_points.append({"F": f, "J": j, "E_GL": green, "PK2": second, "PK1": first,
                                "Cauchy": cauchy, "position": barycentric @ x[:4]})
        fields.append(cell_points)
    return fields, internal, energy


def native_vector(export, name):
    row = next(item for item in export["audit"]["vectors"] if item["name"] == name)
    assert row["size"] == 81 and row["nonzero_count"] == len(row["nonzero_entries"])
    vector = np.zeros(81)
    for entry in row["nonzero_entries"]:
        vector[entry["index"]] = entry["value"]
    return vector.reshape(27, 3)


def comparisons(bundle, output):
    model = load(bundle / "MODEL.json")
    geometry = load(bundle / "GEOMETRY.json")
    criteria = load(bundle / "CRITERIA.json")
    native = bundle / "native"
    export = load(native / "result.json")
    policy = load(native / "policy.json")
    readback = load(native / "readback.json")
    solver = export["solver"]
    receipt = load(bundle / "receipts/solve.json")
    with (bundle / "ANALYTICAL_REFERENCE.csv").open(newline="", encoding="utf-8") as file:
        reference = [{k: float(v) for k, v in row.items()} for row in csv.DictReader(file)]
    coords = np.array(model["nodes"])
    cells = np.array([el["nodes"] for el in model["elements"]])
    mask = np.zeros_like(coords, dtype=bool)
    for record in model["fixed_dofs"]:
        mask[record["node"], [AXES.index(dof) for dof in record["dofs"]]] = True
    loaded_nodes = coords[:, 0] == float(A)
    steps = solver["steps"]
    factors = [0.25, 0.50, 0.75, 1.0]
    assert len(steps) == len(readback) == len(reference) == 4
    observed_dense = load(native / "runtime.json")["dense_global_or_reduced"]
    dense = [(item["module"], item["shape"][0]) for item in observed_dense]
    assert dense == ([("solveur.mesh.validation_rank", 54)] * 2 + [("solveur.core.audit", 81)] * 3
                     + [("solveur.core.audit", 54)] * 3)
    assert load(native / "public-call.json")["ordinal"] == 1
    assert receipt["elapsed_seconds"] <= 300 and receipt["peak_job_commit_bytes"] <= 2**31
    assert receipt["exit_code"] == 0 and not receipt["stop_reason"] and receipt["active_processes_after"] == 0
    field_rows, global_rows, nodal_rows, energy_rows, history_rows = [], [], [], [], []
    trap = trap_ref = work_native_ext = work_native_int = 0.0
    last_u, last_external, last_f, last_ux = np.zeros_like(coords), np.zeros_like(coords), 0.0, 0.0
    coordinate_errors = []
    for item, ref, step, p in zip(readback, reference, steps, factors, strict=True):
        i = item["step"]
        assert item["p"] == ref["p"] == p
        checkpoint = native / item["checkpoint"]
        assert hashlib.sha256(checkpoint.read_bytes()).hexdigest() == item["sha256"]
        scale_f = -ref["reaction_x_n"]
        scale_m = scale_f * float(A)
        u_scale = ref["ux_m"]
        energy_scale = ref["energy_j"]
        u = np.array(item["displacement"]).reshape(27, 3)
        u_ref = coords @ diagonal(ref["stretch"] - 1)
        force = np.array(item["internal_force"]).reshape(27, 3)
        external = force_face(ref["traction_pa"], geometry["axial_face_weights_m2"]["2"])
        reaction_ref = -force_face(ref["traction_pa"], geometry["axial_face_weights_m2"]["0"])
        internal_ref = external + reaction_ref
        residual = force - external
        reaction = np.where(mask, residual, 0)
        expected_reaction = [-scale_f, 0, 0]
        ref_fields = dict(F=np.eye(3) + diagonal(ref["stretch"] - 1), J=ref["stretch"],
                          E_GL=diagonal(ref["E_GL_xx"]), PK2=diagonal(ref["PK2_xx_pa"]),
                          PK1=diagonal(ref["PK1_xx_pa"]), Cauchy=diagonal(ref["Cauchy_xx_pa"]))
        scales = dict(F=ref["stretch"] - 1, J=ref["stretch"] - 1, E_GL=ref["E_GL_xx"],
                      PK2=ref["PK2_xx_pa"], PK1=ref["traction_pa"], Cauchy=ref["traction_pa"])
        rebuilt, rebuilt_force, rebuilt_energy = fields_at_u(coords, u, cells)
        errors = dict.fromkeys(scales, 0.0)
        for cell, points in enumerate(item["points"]):
            for point, raw in enumerate(points):
                assert raw["index"] == point
                v = {field: np.array(raw[key]) for field, key in FIELD_KEYS.items()}
                v["PK1"] = v["F"] @ v["PK2"]
                public = export["element_results"][cell]["integration_points"][point] if i == 4 else {}
                if public:
                    coord_error = maximum(np.array(public["coordinates"]) - rebuilt[cell][point]["position"])
                    coordinate_errors.append(coord_error)
                for field, scale in scales.items():
                    independent = rebuilt[cell][point][field]
                    oracle = ref_fields[field]
                    native_error = maximum(v[field] - oracle) / scale
                    reconstruction_error = maximum(v[field] - independent) / scale
                    key = FIELD_KEYS.get(field)
                    reported = public.get(key) if key else None
                    public_error = maximum(np.asarray(reported) - v[field]) / scale if reported is not None else ""
                    errors[field] = max(errors[field], native_error, reconstruction_error, public_error or 0.0)
                    field_rows.append(dict(step=i, p=p, cell=cell, point=point, field=field,
                                           point_x_m=rebuilt[cell][point]["position"][0],
                                           point_y_m=rebuilt[cell][point]["position"][1],
                                           point_z_m=rebuilt[cell][point]["position"][2],
                                           readback_source="F_times_PK2" if field == "PK1" else "native_kernel",
                                           reference_xx=float(np.asarray(oracle).flat[0]),
                                           readback_xx=float(v[field].flat[0]),
                                           independent_xx=float(np.asarray(independent).flat[0]), scale=scale,
                                           error_inf=native_error, reconstructed_error_inf=reconstruction_error,
                                           public_readback_error_inf=public_error,
                                           public_status="AVAILABLE" if reported is not None else "NOT_VERIFIED_NATIVE_POST"))
        trap += float(np.sum((external + last_external) * (u - last_u)) / 2)
        trap_ref += (scale_f + last_f) * (u_scale - last_ux) / 2
        work_native_ext += step["incremental_external_work"]
        work_native_int += step["incremental_internal_work"]
        last_u, last_external, last_f, last_ux = u, external, scale_f, u_scale
        force_moment = np.cross(coords, external + reaction).sum(axis=0)
        current_moment = np.cross(coords + u, external + reaction).sum(axis=0)
        global_rows.append(dict(
            step=i, p=p, ux_face_mean_m=float(np.mean(u[loaded_nodes, 0])), ux_reference_m=u_scale,
            reaction_x_n=float(reaction[:, 0].sum()), reaction_reference_n=-scale_f,
            displacement=maximum(u-u_ref)/u_scale, **errors,
            internal=max(maximum(force-internal_ref), maximum(force-rebuilt_force))/scale_f,
            reaction_nodal=maximum(reaction-reaction_ref)/scale_f,
            reaction_global=maximum(reaction.sum(axis=0)-expected_reaction)/scale_f,
            free_residual=maximum(residual[~mask])/scale_f,
            force_closure=maximum((external+reaction).sum(axis=0))/scale_f,
            reference_moment_closure=maximum(force_moment)/scale_m,
            current_moment_closure=maximum(current_moment)/scale_m,
            internal_force_closure=maximum(force.sum(axis=0))/scale_f,
            internal_reference_moment=maximum(np.cross(coords, force).sum(axis=0))/scale_m,
            internal_current_moment=maximum(np.cross(coords+u, force).sum(axis=0))/scale_m,
            native_residual_norm_n=step["residual_norm"],
        ))
        energy_rows.append(dict(step=i, p=p, energy_native_readback_j=item["energy"], energy_independent_j=rebuilt_energy,
                                energy_reference_j=energy_scale, continuous_work_j=ref["continuous_work_j"],
                                trap_reference_j=trap_ref, trap_measured_j=trap, trap_minus_continuous_j=trap_ref-ref["continuous_work_j"],
                                native_external_work_j=work_native_ext, native_internal_work_j=work_native_int,
                                native_increment_work_imbalance=step["relative_work_imbalance"],
                                energy=max(abs(item["energy"]-energy_scale), abs(item["energy"]-rebuilt_energy))/energy_scale,
                                trap_work=abs(trap-trap_ref)/energy_scale,
                                native_work=max(abs(work_native_ext-trap), abs(work_native_int-trap))/energy_scale))
        for node in range(len(coords)):
            for axis, name in enumerate(AXES):
                nodal_rows.append(dict(step=i, node=node, dof=name, fixed=bool(mask[node, axis]),
                                       displacement_m=u[node, axis], expected_m=u_ref[node, axis],
                                       internal_n=force[node, axis], expected_internal_n=internal_ref[node, axis],
                                       external_n=external[node, axis], residual_n=residual[node, axis],
                                       reaction_n=reaction[node, axis], expected_reaction_n=reaction_ref[node, axis]))
        for iteration, norm in enumerate(step["residual_history"]):
            history_rows.append(dict(step=i, p=p, iteration=iteration, residual_n=norm,
                                     residual_over_traction_resultant=norm/scale_f, native_iterations=step["iterations"],
                                     native_relative_residual=step["relative_residual"],
                                     line_search_reductions=step["line_search_reductions"],
                                     cutbacks=step["load_step_cutbacks"], state_committed=step["state_committed"]))
    displacements = np.array([[row["dofs"][axis] for axis in AXES] for row in export["displacements"]])
    terminal_vectors = {
        "displacements": maximum(displacements - u) / u_scale,
        "final_internal_force": maximum(native_vector(export, "final_internal_force") - force) / scale_f,
        "final_external_load": maximum(native_vector(export, "final_external_load") - external) / scale_f,
        "reactions": maximum(native_vector(export, "reactions") - reaction) / scale_f,
        "residual": maximum(native_vector(export, "residual") - residual) / scale_f,
    }
    maxima = {}
    for key in (*ACCURACY, *BALANCE):
        maxima[key] = max(row[key] for row in global_rows + energy_rows if key in row)
    convergence = all(s["state_committed"] and s["failure_reason"] is None and
                      s["relative_residual"] <= 1e-9 and s["iterations"] <= 30 for s in steps)
    controller = (solver["load_path"] == factors and [s["load_factor"] for s in steps] == factors and
                  [s["step"] for s in steps] == [1, 2, 3, 4] and
                  [s["load_increment"] for s in steps] == [0.25] * 4 and
                  not solver["adaptive_load_steps"] and not solver["arc_length"] and not solver["history_is_partial"] and
                  solver["rejected_increments"] == 0 and not solver["rejection_log"] and
                  not solver["continuation_rejection_log"] and all(s["load_step_cutbacks"] == 0 for s in steps))
    good = {key: value <= criteria["threshold_global_balance" if key in BALANCE else "threshold_accuracy"]
            for key, value in maxima.items()}

    def verdict(ok):
        return "PASS" if ok else "FAIL"

    recovery_values = max(terminal_vectors.values()) <= criteria["threshold_accuracy"]
    route = (export["analysis"], export["method"], solver["kinematics"]) == (
        "nonlinear_static", "newton_raphson", "total_lagrangian")
    route = route and export["status"] == "PASS" and policy["status"] == "WARNING" and not policy["blocking_errors"]
    results = {
        "public_route_admissibility": verdict(route), "geometric_route_four_increments": "BLOCKED",
        "native_convergence": verdict(convergence), "affine_solution": verdict(good["displacement"] and good["F"] and good["J"]),
        "displacements": verdict(good["displacement"]), "strains": verdict(good["E_GL"]),
        "stresses": verdict(all(good[key] for key in ("PK2", "PK1", "Cauchy"))),
        "reactions": verdict(good["reaction_nodal"] and good["reaction_global"]),
        "internal_forces": verdict(good["internal"]), "energy": verdict(all(good[key] for key in ("energy", "trap_work", "native_work"))),
        "global_equilibrium": verdict(all(good[key] for key in BALANCE)), "nonlinear_control": verdict(controller),
        "native_recovery_values": verdict(recovery_values and all(good[key] for key in scales)),
        "native_recovery": "PARTIAL" if recovery_values and max(coordinate_errors) > 0 else verdict(recovery_values),
        "native_gauss_coordinates": "FAIL" if max(coordinate_errors) > 0 else "PASS",
        "native_post_PK1_and_stored_energy": "NOT_VERIFIED_NATIVE_POST",
        "native_intermediate_post_fields": "NOT_VERIFIED_NATIVE_POST",
        "nonaffine_quadrature": "NOT_DEMONSTRATED", "C48_transfer": "NOT_DEMONSTRATED",
        "product_qualification": "NOT_DEMONSTRATED", "native_policy": policy["status"],
        "benchmark": ("PASS_NATIVE_NONLINEAR_AFFINE_BENCHMARK" if all(good.values()) and convergence and controller
                      and route and recovery_values else "FAIL"),
        "max_normalized_errors": maxima, "terminal_native_vector_error": terminal_vectors,
        "native_gauss_coordinate_max_abs_m": max(coordinate_errors),
        "native_gauss_coordinate_bad_count": sum(value > 0 for value in coordinate_errors),
    }
    for name, rows in (("FIELD_COMPARISON", field_rows), ("GLOBAL_RESULTS", global_rows),
                       ("NODAL_COMPARISON", nodal_rows), ("ENERGY_BALANCE", energy_rows), ("NEWTON_HISTORY", history_rows)):
        csv_write(output / f"{name}.csv", rows)
    (output / "VERDICTS.json").write_text(json.dumps(results, indent=2, sort_keys=True) + "\n", encoding="utf-8")


if __name__ == "__main__":
    comparisons(Path(sys.argv[1]), Path(sys.argv[2]))
