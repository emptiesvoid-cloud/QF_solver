"""Frozen inputs and historic R4 assertions for the 1 m HEX20 patch."""

from __future__ import annotations

import math

import numpy as np

YOUNG = 210.0e9
POISSON = 0.3
STRAIN = 1.0e-4
CORNERS = np.array(
    [
        [0, -0.5, -0.5],
        [1, -0.5, -0.5],
        [1, 0.5, -0.5],
        [0, 0.5, -0.5],
        [0, -0.5, 0.5],
        [1, -0.5, 0.5],
        [1, 0.5, 0.5],
        [0, 0.5, 0.5],
    ]
)
EDGES = ((0, 1), (0, 3), (0, 4), (1, 2), (1, 5), (2, 3), (2, 6), (3, 7), (4, 5), (4, 7), (5, 6), (6, 7))
NODES = np.vstack([CORNERS, [CORNERS[list(edge)].mean(axis=0) for edge in EDGES]])
FIXED_NODES = (0, 3, 4, 7, 9, 10, 15, 17)
NORMALS = np.array([[0, 0, -1], [0, 0, 1], [0, -1, 0], [1, 0, 0], [0, 1, 0], [-1, 0, 0]])
LAMBDA = YOUNG * POISSON / ((1.0 + POISSON) * (1.0 - 2.0 * POISSON))
MU = YOUNG / (2.0 * (1.0 + POISSON))
STRESS = np.array([(LAMBDA + 2.0 * MU) * STRAIN, LAMBDA * STRAIN, LAMBDA * STRAIN, 0, 0, 0])
TRACTIONS = NORMALS * STRESS[:3]
AFFINE = np.column_stack((STRAIN * NODES[:, 0], np.zeros((20, 2)))).ravel()
ENERGY = float(0.5 * STRESS[0] * STRAIN)

CRITERIA = {
    "displacement_m": {"rtol": 1.0e-10, "atol": 1.0e-13},
    "stress_Pa": {"rtol": 1.0e-10, "atol": 1.0e-4},
    "energy_relative_to_reference": 1.0e-10,
    "free_relative_residual": 1.0e-10,
    "force_balance_relative_error": 1.0e-12,
    "moment_balance_relative_error": 1.0e-12,
    "linear_energy_identity_relative_error": 1.0e-10,
}


def model_inputs() -> dict:
    return {
        "nodes": NODES.tolist(),
        "elements": [{"type": "HEX20", "nodes": list(range(20)), "material": "steel"}],
        "materials": {"steel": {"type": "isotropic_3d", "E": YOUNG, "nu": POISSON}},
        "fixed_dofs": [{"node": node, "dofs": ["UX", "UY", "UZ"]} for node in FIXED_NODES],
        "distributed_loads": [
            {
                "type": "surface_traction",
                "element": 0,
                "face": face,
                "value": traction.tolist(),
                "coordinate_system": "global",
            }
            for face, traction in enumerate(TRACTIONS[:5])
        ],
        "units": {"length": "m", "force": "N", "stress": "Pa"},
    }


def historical_checks(observed: dict) -> dict[str, bool]:
    """Evaluate every C1 predicate on one captured result, including late checks."""
    u = np.asarray(observed["displacements"])
    stress = np.asarray(observed["stress"])
    equilibrium = observed["equilibrium"]
    energy_tolerance = CRITERIA["energy_relative_to_reference"] * ENERGY
    return {
        "result_status": observed["status"] == "PASS",
        "mesh_status": observed["mesh_status"] == "PASS",
        "case_size": observed["node_count"] == 20 and observed["element_count"] == 1 and u.shape == (60,),
        "finite_displacements": bool(np.isfinite(u).all()),
        "affine_displacements": u.shape == (60,) and bool(np.allclose(u, AFFINE, **CRITERIA["displacement_m"])),
        "recovered_stress": stress.shape == (6,) and bool(np.allclose(stress, STRESS, **CRITERIA["stress_Pa"])),
        "internal_energy": abs(equilibrium["secant_internal_energy"] - ENERGY) <= energy_tolerance,
        "external_work": abs(equilibrium["external_work_at_final_load"] - 2.0 * ENERGY) <= energy_tolerance,
        **{
            name: math.isfinite(equilibrium[name]) and 0 <= equilibrium[name] <= CRITERIA[name]
            for name in (
                "free_relative_residual",
                "force_balance_relative_error",
                "moment_balance_relative_error",
                "linear_energy_identity_relative_error",
            )
        },
        "solver_converged": observed["converged"] is True,
    }
