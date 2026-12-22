"""Check a regular-l2 result against the independent manufactured solution."""

import argparse
from collections import Counter
import hashlib
from itertools import product
import json
from math import fsum
from pathlib import Path

import numpy as np
from numpy.polynomial.legendre import leggauss

import reference as exact

HERE = Path(__file__).resolve().parent
CRITERIA = HERE.parents[1] / "qualification/hex20_regular_l2/criteria.json"
MODEL = HERE / "regular-l2.json"
MODEL_SHA256 = "97b589bd793697c5d6513cf390bb250459f66b0d4fa3f5fc8491ba436ba3eb78"


def read(path):
    return json.loads(path.read_bytes())


def nodal_resultant(vectors):
    return np.array([fsum(column) for column in vectors.T])


def recover_force(coords, cells, displacement, order):
    """Independent elastic virtual work, using only displacements and geometry."""
    x = coords[cells]
    u = displacement[cells]
    mu = float(exact.E / (2 * (1 + exact.NU)))
    lame = float(exact.E * exact.NU / ((1 + exact.NU) * (1 - 2*exact.NU)))
    local = np.zeros_like(u)
    for _, gradient, weight in exact.quadrature(order):
        jac = x.transpose(0, 2, 1) @ gradient
        grad_basis = gradient @ np.linalg.inv(jac)
        grad_u = u.transpose(0, 2, 1) @ grad_basis
        sigma = mu * (grad_u + grad_u.transpose(0, 2, 1))
        sigma[:, range(3), range(3)] += lame * np.trace(grad_u, axis1=1, axis2=2)[:, None]
        local += (grad_basis @ sigma) * (weight * np.linalg.det(jac))[:, None, None]
    internal = np.zeros_like(displacement)
    np.add.at(internal, cells, local)
    return internal


def stress_error(nodes, cells, element_results):
    if len(element_results) != len(cells):
        raise ValueError("Incomplete HEX20 stress result")
    xt, wt = leggauss(3)
    rules = list(product(zip(xt[::-1], wt[::-1]), repeat=3))
    summed_error = summed_stress = 0.0
    coordinate_error = weight_error = 0.0
    maxima = np.zeros(6)
    shear_weight = np.array([1., 1., 1., 2., 2., 2.])
    for index, (cell, element) in enumerate(zip(cells, element_results, strict=True)):
        if element["element"] != index or element["type"] != "HEX20" or len(element["integration_points"]) != 27:
            raise ValueError(f"Incomplete or unordered HEX20 stress result at element {index}")
        coords = nodes[cell]
        for point_index, (rule, row) in enumerate(zip(rules, element["integration_points"], strict=True)):
            if row["index"] != point_index:
                raise ValueError("Unexpected Gauss point index")
            natural, weights = np.array(rule).T
            np.testing.assert_allclose(row["natural_coordinates"], natural, rtol=0, atol=2e-15)
            basis, gradient = exact.shape((1 + natural) / 2)
            xyz = basis @ coords
            weight = np.linalg.det(coords.T @ gradient) / 8 * np.prod(weights)
            measured = np.array(row["stress"])
            if measured.shape != (6,) or not np.all(np.isfinite(measured)):
                raise ValueError("Expected six finite Cauchy stress components")
            reference = exact.stress(xyz)
            error = measured - reference
            coordinate_error = max(coordinate_error, float(np.max(np.abs(xyz - row["coordinates"]))))
            weight_error = max(weight_error, abs(weight - row["weight"]) / weight)
            summed_error += weight * np.dot(shear_weight, error**2)
            summed_stress += weight * np.dot(shear_weight, reference**2)
            maxima = np.maximum(maxima, abs(error))
    return {
        "stress_l2_relative_error": float(np.sqrt(summed_error / summed_stress)),
        "stress_component_max_error_Pa": maxima.tolist(),
        "gauss_coordinate_max_m": coordinate_error,
        "gauss_weight_relative_max": float(weight_error),
    }


def assess(raw, ref, dto):
    criteria = read(CRITERIA)
    limits = criteria["all_cases"] | criteria["limits"]["regular"]

    nodes = np.array(raw["nodes"])
    cells = np.array([row["nodes"] for row in raw["elements"]])
    fixed = {(row["node"], name) for row in raw["fixed_dofs"] for name in row["dofs"]}
    mask = np.array([[(node, name) in fixed for name in exact.DOFS] for node in range(len(nodes))])
    if len(dto["displacements"]) != len(nodes):
        raise ValueError("Incomplete displacement result")
    displacement = np.zeros_like(nodes)
    for i, row in enumerate(dto["displacements"]):
        if row["node"] != i or set(row["dofs"]) != set(exact.DOFS):
            raise ValueError("Unexpected displacement ordering or DOF names")
        displacement[i] = [row["dofs"][dof] for dof in exact.DOFS]
    if not np.all(np.isfinite(displacement)):
        raise ValueError("Nonfinite displacement result")
    equilibrium = dto["audit"]["equilibrium"]
    reactions = np.zeros_like(nodes)
    reported = set()
    for row in equilibrium["reactions"]:
        key = (row["node"], row["dof"])
        if key in reported or key not in fixed:
            raise ValueError("Unexpected audit reaction DOF")
        reported.add(key)
        reactions[key[0], exact.DOFS.index(key[1])] = row["value"]
    if reported != fixed or not np.all(np.isfinite(reactions)):
        raise ValueError("Incomplete reaction result")
    expected_reactions = np.zeros_like(nodes)
    force = np.zeros_like(nodes)
    for i, f in ref["left_reactions_N"].items():
        expected_reactions[int(i), 0] = float(exact.Q(f))
    for i, f in ref["right_loads_N"].items():
        force[int(i), 0] = float(exact.Q(f))
    residual = recover_force(nodes, cells, displacement, 3) - force
    residual_q8 = recover_force(nodes, cells, displacement, 8) - force
    force_scale = max(float(np.linalg.norm(force[~mask])), 1.0)
    reaction_scale = ref["traction_l1_scale_N"]
    moment_ref = np.array([0., 0., ref["support_moment_z_Nm"]])
    moment = nodal_resultant(np.cross(nodes, reactions))
    resultant = nodal_resultant(reactions)
    tip = displacement[ref["tip_node"], 1]
    energy = float(equilibrium["secant_internal_energy"])
    metrics = {
        "tip_uy_m": float(tip),
        "tip_relative_error": float(abs(tip/ref["tip_uy_m"] - 1)),
        "max_nodal_displacement_error_m": float(np.max(np.abs(displacement - exact.displacement(nodes)))),
        "internal_energy_J": energy,
        "energy_relative_error": abs(energy/ref["internal_energy_J"] - 1),
        "reaction_l2_relative_error": float(np.linalg.norm(reactions - expected_reactions) / np.linalg.norm(expected_reactions)),
        "support_displacement_max_m": float(np.max(np.abs(displacement[mask]))),
        "support_resultant_N": resultant.tolist(),
        "support_moment_Nm": moment.tolist(),
        "support_force_relative_error": float(np.linalg.norm(resultant) / reaction_scale),
        "support_moment_relative_error": float(np.linalg.norm(moment - moment_ref) / np.linalg.norm(moment_ref)),
        "free_independent_residual_N": float(np.linalg.norm(residual[~mask])),
        "free_independent_residual_relative": float(np.linalg.norm(residual[~mask]) / force_scale),
        "free_q8_residual_relative": float(np.linalg.norm(residual_q8[~mask]) / force_scale),
        "free_public_residual_relative": equilibrium["free_relative_residual"],
        "independent_reaction_agreement_relative": float(np.linalg.norm((reactions - residual)[mask]) / reaction_scale),
        **stress_error(nodes, cells, dto["element_results"]),
    }
    checks = {name: bool(np.isfinite(metrics[name]) and metrics[name] <= limit) for name, limit in limits.items()}
    audits = dict(Counter(row["status"] for row in dto["audit"]["checks"]))
    verdict = dto["qualification_summary"]["status"]
    solves = dto["status"] == "PASS" and dto["solver"].get("converged") is True
    return {
        "case": "regular-l2", "public_verdict": verdict, "solver": dto["status"], "converged": solves,
        "audit_counts": audits, "metrics": metrics, "limits": limits, "checks": checks,
        "pass": bool(solves and verdict in {"PASS", "WARNING"}
                     and not audits.get("FAIL") and all(checks.values())),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--result", type=Path, help="Full JSON exported by qf-solver solve")
    args = parser.parse_args()
    model, ref = exact.build(2, False)
    if hashlib.sha256(MODEL.read_bytes()).hexdigest() != MODEL_SHA256 or read(MODEL) != model:
        raise ValueError("Frozen regular-l2 model differs from its reference")
    if args.result is None:
        print(f"Frozen model verified: {len(model['nodes'])} nodes, {len(model['elements'])} HEX20")
        return 0
    assessment = assess(model, ref, read(args.result))
    print(json.dumps(assessment, indent=2, allow_nan=False))
    return 0 if assessment["pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
