"""Gravity admission for sections whose mass is defined by the plies."""

from __future__ import annotations

from math import isclose, isfinite
from sys import float_info
from typing import Any

from solveur.core.errors import InputValidationError
from solveur.materials.laminate import LaminateShellMaterial


def laminate_gravity_density(data: dict[str, Any], section: object) -> float:
    """Check optional Python metadata without substituting it for the layup."""
    if not isinstance(section, LaminateShellMaterial):
        raise InputValidationError("Laminate gravity requires a resolved laminate section.")
    density = section.density
    if not isfinite(density) or density <= 0.0:
        raise InputValidationError("Laminate gravity requires positive density from the plies.")
    for ply in data["plies"]:
        if "density" in ply and "rho" in ply and float(ply["density"]) != float(ply["rho"]):
            raise InputValidationError("Conflicting ply density and rho for gravity.")
    # Strict JSON has no laminate-level density. A redundant declaration
    # in the Python path must agree with the rounded weighted mean. Allow
    # the rounding of n products, two n-term sums and the division.
    rounding = (3 * len(section.laminate.plies) + 1) * float_info.epsilon
    for key in ("density", "rho"):
        if key in data and not isclose(float(data[key]), density, rel_tol=rounding):
            raise InputValidationError("Laminate gravity density conflicts with the resolved ply densities.")
    return density
