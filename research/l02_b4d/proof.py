"""Second, integer Gram certificate. No implementation imported from the primary proof."""

from pathlib import Path
from math import isqrt
from collections import defaultdict
from fractions import Fraction
import sys
import json
import numpy as np
from scipy import sparse
from threadpoolctl import threadpool_info


def gram_proof(A):
    # A includes the positive margin. Reserve half for a strict diagonal-dominance check.
    scale = 2**32
    n = len(A)
    R = [[0] * n for _ in range(n)]
    for i in range(n):
        for j in range(i + 1):
            t = (A[i][j] - (2**53 if i == j else 0)) * scale * scale
            t -= sum(R[i][k] * R[j][k] for k in range(j))
            R[i][j] = isqrt(t) if i == j else t // R[j][j]
    gap = []
    for i in range(n):
        residual = [A[i][j] * scale * scale - sum(a * b for a, b in zip(R[i], R[j])) for j in range(n)]
        gap.append(residual[i] - sum(abs(v) for j, v in enumerate(residual) if i != j))
    assert min(gap) > 0
    return min(gap) / (scale**2 * 2**71)


home, out = map(Path, sys.argv[1:3])
assert all(z["num_threads"] == 1 for z in threadpool_info())
root = home / "inputs/FY"
row = np.load(root / "K0/primary.npz")
reference = json.loads((home / "checkdata/archive.json").read_bytes())
proof = []
for o in (0, 1):
    points = row["xyz"][row["conn"]] if o else np.load(root / "B4a.npz")["xp"]
    K = np.load(root / f"K{o}/elements.npz")["K" if o else "Ke"]
    store = defaultdict(int)
    margins = []
    for e, face in enumerate(row["conn"]):
        dof_ids = [int(6 * n + r) for n in face for r in range(6)]
        M = []
        for i in range(24):
            m = []
            for j in range(24):
                factor = 2 ** (70 + 2 * int(i % 6 >= 3) + 2 * int(j % 6 >= 3))
                z = round(float(K[e, i, j]) * factor) + round(float(K[e, j, i]) * factor)
                if min(dof_ids[i], dof_ids[j]) >= 30:
                    store[dof_ids[i] - 30, dof_ids[j] - 30] += z
                m.append(z + (2**54 if i == j else 0))
            M.append(m)
        for i, j in ((0, 1), (3, 2)):
            assert face[j] - face[i] == 5
            w = [round(float(points[e, j, k] - points[e, i, k]) * 2**37) for k in range(3)]
            assert sum(t * t for t in w) <= 2**60
            for r in range(6):
                a = {6 * i + r: -(2**35 if r < 3 else 2**30), 6 * j + r: 2**35 if r < 3 else 2**30}
                if r < 3:
                    a[6 * i + 3 + (r + 1) % 3] = -w[(r + 2) % 3]
                    a[6 * i + 3 + (r + 2) % 3] = w[(r + 1) % 3]
                for h, v in a.items():
                    for k, u in a.items():
                        M[h][k] -= 800 * v * u
        margins.append(gram_proof(M))
    red = sparse.load_npz(root / f"K{o}/reduced.npz").tocsr()
    sums = [Fraction(0)] * 1440
    for i in range(1440):
        for j, x in zip(red.indices[red.indptr[i] : red.indptr[i + 1]], red.data[red.indptr[i] : red.indptr[i + 1]]):
            val = Fraction.from_float(float(x)) * 4 ** (int(i % 6 >= 3) + int(j % 6 >= 3))
            sums[i] += abs(val - Fraction(store.pop((i, int(j)), 0), 2**71))
    for (i, j), v in store.items():
        sums[i] += abs(Fraction(v, 2**71))
    error = max(sums)
    bound = Fraction(1, 10000) - Fraction(4, 2**17) - error
    cert = reference["operators"][str(o)]["certificate"]
    assert bound > 0 and abs(float(bound) - cert["lower_m"]) < 1e-14
    proof.append(
        dict(
            operator=o,
            gram_count=len(margins),
            min_dominance_Npm=min(margins),
            exact_row_gap=float(error),
            auxiliary_lower=float(bound),
        )
    )
(out / "proof.json").write_text(json.dumps(proof, indent=2) + "\n", encoding="utf-8", newline="\n")
print(proof)
