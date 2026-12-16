"""Reduce only archived operands. No assembly or constitutive evaluation."""

import sys
import json
import hashlib
import shutil
from pathlib import Path
import numpy as np
from threadpoolctl import threadpool_info

home, out = map(Path, sys.argv[1:])
src = Path(__file__).parent


def read(f):
    return json.loads(f.read_bytes())


def sha(f):
    with f.open("rb") as r:
        return hashlib.file_digest(r, "sha256").hexdigest()


def save(f, v):
    f.write_bytes((json.dumps(v, indent=2, sort_keys=True, allow_nan=False) + "\n").encode())


p = {k: Path(v) for k, v in read(src / "execution.json")["archives"].items()}
c = p["confirmation"] / "qf"
a = p["v2"] / "aster"
audit = read(home / "audit/audit.json")
assert not audit["v2_index"]["discrepancies"]
for rec in audit["producers"].values():
    for t in ("packet", "anchors", "runtime"):
        assert not rec[t]["discrepancies"]
inventory = {r: read(r / "artifacts.json") for r in (c, a)}


def primary(root, key):
    f = root / "run" / key
    assert sha(f) == inventory[root][key]
    return f


for key in ("witness", "R1", "v8", "dolfinx", "probes"):
    f = p[key]
    assert sha(f) == (
        read(c / "manifest.json")["pins"][f.as_posix()]
        if key == "witness"
        else read(src / "execution.json")["pins"][key]
    )
    if key == "witness":
        shutil.copyfile(f, out / "witness.npz")
z = dict(np.load(out / "witness.npz"))
levels = read(src / "design.json")["levels"]
assert z["levels"].tolist() == levels and z["x"].shape == (7857, 3) and z["cells"].shape == (4608, 10)
assert z["clamp"].sum() == 81 and np.all(z["x"][z["clamp"], 0] == 0)
assert np.all(np.diff(z["p"]) > 0) and z["p"][-1] == 1.5 and np.max(abs(z["factor"] - z["p"] / 1.5)) < 1e-14
qa = read(primary(c, "accepted.json"))
aa = read(primary(a, "accepted.json"))
assert qa["accepted"] == aa["accepted"] == len(qa["steps"]) == 471
assert np.max(abs(z["p"] - aa["p"])) < 1e-14 and list(aa["indexes"]) == list(range(472))
perm = np.load(primary(a, "aster_to_qf.npy"))
assert len(np.unique(perm)) == 7857
ua, na = [np.load(primary(a, key + ".npy"), mmap_mode="r") for key in ("u", "net")]
assert ua.shape == na.shape == (472, 7857, 3)
active = np.flatnonzero(z["load"][:, 2] != 0)
assert np.all(z["load"][:, :2] == 0)
path = np.zeros((472, 2, len(active)))
free = np.zeros((472, 2))
accepted = np.zeros(472)
maxerr = dict(factor=0, net=0, external=0, constraints=0)
zero = np.zeros_like(z["x"])
for k in range(472):
    if k:
        record = qa["steps"][k - 1]
        assert record["step"] == k
        accepted[k] = record["residual_norm"]
        with np.load(primary(c, f"steps/{k:04d}.npz")) as file:
            hi, lo, force, ext, net = [file[n].reshape(-1, 3) for n in ("high", "low", "force", "external", "net")]
        maxerr["factor"] = max(maxerr["factor"], abs(record["load_factor"] - z["factor"][k]))
        maxerr["external"] = max(maxerr["external"], float(np.max(abs(ext - z["factor"][k] * z["load"]))))
        maxerr["net"] = max(maxerr["net"], float(np.max(abs(net - (force - ext)))))
    else:
        hi = lo = net = zero
    for j, (u, res) in enumerate([(hi, net), (ua[k], na[k])]):
        assert np.isfinite(u).all() and np.isfinite(res).all()
        maxerr["constraints"] = max(maxerr["constraints"], float(np.max(abs(u[z["clamp"]]))))
        path[k, j] = u[active, 2]
        free[k, j] = np.linalg.norm(res[~z["clamp"]])
    if k in levels:
        np.savez_compressed(out / f"level{k}.npz", hi=hi, lo=lo, qnet=net, u=ua[k], anet=na[k])
assert (
    maxerr["factor"] < 1e-14 and maxerr["external"] < 1e-10 and maxerr["net"] < 1e-9 and maxerr["constraints"] < 1e-10
), maxerr
np.savez_compressed(out / "paths.npz", active=active, UZ=path, free=free, reported=accepted, perm=perm)
for key in ("terminal-fields.npz", "terminal-vectors.npz"):
    shutil.copyfile(primary(c, key), out / key)
tv = dict(np.load(out / "terminal-vectors.npz"))
for key, v in [
    ("residual", net),
    ("high", hi),
    ("low", lo),
    ("final_external_load", ext),
    ("final_internal_force", force),
]:
    assert np.array_equal(tv[key].reshape(-1, 3), v), key
r, w, d, b = [dict(np.load(p[k])) for k in ("R1", "v8", "dolfinx", "probes")]
row, point = r["archive_row"], r["archive_q"]
ix = (row[:, None], point)
assert np.array_equal(row, b["archive_row"]) and np.array_equal(point, b["archive_q"])
assert np.array_equal(np.sort(row), np.arange(4608)) and np.all(np.sort(point, axis=1) == np.arange(14))
xyz = w["q_coordinates_m"]
mismatch = [float(np.max(abs(t - xyz))) for t in (b["X_m"], r["X_m"], d["q_coordinates"][ix])]
assert max(mismatch) < 1e-12, mismatch
np.savez_compressed(
    out / "fixed.npz",
    v8=w["cauchy_stress_Pa"],
    probe=b["sigma_Pa"],
    Eref=d["E_GL"][ix],
    ref=d["sigma"][ix],
    H=r["H"],
    F=r["F"],
    J=r["J"],
    E=r["E_GL"],
    R1=r["sigma_Pa"],
    row=row,
    q=point,
    limit=r["limit_Pa"],
    u=w["u"],
    ud=d["u"],
)
summary = dict(
    loaded=len(active),
    support=int(z["clamp"].sum()),
    steps=471,
    free_reported_delta_N=float(np.max(abs(accepted - free[:, 0]))),
    pmax=z["p"][-1],
    load_N=z["load"].sum(axis=0).tolist(),
    fixed_site_mismatch_m=mismatch,
    checks=maxerr,
    threads=threadpool_info(),
    permutation_range=[int(perm.min()), int(perm.max())],
    qf_identity=qa["identity"],
)
assert all(a["num_threads"] == 1 for a in summary["threads"])
save(out / "inputs.json", summary)
print(maxerr, mismatch, len(active), summary["free_reported_delta_N"])
