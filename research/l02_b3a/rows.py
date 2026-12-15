"""Sampled independent binary64 row operators in the actual facet frame."""

import numpy as np
from mechanics import C
from precise import F, exact, sample


def dunavant():
    yield 1 / 3, 1 / 3, 0.1125
    for a, b, w in [
        (0.059715871789770, 0.470142064105115, 0.066197076394253),
        (0.797426985353087, 0.101286507323456, 0.062969590272414),
    ]:
        yield a, b, w
        yield b, a, w
        yield b, b, w


def raw_tri(X, U, D, S):
    L = np.array([[-1, -1], [1, 0], [0, 1]])
    J = L.T @ X
    inv_jac = np.linalg.inv(J)

    def cov(r, z):
        b = 27 * r * z * (1 - r - z)
        N = np.r_[np.array([1 - r - z, r, z]) - b / 3, b]
        row = np.zeros((2, 20))
        row[:, [2, 8, 14]] = L.T
        row[:, [3, 9, 15, 18]] = -np.outer(J[:, 1], N)
        row[:, [4, 10, 16, 19]] = np.outer(J[:, 0], N)
        return row

    c = 1 / 3
    d = 0.0001
    A, B, P, H, K, T = [
        cov(r, z)
        for r, z in [
            (1 / 6, 2 / 3),
            (2 / 3, 1 / 6),
            (1 / 6, 1 / 6),
            (c + d, c - 2 * d),
            (c - 2 * d, c + d),
            (c + d, c + d),
        ]
    ]
    x = 2 / 3 * (B[0] - 0.5 * B[1]) + (P[0] + P[1]) / 3
    y = 2 / 3 * (A[1] - 0.5 * A[0]) + (P[0] + P[1]) / 3
    tau = (T[0] - H[0]) - (T[1] - K[1])

    def op(r, z):
        return inv_jac @ np.vstack([x + tau * (3 * z - 1) / 3, y + tau * (1 - 3 * r) / 3])

    # Only the last two stationarity equations are needed.
    rows = np.zeros((2, 20))
    for r, z, wt in dunavant():
        db = np.array([27 * z * (1 - 2 * r - z), 27 * r * (1 - r - 2 * z)])
        gx, gy = (np.vstack([L - db / 3, db]) @ inv_jac.T).T
        Bm = np.zeros((3, 20))
        Bm[:, [3, 9, 15, 18]] = np.array([np.zeros(4), -gy, -gx])
        Bm[:, [4, 10, 16, 19]] = np.array([gx, np.zeros(4), gy])
        Bs = op(r, z)
        rows += wt * (Bm[:, -2:].T @ (D * C) @ Bm + Bs[:, -2:].T @ (S * np.eye(2)) @ Bs)
    recovery = -np.linalg.solve(rows[:, -2:], rows[:, :18])
    return op, np.r_[U.ravel(), recovery @ U.ravel()]


def raw_quad(X, U):
    def shape(r, z):
        return (
            np.array([(1 - r) * (1 - z), (1 + r) * (1 - z), (1 + r) * (1 + z), (1 - r) * (1 + z)]) / 4,
            np.array([[z - 1, 1 - z, 1 + z, -1 - z], [r - 1, -1 - r, 1 + r, 1 - r]]) / 4,
        )

    def tie(r, z, k):
        N, d = shape(r, z)
        ex, ey = d[k] @ X
        q = np.zeros(24)
        q[2::6], q[3::6], q[4::6] = d[k], -ey * N, ex * N
        return q

    a, b, c, d = tie(0, -1, 0), tie(1, 0, 1), tie(0, 1, 0), tie(-1, 0, 1)

    def op(r, z):
        r, z = 2 * r - 1, 2 * z - 1
        return np.linalg.inv(shape(r, z)[1] @ X) @ np.vstack(
            [((1 - z) * a + (1 + z) * c) / 2, ((1 - r) * d + (1 + r) * b) / 2]
        )

    return op, U.ravel()


def sample_rows(key, nx, ny, field, u, nat, hp):
    length = np.linalg.norm
    for i, j in sample(nx, ny):
        for half in range(1 + field.tri):
            e = (i * ny + j) * (1 + field.tri) + half
            R = nat["frame"][e, :2, :2]
            X = field.x[e]
            edge = X[1] - X[0]
            assert length(R[0] - edge / length(edge)) < 1e-13
            local = (X - X.mean(0)) @ R.T
            U = u[e].copy()
            U[:, 3:5] = U[:, 3:5] @ R.T
            op, uc = raw_tri(local, U, field.D, field.S) if field.tri else raw_quad(local, U)
            for loc, p in enumerate(r for r in hp if int(r["element"]) == e):
                r, z = float(p["r"]), float(p["s"])
                B = op(r, z)
                q = field.S * (B @ uc) @ R
                hp_gap = sum((exact(q[k]) - F(p["Q" + "xy"[k] + "60"])) ** 2 for k in range(2)).sqrt()
                nat_gap = length(q - nat["Q"][e] @ R) if loc == 0 else None
                row_amp = length(abs(B) @ abs(uc)) / length(B @ uc)
                yield dict(
                    id=key,
                    element=e,
                    r=r,
                    s=z,
                    center=int(loc == 0),
                    Qx=q[0],
                    Qy=q[1],
                    row_vs_decimal=float(hp_gap),
                    row_vs_native=nat_gap,
                    row_vs_edges=length(q - np.array([float(p["Qx64"]), float(p["Qy64"])])),
                    row_condition=row_amp,
                )
