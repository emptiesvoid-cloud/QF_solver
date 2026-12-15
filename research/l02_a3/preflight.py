"""A3 preflight: historical mesh identity, quadratures and synthetic equivalence."""

import hashlib
import json
from pathlib import Path
import sys

import numpy as np
import solveur
from threadpoolctl import threadpool_info

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "family"))
sys.path.insert(0, str(HERE))
import vector_math  # noqa: E402
from experiments.wp12_vv3d_adaptive import basis, field_error_draft, load_assembly_draft, oracle, quadrature  # noqa: E402

EXPECTED = {
    "TET4": [(48, 81, 3), (384, 375, 81), (3072, 2187, 1029)],
    "TET10": [(48, 375, 81), (384, 2187, 1029), (3072, 14739, 10125)],
    "HEX8": [(8, 81, 3), (64, 375, 81), (512, 2187, 1029)],
    "HEX20": [(8, 243, 21), (64, 1275, 405), (512, 8019, 4557)],
}


def main(output):
    site = Path(sys.prefix).resolve()
    if not Path(solveur.__file__).resolve().is_relative_to(site):
        raise ValueError("unexpected product import origin")
    pools = [p for p in threadpool_info() if p.get("user_api") == "blas"]
    if not pools or any(pool["num_threads"] != 1 for pool in pools):
        raise ValueError("BLAS thread identity")
    source = HERE / "family/experiments/wp12_vv3d_adaptive/prepared_20261029"
    matrix = json.loads((source / "MATRIX_NOT_AUTHORIZED.json").read_bytes())
    cases = []
    for item in matrix["cases"]:
        raw = (source / item["mesh_file"]).read_bytes()
        if hashlib.sha256(raw).hexdigest() != item["mesh_sha256"]:
            raise ValueError("historical mesh hash mismatch")
        m = json.loads(raw)
        n = len(m["nodes_integer"])
        fixed = m["fixed_node_ids_all_components"]
        dimensions = (len(m["connectivity_zero_based"]), 3 * n, 3 * (n - len(fixed)))
        if dimensions != EXPECTED[m["family"]][item["level"] - 1] or n != item["nodes"]:
            raise ValueError("mesh count mismatch")
        den = m["integer_coordinate_denominator"]
        boundary = [i for i, p in enumerate(m["nodes_integer"]) if any(x in (0, den) for x in p)]
        if boundary != fixed:
            raise ValueError("clamped boundary mismatch")
        determinants = [
            load_assembly_draft._affine_cell_geometry(m["family"], cell, m["nodes_integer"], den)[2]
            for cell in m["connectivity_zero_based"]
        ]
        if min(determinants) <= 0 or not np.isclose(
            min(determinants), item["affine_jacobian_min_m3"], rtol=0, atol=1e-15
        ):
            raise ValueError("cell orientation/Jacobian mismatch")
        cases.append(
            {
                "case_id": item["case_id"],
                "mesh_sha256": item["mesh_sha256"],
                "nodes": n,
                "elements": dimensions[0],
                "dofs": dimensions[1],
                "fixed_dofs": 3 * len(fixed),
                "free_dofs": dimensions[2],
                "min_det": min(determinants),
                "max_det": max(determinants),
            }
        )
    samples = np.array([[0.2, 0.3, 0.4], [0.7, 0.1, 0.9]])
    for point in samples:
        values = vector_math.exact_field(point[None, :])
        expected = oracle.field(tuple(point))
        for value, key in zip(values, ("u_m", "strain", "stress_pa", "body_force_n_m3")):
            if not np.allclose(value[0], expected[key], rtol=2e-15, atol=1e-13):
                raise ValueError("oracle vectorization mismatch")
    equivalence = []
    for family in EXPECTED:
        m = json.loads((source / f"mesh_{family.lower()}_l1.json").read_bytes())
        m["connectivity_zero_based"] = m["connectivity_zero_based"][:1]
        x = np.asarray(m["nodes_integer"], dtype=float) / m["integer_coordinate_denominator"]
        u = np.stack((x[:, 0] * 1e-5, -x[:, 1] * 2e-5, np.sin(x[:, 2]) * 4e-5), axis=1).tolist()
        for order in (8, 12):
            historical = field_error_draft.integrated_errors(m, u, order=order)
            observed = vector_math.integrate_errors(m, u, order)
            for key in (
                "displacement_relative_l2",
                "energy_error_relative",
                "strain_error_relative",
                "stress_error_relative",
                "scalar_energy_j",
            ):
                if not np.isclose(historical[key], observed[key], rtol=1e-11, atol=1e-18):
                    raise ValueError(f"historical postprocessor mismatch {family} {order} {key}")
            rule = (
                quadrature.tetrahedron_duffy_rule(order)
                if family.startswith("TET")
                else quadrature.hexahedron_rule(order)
            )
            cell = m["connectivity_zero_based"][0]
            origin, jac, det = load_assembly_draft._affine_cell_geometry(
                family, cell, m["nodes_integer"], m["integer_coordinate_denominator"]
            )
            scalar = np.zeros((len(m["nodes_integer"]), 3))
            for r, s, t, weight in rule:
                point = tuple(origin[i] + sum(jac[i][j] * (r, s, t)[j] for j in range(3)) for i in range(3))
                density = oracle.field(point)["body_force_n_m3"]
                shape = basis.shape_values(family, (r, s, t))
                for local, node in enumerate(cell):
                    for axis in range(3):
                        scalar[node, axis] += weight * det * shape[local] * density[axis]
            vector = vector_math.assemble_load(m, order)
            if not np.allclose(scalar, vector, rtol=2e-13, atol=1e-12):
                raise ValueError(f"historical load quadrature mismatch {family} {order}")
            equivalence.append({"family": family, "order": order, "historical": historical, "vectorized": observed})
    output.write_text(
        json.dumps(
            {
                "cases": cases,
                "postprocess_equivalence": equivalence,
                "fem_solve_calls": 0,
                "product_origin": str(Path(solveur.__file__).resolve()),
                "blas_pools": pools,
            },
            indent=2,
        )
        + "\n"
    )


if __name__ == "__main__":
    main(Path(sys.argv[1]))
