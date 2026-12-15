"""Independent global-XY reconstruction from the six retained DOFs per corner.

No QF element, assembly, recovery or solution routine is called. The only
stationarity systems are the two-by-two rotation blocks of individual T3s.
"""

import numpy as np
from oracle import C, E, constants, shape, rule


def mv(a, b):
    return (a @ b[..., None])[..., 0]


def spin(rot):
    return np.stack((rot[..., 1], -rot[..., 0]), axis=-1)


def strains(g):
    return np.column_stack((g[:, 0, 0], g[:, 1, 1], g[:, 1, 0] + g[:, 0, 1]))


def bubble(r, s):
    return 27 * r * s * (1 - r - s), 27 * np.array([s * (1 - 2 * r - s), r * (1 - r - 2 * s)])


def covariant(pts, u, tri, r, s):
    n, d = shape(tri, r, s)
    return u[:, :, 2] @ d + mv(d.T @ pts, spin(n @ u[:, :, 3:5]))


class Recovery:
    def __init__(self, xyz, conn, nodal, t):
        self.xy = xyz[conn, :2]
        self.conn = conn
        self.u = nodal[conn, :]
        self.tri = conn.shape[1] == 3
        self.t = t
        c = constants(t)
        self.cm = c["ext"] * C
        self.cb = c["D"] * C
        self.cs = c["S"]
        self.cd = 1.0e-4 * E * t
        self.delta = None
        if self.tri:
            self.init_triangle()
        else:
            self.bottom, self.top, self.left, self.right = [
                covariant(self.xy, self.u, False, r, s)[:, axis]
                for r, s, axis in [(0, -1, 0), (0, 1, 0), (-1, 0, 1), (1, 0, 1)]
            ]

    def init_triangle(self):
        _, d = shape(True, 0, 0)
        jac = d.T @ self.xy
        self.inv = np.linalg.inv(jac)
        self.det = np.linalg.det(jac)
        self.grad = self.inv @ (d.T @ self.u)
        # Affine corner rotations plus b*delta. At all three constant tying
        # locations b=1/2. D,E,F are permutations in barycentric coordinates,
        # so the cubic bubble cancels in their twisting difference.
        h = 1e-4
        a, b, c, d, e, f = [
            covariant(self.xy, self.u, True, r, s)
            for r, s in [
                (1 / 6, 2 / 3),
                (2 / 3, 1 / 6),
                (1 / 6, 1 / 6),
                (1 / 3 + h, 1 / 3 - 2 * h),
                (1 / 3 - 2 * h, 1 / 3 + h),
                (1 / 3 + h, 1 / 3 + h),
            ]
        ]
        self.tie0 = np.column_stack(((2 * b[:, 0] - b[:, 1] + c.sum(1)) / 3, (2 * a[:, 1] - a[:, 0] + c.sum(1)) / 3))
        self.twist = (f[:, 0] - d[:, 0]) - (f[:, 1] - e[:, 1])
        self.base_kappa = strains(spin(self.grad[:, :, 3:5]))
        self.shear_delta = np.array([[0.0, 0.5], [-0.5, 0.0]])
        hessian = np.zeros((len(self.xy), 2, 2))
        rhs = np.zeros((len(self.xy), 2))
        for r, s, weight in rule(True, "operator"):
            bmat = self.bending_delta(r, s)
            bt = bmat.swapaxes(1, 2)
            hessian += weight * (bt @ self.cb @ bmat + self.cs * (self.shear_delta.T @ self.shear_delta))
            rhs += weight * (mv(bt, self.base_kappa @ self.cb) + self.cs * self.tri_shear(r, s) @ self.shear_delta)
        self.delta = np.linalg.solve(hessian, -rhs[..., None])[..., 0]
        self.internals = self.u[:, :, 3:5].mean(axis=1) + self.delta
        self.stationarity = mv(hessian, self.delta) + rhs
        self.cond = np.linalg.cond(hessian)

    def bending_delta(self, r, s):
        db = self.inv @ bubble(r, s)[1]
        x, y = db[:, 0], db[:, 1]
        z = np.zeros_like(x)
        return np.stack((np.column_stack((z, x)), np.column_stack((-y, z)), np.column_stack((-x, y))), axis=1)

    def tri_shear(self, r, s):
        return mv(self.inv, self.tie0 + self.twist[:, None] * np.array([s - 1 / 3, 1 / 3 - r]))

    def evaluate(self, r, s):
        n, dn = shape(self.tri, r, s)
        pos = n @ self.xy
        v = n @ self.u
        rot = v[:, 3:5].copy()
        if self.tri:
            g = self.grad
            det = self.det
            rot += bubble(r, s)[0] * self.delta
            k = self.base_kappa + mv(self.bending_delta(r, s), self.delta)
            gamma = self.tri_shear(r, s) + 0.5 * spin(self.delta)
        else:
            jac = dn.T @ self.xy
            det = np.linalg.det(jac)
            inv = np.linalg.inv(jac)
            g = inv @ (dn.T @ self.u)
            k = strains(spin(g[:, :, 3:5]))
            cov = (
                np.column_stack(
                    ((1 - s) * self.bottom + (1 + s) * self.top, (1 - r) * self.left + (1 + r) * self.right)
                )
                / 2
            )
            gamma = mv(inv, cov)
        eps = strains(g[:, :, :2])
        drill = v[:, 5] + 0.5 * (g[:, 1, 0] - g[:, 0, 1])
        nforce = eps @ self.cm
        moment = k @ self.cb
        shear = self.cs * gamma
        energy = 0.5 * np.column_stack(
            (
                np.sum(nforce * eps, axis=1),
                np.sum(moment * k, axis=1),
                np.sum(shear * gamma, axis=1),
                self.cd * drill**2,
            )
        )
        return dict(
            xy=pos,
            det=det,
            uv=v[:, :2],
            w=v[:, 2],
            rot=rot,
            rz=v[:, 5],
            N=nforce,
            M=moment,
            Q=shear,
            eps=eps,
            kappa=k,
            gamma=gamma,
            drilling=drill,
            energy=energy,
        )

    def center(self, point):
        """Locate the physical center also when the grid intersection moved."""
        p = np.array(point)
        hits = np.flatnonzero(((self.xy.min(axis=1) <= p + 1e-14) & (self.xy.max(axis=1) >= p - 1e-14)).all(axis=1))
        choices = []
        for i in hits:
            rs = np.full(2, 1.0 / 3 if self.tri else 0.0)
            for _ in range(10):
                n, d = shape(self.tri, *rs)
                rs += np.linalg.solve(self.xy[i].T @ d, p - n @ self.xy[i])
            n, _ = shape(self.tri, *rs)
            if np.min(n) >= -1e-12 and np.linalg.norm(p - n @ self.xy[i]) < 1e-13:
                choices.append(dict(index=int(i), rs=rs, weights=n, value=n @ self.u[i, :, 2]))
        if not choices:
            raise ValueError("center could not be located")
        return choices
