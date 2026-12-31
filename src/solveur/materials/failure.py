"""First-ply failure indicators for linear orthotropic laminates."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from math import fsum, hypot, isfinite, sqrt

import numpy as np


@dataclass(frozen=True)
class PlyStrengths:
    """Positive material-axis stress allowables for one lamina.

    ``Xt``/``Xc`` and ``Yt``/``Yc`` are tensile/compressive magnitudes in
    axes 1 and 2. ``S12`` is the in-plane shear magnitude. ``f12_star``
    defines the normalized Tsai-Wu interaction coefficient.
    """

    Xt: float
    Xc: float
    Yt: float
    Yc: float
    S12: float
    f12_star: float = -0.5

    def __post_init__(self) -> None:
        values = (self.Xt, self.Xc, self.Yt, self.Yc, self.S12, self.f12_star)
        if not all(isfinite(value) for value in values):
            raise ValueError("Ply strengths must be finite.")
        if min(self.Xt, self.Xc, self.Yt, self.Yc, self.S12) <= 0.0:
            raise ValueError("Xt, Xc, Yt, Yc and S12 must be positive.")
        if not -1.0 < self.f12_star < 1.0:
            raise ValueError("f12_star must lie strictly between -1 and 1.")


@dataclass(frozen=True)
class PlyStrainAllowables:
    """Positive material-axis engineering-strain allowables."""

    e1t: float
    e1c: float
    e2t: float
    e2c: float
    g12: float

    def __post_init__(self) -> None:
        values = (self.e1t, self.e1c, self.e2t, self.e2c, self.g12)
        if not all(isfinite(value) for value in values):
            raise ValueError("Ply strain allowables must be finite.")
        if min(values) <= 0.0:
            raise ValueError("Ply strain allowables must be positive.")


@dataclass(frozen=True)
class FailureCriterionResult:
    """One non-degrading first-ply failure indicator."""

    criterion: str
    index: float
    reserve_factor: float | None
    margin_of_safety: float | None
    passed: bool
    components: dict[str, float]

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


class CompositeFailureEvaluator:
    """Evaluate documented first-ply criteria in material axes 1-2."""

    @staticmethod
    def maximum_stress(stress: np.ndarray, strengths: PlyStrengths) -> FailureCriterionResult:
        sigma1, sigma2, tau12 = _vector3(stress, "stress")
        components = {
            "fiber": sigma1 / strengths.Xt if sigma1 >= 0.0 else -sigma1 / strengths.Xc,
            "transverse": sigma2 / strengths.Yt if sigma2 >= 0.0 else -sigma2 / strengths.Yc,
            "shear": abs(tau12) / strengths.S12,
        }
        index = max(components.values())
        return _linear_result("maximum_stress", index, components)

    @staticmethod
    def maximum_strain(
        strain: np.ndarray,
        allowables: PlyStrainAllowables,
    ) -> FailureCriterionResult:
        epsilon1, epsilon2, gamma12 = _vector3(strain, "strain")
        components = {
            "fiber": epsilon1 / allowables.e1t if epsilon1 >= 0.0 else -epsilon1 / allowables.e1c,
            "transverse": epsilon2 / allowables.e2t if epsilon2 >= 0.0 else -epsilon2 / allowables.e2c,
            "shear": abs(gamma12) / allowables.g12,
        }
        index = max(components.values())
        return _linear_result("maximum_strain", index, components)

    @staticmethod
    def tsai_hill(stress: np.ndarray, strengths: PlyStrengths) -> FailureCriterionResult:
        sigma1, sigma2, tau12 = map(float, _vector3(stress, "stress"))
        x = strengths.Xt if sigma1 >= 0.0 else strengths.Xc
        y = strengths.Yt if sigma2 >= 0.0 else strengths.Yc
        # In a same-sign quadrant the documented quadratic has a nonpositive
        # direction when Y >= 2 X. Do not turn that unsupported domain into a
        # favorable index. Avoid 2*X, which can overflow for finite inputs.
        same_sign = (sigma1 > 0.0 and sigma2 > 0.0) or (sigma1 < 0.0 and sigma2 < 0.0)
        if same_sign and y >= x and y - x >= x:
            raise ValueError("Tsai-Hill same-sign quadrant requires Y < 2 X.")
        u, v, shear = sigma1 / x, sigma2 / y, tau12 / strengths.S12
        # A vanishing normal stress makes the interaction exactly zero even
        # when the unused ratio sigma2 / X would overflow.
        interaction = 0.0 if sigma1 == 0.0 or sigma2 == 0.0 else -u * (sigma2 / x)
        components = {
            "sigma1_squared": u * u,
            "interaction": interaction,
            "sigma2_squared": v * v,
            "shear_squared": shear * shear,
        }
        if not all(map(isfinite, components.values())):
            raise ValueError("Tsai-Hill index exceeds the floating-point range.")
        if same_sign:
            # Complete the square without subtracting nearly equal O(stress²)
            # terms. Near Y=2X compute the gap as X-(Y-X) to retain it when
            # Y/X would round to 2.0. This is the documented quadratic, not
            # a different failure criterion.
            gap = 0.5 * ((x - (y - x)) / x) if y >= x else 1.0 - 0.5 * (y / x)
            if gap <= 0.0:
                raise ValueError("Tsai-Hill same-sign quadrant requires Y < 2 X.")
            root = hypot((sigma1 - 0.5 * sigma2) / x, sqrt(gap) * sqrt(2.0 - gap) * v, shear)
            index = root * root
        else:
            try:
                index = fsum(components.values())
            except OverflowError as error:
                raise ValueError("Tsai-Hill index exceeds the floating-point range.") from error
        if not isfinite(index) or (index <= 0.0 and any((sigma1, sigma2, tau12))):
            raise ValueError("Tsai-Hill index is not resolvable for the nonzero stress.")
        reserve = None if index == 0.0 else 1.0 / sqrt(index)
        return _result("tsai_hill", index, reserve, components)

    @staticmethod
    def tsai_wu(stress: np.ndarray, strengths: PlyStrengths) -> FailureCriterionResult:
        sigma1, sigma2, tau12 = map(float, _vector3(stress, "stress"))
        # Form sqrt(Q) without squaring a small stress first. The interaction
        # matrix is positive definite because abs(f12_star) < 1.
        ax = sqrt(strengths.Xt) * sqrt(strengths.Xc)
        ay = sqrt(strengths.Yt) * sqrt(strengths.Yc)
        x, y = sigma1 / ax, sigma2 / ay
        c = strengths.f12_star
        norm = hypot(x + c * y, sqrt((1 - c) * (1 + c)) * y, tau12 / strengths.S12)
        linear = fsum((sigma1 / strengths.Xt, -sigma1 / strengths.Xc, sigma2 / strengths.Yt, -sigma2 / strengths.Yc))
        quadratic = norm * norm
        f12 = (c / ax) / ay
        if not all(map(isfinite, (linear, quadratic, f12, linear + quadratic))):
            raise ValueError("Tsai-Wu coefficients exceed the floating-point range.")
        if norm == 0.0 and any((sigma1, sigma2, tau12)):
            raise ValueError("Nonzero Tsai-Wu stress is below the floating-point range.")
        components = {
            "linear": linear,
            "quadratic": quadratic,
            "F12": f12,
        }
        index = linear + quadratic
        reserve = _positive_tsai_wu_root(linear, norm)
        return _result("tsai_wu", index, reserve, components)

    @classmethod
    def evaluate(
        cls,
        stress: np.ndarray,
        strain: np.ndarray,
        strengths: PlyStrengths,
        strain_allowables: PlyStrainAllowables | None = None,
    ) -> tuple[FailureCriterionResult, ...]:
        results = [cls.maximum_stress(stress, strengths)]
        if strain_allowables is not None:
            results.append(cls.maximum_strain(strain, strain_allowables))
        results.extend((cls.tsai_hill(stress, strengths), cls.tsai_wu(stress, strengths)))
        return tuple(results)


def _vector3(value: np.ndarray, name: str) -> np.ndarray:
    result = np.asarray(value, dtype=float)
    if result.shape != (3,) or not np.all(np.isfinite(result)):
        raise ValueError(f"{name} must contain three finite components.")
    return result


def _linear_result(criterion: str, index: float, components: dict[str, float]) -> FailureCriterionResult:
    reserve = None if index == 0.0 else 1.0 / index
    return _result(criterion, index, reserve, components)


def _result(
    criterion: str,
    index: float,
    reserve: float | None,
    components: dict[str, float],
) -> FailureCriterionResult:
    margin = None if reserve is None else reserve - 1.0
    return FailureCriterionResult(
        criterion=criterion,
        index=float(index),
        reserve_factor=None if reserve is None else float(reserve),
        margin_of_safety=None if margin is None else float(margin),
        passed=bool(index <= 1.0 + 1.0e-12),
        components={key: float(value) for key, value in components.items()},
    )


def _positive_tsai_wu_root(linear: float, sqrt_quadratic: float) -> float | None:
    """First positive root of (sqrt_quadratic*r)**2 + linear*r = 1."""
    if sqrt_quadratic == 0.0:
        if linear <= 0.0:
            return None
        root = 1.0 / linear
    else:
        half = linear / 2.0
        radius = hypot(half, sqrt_quadratic)
        # Rationalize only the branch subject to cancellation. Keep the two
        # divisions separate even when Q itself rounds to zero.
        if half >= 0.0:
            root = 1.0 / (radius + half)
        else:
            root = ((radius - half) / sqrt_quadratic) / sqrt_quadratic
    if not isfinite(root) or root <= 0.0:
        raise ValueError("Tsai-Wu reserve factor is outside the floating-point range.")
    return root
