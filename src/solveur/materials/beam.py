"""Isotropic section properties for two-node beam elements."""

from __future__ import annotations

from dataclasses import dataclass
from math import isclose, isfinite

import numpy as np


def resolve_beam_shear_modulus(E: float, *, G: float | None = None, nu: float | None = None) -> float:
    """Resolve the explicit or isotropically derived shear modulus of a beam section."""
    if not isfinite(E) or E <= 0.0:
        raise ValueError("beam_isotropic E must be finite and positive.")
    if G is not None and (not isfinite(G) or G <= 0.0):
        raise ValueError("beam_isotropic G must be finite and positive.")
    if nu is None:
        if G is None:
            raise ValueError("beam_isotropic requires G or nu.")
        return G
    if not -1.0 < nu < 0.5:
        raise ValueError("beam_isotropic nu must satisfy -1 < nu < 0.5.")
    derived = E / (2.0 * (1.0 + nu))
    if not isfinite(derived) or derived <= 0.0:
        raise ValueError("beam_isotropic G derived from E and nu must be finite and positive.")
    if G is None:
        return derived
    if not isclose(G, derived, rel_tol=1.0e-6, abs_tol=0.0):
        raise ValueError("beam_isotropic G is inconsistent with E / (2 * (1 + nu)).")
    return G


@dataclass(frozen=True)
class BeamSectionMaterial:
    """Elastic isotropic beam section expressed in its local principal axes."""

    E: float
    G: float
    A: float
    Iy: float
    Iz: float
    J: float
    density: float = 0.0
    kappa_y: float = 5.0 / 6.0
    kappa_z: float = 5.0 / 6.0
    reference_vector: tuple[float, float, float] | None = None

    def __post_init__(self) -> None:
        for name in ("E", "G", "A", "Iy", "Iz", "J", "kappa_y", "kappa_z"):
            value = float(getattr(self, name))
            if not np.isfinite(value) or value <= 0.0:
                raise ValueError(f"Beam section {name} must be finite and positive.")
        if not np.isfinite(self.density) or self.density < 0.0:
            raise ValueError("Beam section density must be finite and non-negative.")
        if self.reference_vector is not None:
            vector = np.asarray(self.reference_vector, dtype=float)
            if vector.shape != (3,) or not np.all(np.isfinite(vector)):
                raise ValueError("Beam reference_vector must contain three finite values.")
            if not np.any(vector):
                raise ValueError("Beam reference_vector must be non-zero.")

    @property
    def mass_per_length(self) -> float:
        return float(self.density * self.A)

