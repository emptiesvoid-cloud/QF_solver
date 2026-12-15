"""Localize both principal bisectors and differences. All computations use prescribed spectral vectors."""

from pathlib import Path
import sys
import csv
import numpy as np
from threadpoolctl import threadpool_info


def csv_out(name, records):
    with (out / (name + ".csv")).open("x", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=records[0].keys(), lineterminator="\n")
        w.writeheader()
        w.writerows(records)


h, out = map(Path, sys.argv[1:3])
assert all(z["num_threads"] == 1 for z in threadpool_info())
G = np.load(h / "study/geometry.npz")
U = [np.load(h / "spectrum" / f"pairs{o}.npz")["vectors"][:, :2] for o in (0, 1)]
M = U[0].T @ U[1]
# Angle decomposition from the 2 by 2 normal products. No additional global spectral search.
v, A = np.linalg.eigh(M @ M.T)
A = A[:, ::-1]
B = M.T @ A / np.sqrt(v[::-1])
left, right = U[0] @ A, U[1] @ B
L = 0.3048
conn = np.load(h / "inputs/FY/K0/primary.npz")["conn"]
names = ["membrane", "bending", "shear", "drilling"]
headers = []
stations = []
facets = []
vectors = {}
for kind, raw in (("bisector", left + right), ("difference", right - left), ("K0", U[0]), ("K1", U[1])):
    for j, w in enumerate(raw.T):
        u = w / np.linalg.norm(w)
        x = np.zeros((245, 6))
        x[5:] = u.reshape(240, 6)
        x[:, 3:] /= L
        if x[242, 1] < 0:
            x *= -1
        identifier = kind + str(j + 1)
        vectors[identifier] = x
        for i, row in enumerate(x.reshape(49, 5, 6)):
            center = row[2]
            s = i / 48
            n = np.array([0, -np.sin(s * np.pi / 2), np.cos(s * np.pi / 2)])
            stations.append(
                dict(
                    direction=identifier,
                    station=i,
                    s=s,
                    ux=center[0],
                    uy=center[1],
                    uz=center[2],
                    rx=center[3],
                    ry=center[4],
                    rz=center[5],
                    rms_translation=np.sqrt((row[:, :3] ** 2).sum() / 5),
                    rms_scaled_rotation=L * np.sqrt((row[:, 3:] ** 2).sum() / 5),
                    normal_left=row[0, 3:] @ n,
                    normal_right=row[4, 3:] @ n,
                )
            )
        f = {c: np.load(h / "inputs" / c / "K0/primary.npz")["f"] for c in ("FY", "FZ")}
        p = {c: f[c] @ x.ravel() for c in f}
        v = x[conn].reshape(192, 24)
        for o in (0, 1):
            t = (G["T"][o] @ v[..., None])[:, :, 0]
            vals = np.einsum("ei,ebij,ej->eb", t, G["planar"], t, optimize=True)
            total = vals.sum()
            native = np.load(h / "inputs/FY" / f"K{o}" / "elements.npz")["K" if o else "Ke"]
            alt = np.einsum("ei,eij,ej->", v, native, v, optimize=True)
            assert abs(alt / total - 1) < 1e-7
            strips = vals.sum(1)
            for e in range(192):
                facets.append(
                    dict(direction=identifier, operator=o, element=e, norm_work=strips[e], **dict(zip(names, vals[e])))
                )
            headers.append(
                dict(
                    direction=identifier,
                    operator=o,
                    raw_norm=np.linalg.norm(w),
                    translation_fraction=(x[:, :3] ** 2).sum(),
                    tip_rotation_fraction=L * L * (x[-5:, 3:] ** 2).sum(),
                    quotient=total,
                    foot=strips[:4].sum() / total,
                    tip=strips[-4:].sum() / total,
                    **dict(zip(names, vals.sum(0) / total)),
                    pFY=p["FY"],
                    pFZ=p["FZ"],
                    CFY=p["FY"] ** 2 / total,
                    CFZ=p["FZ"] ** 2 / total,
                )
            )
csv_out("DOUBLET", headers)
csv_out("DOUBLET_STATIONS", stations)
csv_out("DOUBLET_FACETS", facets)
np.savez_compressed(out / "doublet.npz", **vectors)
print("Local doublet and signed works checked.")
