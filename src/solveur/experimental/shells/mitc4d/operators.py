"""One spatial Q4. M2-E operators as used by F/G, with no global equation or solver."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .directors import director_columns
from .geometry import GAUSS, TIES, certify, dot, frozen, length, require, shape, unit
from .stabilization import coefficient, project, relative_rotation

BLOCKS = (
    ("membrane", slice(0, 3)),
    ("bending", slice(3, 5)),
    ("torsion", slice(5, 6)),
    ("MITC", slice(6, 8)),
    ("drill", slice(8, 9)),
)


def material(t: float, young: float, nu: float):
    """Conjugate law in engineering components, with the ninth channel isolated."""
    require(np.isfinite([t, young, nu]).all() and t > 0 and young > 0 and -1 < nu < 0.5, "SECTION")
    shear = 0.5 * young / (1 + nu)
    plane = np.array([[1.0, nu, 0.0], [nu, 1.0, 0.0], [0.0, 0.0, 0.5 * (1 - nu)]]) * (young / (1 - nu**2))
    law = np.zeros((9, 9))
    law[:3, :3] = t * plane
    law[3:6, 3:6] = t**3 / 12 * plane
    law[6:, 6:] = np.diag([5 * shear * t / 6, 5 * shear * t / 6, coefficient(young, t)])
    require(np.all(np.diag(law) > 0), "SECTION")
    return frozen(law)


def _transpose(a):
    return a.swapaxes(-1, -2)


def _engineering(a):
    return np.stack((a[..., 0, 0], a[..., 1, 1], a[..., 0, 1] + a[..., 1, 0]), axis=-1)


def _at_dofs(q, matrix):
    return (q @ matrix.reshape(len(matrix), 24, -1)).reshape(len(matrix), *matrix.shape[2:])


@dataclass(frozen=True)
class Spectrum:
    physical_null: int
    stabilized_null: int
    gram_null: int
    negative: int
    gram_bound: float
    weak_ratio: float
    rigid_residual: float
    root_gram_gap: float

    def require_separation(self):
        require((self.physical_null, self.stabilized_null) == (10, 6), "ROOT_MODES")
        require(self.negative == 0 and self.gram_null == 6, "GRAM_SEPARATION")
        require(self.rigid_residual <= 1e-10, "RIGID_MOTION")
        require(self.root_gram_gap <= 1e-10, "GRAM_CONSISTENCY")


class Element:
    """One parent, ordered corners, with units m and rad. B[site,DOF,measure]."""

    def __init__(self, x, directors, sites=GAUSS):
        x, directors = np.asarray(x, dtype=float), np.asarray(directors, dtype=float)
        self.size, self.margins = certify(x, directors)
        self.nodes = frozen(x.copy())
        self.sites = frozen(np.array(sites, dtype=float, copy=True))
        shape(self.sites)
        count = len(self.sites)
        # Ties are evaluated on the same map, including the director variation.
        values, gradients = shape(np.vstack((self.sites, TIES)))
        tangents = gradients @ (x - x[:1])
        area = np.cross(tangents[:, 0], tangents[:, 1])
        n = unit(area)
        e1 = unit(tangents[:, 0])
        axes = np.stack((e1, np.cross(n, e1)), axis=1)
        inverse = np.linalg.inv(tangents @ _transpose(axes))
        coordinate_dofs = np.eye(24).reshape(24, 4, 6)
        displacement, rotation = coordinate_dofs[:, :, :3], coordinate_dofs[:, :, 3:]
        d, ds, v, vs = director_columns(values, gradients, directors, rotation)
        require(np.all(dot(d, n) > 0), "UNCERTIFIED_FACE")
        du = np.einsum("gai,fij->gfaj", gradients, displacement)
        a = tangents[:, None]
        change = inverse[:, None]
        membrane = _engineering(change @ (a @ _transpose(du)) @ _transpose(change))
        bending = _engineering(change @ (a @ _transpose(vs) + ds[:, None] @ _transpose(du)) @ _transpose(change))
        covariant = dot(du, d[:, None, None]) + dot(a, v[:, :, None])
        ties = covariant[count:]
        linked = np.empty_like(covariant[:count])
        for k, r in enumerate((self.sites[:, 1], self.sites[:, 0])):
            low, high = ties[2 * k, :, k], ties[2 * k + 1, :, k]
            linked[..., k] = 0.5 * ((1 - r[:, None]) * low + (1 + r[:, None]) * high)
        shear = linked @ _transpose(inverse[:count])
        self.B = frozen(np.concatenate((membrane[:count], bending[:count], shear), axis=-1))
        relative, spin = relative_rotation(change @ du, rotation, values, axes, n)
        self.relative, self.spin = frozen(relative[:count]), frozen(spin[:count])
        self.raw = frozen((covariant @ _transpose(inverse))[:count])
        self.v, self.vs = frozen(v[:count]), frozen(vs[:count])
        self.d, self.ds = frozen(d[:count]), frozen(ds[:count])
        self.axes, self.n = frozen(axes[:count]), frozen(n[:count])
        self.X = frozen(values[:count] @ x)
        self.W = frozen(length(area[:count]))

    def drill(self, choice):
        return project(self.relative, self.n, self.d, choice)

    def rows(self, choice):
        return np.concatenate((self.B, self.drill(choice)[..., None]), axis=-1)

    def fields(self, q, choice):
        q = np.asarray(q, dtype=float)
        require(q.shape in ((4, 6), (24,)) and np.isfinite(q).all(), "NODAL_DATA")
        q = q.reshape(24)
        return dict(
            S=frozen(np.column_stack((q @ self.B, self.drill(choice) @ q))),
            raw=frozen(q @ self.raw),
            spin=frozen(q @ self.spin),
            v=frozen(q @ self.v),
            vs=frozen(_at_dofs(q, self.vs)),
        )

    def _integration(self):
        require(np.array_equal(self.sites, GAUSS), "INTEGRATION")

    def stiffness(self, choice, law):
        self._integration()
        b = self.rows(choice)
        weights = self.W[:, None, None]
        return frozen(
            np.stack([np.sum(((b[..., i] @ law[i, i]) @ _transpose(b[..., i])) * weights, axis=0) for _, i in BLOCKS])
        )

    def dual(self, resultants, choice):
        """Return five independent 24-component generalized force vectors."""
        self._integration()
        b = self.rows(choice)
        s = np.asarray(resultants, dtype=float)
        require(s.shape == (4, 9) and np.isfinite(s).all(), "RESULTANTS")
        return frozen(
            np.stack(
                [np.sum((s[:, None, i] @ _transpose(b[..., i]))[:, 0] * self.W[:, None], axis=0) for _, i in BLOCKS]
            )
        )

    def stresses(self, q, choice, t, young, nu):
        """Direct point values, independent of any integration or averaging rule."""
        values = self.fields(q, choice)
        strain = values["S"]
        stress = strain @ material(t, young, nu)
        force, moment, shear = stress[:, :3], stress[:, 3:6], stress[:, 6:8]
        density = 0.5 * np.stack([dot(stress[:, i], strain[:, i]) for _, i in BLOCKS], axis=-1)
        return dict(
            **values,
            N=frozen(force),
            M=frozen(moment),
            Q=frozen(shear),
            alpha=strain[:, 8],
            drill_stress=frozen(stress[:, 8]),
            density=frozen(density),
            plus=frozen(force / t + 6 * moment / t**2),
            minus=frozen(force / t - 6 * moment / t**2),
        )

    def recover(self, q, choice, t, young, nu):
        self._integration()
        values = self.stresses(q, choice, t, young, nu)
        resultants = np.column_stack([values[k] for k in ("N", "M", "Q", "drill_stress")])
        return dict(
            **values,
            forces=self.dual(resultants, choice),
            energy=frozen(np.sum(values["density"] * self.W[:, None], axis=0)),
        )

    def scaled_root(self, choice, law):
        """TER energy root in q*=(u,L theta), without forming a global matrix."""
        self._integration()
        scale = np.tile([1.0, 1.0, 1.0, 1 / self.size, 1 / self.size, 1 / self.size], 4)
        b = self.rows(choice) * scale[None, :, None]
        a = np.sqrt(self.W)[:, None, None] * (b @ np.linalg.cholesky(law))
        return frozen(a.transpose(0, 2, 1).reshape(36, 24))

    def spectrum(self, choice, law):
        """Keep both rank decisions. The Gram can lose modes visible to the root."""
        a = self.scaled_root(choice, law)
        physical = a.reshape(4, 9, 24)[:, :8].reshape(32, 24)
        eps = np.finfo(float).eps

        def nullity(m):
            sv = np.linalg.svd(m, compute_uv=False)
            return int(np.count_nonzero(sv <= 100 * max(m.shape) * eps * sv[0]))

        scale = np.tile([1.0, 1.0, 1.0, 1 / self.size, 1 / self.size, 1 / self.size], 4)
        k = self.stiffness(choice, law).sum(axis=0) * np.outer(scale, scale)
        norm = np.linalg.norm(k, 2)
        bound = 100 * 24 * eps * norm
        eig = np.linalg.eigvalsh((k + k.T) / 2)
        rigid = np.broadcast_to(np.eye(6)[:, None, :], (6, 4, 6)).copy()
        rigid[:, :, :3] += np.cross(rigid[:, :, 3:], (self.nodes - self.nodes.mean(0)) / self.size)
        modes = rigid.reshape(6, 24).T
        complement = np.linalg.qr(modes, mode="complete")[0][:, 6:]
        sv = np.linalg.svd(a @ complement, compute_uv=False)
        require(sv[0] > 0 and norm > 0, "ROOT_MODES")
        residual = float(np.max(np.linalg.norm(k @ modes, axis=0) / (norm * length(modes.T))))
        return Spectrum(
            nullity(physical),
            nullity(a),
            int(np.count_nonzero(abs(eig) <= bound)),
            int(np.count_nonzero(eig < -bound)),
            float(bound),
            float(sv[-1] / sv[0]),
            residual,
            float(np.linalg.norm(a.T @ a - k, 2) / norm),
        )
