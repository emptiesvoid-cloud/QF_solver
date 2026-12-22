"""Identify the weakest direction from archived strain factors. No load or solve."""

from pathlib import Path
import json
import numpy as np


def weak_mode(operators):
    with np.load(operators, allow_pickle=False) as data:
        xyz = data["coordinates"]
        free, fixed = data["free"], data["fixed"]
        A = data["preconditioner_matrix"]
        G = np.zeros((32, 98, 459))
        for g, nodes, cell in zip(G, data["pair_nodes"], data["strain_factors"], strict=True):
            ids = (3 * nodes[:, None] + np.arange(3)).ravel()
            g[:, ids] = cell
    G = G.reshape(-1, 459)[:, free]
    _, sigma, vh = np.linalg.svd(G, full_matrices=False)
    s = np.linalg.svd(A, compute_uv=False)
    tau = max(A.shape) * np.finfo(float).eps * s[0]
    tg = max(G.shape) * np.finfo(float).eps * sigma[0]
    assert np.count_nonzero(s > tau) == 431 and np.count_nonzero(sigma > tg) == 432
    v = vh[-1].copy()
    u = np.zeros(len(xyz) * 3)
    u[free] = v
    assert not np.any(u[fixed]) and abs(v @ v - 1) < 1e-12
    u = u.reshape(153, 3)
    if np.mean(u[xyz[:, 0] == 20, 2]) < 0:
        u *= -1
        v *= -1
    sections = u.reshape(3, 3, 17, 3)
    tip_profile = sections[:, :, :, 2].mean(axis=(0, 1))
    # Section slope from longitudinal displacement across the thickness.
    beta = -np.mean(sections[2, :, :, 0] - sections[0, :, :, 0], axis=0) / 0.04
    slope = np.diff(tip_profile) / 1.25
    midpoint = 0.5 * (beta[1:] + beta[:-1])
    fit = np.linalg.norm(midpoint - slope) / np.linalg.norm(slope)
    strain = (G @ v).reshape(64, 49)
    gauss = strain[:, :48].reshape(64, 8, 6)
    W = {"mean_volume": float(np.sum(strain[:, 48] ** 2)), "deviatoric_normal": float(np.sum(gauss[:, :, :3] ** 2))}
    for i, channel in enumerate(("xy", "yz", "xz"), 3):
        W[channel] = float(np.sum(gauss[:, :, i] ** 2))
    work = sum(W.values())
    assert np.all(np.diff(tip_profile) > 0) and fit < 0.02 and np.linalg.norm(u[:, 2]) > 0.999
    assert 0 < work < tau and abs(work / sigma[-1] ** 2 - 1) < 1e-6
    assert np.linalg.norm(G.T @ G - A, np.inf) / np.linalg.norm(A, np.inf) < 1e-12
    return dict(
        shape=list(G.shape),
        svd_rank_K=int(np.count_nonzero(s > tau)),
        sigma_min_K_N_m=float(s[-1]),
        tau_K_N_m=float(tau),
        sigma_min_G=float(sigma[-1]),
        tau_G=float(tg),
        rank_G=int(np.count_nonzero(sigma > tg)),
        nodal_norm_m=float(np.linalg.norm(u)),
        u_z_squared_fraction=float(u[:, 2] @ u[:, 2]),
        section_uz_m=tip_profile.tolist(),
        chord_vs_rotation_relative=float(fit),
        strain_work_J=W,
        work_J=work,
        weak_vector_sign="positive mean tip",
        work_convention="v^T K v, unit nodal Euclidean norm",
        loaded_solves=0,
    )


if __name__ == "__main__":
    import sys

    print(json.dumps(weak_mode(Path(sys.argv[1])), indent=2, allow_nan=False))
