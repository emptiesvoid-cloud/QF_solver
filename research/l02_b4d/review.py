"""Independent spectral readback. Only stored vectors and natural-order CSR and element arithmetic."""

from pathlib import Path
from math import fsum
import csv
import hashlib
import json
import sys
import numpy as np
from scipy import sparse
from threadpoolctl import threadpool_info


def get(path):
    return json.loads(path.read_bytes())


def rows(name):
    with (base / (name + ".csv")).open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


home, out = map(Path, sys.argv[1:3])
assert all(v["num_threads"] == 1 for v in threadpool_info())
base = home / "analysis"
root = home / "inputs"
gate = get(base / "gate.json")
modes = rows("SPECTRAL_RESULTS")
participation = rows("LOAD_PARTICIPATION")
basis = np.load(base / "spaces.npz")
geo = np.load(home / "study/geometry.npz")
ops = []
results = []
error = []
ferr = []
eerr = []
archive = []
L = 0.3048
for o in (0, 1):
    calls = []

    def action(A, v, label):
        y = A @ v
        for a, b in zip(np.atleast_2d(v.T), np.atleast_2d(y.T)):
            calls.append([label, hashlib.sha256(a.tobytes()).hexdigest(), hashlib.sha256(b.tobytes()).hexdigest()])
        assert len(calls) < 500
        return y

    folder = root / "FY" / f"K{o}"
    K = sparse.load_npz(folder / "reduced.npz").tocsr()
    assert K.shape == (1440, 1440) and (K - K.T).nnz == 0
    kk = np.load(folder / "elements.npz")["K" if o else "Ke"]
    node = np.load(folder / "primary.npz")
    ind = (6 * node["conn"][:, :, None] + np.arange(6)).reshape(-1, 24)
    ix = np.repeat(ind, 24, axis=1).ravel()
    iy = np.tile(ind, (1, 24)).ravel()
    B = sparse.csr_matrix((kk.ravel(), (ix, iy)), shape=(1470, 1470))
    assert np.linalg.norm((B[30:, 30:] - K).data) / np.linalg.norm(K.data) < 1e-10
    for c in ("FY", "FZ"):
        p = np.load(root / c / f"K{o}" / "primary.npz")
        assert np.array_equal(node["free"], p["free"])
        u = p["u"][30:]
        y = action(K, u, c)
        C = fsum(p["f"][30:] * u)
        assert abs(C - fsum(y * u)) < 1e-8 * C
        archive.append(C)
    v = np.load(home / "spectrum" / f"pairs{o}.npz")
    V = v["vectors"]
    D = np.ones(1440)
    D[np.arange(1440) % 6 > 2] = 1 / L
    y = D[:, None] * action(K, D[:, None] * V, "physical basis")
    for j, (x, eigval) in enumerate(zip(V.T, v["values"])):
        actual = np.linalg.norm(y[:, j] - eigval * x) / (abs(eigval) * np.linalg.norm(x))
        rec = next(z for z in modes if int(z["operator"]) == o and int(z["j"]) == j + 1)
        if rec["accepted"] != "True":
            continue
        assert actual <= 1e-6 and eigval > 0
        q = np.zeros(1470)
        q[30:] = D * x
        vec = (geo["T"][o] @ q[ind, None])[:, :, 0]
        proj = np.einsum("egij,ej->egi", geo["B"], vec)
        mat = get(root / "FY/model.json")["materials"]["shell"]
        E, nu, t = mat["E"], mat["nu"], mat["t"]
        coeff = E * t / (1 - nu**2)

        def plane(e):
            a, b, c = e.transpose(2, 0, 1)
            return coeff * (a * a + b * b + 2 * nu * a * b + 0.5 * (1 - nu) * c * c)

        blocks = np.array(
            [
                plane(proj[:, :, :3]),
                plane(proj[:, :, 3:6]) * t * t / 12,
                5 / 6 * E * t / (2 + 2 * nu) * (proj[:, :, 6:8] ** 2).sum(2),
                1e-4 * E * t * proj[:, :, 8] ** 2,
            ]
        )
        parts = (blocks * geo["w"]).sum((1, 2))
        eerr.append(
            max(abs(parts / eigval - np.array([float(rec[n]) for n in ("membrane", "bending", "shear", "drilling")])))
        )
        for c in ("FY", "FZ"):
            f = np.load(root / c / f"K{o}" / "primary.npz")["f"]
            p = fsum(f * q)
            ref = next(z for z in participation if int(z["operator"]) == o and int(z["j"]) == j + 1 and z["load"] == c)
            ferr.append(
                abs(p * p / eigval - float(ref["Cj_J"]))
                / get(home / "checkdata/archive.json")["states"][c + str(o)]["C"]
            )
        results.append([o, j + 1, actual])
    for mult in (1.0, 0.5, 2.0):
        for kind in ("pair", "all"):
            select = [
                z
                for z in rows("PROJECTED_COMPLIANCE")
                if int(z["operator"]) == o and z["space"] == kind and float(z["metric"]) == mult
            ]
            if not select:
                continue
            Z = basis[f"V{mult}_{kind}"].copy()
            Z[np.arange(1440) % 6 > 2] /= mult * L
            KZ = action(K, Z, "common" + str(mult) + kind)
            G = Z.T @ KZ
            vals, vec = np.linalg.eigh((G + G.T) / 2)
            assert vals.min() > 0
            for z in select:
                p = np.load(root / z["load"] / f"K{o}" / "primary.npz")
                coef = vec.T @ (Z.T @ p["f"][30:])
                e = vec.T @ (KZ.T @ p["u"][30:])
                cv = fsum(coef * coef / vals)
                en = fsum(e * e / vals)
                z["independent"] = cv
                error.extend(
                    [
                        abs(cv - float(z["restricted_C"])) / float(z["archived_C"]),
                        abs(en - float(z["energy_norm2_J"])) / float(z["archived_C"]),
                    ]
                )
            ops.extend(select)
    (out / f"actions{o}.json").write_text(json.dumps(calls) + "\n", encoding="utf-8", newline="\n")
for v in ops:
    if v["operator"] == "1":
        v0 = next(z for z in ops if z["operator"] == "0" and all(z[k] == v[k] for k in ("metric", "space", "load")))
        error.append(abs((v["independent"] - v0["independent"]) / float(v["delta_C"]) - float(v["delta_share"])))
assert max(error + ferr + eerr + [0]) <= 1e-6
report = dict(
    decision=gate["gate"],
    passed=True,
    compliances_J=archive,
    residuals=results,
    modal_error=max(ferr, default=0),
    space_error=max(error, default=0),
    energy_error=max(eerr, default=0),
)
(out / "review.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8", newline="\n")
print("Checked", len(results), len(ops), report["decision"], max(error + ferr + eerr + [0]))
