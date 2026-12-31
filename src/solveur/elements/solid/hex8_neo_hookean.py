"""Research-only fully integrated Total Lagrangian HEX8. Dead loads, tiny dense patches only."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from solveur.elements.solid.hex8 import Hex8Element
from solveur.materials.finite_strain_elastic import CompressibleNeoHookean


def _real(data: np.ndarray) -> np.ndarray:
    values = np.asarray(data)
    if values.dtype.kind not in "ifu" or not np.isfinite(values).all():
        raise ValueError("Expected finite real entries")
    converted = np.asarray(values, dtype=np.float64)
    if not np.isfinite(converted).all():
        raise ValueError("Not representable as binary64")
    return converted


@dataclass(frozen=True)
class Operators:
    energy: float
    force: np.ndarray
    tangent: np.ndarray
    gradients: np.ndarray
    deformation: np.ndarray
    first_piola: np.ndarray
    second_piola: np.ndarray
    material_tangent: np.ndarray
    weights: np.ndarray


def assemble(x: np.ndarray, cells: np.ndarray, u: np.ndarray, law: CompressibleNeoHookean) -> Operators:
    """Return internal energy, force and unsymmetrised derivative in node-major order."""
    x = _real(x)
    u = _real(u)
    cells = np.asarray(cells)
    if x.ndim != 2 or x.shape[1] != 3 or u.shape != x.shape or not 8 <= len(x) <= 64:
        raise ValueError("Expected a small 3D research patch and matching displacements")
    if (cells.ndim != 2 or cells.shape[1] != 8 or cells.dtype.kind not in "iu"
            or not len(cells) or np.any(cells < 0) or np.any(cells >= len(x))
            or len(np.unique(cells)) != len(x)
            or len(np.unique(np.sort(cells, axis=1), axis=0)) != len(cells)):
        raise ValueError("Invalid research connectivity")
    if any(len(np.unique(row)) != 8 for row in cells):
        raise ValueError("Repeated local node")
    if type(law) is not CompressibleNeoHookean or not 0.5 <= law.bulk_modulus / law.mu <= 5:
        raise ValueError("Outside compressible research domain")
    energy = 0.0
    force = np.zeros_like(u)
    tangent: np.ndarray = np.zeros((u.size, u.size), dtype=float)
    records = []
    with np.errstate(over="raise", divide="raise", invalid="raise"):
        for nodes in cells.astype(np.intp):
            ref = x[nodes] - x[nodes[0]]
            scale = float(np.max(np.abs(ref)))
            if not np.isfinite(scale) or scale <= 0:
                raise ValueError("Unresolved reference geometry")
            unit = ref / scale
            delta = u[nodes] - u[nodes[0]]
            Hex8Element.validate_geometry(unit)
            Hex8Element.validate_geometry(unit + delta / scale)
            dofs = (3 * nodes[:, None] + np.arange(3)).ravel()
            for point in Hex8Element.integration_points:
                derivative = Hex8Element.shape_derivatives_reference(point)
                jac = unit.T @ derivative
                if np.linalg.cond(jac) > 1e5:
                    raise ValueError("Unresolved reference geometry")
                weight = float(np.linalg.det(jac)) * scale**3
                if not np.isfinite(weight) or weight < np.finfo(float).tiny:
                    raise ValueError("Invalid reference quadrature weight")
                b = np.linalg.solve(jac.T, derivative.T).T / scale
                if not np.allclose(ref.T @ b, np.eye(3), rtol=0, atol=1e-11):
                    raise ValueError("Unresolved reference gradient")
                f = np.eye(3) + delta.T @ b
                if not np.isfinite(f).all() or np.linalg.det(f) <= 0:
                    raise ValueError("Nonpositive or unresolved deformation")
                stretches = np.linalg.svd(f, compute_uv=False)
                if stretches.min() < 0.8 or stretches.max() > 1.2:
                    raise ValueError("Outside trial stretch interval")
                response = law.evaluate(f)
                p = response.first_piola_kirchhoff_stress
                a = response.first_piola_tangent_dP_dF
                energy += weight * response.strain_energy_density
                force[nodes] += weight * (b @ p.T)
                # Full derivative, including the geometric contribution exactly once.
                ke = weight * np.einsum("aj,ijkl,bl->aibk", b, a, b).reshape(24, 24)
                tangent[np.ix_(dofs, dofs)] += ke
                records.append((b, f, p, response.second_piola_kirchhoff_stress,
                                response.material_tangent_dS_dE, weight))
    if not np.isfinite(energy) or not np.isfinite(force).all() or not np.isfinite(tangent).all():
        raise ValueError("Nonfinite assembled response")
    if not all(np.isfinite(v).all() for record in records for v in record):
        raise ValueError("Nonfinite quadrature response")
    return Operators(float(energy), force, tangent, *(np.stack(fields) for fields in zip(*records)))


class Rejected(ValueError):
    """No trial is committed. Trace rows give the actual residual and proposed step."""

    def __init__(self, reason: str, trace: list[tuple[float, float]]):
        super().__init__(reason)
        self.trace = tuple(trace)


def increment(
    x: np.ndarray, cells: np.ndarray, law: CompressibleNeoHookean, accepted: np.ndarray,
    fixed: np.ndarray, prescribed: np.ndarray, dead: np.ndarray, *, max_steps: int = 12,
) -> tuple[np.ndarray, Operators, np.ndarray]:
    """Full Newton increments. Return a new state only on stable free equilibrium."""
    u = _real(accepted).copy(order="C")
    fixed = np.asarray(fixed)
    dead, prescribed = _real(dead), _real(prescribed)
    if (fixed.dtype != bool or any(v.shape != u.shape for v in (fixed, dead, prescribed))
            or fixed.all() or not fixed.any() or type(max_steps) is not int or not 0 <= max_steps <= 32):
        raise ValueError("Invalid increment data")
    u[fixed] = prescribed[fixed]
    free = ~fixed.ravel()
    trace: list[tuple[float, float]] = []
    try:
        for iteration in range(max_steps + 1):
            state = assemble(x, cells, u, law)
            residual = (state.force - dead).ravel()[free]
            k = state.tangent[np.ix_(free, free)]
            norm = float(np.linalg.norm(residual, np.inf))
            scale = max(float(np.max(np.abs(dead))), float(np.max(np.abs(state.force))), float(np.finfo(float).tiny))
            if not np.isfinite(norm) or np.linalg.cond(k) > 1e10:
                raise ValueError("Unresolved free equilibrium")
            np.linalg.cholesky(k)
            if norm <= 1e-11 * scale:
                trace.append((norm, 0.0))
                return u, state, np.asarray(trace)
            if iteration == max_steps:
                trace.append((norm, 0.0))
                raise ValueError("Newton limit")
            step = np.linalg.solve(k, -residual)
            if not np.isfinite(step).all():
                raise ValueError("Nonfinite increment")
            trace.append((norm, float(np.linalg.norm(step, np.inf))))
            u.flat[np.flatnonzero(free)] += step
    except (ValueError, ArithmeticError, np.linalg.LinAlgError) as error:
        raise Rejected(str(error), trace) from error
    raise RuntimeError("Unexpected Newton termination")
