"""The single numerical channel of M2-G. Both projections use the same spatial spin."""

from __future__ import annotations

import numpy as np

from .geometry import dot, require


def relative_rotation(gradient, rotations, values, axes, normal):
    """Rotation DOFs relative to the spin of the actual bilinear surface."""
    e1, e2 = axes[:, None, 0], axes[:, None, 1]
    n = normal[:, None]
    slopes = dot(gradient, n[:, :, None])
    spin_n = 0.5 * (dot(gradient[:, :, 0], e2) - dot(gradient[:, :, 1], e1))
    spin = slopes[..., 1, None] * e1 - slopes[..., 0, None] * e2 + spin_n[..., None] * n
    return np.einsum("gi,fij->gfj", values, rotations) - spin, spin


def project(relative, normal, director, choice):
    require(type(choice) is str and choice in ("N", "D"), "one exclusive stabilization required")
    if choice == "N":
        return dot(relative, normal[:, None])
    return dot(relative, director[:, None])


def coefficient(young: float, thickness: float) -> float:
    return 1e-4 * young * thickness
