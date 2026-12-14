"""A3-bis no-solve preflight, including constructed public model inventories."""

import importlib.metadata
import json
from pathlib import Path
import sys

import numpy as np
import qf_solver
import solveur
from solveur.api.public import FiniteElementModel

HERE = Path(__file__).resolve().parents[1] / "l02_a3"
sys.path.insert(0, str(HERE))
import preflight as prior  # noqa: E402


def main(output):
    prior.main(output)
    report = json.loads(output.read_text(encoding="utf-8"))
    source = HERE / "family/experiments/wp12_vv3d_adaptive/prepared_20261029"
    matrix = json.loads((source / "MATRIX_NOT_AUTHORIZED.json").read_bytes())
    allowed = {("TET4", 1), ("TET10", 1), ("HEX8", 1), ("HEX20", 1), ("TET4", 2), ("HEX8", 2)}
    inventories = []
    for record in matrix["cases"]:
        family, level = record["formulation"], record["level"]
        if (family, level) not in allowed:
            continue
        mesh = json.loads((source / record["mesh_file"]).read_bytes())
        x = np.asarray(mesh["nodes_integer"], dtype=float) / mesh["integer_coordinate_denominator"]
        elements = [{"type": family, "nodes": c, "material": "mms"} for c in mesh["connectivity_zero_based"]]
        fixed = [{"node": i, "dofs": ["UX", "UY", "UZ"]} for i in mesh["fixed_node_ids_all_components"]]
        model = FiniteElementModel.from_raw(
            nodes=x.tolist(),
            elements=elements,
            materials={"mms": {"type": "isotropic_3d", "E": 1e6, "nu": 0.30}},
            fixed_dofs=fixed,
            loads=[],
            analysis="linear_static",
            units={"system": "SI", "length": "m", "force": "N", "stress": "Pa"},
        )
        total, constrained = model.dof_manager().ndof, 3 * len(fixed)
        free = total - constrained
        if (
            model.analysis.type != "linear_static"
            or model.analysis.method != "direct"
            or model.analysis.parameters
            or model.verification_profile != "engineering"
        ):
            raise ValueError(f"constructed model numerical parameters mismatch: {family}-{level}")
        if (
            (len(elements), total, constrained, free)
            != (record["elements"], record["dofs"], record["fixed_dofs"], record["free_dofs"])
            or total > 375
            or free > 81
        ):
            raise ValueError(f"constructed model inventory mismatch: {family}-{level}")
        inventories.append(
            {
                "case": f"{family}-{level}",
                "mesh_sha256": record["mesh_sha256"],
                "nodes": len(x),
                "elements": len(elements),
                "total_dofs": total,
                "fixed_dofs": constrained,
                "free_dofs": free,
                "static_path_prediction_not_runtime_trace": {
                    "rank_reduced_order_if_applicable": free if total <= 180 else None,
                    "spd_reduced_order_if_applicable": free if free <= 256 else None,
                    "audit_global_order_if_eligible": total if total <= 200 else None,
                    "audit_reduced_order_if_eligible": free if free <= 200 else None,
                },
            }
        )
    if len(inventories) != 6:
        raise ValueError("six registered models required")
    report["a3_bis"] = {
        "public_models_without_solve": inventories,
        "fem_solve_calls": 0,
        "origins": {
            "solveur": str(Path(solveur.__file__).resolve()),
            "qf_solver": str(Path(qf_solver.__file__).resolve()),
        },
        "versions": {
            name: importlib.metadata.version(name)
            for name in ("qf-solver", "numpy", "scipy", "pytest", "psutil", "threadpoolctl")
        },
    }
    output.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
