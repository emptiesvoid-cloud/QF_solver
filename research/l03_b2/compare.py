"""Compare immutable native, analytic and independent modal data without a product import."""
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import AXES, FIXED, FORCE, FREE, HERE, read, save, write_csv


def unpack(pack):
    return np.asarray(pack["real"]) + 1j * np.asarray(pack["imag"])


def norm(vector):
    return float(np.linalg.norm(vector))


def matrix_error(sparse, expected):
    rows, cols = sparse["shape"]
    assert rows == cols == len(expected)
    assert sparse["row_pointer"][0] == 0 and sparse["row_pointer"][-1] == len(sparse["data"])
    error = 0.0
    for i, row in enumerate(expected):
        start, stop = sparse["row_pointer"][i:i+2]
        observed = dict(zip(sparse["column_indices"][start:stop], sparse["data"][start:stop]))
        assert len(observed) == stop - start and set(observed) <= set(range(cols))
        error = max(error, *(abs(observed.get(j, 0.0) - value) for j, value in enumerate(row)))
    scale = max(abs(value) for row in expected for value in row)
    return error / scale


def phase_error(a, b):
    return abs(math.atan2(math.sin(a - b), math.cos(a - b)))


def phase_relative(value, force):
    quotient = value / force
    # A convention for a signed-real ratio on the branch cut.
    return math.pi if quotient.real < 0 and quotient.imag == 0 else math.atan2(quotient.imag, quotient.real)


def check(study, output):
    output.mkdir(parents=True, exist_ok=True)
    evidence = study / "evidence"
    basis_b1 = read(evidence / "b1/MODAL_BASIS.json")
    criteria = read(study / "CRITERIA.json")
    inputs = read(study / "FREQUENCIES.json")
    analytical = read(study / "ANALYTICAL_SWEEP.json")
    independent = read(study / "INDEPENDENT_SWEEP.json")
    result = read(evidence / "NATIVE_RESULT.json")
    trace = read(evidence / "NATIVE_TRACE.json")
    preflight = read(study / "PREFLIGHT.json")
    assert trace["error"] is None
    assert result["status"] == "PASS" and result["method"] == "modal_superposition"
    assert result["full_dof_count"] == result["response_dof_count"] == 12
    assert result["frequencies_hz"] == [x["input_hz"] for x in inputs]
    assert trace["prepared"]["free"] == FREE
    assert result["dof_map"] == [{"node": node, "dofs": list(AXES)} for node in range(4)]
    assert trace["native_counts"] == dict(harmonic_route=1, autonomous_modal_solver=0, internal_eigensolver=1,
                                         complex_linear_solver=4, prepared=1, modal_basis=1)
    errors_matrix = {key: matrix_error(trace["prepared"][key], basis_b1[key])
                     for key in ("K_global", "M_global", "K_ff", "M_ff")}
    assert max(errors_matrix.values()) <= 1e-14
    assert all(item["shape"] in ([3, 3], [12, 12]) for item in trace["sparse_to_dense"])
    assert trace["basis"]["validation_status"] == "PASS_CERTIFIED"
    V = np.array(trace["basis"]["modes_free"])
    K, M = np.array(basis_b1["K_ff"]), np.array(basis_b1["M_ff"])
    mass_projected = np.array(trace["basis"]["projected_mass"])
    stiffness_projected = np.array(trace["basis"]["projected_stiffness"])
    gram_error = norm(V.T @ M @ V - np.eye(3))
    assert gram_error <= criteria["modal_projection_relative"]
    assert norm(mass_projected - V.T @ M @ V) <= criteria["modal_projection_relative"]
    assert norm(stiffness_projected - V.T @ K @ V) / norm(stiffness_projected) <= criteria["modal_projection_relative"]
    f = np.array(FORCE)
    f_norm = norm(f)
    all_rows, modal_rows, residual_rows = [], [], []
    raw_responses = result["raw_complex_response_vectors"]
    raw_q = result["raw_complex_modal_coordinates"]
    diagnostics = result["solver"]["frequency_diagnostics"] if "frequency_diagnostics" in result["solver"] else result["solver"]["frequency_records"]
    for i, (case, expected, other, vector, q_pack, projected, display, native_diag) in enumerate(zip(
            inputs, analytical, independent, raw_responses, raw_q, trace["projected_forces"],
            result["frequency_response"], diagnostics, strict=True)):
        label = case["case"]
        frequency = case["input_hz"]
        assert frequency == projected["frequency_hz"] == display["frequency_hz"] == native_diag["frequency_hz"]
        u_full, q, observed_g = unpack(vector), unpack(q_pack), unpack({k: projected[k] for k in ("real", "imag")})
        assert u_full.shape == (12,) and q.shape == observed_g.shape == (3,)
        assert np.isfinite(u_full).all() and np.isfinite(q).all() and np.isfinite(observed_g).all()
        assert norm(u_full[FIXED]) <= criteria["zero_absolute_m"]
        u = u_full[FREE]
        ref = np.array(expected["response_m"], dtype=float)
        reconstructed = np.array(other["archived_modal_response_m"])
        axes2 = np.array(other["axis_response_m"])
        assert max(norm(ref - reconstructed), norm(ref - axes2)) / norm(ref) <= criteria["oracle_agreement_relative"]
        assert norm(u - reconstructed) / norm(ref) <= criteria["complex_relative"]
        g = V.T @ f
        q_reference = V.T @ M @ ref
        force_error = norm(observed_g - g) / norm(g)
        q_error = norm(q - q_reference) / norm(q_reference)
        native_reconstruction = V @ q
        native_reconstruction_error = norm(u - native_reconstruction) / norm(ref)
        assert max(force_error, q_error, native_reconstruction_error) <= criteria["modal_projection_relative"]
        omega = 2 * math.pi * frequency
        D = K - omega**2 * M
        Zr = stiffness_projected - omega**2 * mass_projected
        dynamic = D @ u - f
        dynamic_split = K @ u - omega**2 * (M @ u) - f
        ratio = norm(dynamic) / f_norm
        backward = norm(dynamic) / (np.linalg.norm(D, ord=2) * norm(u) + f_norm)
        product_physical = norm(dynamic_split) / (norm(K @ u) + omega**2 * norm(M @ u) + f_norm)
        product_reduced = norm(Zr @ q - observed_g) / (norm(Zr) * norm(q) + norm(observed_g))
        assert ratio <= criteria["dynamic_load_normalized"] and backward <= criteria["dynamic_backward"]
        assert native_diag["physical_residual_assessment"] == "FULL_BASIS_CHECKED"
        assert math.isclose(product_physical, native_diag["physical_free_backward_error"], abs_tol=2e-15)
        assert math.isclose(product_reduced, native_diag["reduced_backward_error"], abs_tol=2e-15)
        modal_rows.append(dict(case=label, frequency_hz=frequency, g_native_real=observed_g.real.tolist(),
                               g_native_imag=observed_g.imag.tolist(), g_independent=g.tolist(),
                               q_native_real=q.real.tolist(), q_native_imag=q.imag.tolist(), q_independent=q_reference.tolist(),
                               projection_relative=force_error, coordinates_relative=q_error,
                               reconstruction_relative=native_reconstruction_error,
                               archived_modal_Reconstructed_m=reconstructed.tolist()))
        reactions = np.array(expected["supports_reference_N"], dtype=float)
        residual_rows.append(dict(case=label, frequency_hz=frequency, omega_rad_s=omega,
                                  residual_real_UX=dynamic[0].real, residual_real_UY=dynamic[1].real,
                                  residual_real_UZ=dynamic[2].real, residual_imag_UX=dynamic[0].imag,
                                  residual_imag_UY=dynamic[1].imag, residual_imag_UZ=dynamic[2].imag,
                                  residual_N=norm(dynamic), load_norm_N=f_norm, load_normalized=ratio,
                                  backward_error=backward, reconstructed_native_physical=product_physical,
                                  reported_native_physical=native_diag["physical_free_backward_error"],
                                  reconstructed_native_reduced=product_reduced,
                                  reported_native_reduced=native_diag["reduced_backward_error"],
                                  reported_linear_relative=native_diag["linear_solver_relative_residual"],
                                  analytical_support_resultant_norm_N=norm(reactions),
                                  conditional_recovery="NOT_VERIFIED_NATIVE_POST"))
        for j, axis in enumerate(AXES):
            native = u[j]
            expected_value = ref[j]
            assert abs(expected_value) > criteria["zero_phase_threshold_m"]
            rendered = display["displacements"][1]["dofs"][axis]
            assert rendered["real"] == native.real and rendered["imag"] == native.imag
            amplitude = float(rendered["amplitude"])
            assert math.isclose(amplitude, abs(native), rel_tol=1e-15)
            complex_error = abs(native - expected_value) / abs(expected_value)
            amplitude_error = abs(amplitude - abs(expected_value)) / abs(expected_value)
            absolute_phase = math.radians(rendered["phase_degrees"])
            expected_absolute_phase = math.pi if expected_value < 0 else 0
            error_phase = phase_error(absolute_phase, expected_absolute_phase)
            assert complex_error <= criteria["complex_relative"] and amplitude_error <= criteria["amplitude_relative"]
            assert error_phase <= criteria["phase_rad"] and native.real * expected_value > 0
            all_rows.append(dict(case=label, frequency_hz=frequency, axis=axis, force_N=f[j].item(),
                                 native_real_m=native.real.item(), native_imag_m=native.imag.item(),
                                 analytical_real_m=expected_value.item(), modal_B1_real_m=reconstructed[j].item(),
                                 native_amplitude_m=amplitude, analytical_amplitude_m=abs(expected_value).item(),
                                 native_absolute_phase_deg=rendered["phase_degrees"],
                                 analytic_absolute_phase_deg=math.degrees(expected_absolute_phase),
                                 native_phase_relative_force_deg=math.degrees(phase_relative(native, f[j])),
                                 analytic_phase_relative_force_deg=math.degrees(phase_relative(expected_value, f[j])),
                                 complex_relative=complex_error.item(), amplitude_relative=amplitude_error.item(),
                                 phase_error_rad=error_phase))
    signs = {(row["case"], row["axis"]): math.copysign(1, row["native_real_m"]) for row in all_rows}
    for lo, hi, axis in (("H1", "H2", "UY"), ("H1", "H2", "UZ"), ("H3", "H4", "UX")):
        assert signs[lo, axis] != signs[hi, axis]
    assert result["result_availability"]["physical_reactions"]["retained"] is False
    write_csv(output / "HARMONIC_RESULTS.csv", all_rows)
    write_csv(output / "DYNAMIC_RESIDUALS.csv", residual_rows)
    save(output / "HARMONIC_RESULTS.json", dict(
        response=all_rows, modal_projection=modal_rows, residuals=residual_rows,
        support_reference=dict(status="NOT_VERIFIED_NATIVE_POST", indices=FIXED,
                               reactions_N=[dict(case=row["case"], real=row["supports_reference_N"],
                                                 imag=[0]*len(FIXED)) for row in analytical]),
        native_run_verdict=result["run_verdict"], matrix_relative_max_entry_difference=errors_matrix,
        native_gram_defect_frobenius=gram_error, sparse_conversions=trace["sparse_to_dense"],
        native_operation_counts=trace["native_counts"], baseline=preflight["baseline"],
    ))
    statuses = {
        "disponibilite_route_publique": "PASS_REDUCED_SWEEP_DIRECT_AUDITED",
        "authenticite_reference_B1": "PASS_PUBLIC_AND_OWNER",
        "reponse_longitudinale": "PASS",
        "reponse_transverse": "PASS",
        "precision_amplitudes": "PASS",
        "precision_phases": "PASS",
        "residus_dynamiques": "PASS",
        "reconstruction_modale": "PASS",
        "invariance_doublet": "PASS_OFFLINE",
        "recuperation_native_efforts_reactions": "NOT_VERIFIED_NATIVE_POST",
        "amortissement": "AUDITED_NOT_EXECUTED",
        "convergence_spatiale": "NOT_ASSESSED_SINGLE_ELEMENT",
        "qualification_produit": "NOT_ASSESSED",
    }
    save(output / "VERDICTS.json", dict(
        overall="PASS_DISCRETE_HARMONIC_BENCHMARK", statuses=statuses,
        scope="One TET4, three free DOFs, four undamped reduced harmonic frequencies",
        max_complex_relative=max(r["complex_relative"] for r in all_rows),
        max_amplitude_relative=max(r["amplitude_relative"] for r in all_rows),
        max_phase_error_rad=max(r["phase_error_rad"] for r in all_rows),
        max_load_normalized_residual=max(r["load_normalized"] for r in residual_rows),
        max_backward_error=max(r["backward_error"] for r in residual_rows),
        max_force_projection_error=max(r["projection_relative"] for r in modal_rows),
        max_modal_coordinate_error=max(r["coordinates_relative"] for r in modal_rows),
        max_native_reconstruction_error=max(r["reconstruction_relative"] for r in modal_rows),
    ))
    print("PASS_DISCRETE_HARMONIC_BENCHMARK")


if __name__ == "__main__":
    check(HERE, Path(sys.argv[1]) if len(sys.argv) > 1 else HERE)
