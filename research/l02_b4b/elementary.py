"""Measure the actual product path using the frozen B4a test functions."""

import csv
import json
from pathlib import Path
import sys

import numpy as np
from numpy.linalg import norm
from threadpoolctl import threadpool_info

home, out = map(Path, sys.argv[1:3])
repo = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(repo / "src"), str(home / "B4a"), str(repo / "tests/unit")]

from common import HERE, PARTS, save
from geometry import geometry
from mechanics import arbitrary, operator_gap, scaling, test_operator, transport
from study import invariance
from solveur.core.dofs import DofManager, SHELL_DOFS
from solveur.core.model import FiniteElementModel
from solveur.elements.shell.mitc4 import MITC4Element, ShellMaterial
from solveur.post.audit import PostProcessingAuditor
from solveur.post.stress import StressPostProcessor
from test_mitc4_transport import test_mitc4_physical_transport
import solveur

assert Path(solveur.__file__).resolve().is_relative_to(repo / "src")
assert threadpool_info() and all(p["num_threads"] == 1 for p in threadpool_info())
test_mitc4_physical_transport()
print("unit node test_mitc4_physical_transport passed", flush=True)
frozen = json.loads((home / "historical/witnesses.json").read_bytes())
el = MITC4Element(ShellMaterial(**frozen["material"]))
records = {
    k: {field: np.array(value) if isinstance(value, list) else value for field, value in w.items()}
    for k, w in frozen["records"].items()
}
dofs = DofManager.from_node_requirements({i: set(SHELL_DOFS) for i in range(4)})
post = StressPostProcessor()
parts = (*PARTS, "total")
rows, ops, geom, stores = [], {}, {}, {}


def recovery(w, b):
    model = FiniteElementModel.from_raw(
        nodes=w["x"].tolist(),
        elements=[dict(type="MITC4", nodes=[0, 1, 2, 3], material="m")],
        materials={"m": dict(type="shell_isotropic", **frozen["material"])},
    )
    m = el.material
    h = w["h"]
    gaps = []
    status = set()
    samples = np.vstack((w["physical"][0], w["probes"]))
    b["fields"] = b["strain"] @ (samples @ b["T"].T).T
    center = []
    for j, u in enumerate(samples):
        v = b["T"] @ u
        audit, frame = PostProcessingAuditor._calculation_displacement(model, model.elements[0], u)
        assert frame == "mitc4_midplane_local"
        r = post.element_results(model, dofs, u)[0]
        nodal = post.nodal_results(model, [r])
        assert len(nodal) == 4
        for row in nodal:
            defined = row["shell_recovery"]["status"] == "defined"
            status.add(row["shell_recovery"]["status"])
            assert all(
                (name in row) == defined
                for name in (
                    "membrane_strain",
                    "curvature",
                    "shear_strain",
                    "shell_top_von_mises",
                    "shell_bottom_von_mises",
                )
            )
        e, k, g = np.split(b["fields"][4, :8, j], [3, 6])
        coord = max(
            np.max(abs(np.array([a["coordinates"] for a in r["nodal_results"]]) - w["x"])),
            norm(r["integration_points"][0]["coordinates"] - w["centroid"]),
        )
        assert coord <= 1e-14
        err = [
            norm((v - audit) / b["D"]) / h,
            norm(r["local_frame"] - w["frame"]),
            norm(r["membrane_strain"] - e),
            h * norm(r["curvature"] - k),
            norm(r["shear_strain"] - g),
            norm(r["membrane_force"] - m.membrane_matrix @ e) / (m.E * m.t),
            norm(r["bending_moment"] - m.bending_matrix @ k) / (m.E * m.t**2),
            norm(r["shear_force"] - m.shear_matrix @ g) / (m.E * m.t),
        ]
        for face, z in zip(r["shell_faces"], [-m.t / 2, m.t / 2], strict=True):
            assert face["z"] == z
            err.extend(
                [norm(face["strain"] - (e + z * k)), norm(face["stress"] - m.membrane_matrix @ (e + z * k) / m.t) / m.E]
            )
        gaps.append(err)
        center.append(r)
    b["center_gaps"] = np.array(gaps)
    return dict(max_gap=np.max(gaps), nodal=sorted(status), center=center)


for name, w in records.items():
    x = w["x"]
    R, xy, T = el.calculation_map(x)
    A = el.transform_dofs(R)
    H = np.linalg.solve(A, T)
    D = scaling(w["h"])
    assert np.array_equal(R, w["frame"]) and np.array_equal(xy, w["xy"])
    b = stores[name] = dict(A=A, H=H, T=T, D=D, x=x, xp=w["xp"], xy=xy, d=w["d"], R=R)
    geom[name] = geometry(el, w, b)
    plan = el.stiffness_local_components(xy)
    plan["total"] = el.stiffness_local(xy)
    actual = el.stiffness_components(x)
    actual["total"] = el.stiffness(x)
    metrics = ops[name] = {}
    with np.load(home / "historical" / (name + ".npz")) as previous:
        assert np.array_equal(previous["mass"], el.mass(x))
        for tag, U in (("N", A), ("C", T)):
            obj = metrics[tag] = {}
            for k in parts:
                K = b[tag + "_" + k] = previous[k] if tag == "N" else actual[k]
                b["local_" + k] = plan[k]
                obj[k] = test_operator(K, plan[k], U, D, w, tag, name, k, b, rows)
            obj["partition_gap"] = max(
                abs(sum(obj[k]["probes"]["energy_J"] for k in PARTS) / obj["total"]["probes"]["energy_J"] - 1)
            )
            obj["sum_gap"] = operator_gap(sum(b[tag + "_" + k] for k in PARTS), b[tag + "_total"], D)
    ref = A @ transport(w["d"])
    gap = {k: operator_gap(actual[k], ref.T @ plan[k] @ ref, D) for k in parts}
    if (HERE / "data" / (name + ".npz")).exists():
        with np.load(HERE / "data" / (name + ".npz")) as archived:
            assert all(np.array_equal(archived["local_" + k], plan[k]) for k in parts)
            gap.update({"B4a_" + k: operator_gap(actual[k], archived["C_" + k], D) for k in parts})
    diff = {k: operator_gap(actual[k], b["N_" + k], D) for k in parts}
    exact = {k: actual[k].tobytes() == b["N_" + k].tobytes() for k in parts}
    a = arbitrary(w, D, A, T, b)
    fields = recovery(w, b)
    q = np.einsum("i,oij->oj", np.array([2, -1, 3]) / np.sqrt(14), w["physical"][:, 3:6]) / D
    S = actual["total"] * np.outer(D, D)
    combined = max(norm(q @ S.T, axis=1) / norm(q, axis=1) / norm(S, 2))
    tgap = norm((T - ref) * D[None, :] / D[:, None], 2)
    same_inertia = all(metrics["C"][k]["spectral"]["rank"] == metrics["N"][k]["spectral"]["rank"] for k in parts)
    passed = bool(
        all(
            all(metrics[tag][k]["passed"] for k in parts)
            and metrics[tag]["sum_gap"] <= 1e-10
            and metrics[tag]["partition_gap"] <= 1e-8
            for tag in ("N", "C")
        )
        and same_inertia
        and max(tgap, combined, fields["max_gap"], a["work"], diff["bending"], diff["shear"], *gap.values()) <= 1e-10
        and max(a["force_P"], a["moment_PL"]) <= 1e-8
        and geom[name]["projection_gap_m"] <= 1e-14
        and (not np.array_equal(T, A) or all(exact.values()))
        and (name != "M1" or (min(diff["membrane"], diff["drilling"]) > 1e-10 and fields["nodal"] == ["non_coplanar"]))
        and (name not in ("control", "regular", "plane") or (diff["total"] <= 1e-10 and fields["nodal"] == ["defined"]))
    )
    metrics.update(
        arbitrary=a,
        reference=gap,
        changes=diff,
        binary=exact,
        exact_map=np.array_equal(A, T),
        inertia=same_inertia,
        combined=combined,
        map_gap=tgap,
        fields=fields,
        passed=passed,
    )
    np.savez_compressed(out / (name + ".npz"), **b)
    print(name, passed, metrics["C"]["total"]["rigid"]["physical_max"], diff["total"], fields["nodal"], flush=True)

inv = invariance(records, stores)
save("invariance.json", inv)
save("operators.json", ops)
save("geometry.json", geom)
with (out / "ELEMENTARY_TESTS.csv").open("x", encoding="utf-8", newline="") as f:
    writer = csv.writer(f, lineterminator="\n")
    writer.writerow(
        "case operator points origin mode action_ratio null_distance energy_J F_P M_PL virtual_probe1_J origin_gap".split()
    )
    writer.writerows(rows)
assert all(m["passed"] for m in ops.values()) and inv["passed"]
