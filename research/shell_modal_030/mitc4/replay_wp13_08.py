"""Read WP13-08 records and optionally reconstruct the 16×4 operators, without modal dispatch."""

import argparse
from decimal import Decimal, localcontext
import hashlib
from itertools import permutations
import json
import math
from pathlib import Path
import subprocess
import sys

import numpy as np
import scipy


ROOT = Path(__file__).resolve().parents[3]
QUALIFICATION = ROOT / "qualification" / "0_2_8"
ARCHIVE = "wp13_08_mitc4_modal_diagnostic"
BASELINE = "de837f9460bcdd0dccd3469935832b40723ea299"
MANIFEST_SHA256 = {
    ARCHIVE: "bfcbe46be3c25ae2f479f5a0ac3bc9bf1c9f7067a7fe6e9146b6e41a8791e81d",
    ARCHIVE + "_attempt1": "c3416dc2f854c344bd9c9307b908d20b607ad19e2179ac1fa5800b0dcbaf976f",
}
LENGTH, WIDTH, THICKNESS = 1.0, 0.2, 0.01
DOF_NAMES = ("UX", "UY", "UZ", "RX", "RY", "RZ")
BETA = 1.875104068711961


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def load_archive(name):
    folder = QUALIFICATION / name
    manifest_raw = (folder / "manifest.json").read_bytes()
    require(sha256(manifest_raw) == MANIFEST_SHA256[name], "Archive manifest SHA-256")
    manifest = json.loads(manifest_raw)
    evidence_raw = (folder / manifest["evidence_file"]).read_bytes()
    evidence_lf = evidence_raw.replace(b"\r\n", b"\n")
    evidence_crlf = evidence_lf.replace(b"\n", b"\r\n")
    require(sha256(evidence_crlf) == manifest["evidence_sha256"], "Producer evidence SHA-256")
    evidence = json.loads(evidence_lf)
    contract_raw = (QUALIFICATION / (ARCHIVE + "_contract.json")).read_bytes()
    require(sha256(contract_raw) == manifest["contract_sha"] == evidence["contract_sha"], "Contract SHA-256")
    historical_raw = (QUALIFICATION / "wp04_mitc_vnv.json").read_bytes()
    require(sha256(historical_raw) == evidence["historical_reference"]["historical_file_sha256"], "WP04 SHA-256")
    require(manifest["repo_sha"] == evidence["repo_sha"], "Evidence producer Git SHA")
    array_path = folder / manifest["arrays_file"]
    require(sha256(array_path.read_bytes()) == manifest["arrays_sha256"], "NPZ SHA-256")
    identifiers = {
        "producer_git_sha": evidence["repo_sha"],
        "manifest_sha256": sha256(manifest_raw),
        "contract_sha256": sha256(contract_raw),
        "historical_wp04_sha256": sha256(historical_raw),
        "evidence_checkout_sha256": sha256(evidence_raw),
        "evidence_producer_sha256": sha256(evidence_crlf),
        "arrays_sha256": manifest["arrays_sha256"],
        "historical_failure_reproduced_flag": evidence["historical_failure_reproduced"],
        "historical_replay_comparison_flag": evidence["replays"]["comparison"]["pass"],
    }
    return identifiers, evidence, json.loads(contract_raw), array_path


def require(condition, label):
    if not condition:
        raise ValueError(f"Verification failed: {label}")


def norm(values):
    return math.hypot(*(float(value) for value in values))


def mac(a, b):
    a = a / norm(a)
    b = b / norm(b)
    return float((a @ b) ** 2)


def mass_gram_metrics(gram):
    return {
        "off_diagonal_relative_frobenius": float(
            np.linalg.norm(gram - np.diag(np.diag(gram))) / max(np.linalg.norm(gram), 1.0)
        ),
        "normalization_max_absolute": float(np.max(np.abs(np.diag(gram) - 1.0))),
    }


def archived_metrics(arrays, point, contract):
    nx, ny = point["mesh"]
    prefix = f"main_m{nx}x{ny}_"
    nodes = arrays[prefix + "nodes"]
    original = arrays[prefix + "runtime_modes"]
    comparison = arrays[prefix + "oracle_modes"]
    values = arrays[prefix + "runtime_eigenvalues"]
    other_values = arrays[prefix + "oracle_eigenvalues"]
    free = nodes[:, 0] > 0.0
    dofs = int(np.count_nonzero(free) * 5)
    require(original.shape == comparison.shape == (dofs, 4), "Retained DOF counts")
    require(dofs == point["reduced_dof_count"], "Archived reduced size")
    for label, vectors, eigenvalues in (("runtime", original, values), ("oracle", comparison, other_values)):
        require(np.isfinite(vectors).all() and np.isfinite(eigenvalues).all(), "Finite pairs")
        require(np.all(eigenvalues > 0) and np.all(np.diff(eigenvalues) > 0), "Positive ordered pairs")
        require(np.all(vectors[np.argmax(abs(vectors), axis=0), np.arange(4)] > 0), "Canonical modal signs")
        np.testing.assert_array_equal(np.sqrt(eigenvalues) / math.tau, arrays[prefix + label + "_frequencies"])
        np.testing.assert_array_equal(eigenvalues, point[label + "_eigenvalues"])

    material = contract["scope"]["material"]
    reference_frequency = (BETA / LENGTH) ** 2 / math.tau * THICKNESS * math.sqrt(
        material["young_modulus_pa"] / (12 * material["density_kg_per_m3"])
    )
    x = BETA * nodes[:, 0] / LENGTH
    coefficient = (math.cosh(BETA) + math.cos(BETA)) / (math.sinh(BETA) + math.sin(BETA))
    reference_shape = np.cosh(x) - np.cos(x) - coefficient * (np.sinh(x) - np.sin(x))
    uz_original = np.zeros(len(nodes))
    uz_original[free] = original[2::5, 0]
    uz_comparison = np.zeros(len(nodes))
    uz_comparison[free] = comparison[2::5, 0]
    frequency = np.sqrt(values) / math.tau
    oracle_frequency = np.sqrt(other_values) / math.tau
    archive_ratio = np.array(point["independent_residual_numerators"]) / point["independent_residual_denominators"]
    np.testing.assert_array_equal(archive_ratio, point["independent_residuals"])
    return {
        "mesh": point["mesh"],
        "global_fixed_condensed_retained_dofs": [len(nodes) * 6, int((~free).sum() * 6), int(free.sum()), dofs],
        "runtime_frequencies_hz": frequency.tolist(),
        "oracle_frequencies_hz": oracle_frequency.tolist(),
        "positive_spectrum_minimum_relative_adjacent_gap": float(min(np.diff(values) / values[:-1])),
        "euler_bernoulli_first_hz": reference_frequency,
        "euler_bernoulli_first_runtime_relative_difference": abs(frequency[0] / reference_frequency - 1.0),
        "euler_bernoulli_first_runtime_uz_mac": mac(uz_original, reference_shape),
        "euler_bernoulli_first_oracle_uz_mac": mac(uz_comparison, reference_shape),
        "archived_norm_ratio": archive_ratio.tolist(),
        "archived_gram_metrics": mass_gram_metrics(arrays[prefix + "mass_gramian"]),
    }


def digest_array(array):
    return [str(array.dtype).encode("ascii"), repr(array.shape).encode("ascii"), array.tobytes(order="C")]


def digest_csr(matrix):
    data = [str(matrix.dtype).encode("ascii"), repr(matrix.shape).encode("ascii")]
    for array in (matrix.data, matrix.indices, matrix.indptr):
        data.extend(digest_array(array))
    return sha256(b"".join(data))


def reconstruct(nodes, contract, point):
    sys.path.insert(0, str(ROOT / "src"))
    import solveur
    from solveur.core.analyses.dynamic_reduction import DynamicDofReducer
    from solveur.core.assembly.assembler import GlobalAssembler
    from solveur.core.model import FiniteElementModel

    require(Path(solveur.__file__).resolve().is_relative_to(ROOT / "src"), "Runtime solveur origin")
    nx, ny = point["mesh"]
    x = np.linspace(0.0, LENGTH, nx + 1)
    y = np.linspace(-WIDTH / 2, WIDTH / 2, ny + 1)
    np.testing.assert_array_equal(nodes, [(xi, yi, 0.0) for xi in x for yi in y])
    elements = []
    for i in range(nx):
        for j in range(ny):
            n0, n1 = i * (ny + 1) + j, (i + 1) * (ny + 1) + j
            elements.append({"type": "MITC4", "nodes": [n0, n1, n1 + 1, n0 + 1], "material": "skin"})
    root = np.flatnonzero(nodes[:, 0] == 0.0)
    material = contract["scope"]["material"]
    model = FiniteElementModel.from_raw(
        analysis={"type": "modal", "method": "eigh", "modes": 4, "dense_modal_max_dofs": 6000,
                  "modal_residual_failure_tolerance": 1.0e-6},
        nodes=nodes.tolist(),
        elements=elements,
        materials={"skin": {"type": "shell_isotropic", "E": material["young_modulus_pa"],
                            "nu": material["poisson_ratio"], "t": THICKNESS,
                            "density": material["density_kg_per_m3"], "drilling_scale": material["drilling_scale"]}},
        fixed_dofs=[{"node": int(node), "dofs": list(DOF_NAMES)} for node in root],
    )
    assembler = GlobalAssembler()
    dofs = model.dof_manager()
    stiffness, mass, _, _ = assembler.assemble_stiffness_and_mass(model, dofs)
    fixed = assembler.fixed_indices(model, dofs)
    reduced = DynamicDofReducer.from_system(model, dofs, mass, stiffness, fixed)
    k, m = reduced.stiffness.toarray(), reduced.mass.toarray()
    hashes = {
        "global_stiffness": digest_csr(stiffness),
        "global_mass": digest_csr(mass),
        "reduced_stiffness": sha256(b"".join(digest_array(k))),
        "reduced_mass": sha256(b"".join(digest_array(m))),
    }
    require(hashes == point["matrix_digests"], f"Archived operator identity; obtained {hashes}")

    np.testing.assert_array_equal(fixed, [dofs.index(int(n), d) for n in root for d in DOF_NAMES])
    np.testing.assert_array_equal(reduced.transform.toarray(), np.eye(reduced.free.size))
    free_nodes = np.flatnonzero(nodes[:, 0] > 0.0)
    np.testing.assert_array_equal(reduced.free[reduced.massless], [dofs.index(int(n), "RZ") for n in free_nodes])
    np.testing.assert_array_equal(reduced.free[reduced.physical], [
        dofs.index(int(n), d) for n in free_nodes for d in DOF_NAMES[:-1]
    ])
    require(stiffness.shape == mass.shape == (510, 510) and k.shape == m.shape == (400, 400), "Exact matrix shapes")
    require(np.array_equal(k, k.T) and np.array_equal(m, m.T), "Reduced symmetry")
    return reduced, k, m, hashes, str(solveur.__file__)


def decimal_rows(matrix):
    return [tuple((i, Decimal.from_float(float(row[i]))) for i in np.flatnonzero(row)) for row in matrix]


def decimal_product(rows, vector):
    return [sum((value * vector[index] for index, value in row), Decimal(0)) for row in rows]


def as_decimal(values):
    return [Decimal.from_float(float(value)) for value in values]


def decimal_dot(a, b):
    return sum((x * y for x, y in zip(a, b)), Decimal(0))


def relative_residual(k_vec, m_vec, eigenvalue):
    residual = k_vec - eigenvalue * m_vec
    return norm(residual) / max(norm(k_vec), abs(float(eigenvalue)) * norm(m_vec), 1.0)


def pair_metrics(k, m, reduced, decimal_k, decimal_m, vector, eigenvalue):
    k64, m64 = k @ vector, m @ vector
    scaled_m64 = eigenvalue * m64
    r64 = k64 - scaled_m64
    eigenvalue = float(eigenvalue)
    q, d_lambda = as_decimal(vector), Decimal.from_float(eigenvalue)
    exact_k, exact_m = decimal_product(decimal_k, q), decimal_product(decimal_m, q)
    exact_r = [ki - d_lambda * mi for ki, mi in zip(exact_k, exact_m)]
    k_norm, m_norm = norm(exact_k), norm(exact_m)
    denominator = max(k_norm, abs(eigenvalue) * m_norm, 1.0)
    mass_rayleigh = decimal_dot(q, exact_m)
    rayleigh = decimal_dot(q, exact_k) / mass_rayleigh
    euclidean_best = decimal_dot(exact_m, exact_k) / decimal_dot(exact_m, exact_m)
    residual_at_rayleigh = [ki - rayleigh * mi for ki, mi in zip(exact_k, exact_m)]
    perpendicular = [ki - euclidean_best * mi for ki, mi in zip(exact_k, exact_m)]
    errors = {
        "K_matvec": norm([x - y for x, y in zip(as_decimal(k64), exact_k)]),
        "lambda_times_M_matvec": abs(eigenvalue) * norm([x - y for x, y in zip(as_decimal(m64), exact_m)]),
        "lambda_times_vector_rounding": norm([x - d_lambda * y for x, y in zip(as_decimal(scaled_m64), as_decimal(m64))]),
        "subtraction_rounding": norm([x - (y - z) for x, y, z in zip(as_decimal(r64), as_decimal(k64), as_decimal(scaled_m64))]),
        "total": norm([x - y for x, y in zip(as_decimal(r64), exact_r)]),
    }
    residual64 = relative_residual(k64, m64, eigenvalue)
    residual_sparse = relative_residual(reduced.stiffness @ vector, reduced.mass @ vector, eigenvalue)
    residual_precise = norm(exact_r) / denominator
    return {
        "lambda": float(eigenvalue),
        "numerator_precise": norm(exact_r),
        "denominator_precise": denominator,
        "K_phi_norm_precise": k_norm,
        "lambda_M_phi_norm_precise": abs(eigenvalue) * m_norm,
        "dense64_relative_residual": residual64,
        "sparse64_relative_residual": residual_sparse,
        "decimal70_relative_residual": residual_precise,
        "float64_minus_decimal70_norm_over_frozen_denominator": {
            key: value / denominator for key, value in errors.items()
        },
        "stiffness_matvec_cancellation_ratio": norm(abs(k) @ abs(vector)) / k_norm,
        "mass_matvec_cancellation_ratio": norm(abs(m) @ abs(vector)) / m_norm,
        "eta_infinity": max(abs(float(value)) for value in exact_r) / (
            (np.linalg.norm(k, np.inf) + abs(eigenvalue) * np.linalg.norm(m, np.inf)) * max(abs(vector))
        ),
        "rayleigh_lambda_delta": float(rayleigh - d_lambda),
        "rayleigh_relative_residual_at_fixed_denominator": norm(residual_at_rayleigh) / denominator,
        "least_squares_lambda_delta": float(euclidean_best - d_lambda),
        "eigenvalue_parallel_residual_over_frozen_denominator": abs(float(d_lambda - euclidean_best)) * m_norm / denominator,
        "vector_transverse_residual_over_frozen_denominator": norm(perpendicular) / denominator,
        # With ||K phi|| >= 1, each branch of the max denominator gives
        # the same sine lower bound from projecting one action on the other.
        "lower_bound_for_any_lambda_fixed_phi": norm(perpendicular) / k_norm if k_norm >= 1.0 else None,
    }


def subspace_metrics(mass, original, oracle):
    # L^T maps the mass inner product to Euclidean space. The transverse QR
    # projection measures small principal angles without arccos near one.
    lower = np.linalg.cholesky(mass)
    a, b = lower.T @ original, lower.T @ oracle
    normalized_a = a / np.linalg.norm(a, axis=0)
    normalized_b = b / np.linalg.norm(b, axis=0)
    mass_mac = (normalized_a.T @ normalized_b) ** 2
    pairing = max(permutations(range(4)), key=lambda p: sum(mass_mac[i, p[i]] for i in range(4)))
    qa, qb = np.linalg.qr(a)[0], np.linalg.qr(b)[0]
    transverse = qb - qa @ (qa.T @ qb)
    sines = np.linalg.svd(transverse, compute_uv=False)
    pair_gaps = []
    for i, j in enumerate(pairing):
        sign = np.sign(normalized_a[:, i] @ normalized_b[:, j])
        pair_gaps.append(norm(normalized_a[:, i] - sign * normalized_b[:, j]))
    return {
        "mass_mac": mass_mac.tolist(),
        "pairing_zero_based": list(pairing),
        "unit_mass_signed_pair_distances": pair_gaps,
        "mass_principal_angles_radians_descending": np.arcsin(np.clip(sines, 0.0, 1.0)).tolist(),
        "original_gram": mass_gram_metrics(original.T @ (mass @ original)),
        "oracle_gram": mass_gram_metrics(oracle.T @ (mass @ oracle)),
    }


def replay(args):
    git_head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    subprocess.run(["git", "merge-base", "--is-ancestor", BASELINE, git_head], cwd=ROOT, check=True)
    primary, evidence, contract, array_path = load_archive(ARCHIVE)
    attempt, _, _, _ = load_archive(ARCHIVE + "_attempt1")
    require(primary["arrays_sha256"] == attempt["arrays_sha256"], "NPZ identical across archived attempts")
    result = {
        "target_git_sha": BASELINE,
        "checkout_git_sha": git_head,
        "python": sys.version,
        "numpy": np.__version__,
        "scipy": scipy.__version__,
        "archive_final": primary,
        "archive_attempt1": attempt,
        "records_only": args.archive_only,
    }
    points = evidence["campaign"]["points"]
    with np.load(array_path, allow_pickle=False) as arrays:
        require(sorted(arrays.files) == evidence["arrays"]["keys"], "Exact NPZ inventory")
        suffixes = sorted(key.split("_", 2)[2] for key in arrays.files if key.startswith("main_m16x4_"))
        result["npz_suffixes"] = suffixes
        result["campaign"] = [archived_metrics(arrays, point, contract) for point in points]
        comparisons = {}
        for nx, ny in evidence["replays"]["mesh_levels"]:
            mesh = f"m{nx}x{ny}"
            comparisons[mesh] = all(
                arrays[f"main_{mesh}_{suffix}"].tobytes() == arrays[f"{replay_name}_{mesh}_{suffix}"].tobytes()
                for replay_name in ("replay1", "replay2") for suffix in suffixes
            )
        require(all(comparisons.values()), "Persisted replay arrays agree byte for byte")
        result["archived_replay_arrays_exact"] = comparisons
        first_frequencies = np.array([point["runtime_frequencies_hz"][0] for point in result["campaign"]])
        result["first_frequency_adjacent_relative_increments"] = (
            abs(np.diff(first_frequencies)) / first_frequencies[1:]
        ).tolist()
        if args.archive_only:
            return result

        subprocess.run(["git", "diff", "--quiet", BASELINE, "--", "src"], cwd=ROOT, check=True)
        point = next(point for point in points if point["mesh"] == [16, 4])
        prefix = "main_m16x4_"
        reduced, k, m, hashes, import_path = reconstruct(arrays[prefix + "nodes"], contract, point)
        original, oracle = arrays[prefix + "runtime_modes"], arrays[prefix + "oracle_modes"]
        result["reconstructed_16x4"] = {
            "solveur_origin": import_path,
            "operator_sha256": hashes,
            "global_size": reduced.full_size,
            "fixed_size": reduced.full_size - reduced.free.size,
            "condensed_and_retained_size": [len(reduced.massless), len(reduced.physical)],
            "retained_dof_first_last_global_zero_based": reduced.free[reduced.physical][[0, -1]].tolist(),
            "reduction_diagnostics": reduced.diagnostics,
            "subspaces": subspace_metrics(m, original, oracle),
            "max_abs_difference_from_lower_triangle_symmetric_matrix": {
                "K": float(np.max(np.abs(k - (np.tril(k) + np.tril(k, -1).T)))),
                "M": float(np.max(np.abs(m - (np.tril(m) + np.tril(m, -1).T)))),
            },
        }
        results = result["reconstructed_16x4"]
        with localcontext() as context:
            context.prec = 70
            decimal_k, decimal_m = decimal_rows(k), decimal_rows(m)
            for label, vectors in (("runtime", original), ("oracle", oracle)):
                values = arrays[prefix + label + "_eigenvalues"]
                results[label] = [pair_metrics(k, m, reduced, decimal_k, decimal_m, phi, lam)
                                  for phi, lam in zip(vectors.T, values)]
        reference = contract["residual_contract"]["frozen_gate"]["value"]
        results["frozen_gate"] = reference
        results["maximum_dense64_runtime"] = max(pair["dense64_relative_residual"] for pair in results["runtime"])
        results["frozen_gate_runtime_pass"] = results["maximum_dense64_runtime"] <= reference
        np.testing.assert_allclose([pair["dense64_relative_residual"] for pair in results["runtime"]],
                                   point["independent_residuals"], rtol=0.0, atol=1e-12)
        np.testing.assert_allclose([pair["sparse64_relative_residual"] for pair in results["runtime"]],
                                   point["runtime_residuals_reported"], rtol=0.0, atol=1e-12)
        np.testing.assert_allclose([pair["dense64_relative_residual"] for pair in results["oracle"]],
                                   point["oracle_residuals"], rtol=0.0, atol=1e-12)
        if args.export_operators is not None:
            with args.export_operators.open("xb") as stream:
                np.savez_compressed(
                    stream, K_r=k, M_r=m, reduced_global_dof_indices=reduced.free[reduced.physical],
                    fixed_global_dof_indices=np.setdiff1d(np.arange(reduced.full_size), reduced.free),
                    condensed_global_dof_indices=reduced.free[reduced.massless],
                    nodes=arrays[prefix + "nodes"], runtime_modes=original, oracle_modes=oracle,
                    runtime_eigenvalues=arrays[prefix + "runtime_eigenvalues"],
                    oracle_eigenvalues=arrays[prefix + "oracle_eigenvalues"],
                )
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive-only", action="store_true", help="Read and compare archived arrays without assembly")
    parser.add_argument("--export-operators", type=Path, help="Create an optional diagnostic NPZ after operator verification")
    arguments = parser.parse_args()
    if arguments.archive_only and arguments.export_operators is not None:
        parser.error("--export-operators requires verified reconstruction")
    print(json.dumps(replay(arguments), indent=2, allow_nan=False))
