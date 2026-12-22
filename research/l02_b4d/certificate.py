"""Integer comparison with the archived sparse forms. Only 24 by 24 leading minors."""

from collections import defaultdict
from fractions import Fraction
import numpy as np
from common import idx, L, source

Q = 2**35
M = Q * Q
m = 0.25
tau = Fraction(1, 2**17)


def minors(A):
    a = A.tolist()
    prev = 1
    bits = []
    for i in range(24):
        d = a[i][i]
        if d <= 0:
            return False, bits
        bits.append(d.bit_length())
        for j in range(i + 1, 24):
            for k in range(j, 24):
                t, r = divmod(a[j][k] * d - a[i][k] * a[i][j], prev)
                assert r == 0
                a[j][k] = t
        prev = d
    return True, bits


def certify(root, op, Ke, Y, reduced):
    ref = defaultdict(int)
    tests = []
    cover = set()
    counts = defaultdict(int)
    for e, face in enumerate(idx):
        D = np.tile([1, 1, 1, 4, 4, 4], 4)
        A = np.array([[round(float(w) * M) for w in row] for row in Ke[e] * np.outer(D, D)], dtype=object)
        B = A + A.T
        W = np.zeros((12, 24), dtype=object)
        for t, (i, j) in enumerate(((0, 1), (3, 2))):
            a, b, c = [round(float(x) * Q) for x in (Y[e, j] - Y[e, i]) / m]
            assert a * a + b * b + c * c <= (Q // 32) ** 2
            # + skew(chord/m) times the scaled rotation
            W[t * 6 : t * 6 + 3, i * 6 + 3 : i * 6 + 6] = [[0, -c, b], [c, 0, -a], [-b, a, 0]]
            for k in range(6):
                fac = Q if k < 3 else Q // 32
                W[t * 6 + k, j * 6 + k] = fac
                W[t * 6 + k, i * 6 + k] = -fac
            cover.add((int(face[i * 6] // 6), int(face[j * 6] // 6)))
        G = B - 800 * (W.T @ W) + np.eye(24, dtype=object) * int(2 * M * tau)
        ok, bits = minors(G)
        tests.append(dict(element=e, positive=ok, checked=len(bits), determinant_bits=bits[-1] if bits else 0))
        for r, i in enumerate(face - 30):
            if i >= 0:
                counts[int(i)] += 1
                for c, j in enumerate(face - 30):
                    if j >= 0:
                        ref[int(i), int(j)] += B[r, c]
    assert cover == {(i, i + 5) for i in range(240)} and len(counts) == 1440 and max(counts.values()) == 4
    K = reduced.tocoo()
    assert (K - K.T).nnz == 0
    for i, j, x in zip(K.row, K.col, K.data):
        ref[int(i), int(j)] -= 2 * round(float(x) * (4 if i % 6 >= 3 else 1) * (4 if j % 6 >= 3 else 1) * M)
    sums = [0] * 1440
    for (i, j), v in ref.items():
        sums[i] += abs(v)
    delta = Fraction(max(sums), 2 * M) + Fraction(1440, M)
    lower = Fraction(400, 4_000_000) - 4 * tau - delta
    good = all(t["positive"] for t in tests) and lower > 0
    scales = {}
    for a in (L, L / 2, 2 * L):
        S = source(root, op, a).tocoo()
        err = [0] * 1440
        # The unscaled undoing of the metric is exact rational arithmetic.
        N, H = (4 * a).as_integer_ratio()
        J = 2**200
        known = {}
        for i, j, x in zip(K.row, K.col, K.data):
            num, den = float(x).as_integer_ratio()
            assert J % den == 0
            k = int(i % 6 >= 3) + int(j % 6 >= 3)
            known[int(i), int(j)] = num * (J // den) * (4**k) * H**2
        for i, j, x in zip(S.row, S.col, S.data):
            num, den = float(x).as_integer_ratio()
            assert J % den == 0
            k = int(i % 6 >= 3) + int(j % 6 >= 3)
            z = num * (J // den) * N**k * H ** (2 - k)
            err[i] += abs(known.pop((int(i), int(j))) - z)
        assert not any(known.values())
        back = Fraction(max(err), J * H**2)
        lb = (lower - back) * min(Fraction(1), Fraction(H, N)) ** 2
        good = good and lb > 0
        scales[str(a)] = dict(error=float(back), lower_Npm=float(lb) if good else None)
    return dict(
        certified=bool(good),
        assembly_error=float(delta),
        lower_m=float(lower) if good else None,
        scales=scales,
        tests=tests,
    )
