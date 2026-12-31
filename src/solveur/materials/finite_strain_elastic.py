"""Isolated material-point kernels for Total-Lagrangian elastic laws.

These kernels do not register with or alter an element, Newton, public-solver,
or result-serialization route.  They use reference-configuration kinematics and
return full tensor stress/tangent fields so that stress measures are explicit.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Context, Decimal, localcontext
from fractions import Fraction
from math import isfinite

import numpy as np


@dataclass(frozen=True)
class FiniteStrainElasticResponse:
    """Material-point response with explicit finite-strain measures.

    Stress components and tangent entries use the caller's consistent stress
    unit (normally Pa); ``strain_energy_density`` uses stress units, e.g. J/m³.
    Tensor axes are in the reference frame except ``cauchy_stress``, whose two
    axes are in the current frame.  Tangents are full fourth-order tensors.
    """

    deformation_gradient: np.ndarray
    green_lagrange_strain: np.ndarray
    jacobian_determinant: float
    strain_energy_density: float
    second_piola_kirchhoff_stress: np.ndarray
    first_piola_kirchhoff_stress: np.ndarray
    cauchy_stress: np.ndarray
    material_tangent_dS_dE: np.ndarray
    first_piola_tangent_dP_dF: np.ndarray


def _validated_lame_parameters(lambda_lame: float, mu: float) -> tuple[float, float]:
    try:
        lam = float(lambda_lame)
        shear = float(mu)
    except (TypeError, ValueError, OverflowError) as error:
        raise ValueError("Lamé parameters must be finite real scalars.") from error
    if not isfinite(lam) or not isfinite(shear):
        raise ValueError("Lamé parameters must be finite.")
    if shear <= 0.0 or lam + (2.0 / 3.0) * shear <= 0.0:
        raise ValueError("Elasticity requires mu > 0 and bulk modulus lambda + 2 mu / 3 > 0.")
    return lam, shear


def _validated_bulk_shear(bulk_modulus: float, mu: float) -> tuple[float, float]:
    if any(isinstance(v, (bool, np.bool_, complex, np.complexfloating)) or np.ndim(v) != 0 for v in (bulk_modulus, mu)):
        raise ValueError("K and mu must be real scalars.")
    try:
        bulk = float(bulk_modulus)
        shear = float(mu)
    except (TypeError, ValueError, OverflowError) as error:
        raise ValueError("Bulk and shear moduli must be finite real scalars.") from error
    if not isfinite(bulk) or not isfinite(shear) or bulk <= 0.0 or shear <= 0.0:
        raise ValueError("Compressible Neo-Hookean elasticity requires K > 0 and mu > 0.")
    return bulk, shear


def _validated_deformation_gradient(value: np.ndarray) -> tuple[np.ndarray, float, float]:
    deformation = np.asarray(value, dtype=float)
    if deformation.shape != (3, 3) or not np.all(np.isfinite(deformation)):
        raise ValueError("Deformation gradient F must be a finite 3-by-3 tensor.")
    try:
        sign, log_j = np.linalg.slogdet(deformation)
    except np.linalg.LinAlgError as error:
        raise ValueError("Deformation gradient F is singular or invalid.") from error
    if sign <= 0.0 or not isfinite(float(log_j)):
        raise ValueError("Total-Lagrangian elasticity requires finite positive J = det(F).")
    # Exponentiating log(J) makes overflow/underflow explicit.  No arbitrary
    # physical J_min is imposed here; a route must declare its own admissible
    # lower bound if its application requires one.
    with np.errstate(over="ignore", under="ignore", invalid="ignore"):
        jacobian = float(np.exp(log_j))
    if not isfinite(jacobian) or jacobian <= 0.0:
        raise ValueError("Positive J is outside the representable finite domain.")
    try:
        inverse = np.linalg.inv(deformation)
    except np.linalg.LinAlgError as error:
        raise ValueError("Deformation gradient F cannot be inverted reliably.") from error
    if not np.all(np.isfinite(inverse)):
        raise ValueError("Inverse deformation gradient is non-finite.")
    return deformation.copy(), jacobian, float(log_j)


def _elasticity_tensor(lambda_lame: float, mu: float) -> np.ndarray:
    identity = np.eye(3)
    return (
        lambda_lame * np.einsum("IJ,KL->IJKL", identity, identity)
        + mu * np.einsum("IK,JL->IJKL", identity, identity)
        + mu * np.einsum("IL,JK->IJKL", identity, identity)
    )


def _response(
    deformation: np.ndarray,
    jacobian: float,
    green: np.ndarray,
    energy: float,
    second: np.ndarray,
    first: np.ndarray,
    material_tangent: np.ndarray,
    first_tangent: np.ndarray,
) -> FiniteStrainElasticResponse:
    with np.errstate(over="ignore", divide="ignore", invalid="ignore"):
        cauchy = first @ deformation.T / jacobian
    arrays = (green, second, first, cauchy, material_tangent, first_tangent)
    if not isfinite(float(energy)) or any(not np.all(np.isfinite(item)) for item in arrays):
        raise ValueError("Finite-strain constitutive response is non-finite.")
    return FiniteStrainElasticResponse(
        deformation_gradient=deformation,
        green_lagrange_strain=green,
        jacobian_determinant=jacobian,
        strain_energy_density=float(energy),
        second_piola_kirchhoff_stress=second,
        first_piola_kirchhoff_stress=first,
        cauchy_stress=cauchy,
        material_tangent_dS_dE=material_tangent,
        first_piola_tangent_dP_dF=first_tangent,
    )


@dataclass(frozen=True)
class StVenantKirchhoff:
    """StVK material-point law, restricted to orientation-preserving F."""

    lambda_lame: float
    mu: float

    def __post_init__(self) -> None:
        _validated_lame_parameters(self.lambda_lame, self.mu)

    def evaluate(self, deformation_gradient: np.ndarray) -> FiniteStrainElasticResponse:
        """Evaluate W, S, P, Cauchy stress, and consistent material tangents."""
        lam, shear = _validated_lame_parameters(self.lambda_lame, self.mu)
        deformation, jacobian, _ = _validated_deformation_gradient(deformation_gradient)
        identity = np.eye(3)
        green = 0.5 * (deformation.T @ deformation - identity)
        elasticity = _elasticity_tensor(lam, shear)
        second = lam * float(np.trace(green)) * identity + 2.0 * shear * green
        first = deformation @ second
        energy = 0.5 * lam * float(np.trace(green)) ** 2 + shear * float(np.sum(green * green))
        first_tangent = np.einsum(
            "iA,AJBL,kB->iJkL", deformation, elasticity, deformation
        ) + np.einsum("ik,LJ->iJkL", identity, second)
        return _response(
            deformation,
            jacobian,
            green,
            energy,
            second,
            first,
            elasticity,
            first_tangent,
        )


def _neo_grid(value: np.ndarray) -> tuple[np.ndarray, int, list[int], int]:
    """Express the nine binary64 entries as A/d and retain det(A) exactly."""
    raw = np.asarray(value)
    if raw.shape != (3, 3) or raw.dtype.kind not in "iuf" or raw.dtype.itemsize > 8:
        raise ValueError("F must be a real 3-by-3 tensor representable in binary64.")
    f = raw.astype(float, copy=True)
    if not np.all(np.isfinite(f)) or (raw.dtype.kind in "iu" and any(
        int(x) != int(y) for x, y in zip(raw.flat, f.flat, strict=True)
    )):
        raise ValueError("F requires finite binary64 entries.")
    ratios = [float(v).as_integer_ratio() for v in f.flat]
    d = max(q for _, q in ratios)
    a = [n * (d // q) for n, q in ratios]
    p = (a[0]*(a[4]*a[8]-a[5]*a[7]) - a[1]*(a[3]*a[8]-a[5]*a[6])
         + a[2]*(a[3]*a[7]-a[4]*a[6]))
    if p <= 0:
        raise ValueError("Total-Lagrangian elasticity requires finite positive J = det(F).")
    return f, d, a, p


def _binary64(value: Decimal | Fraction) -> float:
    """Round only the requested output. Never erase a nonzero component."""
    try:
        result = float(value)
    except OverflowError as exc:
        raise ValueError("Constitutive output overflows binary64.") from exc
    if not isfinite(result) or (not result and value):
        raise ValueError("Constitutive output outside the nonzero binary64 range.")
    return result


def _decimal(value: Fraction) -> Decimal:
    return Decimal(value.numerator) / Decimal(value.denominator)


def _neo_point(f: np.ndarray, d: int, a: list[int], p: int,
               bulk: float, shear: float) -> FiniteStrainElasticResponse:
    # Rational kinematics avoid inverse products rounded to zero before
    # multiplication by the moduli. Only log(J) and J**(-2/3) need rounding.
    j = Fraction(p, d**3)
    jacobian = _binary64(j)
    t = sum(v*v for v in a)
    trace = Fraction(t, d*d)
    third = trace / 3
    x = np.array([Fraction(v, d) for v in a], dtype=object).reshape(3, 3)
    eye = np.array([[Fraction(i == k) for k in range(3)] for i in range(3)])
    g = np.empty_like(x)
    for i, k in np.ndindex(3, 3):
        m, n = (i+1) % 3, (i+2) % 3
        r, s = (k+1) % 3, (k+2) % 3
        g[i, k] = (x[m, r]*x[n, s] - x[m, s]*x[n, r]) / j
    inv_c = g.T @ g
    green = np.array([_binary64(v) for v in ((x.T @ x-eye)/2).flat]).reshape(3, 3)

    # Resolve det(F)-1 even for cancellations between nearly equal dyadics.
    with localcontext(Context(prec=90)) as ctx:
        if j != 1 and Fraction(1, 2) <= j <= 2:
            ctx.prec += max(0, -_decimal(abs(j-1)).adjusted())
        ell = _decimal(j).ln()
        ctx.prec = 90
        q = (-2*ell/3).exp()
        invariant = q * _decimal(trace)
        excess = _decimal(Fraction(t**3 - 27*p*p, p*p)) / (invariant**2 + 3*invariant + 9)
        energy = _binary64((Decimal(shear)*excess + Decimal(bulk)*ell**2)/2)

        def field(iso: np.ndarray, vol: np.ndarray,
                  logarithmic: np.ndarray) -> np.ndarray:
            result = np.empty(iso.shape)
            for index in np.ndindex(iso.shape):
                u = Fraction(shear) * iso[index]
                v = Fraction(bulk) * vol[index]
                w = Fraction(bulk) * logarithmic[index]
                if j == 1:
                    result[index] = _binary64(u + v)
                    continue
                left, right = q*_decimal(u), _decimal(v)
                if u*v < 0:
                    # q**3 = 1/J**2. The exact numerator preserves true
                    # zeros and resolves neighboring nonzero coefficients.
                    cubes = u**3 / j**2 + v**3
                    elastic = _decimal(cubes) / (left**2 - left*right + right**2)
                else:
                    elastic = left + right
                terms = (elastic, ell*_decimal(w))
                total = terms[0] + terms[1]
                # Fail closed if fewer than 30 decimal guard digits remain.
                if abs(total) < max(map(abs, terms))*Decimal("1e-60"):
                    raise ValueError("Unresolved constitutive cancellation.")
                result[index] = _binary64(total)
            return result

        zeros = eye * 0
        second = field(eye-third*inv_c, zeros, inv_c)
        first = field(x-third*g, zeros, g)
        cauchy = field((x @ x.T-third*eye)/j, zeros, eye/j)

        # Both maps differentiate the same potential. Compute dP/dF directly,
        # never by re-expanding a possibly subnormal rounded dS/dE.
        outer = np.multiply.outer
        gg = outer(g, g)
        swap = gg.transpose(0, 3, 2, 1)
        identity = outer(eye, eye).transpose(0, 2, 1, 3)
        iso_f = identity + third*swap + 2*(third*gg - outer(x, g) - outer(g, x))/3
        first_tangent = field(iso_f, gg, -swap)

        aa = outer(inv_c, inv_c)
        pair = aa.transpose(0, 2, 1, 3) + aa.transpose(0, 3, 2, 1)
        iso_e = third*pair + 2*(third*aa - outer(eye, inv_c) - outer(inv_c, eye))/3
        material = field(iso_e, aa, -pair)
    return FiniteStrainElasticResponse(f, green, jacobian, energy, second, first,
                                       cauchy, material, first_tangent)


@dataclass(frozen=True)
class CompressibleNeoHookean:
    r"""Isochoric/volumetric compressible Neo-Hookean material point.

    ``W = mu/2 (J^(-2/3) tr(C) - 3) + K/2 (ln J)^2``.
    Its domain is orientation-preserving, representable, nonsingular ``F``.
    This class intentionally has no application-independent positive ``J_min``.
    """

    bulk_modulus: float
    mu: float

    def __post_init__(self) -> None:
        _validated_bulk_shear(self.bulk_modulus, self.mu)

    def evaluate(self, deformation_gradient: np.ndarray) -> FiniteStrainElasticResponse:
        """Evaluate the energy, PK stresses, and exact consistent tangents."""
        bulk, shear = _validated_bulk_shear(self.bulk_modulus, self.mu)
        return _neo_point(*_neo_grid(deformation_gradient), bulk, shear)


__all__ = [
    "CompressibleNeoHookean",
    "FiniteStrainElasticResponse",
    "StVenantKirchhoff",
]
