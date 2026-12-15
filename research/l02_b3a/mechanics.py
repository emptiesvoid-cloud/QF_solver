"""Independent edge reconstruction on the regular B1 geometries (XY, SI)."""

import numpy as np

E, nu = 70e9, 0.3
a, b = np.pi, np.pi / 0.8
s = a * a + b * b
C = np.array([[1.0, nu, 0], [nu, 1.0, 0], [0, 0, (1 - nu) / 2]])


def constants(t):
    return E * t**3 / (12 * (1 - nu**2)), (5 / 6) * E * t / (2 * (1 + nu))


def dot(x, y):
    return (x * y).sum(-1)


def sq(x):
    return dot(x, x)


def mv(m, v):
    return (m @ v[..., None])[..., 0]


def oracle(x, D, S):
    X, Y = x[..., 0] * a, x[..., 1] * b
    sx, sy, cx, cy = np.sin(X), np.sin(Y), np.cos(X), np.cos(Y)
    phi = sx * sy
    grad = np.stack([a * cx * sy, b * sx * cy], -1)
    B = -1 / (D * s * s)
    w = (B - 1 / (S * s)) * phi
    v = -B * grad
    M = (
        D
        * B
        * np.stack(
            [(a * a + nu * b * b) * phi, (b * b + nu * a * a) * phi, -(1 - nu) * a * b * cx * cy], -1
        )
    )
    return w, v, M, -grad / s


def rule(tri):
    u, w = np.polynomial.legendre.leggauss(12)
    p, q = [v.ravel() for v in np.meshgrid((1 + u) / 2, (1 + u) / 2)]
    wt = np.outer(w, w).ravel() / 4
    if tri:
        return p, q * (1 - p), 2 * (1 - p) * wt
    return p, q, wt


def check_grid(xy, con, nx, ny, tri):
    i, j = np.indices((nx + 1, ny + 1)).reshape(2, -1)
    assert np.max(abs(xy - np.c_[i / nx, 0.8 * j / ny])) < 1e-14
    faces = []
    for i in range(nx):
        for j in range(ny):
            A = i * (ny + 1) + j
            B, C, D = A + ny + 1, A + ny + 2, A + 1
            if tri:
                faces.extend([[A, B, C], [A, C, D]] if (i + j) % 2 == 0 else [[A, B, D], [B, C, D]])
            else:
                faces.append([A, B, C, D])
    assert np.array_equal(faces, con)


class Fields:
    # v=(RY,-RX). Natural coordinates on unit square for Q4.
    def __init__(self, x, u, t):
        self.x = x
        self.w = u[:, :, 2]
        self.v = np.stack([u[:, :, 4], -u[:, :, 3]], -1)
        self.D, self.S = D, S = constants(t)
        self.tri = x.shape[1] == 3
        J = x[:, [1, -1]] - x[:, 0:1]
        self.area = np.linalg.det(J) / (2 if self.tri else 1)
        assert np.min(self.area) > 0
        self.inv = np.linalg.inv(J)
        self.grad = mv(self.inv, self.w[:, [1, -1]] - self.w[:, 0:1])
        if self.tri:
            self.triangle(J)
        else:
            assert abs(x[:, 2] - x[:, 1] - x[:, 3] + x[:, 0]).max() < 1e-14
            self.h = J[:, 0, 0]
            self.k = J[:, 1, 1]
            self.edges = np.column_stack([self.edge(i, j) for i, j in [(0, 1), (3, 2), (0, 3), (1, 2)]])

    def edge(self, i, j):
        return (
            self.w[:, j]
            - self.w[:, i]
            + dot(self.x[:, j] - self.x[:, i], (self.v[:, i] + self.v[:, j]) * 0.5)
        )

    def triangle(self, J):
        e01, e12, e02 = self.edge(0, 1), self.edge(1, 2), self.edge(0, 2)
        circ = e01 + e12 - e02
        self.g = mv(self.inv, np.column_stack([e01 - circ / 3, e02 + circ / 3]))
        dv = self.v[:, 1:] - self.v[:, :1]
        self.tw = 3e-4 * (dot(J[:, 0], dv[:, 1]) - dot(J[:, 1], dv[:, 0]))
        self.G = self.inv @ dv
        # Exact area average of grad(bubble) outer grad(bubble).
        L = 4.05 * (self.inv @ np.array([[2.0, 1.0], [1.0, 2.0]]) @ self.inv.transpose(0, 2, 1))
        identity = np.eye(2)
        self.H = (
            self.D * ((1 - nu) * np.trace(L, axis1=1, axis2=2)[:, None, None] * identity + (1 + nu) * L) / 2
        )
        A = self.H + self.S / 4 * identity
        self.delta = np.linalg.solve(A, (-self.S / 2 * self.g)[..., None])[..., 0]
        self.internal = self.v.mean(1) + self.delta
        self.cond = np.linalg.cond(A)
        self.station = np.linalg.norm(mv(A, self.delta) + self.S / 2 * self.g, axis=1)
        self.mean = self.S * (self.g + 0.5 * self.delta)
        self.filter = self.H @ np.linalg.inv(A)

    def shear(self, r, z):
        # q, grad w, MITC rotation part without bubble, bubble part
        if self.tri:
            tw = mv(self.inv, self.tw[:, None] * np.array([z - 1 / 3, 1 / 3 - r]))
            return self.mean + self.S * tw, self.grad, self.g - self.grad + tw, self.delta * 0.5
        a, b, c, d = self.edges.T
        q = np.column_stack([((1 - z) * a + z * b) / self.h, ((1 - r) * c + r * d) / self.k])
        u, v, w, y = self.w.T
        g = np.column_stack(
            [((1 - z) * (v - u) + z * (w - y)) / self.h, ((1 - r) * (y - u) + r * (w - v)) / self.k]
        )
        return self.S * q, g, q - g, np.zeros_like(g)

    def all(self, r, z):
        if self.tri:
            N = np.array([1 - r - z, r, z])
            v = N @ self.v + 27 * r * z * (1 - r - z) * self.delta
            db = self.inv @ np.array([27 * z * (1 - 2 * r - z), 27 * r * (1 - r - 2 * z)])
            G = self.G + db[:, :, None] * self.delta[:, None, :]
        else:
            N = np.array([(1 - r) * (1 - z), r * (1 - z), r * z, (1 - r) * z])
            v = N @ self.v
            G = self.inv @ np.array([[z - 1, 1 - z, z, -z], [r - 1, -r, r, 1 - r]]) @ self.v
        M = self.D * np.column_stack([G[:, 0, 0], G[:, 1, 1], G[:, 1, 0] + G[:, 0, 1]]) @ C
        return N @ self.x, self.w @ N, v, M, self.shear(r, z)
