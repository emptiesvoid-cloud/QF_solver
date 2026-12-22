"""Report the blocked public result and verify the evidence that was captured."""
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import AXES, FIXED, FORCE, FREE, HERE, read, save, write_csv
from compare import matrix_error


def norm(values):
    return float(np.linalg.norm(values))


def phase(value):
    return 180 if value < 0 else 0


def run(study, output):
    output.mkdir(parents=True, exist_ok=True)
    evidence = study / "evidence"
    trace = read(evidence / "NATIVE_TRACE.json")
    failure = trace["error"]
    assert failure["type"] == "FileNotFoundError"
    assert failure["message"].replace("\\", "/").replace("//", "/").endswith("src/solveur/compatibility/preflight.py'")
    assert not (evidence / "NATIVE_RESULT.json").exists()
    reservation = read(evidence / "CALL_RESERVATION.json")
    provenance = read(study / "PREFLIGHT.json")
    budget = read(study / "CRITERIA.json")
    model_inputs = read(study / "FREQUENCIES.json")
    analytic = read(study / "ANALYTICAL_SWEEP.json")
    independent = read(study / "INDEPENDENT_SWEEP.json")
    b1 = read(evidence / "b1/MODAL_BASIS.json")
    operator_keys = ("K_global", "M_global", "K_ff", "M_ff")
    assert trace["prepared"]["free"] == FREE
    assert trace["prepared"]["dof_signature"] == [[node, list(AXES)] for node in range(4)]
    assert trace["native_counts"] == dict(harmonic_route=1, autonomous_modal_solver=0, internal_eigensolver=1,
                                          complex_linear_solver=4, modal_basis=1, prepared=1)
    assert len(trace["sparse_to_dense"]) == 6 and all(item["shape"] == [3, 3] for item in trace["sparse_to_dense"])
    assert trace["basis"]["validation_status"] == "PASS_CERTIFIED"
    operators = {key: matrix_error(trace["prepared"][key], b1[key]) for key in operator_keys}
    assert max(operators.values()) <= 1e-14
    archive_basis = np.asarray(b1["mass_normalized_vectors_free"])
    observed_basis = np.asarray(trace["basis"]["modes_free"])
    mass, stiffness = np.asarray(b1["M_ff"]), np.asarray(b1["K_ff"])
    eigenvalues = np.asarray(trace["basis"]["eigenvalues_s_2"])
    eigenvalue_error = max(abs(eigenvalues - b1["eigenvalues_s_2"]) / eigenvalues)
    gram_error = norm(observed_basis.T @ mass @ observed_basis - np.eye(3))
    assert max(eigenvalue_error, gram_error) <= budget["modal_projection_relative"]
    f = np.array(FORCE)
    f_norm = norm(f)
    internal_reference = observed_basis.T @ f
    response_rows, residual_rows, projection_rows = [], [], []
    for case, a, b, projected in zip(model_inputs, analytic, independent, trace["projected_forces"], strict=True):
        label, hz = case["case"], case["input_hz"]
        assert hz == a["input_hz"] == projected["frequency_hz"] and label == a["case"] == b["case"]
        projection = np.asarray(projected["real"]) + 1j * np.asarray(projected["imag"])
        projection_error = norm(projection - internal_reference) / norm(internal_reference)
        assert projection_error <= budget["modal_projection_relative"]
        assert np.allclose(archive_basis.T @ f, b["archived_modal_force"], atol=0, rtol=1e-14)
        projection_rows.append(dict(case=label, frequency_hz=hz, observed_internal_real=projected["real"],
                                    observed_internal_imag=projected["imag"], independent_projection=internal_reference.tolist(),
                                    relative_error=projection_error, status="PASS_OBSERVED_INTERNAL"))
        u0 = np.array(a["response_m"], dtype=float)
        um = np.array(b["archived_modal_response_m"])
        u_alt = np.array(b["axis_response_m"])
        oracle_error = norm(u0 - um) / norm(u0)
        assert max(oracle_error, norm(u0 - u_alt) / norm(u0)) <= budget["oracle_agreement_relative"]
        diag = stiffness.diagonal() - (2 * math.pi * hz)**2 * mass.diagonal()
        residual = diag * um - f
        normalized = norm(residual) / f_norm
        backward = norm(residual) / (max(abs(diag)) * norm(um) + f_norm)
        assert normalized <= budget["dynamic_load_normalized"] and backward <= budget["dynamic_backward"]
        residual_rows.append(dict(
            case=label, frequency_hz=hz, physical_load_norm_N=f_norm, offline_modal_residual_UX_N=residual[0],
            offline_modal_residual_UY_N=residual[1], offline_modal_residual_UZ_N=residual[2],
            offline_modal_residual_norm_N=norm(residual), offline_modal_load_normalized=normalized,
            offline_modal_backward=backward, expected_appui_resultant_norm_N=norm(np.array(a["supports_reference_N"], dtype=float)),
            native_residual_norm_N=None, native_load_normalized=None, native_backward=None,
            native_status="NOT_VERIFIED_PUBLIC_RESULT",
        ))
        for j, axis in enumerate(AXES):
            assert abs(u0[j]) > budget["zero_phase_threshold_m"]
            response_rows.append(dict(
                case=label, frequency_hz=hz, axis=axis, load_N=int(f[j]), analytical_real_m=float(u0[j]),
                analytical_imag_m=0.0, analytical_amplitude_m=abs(float(u0[j])),
                analytical_absolute_phase_deg=phase(u0[j]), analytical_phase_relative_force_deg=phase(u0[j] / f[j]),
                independently_reconstructed_real_m=float(um[j]), second_implementation_axes_real_m=float(u_alt[j]),
                independent_modal_relative_error=abs(float(um[j] - u0[j])) / abs(float(u0[j])),
                native_real_m=None, native_imag_m=None, native_amplitude_m=None, native_phase_deg=None,
                native_complex_relative_error=None, native_status="NOT_VERIFIED_PUBLIC_RESULT",
            ))
    signs = {(row["case"], row["axis"]): math.copysign(1, row["analytical_real_m"]) for row in response_rows}
    for lo, hi, axis in (("H1", "H2", "UY"), ("H1", "H2", "UZ"), ("H3", "H4", "UX")):
        assert signs[lo, axis] != signs[hi, axis]
    write_csv(output / "HARMONIC_RESULTS.csv", response_rows)
    write_csv(output / "DYNAMIC_RESIDUALS.csv", residual_rows)
    save(output / "HARMONIC_RESULTS.json", dict(
        native_public_status="BLOCKED", public_document_returned=False, call=reservation, failure=failure,
        records=response_rows, residuals=residual_rows, internal_native_modal_forces=projection_rows,
        internal_native_matrix_errors=operators, internal_basis_eigenvalue_relative=float(eigenvalue_error),
        internal_basis_mass_gram_frobenius=gram_error, support_reference=dict(
            status="NOT_VERIFIED_NATIVE_POST", fixed_dofs=FIXED,
            cases=[dict(case=a["case"], reference_only_reactions_N=a["supports_reference_N"]) for a in analytic]),
        sparse_conversions=trace["sparse_to_dense"], internal_call_counts=trace["native_counts"],
    ))
    statuses = {
        "disponibilite_route_publique": "BLOCKED_INSTALLED_WHEEL_REDUCED_RESULT",
        "route_directe": "AUDITED_NOT_EXECUTED",
        "authenticite_reference_B1": "PASS_PUBLIC_AND_OWNER" if provenance["b1_owner"]["status"] == "VERIFIED" else "PASS_PUBLIC",
        "reponse_harmonique_longitudinale": "NOT_VERIFIED_PUBLIC_RESULT",
        "reponse_harmonique_transverse": "NOT_VERIFIED_PUBLIC_RESULT",
        "precision_amplitudes": "NOT_VERIFIED_PUBLIC_RESULT",
        "precision_phases": "NOT_VERIFIED_PUBLIC_RESULT",
        "residus_dynamiques": "PASS_OFFLINE_NATIVE_NOT_VERIFIED",
        "reconstruction_modale": "PASS_OFFLINE_NATIVE_NOT_VERIFIED",
        "projection_charges_modales": "PASS_OBSERVED_INTERNAL",
        "invariance_doublet": "PASS_OFFLINE",
        "recuperation_native": "NOT_VERIFIED_NATIVE_POST",
        "amortissement": "AUDITED_NOT_EXECUTED",
        "convergence_spatiale": "NOT_ASSESSED_SINGLE_ELEMENT",
        "qualification_produit": "NOT_ASSESSED",
    }
    save(output / "VERDICTS.json", dict(
        overall="BLOCKED", statuses=statuses,
        scope="One undamped four-frequency public sweep, experimental full-basis TET4 reduced harmonic route",
        native_public_harmonic_invocations=1, native_public_modal_invocations=0, native_transient_invocations=0,
        scientific_frequencies=len(model_inputs), native_public_result=False,
        max_offline_modal_relative=max(row["independent_modal_relative_error"] for row in response_rows),
        max_offline_load_normalized_residual=max(row["offline_modal_load_normalized"] for row in residual_rows),
        max_offline_backward_error=max(row["offline_modal_backward"] for row in residual_rows),
        max_internal_native_projection_error=max(row["relative_error"] for row in projection_rows),
    ))
    print("BLOCKED: internal projection and offline references verified, no public displacement result.")


if __name__ == "__main__":
    run(HERE, Path(sys.argv[1]) if len(sys.argv) > 1 else HERE)
