"""Distributed finite element load definitions and integration."""

from solveur.loads.entities import BodyLoad, EdgeLoad, GravityLoad, Quad8NodalTraction, SurfaceLoad

__all__ = ["BodyLoad", "EdgeLoad", "GravityLoad", "Quad8NodalTraction", "SurfaceLoad"]
