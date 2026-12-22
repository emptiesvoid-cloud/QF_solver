"""One registered VV3D native public solve and independent Q8/Q12 evaluation."""

import json
from pathlib import Path
import sys
import time

import numpy as np
import solveur
from solveur.api.public import FiniteElementModel, solve_model
from threadpoolctl import threadpool_info

HERE = Path(__file__).resolve().parents[1] / "l02_a3"
sys.path.insert(0, str(HERE / "family"))
sys.path.insert(0, str(HERE))
import vector_math  # noqa: E402
from experiments.wp12_vv3d_adaptive import oracle  # noqa: E402


def write(path, data):
    path.write_text(
        json.dumps(data, indent=2, allow_nan=False, default=lambda x: x.item() if isinstance(x, np.generic) else x)
        + "\n"
    )


def main(family, level, output):
    start = time.monotonic()
    if not Path(solveur.__file__).resolve().is_relative_to(Path(sys.prefix).resolve()):
        raise ValueError("product import outside isolated environment")
    pools = [p for p in threadpool_info() if p.get("user_api") == "blas"]
    if not pools or any(pool["num_threads"] != 1 for pool in pools):
        raise ValueError("BLAS threads")
    source = HERE / "family/experiments/wp12_vv3d_adaptive/prepared_20261029"
    matrix = json.loads((source / "MATRIX_NOT_AUTHORIZED.json").read_bytes())
    record = next(c for c in matrix["cases"] if c["formulation"] == family and c["level"] == level)
    mesh = json.loads((source / record["mesh_file"]).read_bytes())
    # A3-bis explicitly authorizes only the six small native diagnostic paths.
    allowed = {("TET4", 1), ("TET10", 1), ("HEX8", 1), ("HEX20", 1), ("TET4", 2), ("HEX8", 2)}
    if (family, level) not in allowed or record["dofs"] > 375 or record["free_dofs"] > 81:
        raise ValueError("cell or dimensions not registered for A3-bis")
    load_start = time.monotonic()
    load8 = vector_math.assemble_load(mesh, 8)
    load12 = vector_math.assemble_load(mesh, 12)
    delta = np.linalg.norm(load8 - load12) / max(np.linalg.norm(load12), 1e-30)
    x = np.asarray(mesh["nodes_integer"], dtype=float) / mesh["integer_coordinate_denominator"]
    exact = oracle.exact_global_balance()
    resultant = load12.sum(axis=0)
    moment = np.cross(x, load12).sum(axis=0)
    force_error = np.linalg.norm(resultant - np.asarray(exact["body_force_n"])) / np.linalg.norm(exact["body_force_n"])
    moment_error = np.linalg.norm(moment - np.asarray(exact["body_moment_origin_nm"])) / np.linalg.norm(
        exact["body_moment_origin_nm"]
    )
    if max(delta, force_error, moment_error) > 1e-6:
        raise ValueError("common Q8/Q12 load/oracle mismatch")
    write(
        output / "load-check.json",
        {
            "relative_q8_q12": delta,
            "analytic_force_error": force_error,
            "analytic_moment_error": moment_error,
            "load_seconds": time.monotonic() - load_start,
        },
    )
    elements = [{"type": family, "nodes": cell, "material": "mms"} for cell in mesh["connectivity_zero_based"]]
    fixed = [{"node": node, "dofs": ["UX", "UY", "UZ"]} for node in mesh["fixed_node_ids_all_components"]]
    loads = [
        {"node": i, "dof": axis, "value": float(load12[i, j])}
        for i in range(len(x))
        for j, axis in enumerate(("UX", "UY", "UZ"))
        if load12[i, j] != 0
    ]
    model = FiniteElementModel.from_raw(
        nodes=x.tolist(),
        elements=elements,
        materials={"mms": {"type": "isotropic_3d", "E": oracle.E_PA, "nu": oracle.NU}},
        fixed_dofs=fixed,
        loads=loads,
        analysis="linear_static",
        units={"system": "SI", "length": "m", "force": "N", "stress": "Pa"},
    )
    dofs = model.dof_manager()
    if dofs.ndof != record["dofs"] or dofs.ndof - 3 * len(fixed) != record["free_dofs"]:
        raise ValueError("model dof mismatch")
    if (
        model.analysis.type != "linear_static"
        or model.analysis.method != "direct"
        or model.analysis.parameters
        or model.verification_profile != "engineering"
    ):
        raise ValueError("unexpected public model numerical parameters")
    write(
        output / "native-started.json",
        {
            "case": record["case_id"],
            "origin": str(Path(solveur.__file__).resolve()),
            "dofs": dofs.ndof,
            "free_dofs": record["free_dofs"],
            "analysis": model.analysis.type,
            "requested_method": model.analysis.method,
            "parameters": model.analysis.parameters,
            "verification_profile": model.verification_profile,
            "enforce_policy": True,
            "blas_pools": pools,
        },
    )
    solve_start = time.monotonic()
    result = solve_model(model, enforce_policy=True)
    api_seconds = time.monotonic() - solve_start
    u = np.array(
        [
            [float(result.displacements[result.dofs.index(i, name)]) for name in ("UX", "UY", "UZ")]
            for i in range(len(x))
        ]
    )
    np.savez_compressed(
        output / "primary.npz",
        coordinates=x,
        displacements=u,
        loads=load12,
        connectivity=np.asarray(mesh["connectivity_zero_based"], dtype=np.int64),
        fixed=np.asarray(mesh["fixed_node_ids_all_components"], dtype=np.int64),
    )
    equilibrium = result.audit.equilibrium if result.audit is not None else {}
    write(
        output / "native-result.json",
        {
            "case": record["case_id"],
            "status": result.status,
            "method": result.method,
            "solver": result.solver,
            "equilibrium": equilibrium,
            "api_seconds": api_seconds,
            "boundary_max": float(np.max(np.abs(u[mesh["fixed_node_ids_all_components"]]), initial=0)),
        },
    )
    post_start = time.monotonic()
    e8 = vector_math.integrate_errors(mesh, u, 8)
    e12 = vector_math.integrate_errors(mesh, u, 12)
    for result_error in (e8, e12):
        result_error["scalar_energy_relative_error"] = (
            abs(result_error["scalar_energy_j"] - oracle.exact_energy_j()) / oracle.exact_energy_j()
        )
    keys = (
        "displacement_relative_l2",
        "energy_error_relative",
        "strain_error_relative",
        "stress_error_relative",
        "scalar_energy_relative_error",
    )
    differences = {k: abs(e8[k] - e12[k]) / max(abs(e12[k]), 1e-30) for k in keys}
    write(
        output / "metrics.json",
        {
            "case": record["case_id"],
            "mesh_sha256": record["mesh_sha256"],
            "order_8": e8,
            "order_12": e12,
            "quadrature_relative_difference": differences,
            "postprocess_seconds": time.monotonic() - post_start,
            "total_child_seconds": time.monotonic() - start,
        },
    )


if __name__ == "__main__":
    main(sys.argv[1], int(sys.argv[2]), Path(sys.argv[3]))
