"""Descriptive readback only, no decision threshold. Exact dyadic products at the last J23 step."""

import sys, math
from pathlib import Path
from fractions import Fraction as F

sys.path.insert(0, str(Path(__file__).parent))
from common import H, I, C, check, sha, load, save, rows, table, np, arr, norm, peak
from scipy import sparse

check()
folder = H / "native"
assert sha(folder / "result.json") == load(folder / "receipt.json")["result"]
result = load(folder / "result.json")
a = result["audit"]
q = result["qualification_summary"]
v = {r["name"]: {e["index"]: e["value"] for e in r["nonzero_entries"]} for r in a["vectors"]}
assert not v["final_damping_force"] and not v["final_external_load"]
K, M = [sparse.load_npz(H / f"{k}.npz") for k in ("K", "M")]
u, a1 = [arr(folder / "state.npz")[k] for k in ("displacement", "acceleration")]


def dense_vector(k):
    return np.array([v[k].get(i, 0.0) for i in range(len(u))])


assert np.array_equal(K @ u, dense_vector("final_internal_force"))
assert np.array_equal(M @ a1, dense_vector("final_inertial_force"))
raw = dense_vector("dynamic_residual")
assert np.array_equal(raw, M @ a1 + K @ u)


def dyadic(b):
    n, d = float(b).as_integer_ratio()
    return n, d.bit_length() - 1


def mul(A, x):
    split = list(map(dyadic, x))
    for lo, hi in zip(A.indptr[:-1], A.indptr[1:]):
        p = 0
        e = 0
        for k, j in zip(A.data[lo:hi], A.indices[lo:hi], strict=True):
            i, m = dyadic(k)
            h, n = split[j]
            expo = m + n
            q = i * h
            if expo > e:
                p <<= expo - e
                e = expo
            p += q << (e - expo)
        yield F(p, 1 << e)


free = a["boundary"]["free_indices"]
ex = [x + y for x, y in zip(mul(K, u), mul(M, a1), strict=True)]
exact2 = sum(ex[i] * ex[i] for i in free)
gap2 = sum((ex[i] - F(raw[i])) ** 2 for i in free)
stored2 = sum(F(raw[i]) ** 2 for i in free)
cross = sum(2 * ex[i] * (F(raw[i]) - ex[i]) for i in free)
assert stored2 == exact2 + gap2 + cross
out = dict(
    status=result["status"],
    verification_profile=q["verification_profile"],
    run_verdict=q["run_verdict"],
    blocking_errors=q["blocking_errors"],
    warnings=q["warnings"],
    state_sha256=sha(folder / "state.npz"),
    source_K=sha(H / "K.npz"),
    source_M=sha(H / "M.npz"),
    termwise_native_matches=True,
    final_native=a["equilibrium"]["free_residual_norm"],
    exact_squared_N2=str(exact2),
    exact_norm_N=math.sqrt(float(exact2)),
    evaluation_gap_norm_N=math.sqrt(float(gap2)),
    cross_N2=float(cross),
    raw_squared_N2=str(stored2),
    max_component_index=max(free, key=lambda i: abs(ex[i])),
    scope="descriptive check on preflight CSR confirmed by native terminal vectors",
)
save(H / "supplement.json", out)
table(
    H / "J23_LAST_FREE.csv",
    [
        dict(
            index=i,
            node=i // 3,
            component=("UX", "UY", "UZ")[i % 3],
            native_N=raw[i],
            exact_rational_N=str(ex[i]),
            exact_N=float(ex[i]),
            evaluation_N=float(F(raw[i]) - ex[i]),
        )
        for i in free
    ],
)
print({k: v for k, v in out.items() if not k.endswith("N2")})
