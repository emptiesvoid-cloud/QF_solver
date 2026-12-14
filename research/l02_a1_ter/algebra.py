"""Bounded linear algebra on archived binary systems, no FEM imports."""

import io
import json
import sys
import time
import zipfile
from fractions import Fraction
from pathlib import Path

sys.path.insert(0, r"E:/qf_l02_a1_ter_20261214/deps")
import mpmath as mp
import numpy as np
import scipy
from scipy.sparse import csr_matrix
from scipy.sparse.linalg import splu

archive = Path(sys.argv[1])
case = sys.argv[2]
action = sys.argv[3]
out = Path(sys.argv[4])
with zipfile.ZipFile(archive) as z:
    data = np.load(io.BytesIO(z.read(f"{case}0/primary/operands.npz")), allow_pickle=False)
    arr = {k: data[k] for k in data.files}
    data3 = np.load(io.BytesIO(z.read(f"{case}3/primary/operands.npz")), allow_pickle=False)
    a3 = {k: data3[k] for k in data3.files}
    guard = json.loads(z.read(f"{case}0/primary/guard.json"))
    model = json.loads(z.read(f"{case}0/primary/model.json"))
for k in ("A_data", "A_indices", "A_indptr", "A_shape", "b"):
    assert arr[k].dtype == a3[k].dtype and arr[k].tobytes() == a3[k].tobytes(), k
assert np.array_equal(arr["x"], a3["refinement_x_0"])
a = csr_matrix((arr["A_data"], arr["A_indices"], arr["A_indptr"]), shape=tuple(arr["A_shape"]))
b = arr["b"]
assert a.shape == ((432, 432) if case == "B" else (108, 108))
assert a.dtype == b.dtype == arr["x"].dtype == np.float64
ind = arr["independent"]
mapping = guard["reductions"][0]["dofs"]
assert len(mapping) == len(model["nodes"]) * 3 and len(ind) == a.shape[0]
tip = [3 * i + 2 for i, p in enumerate(model["nodes"]) if p[0] == 20.0]
indices = [int(np.where(ind == x)[0][0]) for x in tip]


def exact(v):
    p, q = float(v).as_integer_ratio()
    return mp.mpf(p) / q


def vec(x):
    return [exact(v) for v in x]


def product(x):
    return [
        mp.fsum(exact(a.data[k]) * x[a.indices[k]] for k in range(a.indptr[i], a.indptr[i + 1])) for i in range(len(b))
    ]


def norm(x):
    return mp.sqrt(mp.fsum(v * v for v in x))


def ratio(x):
    p = product(x)
    r = [u - exact(v) for u, v in zip(p, b)]
    den = max(norm(p), norm(vec(b)))
    return norm(r) / den if den else (mp.mpf(0) if not norm(r) else mp.inf)


def save(x):
    return [mp.nstr(v, 145) for v in x]


def load(path):
    return [mp.mpf(v) for v in json.loads(path.read_text())["solution"]]


def rounded_metrics(x):
    xf = np.array([float(v) for v in x])
    native = a @ xf
    rr = native - b
    dn = max(np.linalg.norm(native), np.linalg.norm(b))
    nr = float(np.linalg.norm(rr) / dn) if dn else (0 if not np.linalg.norm(rr) else float("inf"))
    xx = [Fraction.from_float(float(v)) for v in xf]
    bb = [Fraction.from_float(float(v)) for v in b]
    pp = [
        sum(
            (Fraction.from_float(float(a.data[k])) * xx[a.indices[k]] for k in range(a.indptr[i], a.indptr[i + 1])),
            Fraction(),
        )
        for i in range(len(b))
    ]
    r = [u - v for u, v in zip(pp, bb)]
    n = sum(t * t for t in r)
    d = max(sum(t * t for t in pp), sum(t * t for t in bb))
    er = (
        mp.sqrt(mp.mpf(n.numerator) / n.denominator / (mp.mpf(d.numerator) / d.denominator))
        if d
        else (0 if n == 0 else mp.inf)
    )
    return {
        "native_ratio": nr,
        "dyadic_ratio": str(er),
        "raw": "PASS" if nr <= 1e-7 else "REJECT_RAW",
        "full_guard": "NOT_EVALUATED",
    }


def metrics(label, x, ref):
    delta = [a - b for a, b in zip(x, ref)]
    denom = norm(ref)
    tipref = mp.fsum(ref[i] for i in indices) / len(indices)
    tipval = mp.fsum(x[i] for i in indices) / len(indices)
    return {
        "label": label,
        "mp_ratio": str(ratio(x)),
        "rounded": rounded_metrics(x),
        "relative_displacement": str(norm(delta) / denom if denom else (0 if norm(delta) == 0 else mp.inf)),
        "weighted_tip": str(tipval),
        "weighted_tip_difference": str(tipval - tipref),
        "weighted_tip_relative": str(abs((tipval - tipref) / tipref) if tipref else (0 if tipval == 0 else mp.inf)),
    }


start = time.monotonic()
if action in ("80", "120"):
    mp.mp.dps = int(action)
    A = mp.matrix(a.shape[0])
    for i in range(a.shape[0]):
        for k in range(a.indptr[i], a.indptr[i + 1]):
            A[i, int(a.indices[k])] = exact(a.data[k])
    sol = mp.lu_solve(A, mp.matrix(vec(b)))
    x = list(sol)
    r = ratio(x)
    result = {
        "precision": int(action),
        "algorithm": "mpmath LU with partial pivoting, no SPD assumption",
        "normalized_residual_independent_csr": str(r),
        "solution": save(x),
        "reference_solves": 1,
        "factorizations": 1,
        "residual_evaluations": 1,
    }
else:
    mp.mp.dps = 120
    ref80 = load(out.parent / f"{case}-80.json")
    ref = load(out.parent / f"{case}-120.json")
    agreement = norm([a - b for a, b in zip(ref80, ref)]) / norm(ref)
    assert ratio(ref80) <= mp.mpf("1e-30") and ratio(ref) <= mp.mpf("1e-30") and agreement <= mp.mpf("1e-20")
    items = [
        metrics("reference_80", ref80, ref),
        metrics("reference_120", ref, ref),
        metrics(case + "0", vec(arr["x"]), ref),
        metrics(case + "3", vec(a3["x"]), ref),
    ]
    mp.mp.dps = 80
    ref = [mp.mpf(x) for x in ref]
    x = vec(arr["x"])
    factor = splu(a.tocsc(), permc_spec="COLAMD", diag_pivot_thresh=1.0, options={"Equil": True})
    for step in range(1, 4):
        res = [exact(v) - p for v, p in zip(b, product(x))]
        correction = factor.solve(np.array([float(v) for v in res]))
        x = [u + exact(v) for u, v in zip(x, correction)]
        item = metrics("correction_" + str(step), x, ref)
        item["solution"] = save(x)
        items.append(item)
    result = {
        "agreement_80_120": str(agreement),
        "items": items,
        "factorizations": 1,
        "correction_solves": 3,
        "algorithm": "SuperLU binary64 COLAMD pivot=1 Equil=True; 80-decimal residual and accumulation",
        "reference_solves": 0,
    }
result.update(
    case=case,
    elapsed_seconds=time.monotonic() - start,
    mpmath=mp.__version__,
    mp_backend=mp.libmp.BACKEND,
    numpy=np.__version__,
    scipy=scipy.__version__,
    native_fem_calls=0,
)
out.write_text(json.dumps(result, indent=2) + "\n")
