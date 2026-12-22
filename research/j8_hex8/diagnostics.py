"""Reconstruct J8 diagnostics on stored displacements and stiffness matrices."""

from __future__ import annotations

import hashlib
import json
import math
import os
import tempfile
from pathlib import Path
from typing import Any

import numpy as np


CASE_FILES = {
    "regular": ("regular_nu04999_nx16_result.json", "regular_nu04999_nx16_state.npz"),
    "near_degenerate": (
        "near_degenerate_nu0495_nx4_result.json",
        "near_degenerate_nu0495_nx4_state.npz",
    ),
}


FLOAT64_U = float(np.finfo(np.float64).eps / 2.0)


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def canonical_sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def gamma(k: int) -> float:
    product = k * FLOAT64_U
    if product >= 1.0:
        raise ValueError("gamma(k) is undefined for k*u >= 1")
    return product / (1.0 - product)


def compensated_matvec(matrix: np.ndarray, vector: np.ndarray) -> np.ndarray:
    """Compute each row dot product with rounded binary64 products and math.fsum."""
    a = np.asarray(matrix, dtype=np.float64)
    x = np.asarray(vector, dtype=np.float64)
    if a.ndim != 2 or x.shape != (a.shape[1],):
        raise ValueError("matrix/vector dimensions do not agree")
    return np.fromiter(
        (math.fsum(float(value) * float(component) for value, component in zip(row, x)) for row in a),
        dtype=np.float64,
        count=a.shape[0],
    )


def partitioned_residuals(
    stiffness: np.ndarray,
    force: np.ndarray,
    displacement: np.ndarray,
    fixed_mask: np.ndarray,
) -> dict[str, np.ndarray]:
    """Return residuals/reactions using the full nonzero prescribed-value partition."""
    k = np.asarray(stiffness, dtype=np.float64)
    f = np.asarray(force, dtype=np.float64)
    u = np.asarray(displacement, dtype=np.float64)
    fixed = np.asarray(fixed_mask, dtype=bool)
    if k.ndim != 2 or k.shape[0] != k.shape[1]:
        raise ValueError("stiffness must be square")
    if f.shape != (k.shape[0],) or u.shape != f.shape or fixed.shape != f.shape:
        raise ValueError("force, displacement, and fixed mask must match stiffness size")
    raw = compensated_matvec(k, u) - f
    reactions = np.zeros_like(raw)
    reactions[fixed] = raw[fixed]
    equilibrium = raw - reactions
    free = ~fixed
    # These are the partitioned equations, including K_fc*u_c for nonzero supports.
    effective_rhs = f[free] - compensated_matvec(k[np.ix_(free, fixed)], u[fixed])
    return {
        "raw_residual": raw,
        "reactions": reactions,
        "equilibrium_residual": equilibrium,
        "free_matrix": k[np.ix_(free, free)],
        "effective_free_rhs": effective_rhs,
        "free_displacement": u[free],
        "free_mask": free,
        "fixed_values": u[fixed],
    }


def _sum_components(values: np.ndarray) -> np.ndarray:
    rows = np.asarray(values, dtype=np.float64).reshape((-1, 3))
    return np.array([math.fsum(float(value) for value in rows[:, axis]) for axis in range(3)])


def _moment_sum(coordinates: np.ndarray, vectors: np.ndarray, origin: np.ndarray) -> np.ndarray:
    xyz = np.asarray(coordinates, dtype=np.float64)
    force_rows = np.asarray(vectors, dtype=np.float64).reshape((-1, 3))
    relative = xyz - np.asarray(origin, dtype=np.float64)
    components = [[], [], []]
    for point, load in zip(relative, force_rows):
        components[0].append(float(point[1]) * float(load[2]) - float(point[2]) * float(load[1]))
        components[1].append(float(point[2]) * float(load[0]) - float(point[0]) * float(load[2]))
        components[2].append(float(point[0]) * float(load[1]) - float(point[1]) * float(load[0]))
    return np.array([math.fsum(component) for component in components])


def global_balances(
    coordinates_m: np.ndarray,
    force_n: np.ndarray,
    reactions_n: np.ndarray,
    reference_length_m: float,
) -> dict[str, Any]:
    coordinates = np.asarray(coordinates_m, dtype=np.float64)
    force = np.asarray(force_n, dtype=np.float64)
    reactions = np.asarray(reactions_n, dtype=np.float64)
    external = _sum_components(force)
    support = _sum_components(reactions)
    closure = external + support
    centroid = np.array(
        [math.fsum(float(value) for value in coordinates[:, axis]) / len(coordinates) for axis in range(3)]
    )
    moment_external_origin = _moment_sum(coordinates, force, np.zeros(3))
    moment_reaction_origin = _moment_sum(coordinates, reactions, np.zeros(3))
    moment_external_centroid = _moment_sum(coordinates, force, centroid)
    moment_reaction_centroid = _moment_sum(coordinates, reactions, centroid)
    moment_origin = moment_external_origin + moment_reaction_origin
    moment_centroid = moment_external_centroid + moment_reaction_centroid
    force_scale = float(np.linalg.norm(force))  # frozen J7 used the assembled nodal vector norm
    moment_scale_terms = []
    for point, load, reaction in zip(coordinates - centroid, force.reshape((-1, 3)), reactions.reshape((-1, 3))):
        radius = math.sqrt(math.fsum(float(value) ** 2 for value in point))
        moment_scale_terms.append(radius * math.sqrt(math.fsum(float(value) ** 2 for value in load)))
        moment_scale_terms.append(radius * math.sqrt(math.fsum(float(value) ** 2 for value in reaction)))
    contribution_scale = math.fsum(moment_scale_terms)
    return {
        "external_resultant_n": external.tolist(),
        "reaction_resultant_n": support.tolist(),
        "force_closure_n": closure.tolist(),
        "force_closure_norm_n": float(np.linalg.norm(closure)),
        "j7_force_closure_relative": float(np.linalg.norm(closure) / max(force_scale, 1.0)),
        "moment_origin_external_nm": moment_external_origin.tolist(),
        "moment_origin_reaction_nm": moment_reaction_origin.tolist(),
        "moment_closure_origin_nm": moment_origin.tolist(),
        "moment_closure_origin_norm_nm": float(np.linalg.norm(moment_origin)),
        "moment_centroid_external_nm": moment_external_centroid.tolist(),
        "moment_centroid_reaction_nm": moment_reaction_centroid.tolist(),
        "moment_closure_centroid_nm": moment_centroid.tolist(),
        "moment_closure_centroid_norm_nm": float(np.linalg.norm(moment_centroid)),
        "j7_moment_force_length_relative": float(
            np.linalg.norm(moment_origin) / max(force_scale * reference_length_m, 1.0)
        ),
        "moment_contribution_scale_centroid_nm": contribution_scale,
        "moment_contribution_scaled_indicator": (
            float(np.linalg.norm(moment_centroid) / contribution_scale) if contribution_scale else 0.0
        ),
        "centroid_m": centroid.tolist(),
        "origin_transport_residual_nm": (
            moment_centroid - (moment_origin - np.cross(centroid, closure))
        ).tolist(),
    }


def energy_diagnostics(
    stiffness: np.ndarray,
    force: np.ndarray,
    displacement: np.ndarray,
    ku_compensated: np.ndarray,
) -> dict[str, float | bool]:
    u = np.asarray(displacement, dtype=np.float64)
    f = np.asarray(force, dtype=np.float64)
    ku = np.asarray(ku_compensated, dtype=np.float64)
    strain_energy_j = 0.5 * math.fsum(float(ui) * float(ki) for ui, ki in zip(u, ku))
    external_work_j = 0.5 * math.fsum(float(ui) * float(fi) for ui, fi in zip(u, f))
    delta_j = strain_energy_j - external_work_j
    relative_scale = max(abs(strain_energy_j), abs(external_work_j))
    delta_from_residual_j = 0.5 * math.fsum(
        float(ui) * float(ki - fi) for ui, ki, fi in zip(u, ku, f)
    )
    n = len(u)
    row_absolute_sums = [
        math.fsum(abs(float(a) * float(component)) for a, component in zip(row, u))
        for row in np.asarray(stiffness, dtype=np.float64)
    ]
    strain_terms = [abs(float(ui) * float(ki)) for ui, ki in zip(u, ku)]
    work_terms = [abs(float(ui) * float(fi)) for ui, fi in zip(u, f)]
    strain_evaluation_bound_j = 0.5 * 4.0 * (
        gamma(n + 1) * math.fsum(abs(float(ui)) * row_sum for ui, row_sum in zip(u, row_absolute_sums))
        + gamma(n + 2) * math.fsum(strain_terms)
    )
    work_evaluation_bound_j = 0.5 * 4.0 * gamma(n + 2) * math.fsum(work_terms)
    comparison_bound_j = strain_evaluation_bound_j + work_evaluation_bound_j
    legacy_si = abs(delta_j) / max(abs(external_work_j), 1.0)
    strain_energy_nmm = strain_energy_j * 1000.0
    external_work_nmm = external_work_j * 1000.0
    delta_nmm = delta_j * 1000.0
    legacy_nmm = abs(delta_nmm) / max(abs(external_work_nmm), 1.0)
    return {
        "strain_energy_j": strain_energy_j,
        "external_work_j": external_work_j,
        "energy_delta_j": delta_j,
        "energy_delta_from_residual_identity_j": delta_from_residual_j,
        "energy_identity_evaluation_bound_j": comparison_bound_j,
        "strain_energy_evaluation_bound_j": strain_evaluation_bound_j,
        "external_work_evaluation_bound_j": work_evaluation_bound_j,
        "legacy_metric_si": legacy_si,
        "strain_energy_nmm": strain_energy_nmm,
        "external_work_nmm": external_work_nmm,
        "legacy_metric_nmm": legacy_nmm,
        "legacy_metric_nmm_to_si_ratio": legacy_nmm / legacy_si if legacy_si else 1.0,
        "prospective_unit_covariant_indicator": abs(delta_j) / relative_scale if relative_scale else 0.0,
    }


def backward_error_inf(matrix: np.ndarray, vector: np.ndarray, rhs: np.ndarray) -> dict[str, float]:
    a = np.asarray(matrix, dtype=np.float64)
    x = np.asarray(vector, dtype=np.float64)
    b = np.asarray(rhs, dtype=np.float64)
    residual = compensated_matvec(a, x) - b
    a_inf = max(math.fsum(abs(float(value)) for value in row) for row in a)
    denominator = a_inf * float(np.max(np.abs(x))) + float(np.max(np.abs(b)))
    eta = float(np.max(np.abs(residual)) / denominator) if denominator else 0.0
    limit = 20.0 * gamma(a.shape[0] + 1)
    return {
        "residual_inf": float(np.max(np.abs(residual))),
        "backward_error_inf": eta,
        "indicator_limit": limit,
        "within_backward_error_indicator": eta <= limit,
    }


def _write_json_atomic(path: Path, payload: dict[str, Any]) -> None:
    encoded = (json.dumps(payload, sort_keys=True, indent=2, allow_nan=False) + "\n").encode("utf-8")
    with tempfile.NamedTemporaryFile(dir=path.parent, prefix=path.name + ".", suffix=".tmp", delete=False) as stream:
        temp_path = Path(stream.name)
        stream.write(encoded)
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(temp_path, path)


def method_checkpoint_snapshot(
    initial: dict[str, Any],
    completed_methods: dict[str, dict[str, Any]],
    execution_status: str,
) -> dict[str, Any]:
    """Build a durable checkpoint while retaining every earlier method record."""
    checkpoint = dict(initial)
    checkpoint["methods"] = dict(completed_methods)
    checkpoint["execution_status"] = execution_status
    return checkpoint


def _state_metrics(
    stiffness: np.ndarray,
    force: np.ndarray,
    displacement: np.ndarray,
    fixed_mask: np.ndarray,
    coordinates: np.ndarray,
    reference_length_m: float,
) -> dict[str, Any]:
    partition = partitioned_residuals(stiffness, force, displacement, fixed_mask)
    balances = global_balances(coordinates, force, partition["reactions"], reference_length_m)
    energy = energy_diagnostics(stiffness, force, displacement, compensated_matvec(stiffness, displacement))
    energy["prescribed_support_values_are_zero"] = bool(np.all(partition["fixed_values"] == 0.0))
    backward = backward_error_inf(
        partition["free_matrix"], partition["free_displacement"], partition["effective_free_rhs"]
    )
    return {
        "free_residual_norm_n": float(np.linalg.norm(partition["equilibrium_residual"][partition["free_mask"]])),
        "free_residual_relative_to_force_norm": float(
            np.linalg.norm(partition["equilibrium_residual"][partition["free_mask"]])
            / max(float(np.linalg.norm(force)), 1.0)
        ),
        "max_prescribed_displacement_m": float(np.max(np.abs(partition["fixed_values"]))),
        "backward_error": backward,
        "balances": balances,
        "energy": energy,
        "raw_residual_n": partition["raw_residual"],
        "reactions_n": partition["reactions"],
        "equilibrium_residual_n": partition["equilibrium_residual"],
    }
