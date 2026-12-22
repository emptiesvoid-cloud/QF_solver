"""Mechanical data and observables for the regular J7 restitution experiment."""

from __future__ import annotations

from dataclasses import dataclass, fields
from fractions import Fraction
import hashlib
import math

import numpy as np


CASE = "J7-HEX8-SRI-REGULAR-NU04999-NX16"
NDOF = 459
LIMIT = 1e-10
AXES = ("UX", "UY", "UZ")


def regular_coordinates():
    return np.array([(1.25 * i, 0.5 * j, 0.5 * k) for k in range(3) for j in range(3) for i in range(17)])


def regular_load_and_supports(xyz):
    fixed = np.flatnonzero(np.repeat(xyz[:, 0] == 0.0, 3))
    load = np.zeros(NDOF)
    load[3 * np.flatnonzero(xyz[:, 0] == 20.0) + 2] = -1.0 / 9
    return load, fixed


def immutable(array, dtype):
    values = np.ascontiguousarray(array, dtype=dtype)
    return np.frombuffer(values.tobytes(), dtype=values.dtype).reshape(values.shape)


def fingerprint(header, named_arrays):
    digest = hashlib.sha256(header.encode("ascii"))
    for name, a in named_arrays:
        digest.update(f"\n{name}:{a.dtype.str}:{a.shape}:".encode("ascii"))
        digest.update(a.tobytes(order="C"))
    return digest.hexdigest()


def accurate_products(pairs):
    """Sum exact products, then round the whole row once for this normal-range case."""
    if not hasattr(math, "fma"):
        return float(sum(Fraction(float(a)) * Fraction(float(b)) for a, b in pairs))
    parts = []
    for a, b in pairs:
        top = a * b
        parts.extend((top, math.fma(a, b, -top)))
    return math.fsum(parts)


@dataclass(frozen=True, eq=False)
class Mechanics:
    coordinates_m: np.ndarray
    load_n: np.ndarray
    fixed: np.ndarray
    indptr: np.ndarray
    indices: np.ndarray
    deviatoric: np.ndarray
    volumetric_hi: np.ndarray
    volumetric_lo: np.ndarray

    def __post_init__(self):
        for field in fields(self):
            value = np.asarray(getattr(self, field.name))
            integer = field.name in ("fixed", "indptr", "indices")
            if integer:
                if value.dtype.kind not in "iu" or np.any(value < 0) or np.any(value > NDOF**2):
                    raise ValueError(f"invalid integer array {field.name}")
            elif value.dtype.kind != "f" or value.dtype.itemsize != 8 or not np.isfinite(value).all():
                raise ValueError(f"invalid binary64 array {field.name}")
            object.__setattr__(self, field.name, immutable(value, "<i4" if integer else "<f8"))
        xyz = regular_coordinates()
        if not np.array_equal(self.coordinates_m, xyz):
            raise ValueError("geometry or node ordering differs from regular J7")
        load, expected_fixed = regular_load_and_supports(xyz)
        if not np.array_equal(self.fixed, expected_fixed) or not np.array_equal(self.load_n, load):
            raise ValueError("supports or loading differ from regular J7")
        n = self.indices.size
        if (
            self.indices.ndim != 1
            or self.indptr.shape != (NDOF + 1,)
            or self.indptr[0] != 0
            or self.indptr[-1] != n
            or np.any(np.diff(self.indptr) <= 0)
            or np.any(self.indices >= NDOF)
            or any(a.shape != (n,) for a in self.channels)
        ):
            raise ValueError("invalid common CSR graph")
        for i, j in zip(self.indptr[:-1], self.indptr[1:]):
            if np.any(np.diff(self.indices[i:j]) <= 0):
                raise ValueError("expected strictly increasing CSR columns")

    @property
    def channels(self):
        return self.deviatoric, self.volumetric_hi, self.volumetric_lo

    @property
    def free(self):
        return np.setdiff1d(np.arange(NDOF), self.fixed)

    def arrays(self):
        return {f.name: getattr(self, f.name) for f in fields(self)}

    def digest(self):
        return fingerprint(CASE, self.arrays().items())

    def action(self, high, low):
        out = np.empty(NDOF)
        for row, (start, end) in enumerate(zip(self.indptr[:-1], self.indptr[1:])):
            out[row] = accurate_products(
                (channel[pos], word[self.indices[pos]])
                for pos in range(start, end)
                for channel in self.channels
                if channel[pos] != 0.0
                for word in (high, low)
            )
        return out

    def observables(self, high, low):
        internal = self.action(high, low)
        residual = internal - self.load_n
        reaction = np.zeros(NDOF)
        reaction[self.fixed] = residual[self.fixed]
        applied = self.load_n.reshape(-1, 3)
        supports = reaction.reshape(-1, 3)
        total_force = applied.sum(axis=0) + supports.sum(axis=0)
        xyz = self.coordinates_m
        total_moment = np.cross(xyz, applied).sum(axis=0) + np.cross(xyz, supports).sum(axis=0)

        def half_work(force):
            return 0.5 * accurate_products((a, b) for word in (high, low) for a, b in zip(word, force))

        work = half_work(self.load_n)
        load_norm = np.linalg.norm(self.load_n)
        absolute = [
            abs(half_work(internal) - work),
            np.linalg.norm(residual[self.free]),
            np.linalg.norm(total_force),
            np.linalg.norm(total_moment),
        ]
        scale = [max(abs(work), 1.0), max(load_norm, 1.0), max(load_norm, 1.0), max(20 * load_norm, 1.0)]
        names = ("energy", "free_residual", "force", "moment")
        criteria = {
            name: {
                "absolute": float(a),
                "denominator": float(s),
                "unit": unit,
                "ratio": float(a / s),
                "limit": LIMIT,
                "verdict": "PASS" if a / s <= LIMIT else "FAIL",
            }
            for name, a, s, unit in zip(names, absolute, scale, ("J", "N", "N", "N m"))
        }
        return {
            "criteria": criteria,
            "internal_n": internal.tolist(),
            "residual_n": residual.tolist(),
            "reactions_n": reaction[self.fixed].tolist(),
            "total_force_n": total_force.tolist(),
            "total_moment_nm": total_moment.tolist(),
        }
