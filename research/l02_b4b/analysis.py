"""Supplementary inspection of the four new saved states. No product import or solve."""

from pathlib import Path
import csv
import json
import sys

import numpy as np
from scipy.sparse import load_npz
from threadpoolctl import threadpool_info


def read(path):
    return json.loads(path.read_bytes())


def table(name, data):
    with (out / name).open("x", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(data[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(data)


def array_dict(a, names):
    return dict(zip(names.split(), map(float, a), strict=True))


def peak(arr):
    return float(np.max(np.abs(arr)))


home, out = map(Path, sys.argv[1:3])
here = Path(__file__).parent
assert all(p["num_threads"] == 1 for p in threadpool_info())
gate = read(here / "gateB.json")
assert gate["passed"] and gate == read(home / "package-gate/gateB.json")
models = read(home / "prepare/models.json")
report, spans, clamp, traces = {}, [], [], []
states = {}
P, L = 4.4482216152605, 0.3048
for cell in ("NR1", "NR2", "FY", "FZ"):
    d = home / "states" / cell
    raw = read(d / "native.json")
    audit = raw["audit"]
    check = read(home / ("review-" + cell) / "result.json")
    result = read(home / ("verify-" + cell) / "result.json")
    assert result["api"] == "RETURNED" and check["agrees"] and check["mechanics"] and check["recovery"]
    assert check["independent_pass"] == result["passed"]
    assert read(d / "started.json")["enforce_policy"] and read(d / "reservation.json")["wheel"] == gate["wheel"]
    dense = read(d / "dense.json")
    assert dense["active"]
    for row in dense["calls"]:
        traces.append(
            dict(
                cell=cell,
                caller=row["caller"],
                function=row["function"],
                line=row["line"],
                matrix=row["matrix"],
                rows=row["source"][0],
                cols=row["source"][1],
                method=row["method"],
            )
        )
    info = report[cell] = dict(
        native_equilibrium=[r for r in audit["checks"] if r["name"].startswith("equilibrium:")],
        warnings=raw["qualification_summary"]["warnings"],
        solver=audit["solver_selection"],
        rank=raw["mesh_report"]["details"]["mechanical_rank"],
        dense=dense,
        api=result["api"],
        mechanics=result["mechanics"],
        precision=result["precise"],
        agreed=check["agrees"],
        recovered=result["recovered"],
        verdict=result["passed"],
    )
    if cell.startswith("NR"):
        # The old nodal convention averaged element components before any rotation.
        old = read(home / "prepare" / cell / "native.json")
        values = [[] for _ in old["nodal_results"]]
        for el in old["element_results"]:
            for row in el["nodal_results"]:
                values[row["node"]].append(row["membrane_strain"])
        direct = np.array([np.mean(group, axis=0) for group in values])
        original = np.array([r["membrane_strain"] for r in old["nodal_results"]])
        new = np.array([r["membrane_strain"] for r in raw["nodal_results"]])
        ref = np.array([1e-6, -2e-7, 5e-7])
        info.update(
            old_component_mean_abs=peak(direct - original),
            old_vs_B2a_abs=peak(original - new),
            nodal_strain_max_relative=peak(new - ref) / peak(ref),
            defined=check["counts"]["defined"],
        )
        assert dense == gate["checks"][cell]["dense"] and result["passed"]
        continue

    assert not dense["calls"] and check["counts"] == {"non_coplanar": 245}
    p = states[cell] = dict(np.load(d / "primary.npz"))
    xyz, idx, conn, free = [p[k] for k in ("xyz", "dofs", "conn", "free")]
    u, r, f = [p[k][idx] for k in ("u", "reactions", "f")]
    axis = 1 if cell == "FY" else 2
    assert np.array_equal(np.sort(idx[:5].ravel()), p["fixed"])
    assert np.array_equal(np.unique(np.where(f != 0)[0]), np.arange(240, 245))
    assert np.all(f[240:, axis] > 0) and np.count_nonzero(f) == 5
    assert np.isclose(f[:, axis].sum(), P, atol=1e-14, rtol=0)
    assert np.all(xyz[2::5, 1:] == 0) and xyz[242, 0] == L
    qtip = u[242, axis] * 1e6
    archived = result["historical_observations"][0]
    assert qtip == result["observations"][0]
    a = dict(np.load(home / ("verify-" + cell) / "local.npz"))
    arms = a["arms"]
    rotation = a["T"][:, :3, :3]
    local = a["projected_forces"].reshape(-1, 4, 6)
    force = local[:, :, :3] @ rotation
    moment = local[:, :, 3:] @ rotation
    shift = np.cross(arms, force)
    physical = a["physical_forces"].reshape(-1, 4, 6)
    # Check d x f against the change in moment about the same physical origin.
    dual_sum = shift.sum(axis=(0, 1))
    axes_only = (np.cross(xyz[conn], force) + moment).sum(axis=(0, 1))
    projected = (np.cross(xyz[conn] + arms, force) + moment).sum(axis=(0, 1))
    integrated = (np.cross(xyz[conn], physical[:, :, :3]) + physical[:, :, 3:]).sum(axis=(0, 1))
    ext = f + r
    total_force = ext[:, :3].sum(0)
    torques = []
    for origin in (np.zeros(3), xyz[242], np.array([L / 3, L / 5, -L / 7])):
        total_moment = (np.cross(xyz - origin, ext[:, :3]) + ext[:, 3:]).sum(0)
        if not torques:
            origin_zero = total_moment
        torques.append(
            dict(
                origin_m=origin.tolist(),
                moment_Nm=total_moment.tolist(),
                origin_relation_PL=np.linalg.norm(total_moment - origin_zero + np.cross(origin, total_force)) / (P * L),
            )
        )
    umag = np.linalg.norm(u[:, :3], axis=1)
    lengths = np.linalg.norm(arms, axis=2)
    changes = np.cross(u[conn, 3:], arms)
    energies = a["energy"]
    hc = a["energy_A_fixed_u"]
    en = energies.sum(0)
    block_order = "membrane bending shear drilling"
    for j in range(49):
        mid = j * 5 + 2
        spans.append(
            dict(
                cell=cell,
                node=mid,
                x_m=xyz[mid, 0],
                **array_dict(u[mid, :3] * 1e6, "ux_um uy_um uz_um"),
                **array_dict(u[mid, 3:], "rx_rad ry_rad rz_rad"),
            )
        )
    for j in range(5):
        clamp.append(dict(cell=cell, node=j, y_m=xyz[j, 1], **array_dict(r[j], "Fx_N Fy_N Fz_N Mx_Nm My_Nm Mz_Nm")))
    K = load_npz(d / "reduced.npz")
    scale = np.ones(len(p["u"]))
    scale[idx[:, 3:]] = 1 / L
    D = scale[free]
    S = K.multiply(D[:, None]).multiply(D[None, :]).tocsr()
    q = p["u"][free] / D
    s_inf = peak(np.asarray(abs(S).sum(axis=1)).ravel())
    diag = S.diagonal()
    info.update(
        signed_tip_um=qtip,
        old_refusal_um=archived,
        delta_um=qtip - archived,
        relative_to_refusal=qtip / archived - 1,
        band_um=(np.array(models[cell]["band_m"]) * 1e6).tolist(),
        relative_error=result["accuracy"]["0"],
        loaded_nodes=list(range(240, 245)),
        loads_N=f[240:, axis].tolist(),
        tip_vector_um=(u[242, :3] * 1e6).tolist(),
        max_translation_um=float(umag.max() * 1e6),
        max_node=int(umag.argmax()),
        max_rotation_rad=float(np.linalg.norm(u[:, 3:], axis=1).max()),
        total_force_N=total_force.tolist(),
        torques=torques,
        support=result["support"],
        arms_nonzero=int(np.count_nonzero(lengths)),
        norm_d_range_m=[lengths.min(), lengths.max()],
        nodal_transport_peak_m=float(np.linalg.norm(changes, axis=2).max()),
        maximum_dual_couple_Nm=float(np.linalg.norm(shift, axis=2).max()),
        sum_dual_couple_Nm=dual_sum.tolist(),
        axes_only_at_physical_nodes_Nm=axes_only.tolist(),
        omitted_couple_ratio=float(np.linalg.norm(dual_sum) / (P * L)),
        projected_balance_PL=np.linalg.norm(projected) / (P * L),
        integrated_balance_PL=np.linalg.norm(integrated) / (P * L),
        dual_identity_PL=np.linalg.norm(dual_sum + axes_only - projected) / (P * L),
        dual_force_peak_N=peak(force - physical[:, :, :3]),
        dual_moment_peak_Nm=peak(moment + shift - physical[:, :, 3:]),
        scaled_lower_bound_inf=s_inf * peak(q) / peak(S @ q),
        scaled_diagonal_spread=diag.max() / diag.min(),
        membrane_reduction_fixed_u=1 - en[0] / hc[:, 0].sum(),
        drill_delta_fixed_u_J=en[3] - hc[:, 3].sum(),
        shares=array_dict(en / en.sum(), block_order),
        energy_J=array_dict(en, block_order),
        integrated_J=float(en.sum()),
        quadratic_J=result["quadratic_J"] / 2,
        work_J=result["work_J"],
        drilling_support_quarter=float(energies[xyz[conn, 0].mean(1) < L / 4, 3].sum() / en[3]),
        energy_min_J=array_dict(energies.min(0), block_order),
        bending_shear_unchanged=bool(np.array_equal(energies[:, 1:3], hc[:, 1:3])),
    )

y, z = (states[k] for k in ("FY", "FZ"))
assert all(np.array_equal(y[k], z[k]) for k in ("xyz", "conn", "dofs", "fixed", "free"))
assert (load_npz(home / "states/FY/K.npz") - load_npz(home / "states/FZ/K.npz")).nnz == 0
yz, zy = y["f"] @ z["u"], z["f"] @ y["u"]
report["reciprocity"] = dict(
    fy_uz_J=yz, fz_uy_J=zy, normalized=abs(yz - zy) / np.sqrt((y["f"] @ y["u"]) * (z["f"] @ z["u"]))
)
for filename, rows in (("CENTERLINE.csv", spans), ("REACTIONS.csv", clamp), ("DENSE_CALLS.csv", traces)):
    table(filename, rows)
(out / "readback.json").write_text(
    json.dumps(report, indent=2, sort_keys=True, allow_nan=False) + "\n", encoding="utf-8", newline="\n"
)
print("Read back", list(report), len(traces), "native diagnostic conversions", report["reciprocity"])
