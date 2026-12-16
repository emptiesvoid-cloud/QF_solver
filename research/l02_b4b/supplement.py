"""Read the preserved numerical reserve and both unexecuted public patch inputs locally."""

import json
from pathlib import Path
import shutil
import sys
import tarfile
import zipfile

import numpy as np
from solveur.elements.shell.mitc4 import MITC4Element, ShellMaterial
from threadpoolctl import threadpool_info

home, out = map(Path, sys.argv[1:3])
sys.path[:0] = [str(home / "B4a"), str(Path(__file__).resolve().parents[1] / "l02_b1")]
from roundoff import read_roundoff
from crosscheck import audit_case
from evidence import save, load, inf

assert all(p["num_threads"] == 1 for p in threadpool_info())
data = out / "data"
data.mkdir()
for src in (home / "elementary-fixture").iterdir():
    if src.suffix == ".npz" or src.name == "geometry.json":
        shutil.copyfile(src, data / src.name)
shutil.copyfile(home / "elementary-fixture/ELEMENTARY_TESTS.csv", data / "rigid.csv")
shutil.copyfile(home / "historical/witnesses.json", out / "witnesses.json")
res = read_roundoff(out)
save(out / "roundoff.json", res)
print("reserve", len(res["rows"]), max(row["gauss_bilinear"]["ratio"] for row in res["rows"]))
cases = load(home / "prepare/models.json")
prior = {}
wanted = {"campaign/jobs/" + r["historical"] + "/receipt.json": name for name, r in cases.items()}
with tarfile.open(home / "evidence.tar.xz", "r|xz") as z:
    for m in z:
        if m.name in wanted:
            prior[wanted[m.name]] = json.loads(z.extractfile(m).read())
for k in ("B2b", "B4"):
    with zipfile.ZipFile(home / ("L02-" + k + "-public.zip")) as z:
        for path, name in wanted.items():
            if path in z.namelist():
                prior[name] = json.loads(z.read(path))
prior["NR5"] = load(home / "prepare/NR5/receipt.json")
assert set(prior) == set(cases)
save(out / "previous_jobs.json", prior)
for cell in ("NR1", "NR2"):
    src = home / "prepare" / cell
    c = load(src / "checks.json")
    archived = audit_case(src, c)
    save(out / (cell + "-old.json"), archived)
    mat = load(src / "model.json")["materials"]["shell"]
    mat.pop("type")
    el = MITC4Element(ShellMaterial(**mat))
    a = dict(np.load(src / "preflight.npz"))
    # Prescribed affine field only. Never feed an archived solved displacement to the new operator.
    exact = np.array([1e-6, -2e-7, 5e-7])
    rows = []
    for face in a["conn"]:
        x = a["xyz"][face]
        R, xy, T = el.calculation_map(x)
        A = el.transform_dofs(R)
        K = el.stiffness(x)
        assert np.array_equal(T, A) and K.tobytes() == (A.T @ el.stiffness_local(xy) @ A).tobytes()
        v = np.zeros((4, 6))
        v[:, 0] = exact[0] * x[:, 0] + exact[2] * x[:, 1]
        v[:, 1] = exact[1] * x[:, 1]
        v[:, 5] = -exact[2] / 2
        e = T @ v.ravel()
        peak = 0.0
        for r, s in el.gauss_pts:
            B = el.strain_matrices_local(xy, r, s, el.shear_tying_vectors(xy))
            a0, b0, g = B.Bm @ e
            E = R[:2, :2].T @ np.array([[a0, g / 2], [g / 2, b0]]) @ R[:2, :2]
            err = inf(np.array([E[0, 0], E[1, 1], 2 * E[0, 1]]) - exact)
            peak = max(peak, err, inf(B.Bd @ e), inf(B.Bs @ e), inf(B.Bb @ e))
        rows.append(peak / inf(exact))
    save(
        out / (cell + "-local.json"),
        dict(
            archived_id=c["id"],
            public_calls=0,
            local_matrices_exact=len(rows),
            relative_errors=rows,
            maximum=max(rows),
            dense_routes=c["dense"],
        ),
    )
    print(cell, len(rows), max(rows), archived["patch_u_relative"])
