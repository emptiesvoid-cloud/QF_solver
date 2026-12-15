"""Replay fixed L01 outputs. No product import or mechanical solve."""
import argparse
import csv
import json
import math
import sys
from decimal import Decimal, localcontext
from fractions import Fraction
from pathlib import Path

import numpy as np
from threadpoolctl import threadpool_info

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from independent import (actions, barycentric_mass, decimal, exact_gram, exact_projector, norm_square,
                         tensor_stiffness)
from oracle import PI, reference

AXES = ("UX", "UY", "UZ")


def read(path):
    return json.loads(path.read_bytes())


def rows(path, records):
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(records[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(records)


def save(path, data):
    path.write_bytes((json.dumps(data, indent=2, allow_nan=False) + "\n").encode())


def spectral(matrix):
    return float(np.linalg.norm(matrix, ord=2))


def error(value, ref):
    return abs(value - ref) / abs(ref)


def matrix_rel(actual, expected):
    return spectral(actual - expected) / spectral(expected)


def expected_dofs():
    return [(node, axis) for node in range(4) for axis in AXES]


def extract(result, model):
    assert result["status"] == "PASS" and result["method"] == "eigh" and result["analysis"] == "modal"
    assert result["node_count"] == 4 and result["ndof"] == 12 and result["element_count"] == 1
    assert result["mesh_report"]["status"] == "PASS"
    audit = result["audit"]
    ordered = [(row["node"], axis) for row in audit["dof_map"]
               for axis, _ in sorted(row["dofs"].items(), key=lambda item: int(item[1]))]
    assert ordered == expected_dofs()
    assert [row["dofs"][axis] for row in audit["dof_map"] for axis in AXES] == list(range(12))
    assert len(audit["element_audits"]) == 1
    element, = audit["element_audits"]
    assert element["type"] == "TET4" and element["nodes"] == [0, 1, 2, 3]
    assert element["material_data"] == model["materials"]["solid"]
    assert element["global_dof_indices"] == list(range(12))
    assert [(row["node"], row["dof"]) for row in element["local_dofs"]] == ordered
    assert [row["global_index"] for row in element["local_dofs"]] == list(range(12))
    local = {item["name"]: np.asarray(item["values"]) for item in element["matrices"]}
    KL, ML = local["local_stiffness"], local["local_mass"]
    assert KL.shape == ML.shape == (12, 12) and np.isfinite(KL).all() and np.isfinite(ML).all()
    K = np.zeros_like(KL)
    for entry in element["assembly_entries"]:
        i, j = entry["local_row"], entry["local_col"]
        a, b = entry["global_row"], entry["global_col"]
        assert [i, j] == [a, b] and KL[i, j] == entry["value"]
        K[a, b] += entry["value"]
    assert np.array_equal(K, KL)
    # One element, identity scatter, zero additional nodal masses or springs.
    M = np.zeros_like(ML)
    indices = element["global_dof_indices"]
    M[np.ix_(indices, indices)] += ML
    assembly = result["solver"]["assembly"]
    assert assembly["mass"]["concentrated_mass_count"] == assembly["stiffness"]["spring_count"] == 0
    assert audit["mesh_details"]["multipoint_constraint_count"] == 0
    assert audit["mesh_details"]["rbe2_count"] == audit["mesh_details"]["rbe3_count"] == 0
    fixed = audit["boundary"]["fixed_indices"]
    free = audit["boundary"]["free_indices"]
    assert fixed == [0, 1, 2, 6, 7, 8, 9, 10, 11] and free == [3, 4, 5]
    assert result["solver"]["dynamic_reduction"]["retained_dof_count"] == 3
    assert result["solver"]["dynamic_reduction"]["condensed_drilling_dof_count"] == 0
    Kf, Mf = K[np.ix_(free, free)], M[np.ix_(free, free)]
    for item, matrix in zip(audit["matrices"], (K, M, Kf, Mf), strict=True):
        assert tuple(item["shape"]) == matrix.shape and item["nnz"] == np.count_nonzero(matrix)
        assert math.isclose(item["data_norm"], np.linalg.norm(matrix), rel_tol=1e-14)
        assert item["diagonal_min"] == min(matrix.diagonal()) and item["diagonal_max"] == max(matrix.diagonal())
        assert item["is_symmetric"] and item["symmetry_relative_error"] == 0
        assert item["rank_estimate"] == (6 if item["name"] == "stiffness" else len(matrix))
    assert [mode["index"] for mode in result["modes"]] == [1, 2, 3]
    vectors = []
    for mode in result["modes"]:
        assert [r["node"] for r in mode["shape"]] == [0, 1, 2, 3]
        assert all(set(r["dofs"]) == set(AXES) for r in mode["shape"])
        vectors.append([row["dofs"][axis] for row in mode["shape"] for axis in AXES])
    phi = np.asarray(vectors).T
    values = np.asarray([m["eigenvalue"] for m in result["modes"]])
    frequencies = np.asarray([m["frequency_hz"] for m in result["modes"]])
    assert np.isfinite(phi).all() and np.isfinite(frequencies).all() and np.isfinite(values).all()
    assert np.all(phi[fixed] == 0) and np.all(values > 0)
    assert np.all(np.diff(values) >= 0) and np.all(np.diff(frequencies) >= 0)
    return (KL, ML, K, M, Kf, Mf), phi, values, frequencies


def residual(K, M, value, vector):
    elastic = K @ vector
    momentum = M @ vector
    norm_k = float(np.linalg.norm(elastic))
    norm_m = abs(value) * float(np.linalg.norm(momentum))
    denominator = norm_k + norm_m
    assert denominator > 0
    difference = elastic - value * momentum
    numerator = float(np.linalg.norm(difference))
    return numerator / denominator, numerator / max(norm_k, norm_m, 1.0), denominator, difference


def subspace(native, ref):
    overlap = ref.T @ native
    singular = np.linalg.svd(overlap, compute_uv=False)
    angles = np.arccos(np.clip(singular, 0, 1))
    p = native @ native.T
    target = ref @ ref.T
    return dict(
        singular_values=singular.tolist(), principal_angles_rad=angles.tolist(),
        projector_spectral=spectral(p - target), projector_frobenius=float(np.linalg.norm(p - target)),
        projection_spectral=spectral((np.eye(3) - target) @ native),
        reverse_projection_spectral=spectral((np.eye(3) - p) @ ref),
    ), p


def check(study, output):
    output.mkdir(parents=True, exist_ok=True)
    ref = read(study / "ANALYTICAL_REFERENCE.json")
    limits = read(study / "CRITERIA.json")
    model = read(study / "TET4_MODAL_THREE.json")
    provenance = read(study / "PROVENANCE.json")
    assert ref == json.loads(json.dumps(reference()))
    assert model["analysis"] == {"type": "modal", "method": "eigh", "modes": 3}
    assert model["elements"] == [{"type": "TET4", "nodes": [0, 1, 2, 3], "material": "solid"}]
    assert model["fixed_dofs"] == [{"node": node, "dofs": list(AXES)} for node in [0, 2, 3]]
    assert model["materials"]["solid"] == dict(type="isotropic_3d", E=210e9, nu=0.3, density=7800.0)
    threads = threadpool_info()
    assert threads and all(pool["num_threads"] == limits["blas_threads"] for pool in threads)

    def array(key):
        return np.array([[float(Fraction(x)) for x in line] for line in ref[key]])

    names = ("K_local", "M_local", "K_global", "M_global", "K_ff", "M_ff")
    ref_k, ref_m = array("K_local_N_m"), array("M_local_kg")
    ref_kf, ref_mf = array("K_ff_N_m"), array("M_ff_kg")
    references = (ref_k, ref_m, ref_k, ref_m, ref_kf, ref_mf)
    assert tensor_stiffness(ref) == [[Fraction(v) for v in row] for row in ref["K_local_N_m"]]
    assert barycentric_mass(ref) == [[Fraction(v) for v in row] for row in ref["M_local_kg"]]
    expected_values = np.array([float(Fraction(x)) for x in ref["eigenvalues_s_2"]])
    expected_omega = np.array(ref["omega_rad_s_80_digits"], dtype=float)
    expected_hz = np.array(ref["frequency_Hz_80_digits"], dtype=float)
    evidence = study / "evidence"
    archive = read(evidence / "L01-97-direct-primary-result.json")
    native_matrices, phi, values, frequencies = extract(archive, model)
    KL, ML, K, M, Kf, Mf = native_matrices
    free = ref["free_indices"]
    v = phi[free, :]
    archive_rows = []
    for label in ("L01-initial-direct", "L01-97-direct", "L01-97-sdist", "BASELINE-direct"):
        alternative = read(evidence / (label + "-primary-result.json"))
        other, vectors, eigenvalues, hz = extract(alternative, model)
        transformed = (np.sqrt(130) * vectors[free, :])
        span = np.linalg.qr(transformed[:, :2])[0]
        archive_rows.append(dict(
            archive=label, run_verdict=alternative["run_verdict"], coordinate_mass_kg=other[-1][0, 0],
            max_matrix_relative=max(matrix_rel(a, b) for a, b in zip(other, references)),
            max_frequency_relative=max(error(hz, expected_hz)), max_eigenvalue_relative=max(error(eigenvalues, expected_values)),
            doublet_projector_spectral=spectral(span @ span.T - ref["P_YZ"]),
        ))
    for row in archive_rows:
        assert row["max_matrix_relative"] <= limits["matrix_relative"]
        assert max(row["max_frequency_relative"], row["max_eigenvalue_relative"]) <= limits["eigenpair_relative"]
        assert row["doublet_projector_spectral"] <= limits["projector_spectral"]
    corroborating = read(evidence / "BASELINE-direct-primary-result.json")
    assert corroborating["modes"] == archive["modes"]
    assert corroborating["solver"]["modal_residual_validation"] == archive["solver"]["modal_residual_validation"]
    rows(output / "ARCHIVE_COMPARISON.csv", archive_rows)
    coords = np.array(model["nodes"], dtype=float)
    jacobian = (coords[1:] - coords[0]).T
    assert np.array_equal(jacobian, ref["jacobian_m"])
    det_j = float(np.linalg.det(jacobian))
    volume = det_j / 6
    archived_volume = archive["audit"]["element_audits"][0]["geometry"]["signed_corner_volume"]
    assert error(archived_volume, volume) <= limits["matrix_relative"]
    translation = np.tile(np.eye(3), (4, 1))
    rotation = np.column_stack([np.cross(axis, coords).ravel() for axis in np.eye(3)])
    rigid = np.column_stack([translation, rotation])
    physical_mass = np.diag(translation.T @ M @ translation)
    assert np.all(error(physical_mass, 1300) <= limits["matrix_relative"])
    assert np.linalg.matrix_rank(rigid) == 6
    rigid_residual = spectral(KL @ rigid) / (spectral(KL) * spectral(rigid))
    assert rigid_residual <= limits["matrix_relative"]
    assert np.array_equal(np.array(ref["B_per_m"]) @ rigid, np.zeros((6, 6)))
    matrix_rows, matrix_checks = [], {}
    for name, actual, expected in zip(names, native_matrices, references):
        relative = matrix_rel(actual, expected)
        symmetry = matrix_rel(actual, actual.T)
        assert relative <= limits["matrix_relative"] and symmetry <= limits["matrix_relative"]
        spectrum = np.linalg.eigvalsh(actual)
        cutoff = limits["rigid_eigenvalue_relative_cutoff"] * max(abs(spectrum))
        if name in ("K_local", "K_global"):
            assert np.count_nonzero(np.abs(spectrum) <= cutoff) == np.count_nonzero(spectrum > cutoff) == 6
        else:
            assert min(spectrum) > 0
        matrix_checks[name] = dict(relative_spectral=relative, symmetry_relative=symmetry,
                                   eigenvalues=spectrum.tolist(), zero_cutoff=cutoff)
        for i, j in np.ndindex(actual.shape):
            matrix_rows.append(dict(matrix=name, row=i, column=j, units="kg" if name.startswith("M") else "N/m",
                                    archived=actual[i, j], analytical=expected[i, j],
                                    difference=actual[i, j] - expected[i, j]))
    rows(output / "MATRIX_COMPARISON.csv", matrix_rows)

    gm = v.T @ (Mf @ v)
    v_mass = v / np.sqrt(np.diag(gm))
    target_k = np.diag(expected_values)
    grams = {}
    gram_rows = []
    for state, modes in (("native", v), ("mass_normalized", v_mass)):
        mass_gram, stiff_gram = modes.T @ (Mf @ modes), modes.T @ (Kf @ modes)
        exact_M = exact_gram(Mf.tolist(), modes.tolist())
        exact_K = exact_gram(Kf.tolist(), modes.tolist())
        row = dict(G_M=mass_gram.tolist(), G_K=stiff_gram.tolist(),
                   G_M_error=spectral(mass_gram - np.eye(3)), G_K_relative=matrix_rel(stiff_gram, target_k))
        grams[state] = row
        for i, j in np.ndindex((3, 3)):
            gram_rows.append(dict(state=state, row=i+1, column=j+1, G_M=mass_gram[i, j],
                                  G_M_minus_I=mass_gram[i, j] - float(i == j), G_M_exact=str(exact_M[i][j]),
                                  G_K=stiff_gram[i, j], G_K_minus_target=stiff_gram[i, j] - target_k[i, j],
                                  G_K_exact=str(exact_K[i][j])))
    rows(output / "MASS_ORTHOGONALITY.csv", gram_rows)
    assert grams["mass_normalized"]["G_M_error"] <= limits["mass_gram_spectral"]
    assert grams["mass_normalized"]["G_K_relative"] <= limits["stiffness_gram_relative_spectral"]

    solver = archive["solver"]
    assert solver["modal_residual_validation"]["status"] == "PASS_CERTIFIED"
    assert solver["eigenpair_refinement"]["iterations_performed"] == 0 and solver["dense_conversion_used"]
    gk = np.array(grams["native"]["G_K"])
    native_mass_error = np.linalg.norm(gm - np.diag(np.diag(gm))) / max(np.linalg.norm(gm), 1)
    native_stiff_error = np.linalg.norm(gk - np.diag(values * np.diag(gm))) / max(np.linalg.norm(gk), 1)
    assert native_mass_error == solver["mass_orthogonality_error"]
    assert math.isclose(native_stiff_error, solver["stiffness_diagonal_error"], abs_tol=4e-16)
    assert np.allclose(np.diag(gm), solver["modal_masses"], rtol=2e-15, atol=0)
    assert np.allclose(np.diag(gk), solver["modal_stiffnesses"], rtol=2e-15, atol=0)
    eigen_rows = []
    with localcontext() as context:
        context.prec = 80
        for i, (value, hz) in enumerate(zip(values, frequencies)):
            omega = math.sqrt(value)
            eta, legacy, denominator, rv = residual(Kf, Mf, value, v[:, i])
            eta_ref, _, _, _ = residual(ref_kf, ref_mf, value, v[:, i])
            eta_norm, _, _, _ = residual(Kf, Mf, value, v_mass[:, i])
            exact_k, exact_m = actions(Kf.tolist(), Mf.tolist(), float(value), v[:, i].tolist())
            squared = norm_square([a - b for a, b in zip(exact_k, exact_m)])
            exact_ratio = squared / max(norm_square(exact_k), norm_square(exact_m))
            exact_eta = decimal(squared).sqrt() / (decimal(norm_square(exact_k)).sqrt() + decimal(norm_square(exact_m)).sqrt())
            native_exact = solver["modal_residual_validation"]["checks"][i]
            assert exact_ratio == Fraction(native_exact["residual_ratio_squared"])
            assert exact_ratio <= Fraction(limits["native_residual_product_default"])**2
            assert math.isclose(legacy, solver["relative_residuals"][i], rel_tol=2e-14, abs_tol=1e-30)
            assert max(eta, eta_ref, eta_norm, float(exact_eta)) <= limits["independent_residual"]
            omega_80 = Decimal(float(value)).sqrt()
            hz_80 = omega_80 / (2 * PI)
            expected_value_80 = decimal(Fraction(ref["eigenvalues_s_2"][i]))
            hz_relative_80 = error(Decimal(float(hz)), Decimal(ref["frequency_Hz_80_digits"][i]))
            lambda_relative_80 = error(Decimal(float(value)), expected_value_80)
            assert max(hz_relative_80, lambda_relative_80) <= Decimal(str(limits["eigenpair_relative"]))
            assert math.isclose(hz, omega / (2 * math.pi), rel_tol=2e-15)
            eigen_rows.append(dict(
                mode=i+1, eigenvalue_s_2=value, analytical_eigenvalue_s_2=expected_values[i],
                eigenvalue_relative=error(value, expected_values[i]), omega_rad_s=omega,
                analytical_omega_rad_s=expected_omega[i], omega_relative=error(omega, expected_omega[i]),
                frequency_Hz=hz, analytical_frequency_Hz=expected_hz[i], frequency_relative=error(hz, expected_hz[i]),
                eta_archived=eta, eta_analytical=eta_ref, eta_mass_normalized=eta_norm, denominator=denominator,
                residual_UX=rv[0], residual_UY=rv[1], residual_UZ=rv[2], fixed_max_abs=max(abs(phi[[0,1,2,6,7,8,9,10,11], i])),
                native_floating=solver["relative_residuals"][i], reconstructed_native_floating=legacy,
                exact_native_ratio_squared=str(exact_ratio), exact_eta_archived=str(exact_eta),
                omega_rad_s_80=str(omega_80), frequency_from_eigenvalue_Hz_80=str(hz_80),
                frequency_relative_80=str(hz_relative_80), eigenvalue_relative_80=str(lambda_relative_80),
            ))
    rows(output / "EIGENPAIR_COMPARISON.csv", eigen_rows)

    mass_eigenvalues, mass_axes = np.linalg.eigh(Mf)
    sqrt_m = (mass_axes * np.sqrt(mass_eigenvalues)) @ mass_axes.T
    chosen = np.eye(3)[:, [1, 2, 0]]
    ref_basis = np.linalg.solve(sqrt_m, chosen)
    q = sqrt_m @ v_mass
    basis = np.linalg.qr(q[:, :2])[0]
    transcript = np.linalg.solve(sqrt_m, basis)
    single = q[:, 2:] / np.linalg.norm(q[:, 2:])
    long = np.eye(3)[:, :1]
    doublet, pd = subspace(basis, chosen[:, :2])
    longitudinal, pl = subspace(single, long)
    a, b = v[:, 2], ref_basis[:, 2]
    mac = float(abs(a @ Mf @ b)**2 / ((a @ Mf @ a) * (b @ Mf @ b)))
    assert 1 - mac <= limits["one_minus_mac"]
    exact_P = exact_projector(v[:, :2].tolist())
    exact_diff = [[x - Fraction(y) for x, y in zip(row, target)]
                  for row, target in zip(exact_P, ref["P_YZ"])]
    assert max(abs(value) for row in exact_diff for value in row) <= limits["projector_spectral"]
    subspace_rows = []
    for label, obs in (("doublet_YZ", doublet), ("simple_X", longitudinal)):
        assert obs["projector_spectral"] <= limits["projector_spectral"]
        assert max(obs["projection_spectral"], obs["reverse_projection_spectral"]) <= limits["projection_spectral"]
        subspace_rows.append(dict(space=label, rank=len(obs["singular_values"]), mac_M=mac if label == "simple_X" else "",
                                  **{key: json.dumps(val) if isinstance(val, list) else val for key, val in obs.items()}))
    rows(output / "SUBSPACE_COMPARISON.csv", subspace_rows)
    angle = math.radians(limits["rotation_deg"])
    rotations = [
        ("doublet_sign", np.diag([-1, 1])), ("doublet_permutation", np.array([[0, 1], [1, 0]])),
        ("doublet_rotation_37deg", np.array([[math.cos(angle), -math.sin(angle)], [math.sin(angle), math.cos(angle)]])),
    ]
    invariance, projectors = [], {}
    for label, tested, target, original in [
        *((label, basis @ transform, chosen[:, :2], pd) for label, transform in rotations),
        ("simple_sign", -single, long, pl),
    ]:
        metrics, projector = subspace(tested, target)
        difference = spectral(projector - original)
        assert difference <= limits["basis_invariance_spectral"]
        assert metrics["projector_spectral"] <= limits["projector_spectral"]
        assert metrics["projection_spectral"] <= limits["projection_spectral"]
        invariance.append(dict(operation=label, delta_projector_spectral=difference,
                               delta_projector_frobenius=float(np.linalg.norm(projector - original)),
                               **{key: json.dumps(val) if isinstance(val, list) else val for key, val in metrics.items()}))
        projectors[label] = projector.tolist()
    rows(output / "PROJECTION_INVARIANCE.csv", invariance)

    save(output / "MODAL_BASIS.json", dict(
        model_git_blob=provenance["model_git_blob"], model_sha256=provenance["model_sha256"],
        archive_wheel_sha256=provenance["archived_wheel_sha256"], baseline_wheel_sha256=provenance["baseline_wheel_sha256"],
        mode_layout="rows are DOFs; columns are modes 1, 2, 3", fixed_indices=archive["audit"]["boundary"]["fixed_indices"],
        free_indices=free, dofs=[dict(index=i, node=node, dof=axis) for i, (node, axis) in enumerate(expected_dofs())],
        **{name: array.tolist() for name, array in zip(names, native_matrices)},
        eigenvalues_s_2=values.tolist(), frequencies_Hz=frequencies.tolist(),
        native_vectors_global=phi.tolist(), native_vectors_free=v.tolist(), mass_normalized_vectors_free=v_mass.tolist(),
        orthonormal_yz_free=transcript.tolist(), analytical_mass_normalized_vectors_free=ref_basis.tolist(),
        sqrt_M_ff=sqrt_m.tolist(), P_YZ=pd.tolist(), P_X=pl.tolist(),
        analytical_P_YZ=ref["P_YZ"], analytical_P_X=ref["P_X"], transformed_projectors=projectors,
    ))
    save(output / "CHECKS.json", dict(
        verdict="PASS_ARCHIVED_MODAL_TRANSFER", public_calls_l03_b1=0, baseline=provenance["baseline"],
        archived_public_status=archive["status"], archived_run_verdict=archive["run_verdict"],
        archived_modal_residual_validation=solver["modal_residual_validation"]["status"],
        matrix=matrix_checks, physical_mass_kg_by_translation=physical_mass.tolist(),
        analytical_det_J_m3=det_j, archived_implied_det_J_m3=6*archived_volume, archived_volume_m3=archived_volume,
        rigid_basis_rank=6, rigid_residual_relative=rigid_residual, fixed_mode_component_max=float(np.max(abs(phi[[0,1,2,6,7,8,9,10,11]]))),
        transverse_split_Hz=float(frequencies[1] - frequencies[0]), transverse_split_s_2=float(values[1] - values[0]),
        longitudinal_gap_Hz=float(frequencies[2] - frequencies[1]), longitudinal_gap_s_2=float(values[2] - values[1]),
        max_frequency_relative_80=max(float(row["frequency_relative_80"]) for row in eigen_rows),
        max_eigenvalue_relative_80=max(float(row["eigenvalue_relative_80"]) for row in eigen_rows),
        native_max_eta=max(row["eta_archived"] for row in eigen_rows),
        native_max_residual_reproduced=max(row["reconstructed_native_floating"] for row in eigen_rows),
        gram=grams, native_mass_off_diagonal_relative=float(native_mass_error),
        native_stiffness_diagonal_relative=float(native_stiff_error),
        mass_participation=solver["effective_modal_mass"], doublet=doublet, longitudinal=longitudinal,
        longitudinal_mac_M=mac, exact_doublet_projector_difference=[[str(v) for v in row] for row in exact_diff],
        max_transform_delta=max(row["delta_projector_spectral"] for row in invariance),
    ))
    print("PASS_ARCHIVED_MODAL_TRANSFER")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=HERE)
    options = parser.parse_args()
    check(HERE, options.out)
