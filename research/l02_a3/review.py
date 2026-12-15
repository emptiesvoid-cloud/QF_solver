"""Independent historical Q8 replay of an archived native displacement."""

import json
from pathlib import Path
import sys
import time

import numpy as np

root = Path(sys.argv[1])
case = sys.argv[2]
out = Path(sys.argv[3])
start = time.monotonic()
sys.path.insert(0, str(root / "frozen/research/l02_a3/family"))
from experiments.wp12_vv3d_adaptive import field_error_draft, oracle  # noqa: E402

family, level = case.split("-")
source = root / "frozen/research/l02_a3/family/experiments/wp12_vv3d_adaptive/prepared_20261029"
mesh = json.loads((source / f"mesh_{family.lower()}_l{level}.json").read_bytes())
recorded = json.loads((root / case / "metrics.json").read_bytes())["order_8"]
with np.load(root / case / "primary.npz", allow_pickle=False) as archive:
    displacement = archive["displacements"]
    loads = archive["loads"]
    xyz = archive["coordinates"]
    fixed = archive["fixed"]
    assert np.array_equal(archive["connectivity"], np.asarray(mesh["connectivity_zero_based"]))
    assert np.array_equal(xyz, np.asarray(mesh["nodes_integer"], dtype=float) / mesh["integer_coordinate_denominator"])
    assert np.array_equal(fixed, np.asarray(mesh["fixed_node_ids_all_components"]))
    assert np.max(np.abs(displacement[fixed]), initial=0) == 0
    resultant = loads.sum(axis=0)
    moment = np.cross(xyz, loads).sum(axis=0)
    exact = oracle.exact_global_balance()
    load_force_relative = float(
        np.linalg.norm(resultant - exact["body_force_n"]) / np.linalg.norm(exact["body_force_n"])
    )
    load_moment_relative = float(
        np.linalg.norm(moment - exact["body_moment_origin_nm"]) / np.linalg.norm(exact["body_moment_origin_nm"])
    )
    observed = field_error_draft.integrated_errors(mesh, displacement.tolist(), order=8)
keys = (
    "displacement_relative_l2",
    "energy_error_relative",
    "strain_error_relative",
    "stress_error_relative",
    "scalar_energy_j",
)
diffs = {key: abs(recorded[key] - observed[key]) / max(abs(observed[key]), 1e-30) for key in keys}
if max(diffs.values()) > 1e-9 or max(load_force_relative, load_moment_relative) > 1e-6:
    raise ValueError(f"independent replay disagreement: {diffs}")
out.write_text(
    json.dumps(
        {
            "case": case,
            "historical_scalar_Q8": observed,
            "relative_differences": diffs,
            "load_force_relative": load_force_relative,
            "load_moment_relative": load_moment_relative,
            "global_solves": 0,
            "seconds": time.monotonic() - start,
        },
        indent=2,
    )
    + "\n"
)
