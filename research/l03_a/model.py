"""Translate archived arrays to the documented JSON model. No mesh generation."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from common import H, I, C, check, sha, load, save, rows, arr, np, peak

check()
assert load(H / "replay.json")["normalized_lines_equal"]
for name, h in load(H / "input-hashes.json").items():
    assert sha(I / name) == h
source = load(I / "model.json")
parent = "j13_tet10_8x4x4_"
hist = arr(I / (parent + "qf_history.npz"))
inp = arr(I / (parent + "model_inputs.npz"))
old = load(I / (parent + "qf_result.json"))
ref = old["case_results"][0]
assert ref["input_archive_sha256"] == sha(I / (parent + "model_inputs.npz"))
assert ref["case_archive_sha256"] == sha(I / (parent + "qf_history.npz"))
transfer = arr(I / "transfer.npz")
x, c, f = [transfer[key] for key in ("coordinates", "connectivity", "nodal_force_n")]
for a, b, d in [
    (x, "coordinates_nx8_ny4_nz4_m", "mesh_coordinates_m"),
    (c, "connectivity_nx8_ny4_nz4_tet10", "mesh_connectivity_tet10"),
    (f, "nodal_force_nx8_ny4_nz4_n", "assembled_nodal_force_n"),
]:
    assert np.array_equal(inp[b], hist[d])
    if d == "assembled_nodal_force_n":
        delta = a - hist[d]
        discrepancy = dict(
            max_N=peak(delta),
            l1_N=float(np.abs(delta).sum()),
            count=int(np.count_nonzero(delta)),
            QF_J13=hist[d].sum(0),
            J23_Aster=a.sum(0),
            difference_moment_Nm=np.cross(x, delta).sum(0),
        )
        assert discrepancy["max_N"] == source["load_audit"]["archive_load_max_abs_difference_n"]
        assert discrepancy["l1_N"] == source["load_audit"]["archive_load_l1_difference_n"]
        assert np.array_equal(a != 0, hist[d] != 0)
        save(H / "forcing-difference.json", discrepancy)
    else:
        assert np.array_equal(a, hist[d])
assert x.shape == f.shape == (1377, 3) and c.shape == (768, 10)
assert len(np.unique(x, axis=0)) == len(x) and np.array_equal(np.unique(c), np.arange(len(x)))
assert np.all(np.diff(np.sort(c, axis=1), axis=1) > 0) and len(np.unique(np.sort(c[:, :4], axis=1), axis=0)) == len(c)
assert peak(x.min(0)) == 0 and peak(x.max(0) - [2, 0.1, 0.1]) < 1e-15
clamp = np.flatnonzero(x[:, 0] == 0).tolist()
loaded = np.flatnonzero(f[:, 2]).tolist()
print("clamped,loaded", len(clamp), len(loaded), flush=True)
assert clamp == source["clamp_qf_indices"] and len(clamp) == 81 and len(loaded) == 56
assert peak(f[:, :2]) == 0 and np.all(f[loaded, 2] > 0) and np.all(x[loaded, 0] == 2.0)
assert peak(f.sum(0) - [0, 0, 100]) < 1e-12 and peak(np.cross(x, f).sum(0) - [5, -200, 0]) < 1e-12
for i, (node, point) in enumerate(zip(rows(I / "node-map.csv"), x, strict=True)):
    assert int(node["qf_node_index"]) == i and node["aster_node"] == "N" + str(i + 1)
    assert np.array_equal(point, [float(node[k + "_m"]) for k in "xyz"])
    assert int(node["clamp"]) == (i in clamp) and float(node["peak_fz_n"]) == f[i, 2]
for i, (cell, conn) in enumerate(zip(rows(I / "element-map.csv"), c, strict=True)):
    assert int(cell["qf_element_index"]) == i and cell["aster_element"] == "M" + str(i + 1)
    assert all(cell[f"N{j + 1}"] == "N" + str(k + 1) for j, k in enumerate(conn))
assert source["probe_qf_indices"] == dict(MIDSPAN=112, TIP=116)
points = dict(midspan_center=112, tip_center=116)
assert all(np.array_equal(x[node], old["model"]["physical_probe_positions_m"][key]) for key, node in points.items())
probes = [dict(node=n, dof="UZ", label=k) for k, n in points.items()]
probes.extend(dict(node=n, dof="UZ", label=f"load_face_node_{n}_uz") for n in loaded if n not in points.values())
assert (source["young_pa"], source["poisson"], source["density_kg_m3"]) == (210e9, 0.30, 7800)
assert source["initial_u_v_a"] == "zero" and source["damping"] == "none"
assert source["steps"] == 800 and source["dt_s"] == ref["dt_s"] == 1e-4 and source["duration_s"] == 0.08
assert source["pulse_seconds_factor"] == [[0, 0], [0.01, 1], [0.02, 0], [0.08, 0]]
assert old["model"]["newmark"] == dict(beta=0.25, gamma=0.5)
for name, stride in [("sondes-uz", 1), ("torseurs", 8)]:
    records = rows(I / (name + ".csv"))
    assert len(records) == 800 // stride
    for i, r in enumerate(records, 1):
        for k in ("time_s", "qf_time_s", "aster_time_s"):
            assert abs(float(r[k]) - i * stride * 1e-4) <= 1e-12
        if stride == 1:
            for label in points:
                assert float(r["qf_" + label.split("_")[0] + "_uz_m"]) == hist["qf_" + label + "_displacement"][i - 1]
a = dict(
    type="transient_dynamic",
    method="newmark",
    steps=800,
    time_step=0.0001,
    newmark_beta=0.25,
    newmark_gamma=0.5,
    rayleigh_alpha=0.0,
    rayleigh_beta=0.0,
    load_table=old["model"]["load"]["time_history"],
    record_time_history=True,
    history_probes=probes,
    postprocess_mode="summary",
    checkpoint_path="native/state.npz",
    checkpoint_interval=1,
    checkpoint_keep_steps=True,
)
assert a["load_table"] == [dict(time=t, factor=y) for t, y in source["pulse_seconds_factor"]]
model = dict(
    nodes=x.tolist(),
    elements=[dict(type="TET10", nodes=v.tolist(), material="steel") for v in c],
    materials={"steel": dict(type="isotropic_3d", E=210e9, nu=0.3, density=7800.0)},
    fixed_dofs=[dict(node=n, dofs=["UX", "UY", "UZ"]) for n in clamp],
    loads=[dict(node=n, dof="UZ", value=float(f[n, 2])) for n in loaded],
    analysis=a,
)
save(H / "J23_MODEL.json", model)
print("exact transfer", sha(H / "J23_MODEL.json"), "probes", len(probes))
