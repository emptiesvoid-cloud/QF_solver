"""A1. Reproduce the expected failure with the unchanged B2a binary."""

import json
from pathlib import Path
import sys
import numpy as np
from solveur.elements.shell.mitc4 import MITC4Element, ShellMaterial

home, out = map(Path, sys.argv[1:3])
sys.path.insert(0, str(home / "B4a"))
from common import HERE, P, L, check_environment, save
from mechanics import scaling, spectrum, wrench


def data(el, x, conn, **metadata):
    R, xy = el.project_to_local_midplane(x)
    c = x.mean(axis=0)
    xp = c + xy @ R[:2]
    h = max(np.linalg.norm(x - np.roll(x, 1, axis=0), axis=1))
    origins = np.array([c, np.zeros(3), c + h * np.array([2.0, -3.0, 5.0])])

    def rigid(points):
        cases = []
        for o in origins:
            modes = [np.tile(np.r_[h * a, np.zeros(3)], 4) for a in np.eye(3)]
            for a in np.vstack((np.eye(3), R[2])):
                modes.append(np.c_[np.cross(a, points - o), np.tile(a, (4, 1))].ravel())
            cases.append(modes)
        return cases

    j = np.arange(24)
    length = np.where(j % 6 < 3, h, 1.0)
    probes = np.array([(((7 + 4 * k) * j + 5 * k) % 29 - 14) / 14 for k in (1, 2, 3)]) * 1e-5 * length
    probes = np.vstack([probes, np.where(j % 6 < 3, 0.0, probes[0])])
    dual = ((13 * j + 3) % 31 - 15) / 15 * P * np.where(j % 6 < 3, 1.0, h)
    return dict(
        x=x,
        xp=xp,
        d=xp - x,
        xy=xy,
        frame=R,
        centroid=c,
        h=h,
        conn=conn,
        origins=origins,
        physical=rigid(x),
        projected=rigid(xp),
        probes=probes,
        dual=dual,
        **metadata,
    )


save("environment.json", check_environment())
frozen = json.loads((HERE / "witnesses.json").read_bytes())
el = MITC4Element(ShellMaterial(**frozen["material"]))
records = frozen["records"]
m1 = records["M1"]
records["opposite"] = data(el, 2 * np.array(m1["xp"]) - m1["x"], m1["conn"])
records["regular"] = data(el, np.array([[0, 0, 0], [0.018, 0, 0], [0.018, 0.014, 0], [0, 0.014, 0]]), list(range(4)))
save("witnesses.json", frozen)
report = {}
for key, w in records.items():
    x = np.asarray(w["x"])
    K = el.stiffness(x)
    blocks = dict(el.stiffness_components(x), total=K)
    A = el.transform_dofs(np.array(w["frame"]))
    D = scaling(w["h"])
    S, s, Z, spec = spectrum(K, D)
    q = np.array(w["physical"])[0, 3:6] / D
    singular = np.linalg.svd(S @ q.T, compute_uv=False) / s / w["h"]
    a = max(np.linalg.norm(S @ v) / s / np.linalg.norm(v) for v in q)
    m = max(np.linalg.norm(wrench(K @ v, x, o)[3:]) / P / L for v in w["probes"] for o in w["origins"])
    binary = HERE / "data" / (key + ".npz")
    if binary.exists():
        with np.load(binary) as b:
            assert all(v.tobytes() == b["N_" + k].tobytes() for k, v in blocks.items())
    np.savez_compressed(out / (key + ".npz"), **blocks, mass=el.mass(x))
    report[key] = dict(
        singular=singular,
        loss=int(sum(singular > 1e-10)),
        action=a,
        moment_PL=m,
        rank=spec["rank"],
        archived=binary.exists(),
    )
    assert np.array_equal(A, np.kron(np.eye(8), w["frame"]))
    assert all(
        np.array_equal(A.T @ v @ A, blocks[k]) for k, v in el.stiffness_local_components(np.array(w["xy"])).items()
    )
save("failures.json", report)
print(report["M1"], report["control"])
assert len(records) == 14 and sum(k["archived"] for k in report.values()) == 12
assert report["M1"]["loss"] == 2 and report["M1"]["action"] > 1e-10 and report["M1"]["moment_PL"] > 1e-8
assert all(report[k]["action"] <= 1e-10 and report[k]["moment_PL"] <= 1e-8 for k in ("control", "regular", "plane"))
