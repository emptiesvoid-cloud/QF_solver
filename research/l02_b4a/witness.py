"""Materialize geometry and test data with the B2a projection. No candidate here."""

from dataclasses import asdict
import json
from pathlib import Path
import sys
import zipfile

import numpy as np
from solveur.elements.shell.mitc4.element import MITC4Element
from solveur.elements.shell.mitc4.material import ShellMaterial

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import MODES, P, PUBLIC, arrays, check_environment, save


def rotation(axis, angle):
    a = np.asarray(axis) / np.linalg.norm(axis)
    s = np.cross(np.eye(3), a)
    return np.eye(3) + np.sin(angle) * s + (1 - np.cos(angle)) * (s @ s)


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


env = check_environment()
records = {}
with zipfile.ZipFile(PUBLIC) as z:
    for m, conn in (("M1", [0, 3, 4, 1]), ("M2", [0, 5, 6, 1])):
        for load in ("FY", "FZ"):
            key = "MITC4-" + m + "-" + load
            v = arrays(z, key + "/primary")
            b = arrays(z, "models/" + key + "/preflight")
            model = json.loads(z.read("campaign/models/" + key + "/model.json"))
            mat = model["materials"]["shell"]
            assert mat.pop("type") == "shell_isotropic"
            el = MITC4Element(ShellMaterial(**mat))
            assert list(v["conn"][0]) == conn and np.array_equal(v["xyz"], b["xyz"])
            x = v["xyz"][conn]
            if load == "FY":
                records[m] = data(el, x, conn, source=m, alpha=1.0)
            else:
                assert np.array_equal(records[m]["x"], x)
            assert np.array_equal(records[m]["frame"], b["native_frames"][0])
            assert np.array_equal(x, np.array(model["nodes"])[conn])
            assert el.shear_scheme == "mitc" and el.material == ShellMaterial(
                E=199947961501.88248, nu=0.22, t=0.008128, density=1.0
            )
x, xp, conn = [records["M1"][k] for k in ("x", "xp", "conn")]
records["plane"] = data(el, xp, conn, source="M1 projected", alpha=0.0)
records["control"] = data(
    el,
    np.array([[0, 0, 0], [0.018, 0, 0], [0.021, 0.012, 0], [0.002, 0.014, 0]]),
    [0, 1, 2, 3],
    source="synthetic",
)
for i, alpha in enumerate((0.5, 0.1, 0.01, 0.001, 1.0e-6)):
    records[f"warp{i}"] = data(el, xp + alpha * (x - xp), conn, source="M1 path", alpha=alpha)
move = np.array([0.123, -0.067, 0.091])
for label, U, t in (
    ("translated", np.eye(3), move),
    ("turned", rotation([2, -1, 3], 0.713), np.zeros(3)),
    ("combined", rotation([-1, 4, 2], -1.127), move),
):
    records[label] = data(el, x @ U.T + t, conn, source="M1 transformed", U=U, t=t)
save("witnesses.json", dict(material=asdict(el.material), modes=MODES, records=records))
save("installation.json", env)
print(len(records), "geometries, data only")
