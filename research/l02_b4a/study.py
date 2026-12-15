"""Primary local study. Run in an isolated child of supervise.py."""

import csv
import json
from pathlib import Path
import sys
import numpy as np
from numpy.linalg import norm
from solveur.elements.shell.mitc4.element import MITC4Element
from solveur.elements.shell.mitc4.material import ShellMaterial
from solveur.post.stress import StressPostProcessor

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import HERE, OUT, PARTS, check_environment, save
from geometry import geometry
from history import readback
from mechanics import arbitrary, negative, operator_gap, scaling, test_operator, transport

ALL = (*PARTS, "total")


def fields(el, w, store):
    """The center readout is not a Gauss-point envelope."""
    samples = np.vstack((w["physical"][0], w["probes"]))
    fields = {}
    for tag in ("N", "C"):
        map_ = store["A" if tag == "N" else "T"]
        local = samples @ map_.T
        values = store["strain"] @ local.T
        store[tag + "_fields"] = values
        center = []
        for i, u in enumerate(samples):
            # Supply equivalent input to the unmodified local postprocessor for diagnostic C.
            v = u if tag == "N" else store["H"] @ u
            r = StressPostProcessor._mitc4_result(0, "MITC4", tuple(w["conn"]), el.material, w["x"], v)
            eps = np.concatenate([r[k] for k in ("membrane_strain", "curvature", "shear_strain")])
            resultant = np.concatenate([r[k] for k in ("membrane_force", "bending_moment", "shear_force")])
            center.append([eps, resultant])
        center = np.array(center)
        store[tag + "_center"] = center
        dims = np.array([1.0] * 3 + [w["h"]] * 3 + [1.0] * 2)
        err = abs(center[:, 0] - values[4, :8].T) * dims
        fields[tag] = dict(
            center_agreement=err.max(),
            rigid_peak_gauss=[
                abs(values[:4, s, :7]).max() for s in (slice(3), slice(3, 6), slice(6, 8), slice(8, 9))
            ],
            rigid_peak_center=[
                abs(values[4, s, :7]).max() for s in (slice(3), slice(3, 6), slice(6, 8), slice(8, 9))
            ],
        )
    gap = abs(store["C_center"][7:] - store["N_center"][7:]).max(axis=0)
    fields["probe_center_diff"] = gap
    return fields


def one(label, w, el, rows):
    x = w["x"]
    R, xy = el.project_to_local_midplane(x)
    assert np.array_equal(R, w["frame"]) and np.array_equal(xy, w["xy"])
    A = el.transform_dofs(R)
    assert np.array_equal(A, np.kron(np.eye(8), R))
    H = transport(w["d"])
    T = A @ H
    D = scaling(w["h"])
    store = dict(A=A, H=H, T=T, D=D, x=x, xp=w["xp"], xy=xy, d=w["d"], R=R)
    geom = geometry(el, w, store)
    blocks = el.stiffness_local_components(xy)
    blocks["total"] = el.stiffness_local(xy)
    assert np.array_equal(sum(blocks[k] for k in PARTS), blocks["total"])
    native = el.stiffness_components(x)
    native["total"] = el.stiffness(x)
    for k in ALL:
        store["local_" + k] = blocks[k]
    result = {}
    for tag, U in (("N", A), ("C", T)):
        metrics = {}
        for k in ALL:
            K = U.T @ blocks[k] @ U
            if tag == "N":
                assert np.array_equal(K, native[k])
            store[tag + "_" + k] = K
            metrics[k] = test_operator(K, blocks[k], U, D, w, tag, label, k, store, rows)
        total = store[tag + "_total"]
        part_sum = sum(store[tag + "_" + k] for k in PARTS)
        metrics["sum_gap"] = operator_gap(part_sum, total, D)
        energies = sum(metrics[k]["probes"]["energy_J"] for k in PARTS)
        metrics["partition_gap"] = max(abs(energies / metrics["total"]["probes"]["energy_J"] - 1))
        metrics["passed"] = bool(
            all(metrics[k]["passed"] for k in ALL)
            and metrics["sum_gap"] <= 1e-10
            and metrics["partition_gap"] <= 1e-8
        )
        result[tag] = metrics
    result["block_changes"] = {k: operator_gap(store["C_" + k], store["N_" + k], D) for k in ALL}
    result["fields"] = fields(el, w, store)
    result["arbitrary"] = a = arbitrary(w, D, A, T, store)
    result["negative"] = negative(w, A, H, blocks, D)
    result["cond_H"] = np.linalg.cond(H * D[None, :] / D[:, None])
    result["motion_map"] = norm((w["physical"] @ T.T - w["projected"] @ A.T) / D, axis=-1).max() / w["h"]
    result["passed"] = bool(
        result["N"]["passed"]
        and result["C"]["passed"]
        and a["work"] <= 1e-10
        and max(a["force_P"], a["moment_PL"]) <= 1e-8
        and result["motion_map"] <= 1e-10
        and max(result["fields"][k]["center_agreement"] for k in ("N", "C")) <= 1e-10
        and geom["projection_gap_m"] <= 1e-14
        and geom["frame_gap"] <= 1e-10
        and geom["det_R"] > 0
        and min(s["det_m2"] for s in geom["samples"]) > 0
    )
    np.savez_compressed(OUT / (label + ".npz"), **store)
    return result, geom, store


def invariance(records, all_matrices):
    ref = all_matrices["M1"]
    D = ref["D"]
    planar = all_matrices["plane"]
    series = []
    cov = {}
    ok = True
    for label, w in records.items():
        b = all_matrices[label]
        if "alpha" in w and label != "M2":
            series.append(
                dict(
                    label=label,
                    alpha=w["alpha"],
                    transport=norm((b["H"] - np.eye(24)) * D[None, :] / D[:, None], 2),
                    C_plane=operator_gap(b["C_total"], planar["N_total"], D),
                    N_plane=operator_gap(b["N_total"], planar["N_total"], D),
                    C_native=operator_gap(b["C_total"], b["N_total"], D),
                )
            )
        if "U" in w:
            U = w["U"]
            J = np.kron(np.eye(8), U)
            errors = {
                k: operator_gap(J.T @ b[k] @ J, ref[k], D)
                for k in (tag + "_" + part for tag in ("C", "N") for part in ALL)
            }
            errors.update(
                frame=norm(b["R"] @ U - ref["R"]),
                projected=norm(b["xp"] - ref["xp"] @ U.T - w["t"]) / w["h"],
                transform=norm((b["T"] @ J - ref["T"]) * D[None, :] / D[:, None], 2),
                determinant=abs(np.linalg.det(U) - 1),
            )
            cov[label] = errors
            ok = ok and max(errors.values()) <= 1e-10
    series.sort(key=lambda r: -r["alpha"])
    coplanar = {
        label: {
            part: operator_gap(all_matrices[label]["C_" + part], all_matrices[label]["N_" + part], D)
            for part in ALL
        }
        for label in ("plane", "control")
    }
    ok = ok and all(r["C_plane"] <= l["C_plane"] + 1e-10 for l, r in zip(series, series[1:]))
    ok = ok and max(max(r.values()) for r in coplanar.values()) <= 1e-10
    return dict(covariance=cov, path=series, coplanar=coplanar, passed=bool(ok))


def main():
    save("environment.json", check_environment())
    frozen = json.loads((HERE / "witnesses.json").read_bytes())
    el = MITC4Element(ShellMaterial(**frozen["material"]))
    ok = readback(el)
    records = {
        k: {field: np.array(value) if isinstance(value, list) else value for field, value in w.items()}
        for k, w in frozen["records"].items()
    }
    summaries, geoms, stores, rows = {}, {}, {}, []
    for label, w in records.items():
        summaries[label], geoms[label], stores[label] = one(label, w, el, rows)
    inv = invariance(records, stores)
    save("geometry.json", geoms)
    save("operators.json", summaries)
    save("invariance.json", inv)
    with (OUT / "rigid.csv").open("x", encoding="utf-8", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(
            "case operator points origin mode action_ratio null_distance energy_J F_P M_PL virtual_probe1_J origin_gap".split()
        )
        writer.writerows(rows)
    status = dict(archived=ok, invariance=inv["passed"], witnesses={k: v["passed"] for k, v in summaries.items()})
    save("decisions.json", status)
    print(status)
    assert ok and inv["passed"] and all(status["witnesses"].values())


if __name__ == "__main__":
    main()
