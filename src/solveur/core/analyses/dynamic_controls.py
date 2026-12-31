"""Validated damping calibration and multi-component dynamic load controls."""

from __future__ import annotations

import math
from numbers import Real
from dataclasses import dataclass
from typing import Any, Mapping, SupportsFloat, cast

import numpy as np

from solveur.core.dofs import normalize_dof_name
from solveur.core.errors import InputValidationError


# Python permits these defaults. The strict input schema requires explicit values.
NEWMARK_DEFAULT_DT = 0.01
NEWMARK_DEFAULT_STEPS = 1


@dataclass(frozen=True)
class RayleighDampingDefinition:
    """Rayleigh coefficients and their traceable source."""

    alpha: float
    beta: float
    source: str
    modal_targets: tuple[dict[str, float], ...] = ()

    def to_dict(self) -> dict[str, object]:
        return {
            "source": self.source,
            "rayleigh_alpha": self.alpha,
            "rayleigh_beta": self.beta,
            "modal_targets": list(self.modal_targets),
        }


def rayleigh_damping_definition(
    parameters: dict[str, object],
) -> RayleighDampingDefinition:
    """Return explicit coefficients or fit them to two modal damping targets."""
    declared_model = parameters.get("damping_model")
    if declared_model is not None:
        if not isinstance(declared_model, str) or declared_model.strip().lower() != "rayleigh":
            raise InputValidationError(
                "Unsupported damping model; the dynamic scope supports only Rayleigh damping."
            )
    raw_targets = parameters.get("modal_damping_targets")
    if raw_targets is None:
        alpha = _nonnegative_float(parameters.get("rayleigh_alpha", 0.0), "rayleigh_alpha")
        beta = _nonnegative_float(parameters.get("rayleigh_beta", 0.0), "rayleigh_beta")
        return RayleighDampingDefinition(alpha, beta, "explicit_rayleigh")
    if "rayleigh_alpha" in parameters or "rayleigh_beta" in parameters:
        raise InputValidationError(
            "modal_damping_targets cannot be combined with rayleigh_alpha or rayleigh_beta."
        )
    targets = _modal_targets(raw_targets)
    low, high = sorted(targets, key=lambda item: item["frequency_hz"])
    w1, w2 = (2.0 * math.pi * item["frequency_hz"] for item in (low, high))
    if not math.isfinite(w2) or w1 == w2:
        raise InputValidationError("modal_damping_targets frequencies must be distinct and finite.")
    z1, z2 = low["damping_ratio"], high["damping_ratio"]
    # Solve for dimensionless A = alpha/(2*w1), B = beta*w2/2.
    # Comparing alpha and beta directly would mix inverse seconds and seconds.
    r = w1 / w2
    denominator = (1.0 - r) * (1.0 + r)
    a = (z1 - r * z2) / denominator
    b = (z2 - r * z1) / denominator
    slack = 1.0e-12 * max(z1, z2)
    if min(a, b) < -slack:
        raise InputValidationError(
            "modal_damping_targets produce a negative Rayleigh coefficient; "
            "choose physically compatible frequencies and damping ratios."
        )
    alpha = max(a, 0.0) * w1 * 2.0
    beta = max(b, 0.0) / w2 * 2.0
    for omega, target in ((w1, z1), (w2, z2)):
        reconstructed = 0.5 * (alpha / omega + beta * omega)
        if not math.isclose(reconstructed, target, rel_tol=1.0e-12):
            raise InputValidationError("Rayleigh coefficients cannot reproduce both modal_damping_targets.")
    return RayleighDampingDefinition(
        alpha,
        beta,
        "rayleigh_fitted_to_modal_targets",
        tuple(targets),
    )


def interpolate_history(left_t: float, left: float, right_t: float, right: float, time: float) -> float:
    """Interpolate a validated interval without reconstructing values at knots."""
    if time == left_t:
        return left
    if time == right_t:
        return right
    # Compute the small distance directly. Subtracting a rounded ratio
    # from one would discard the contribution of the more distant sample.
    distance, remaining = time - left_t, right_t - time
    if remaining < distance:
        distance, left, right = remaining, right, left
    fraction = distance / (right_t - left_t)
    delta = right - left
    if not math.isfinite(delta):
        # Finite, opposite-sign endpoints can have an overflowing difference.
        return (1.0 - fraction) * left + fraction * right
    return left + fraction * delta


def global_load_source(params: dict[str, object]) -> str:
    """Select the global fallback once, rejecting competing declarations."""
    declared = [key for key in ("load_function", "load_table", "load_factors") if key in params]
    if len(declared) > 1:
        raise InputValidationError(
            "Declare only one global dynamic load history: load_function, load_table or load_factors."
        )
    return declared[0] if declared else "load_function"


def _finite_factor(value: object) -> bool:
    if not isinstance(value, Real) or isinstance(value, (bool, np.bool_)):
        return False
    try:
        return math.isfinite(value)
    except OverflowError:
        return False


def initial_state_entries(entries: object, field_name: str) -> dict[tuple[int, str], float]:
    """Resolve named and numeric aliases before flattening or mapping to active DOFs."""
    if not isinstance(entries, list):
        raise InputValidationError("Initial conditions must be provided as a list of {node, dof, value} entries.")
    state: dict[tuple[int, str], float] = {}
    for position, entry in enumerate(entries):
        if not isinstance(entry, dict):
            raise InputValidationError(f"Initial-condition entry {position} must be an object with node, dof and value.")
        missing = {"node", "dof", "value"}.difference(entry)
        if missing:
            names = ", ".join(sorted(missing))
            raise InputValidationError(f"Initial-condition entry {position} is missing required field(s): {names}.")
        try:
            raw_node, dof, raw_value = entry["node"], entry["dof"], entry["value"]
            if isinstance(raw_node, bool) or not isinstance(raw_node, (int, np.integer)) or raw_node < 0:
                raise ValueError("node must be a nonnegative integer")
            if not isinstance(dof, str):
                if isinstance(dof, bool) or not isinstance(dof, (int, np.integer)) or dof < 0:
                    raise ValueError("dof must be a name or nonnegative integer")
                dof = int(dof)
            if not _finite_factor(raw_value):
                raise ValueError("value must be finite and real")
            key = (int(raw_node), normalize_dof_name(dof))
            value = float(raw_value)
        except (TypeError, ValueError, OverflowError) as exc:
            raise InputValidationError(f"Invalid initial-condition entry {position}: {exc}.") from exc
        if key in state and state[key] != value:
            raise InputValidationError(f"Conflicting {field_name} at entry {position} for {key}.")
        state[key] = value
    return state


def validate_newmark_declarations(
    parameters: Mapping[str, Any], nested: Mapping[str, Any] | None = None,
) -> None:
    """Check time and load scalars before flattening and again on mutable input."""
    sources = (parameters,) if nested is None else (parameters, nested)
    for field in ("initial_velocities", "initial_displacements"):
        if nested is not None and field in parameters and field in nested:
            if initial_state_entries(parameters[field], field) != initial_state_entries(nested[field], field):
                raise InputValidationError(f"Conflicting Newmark declarations for {field}.")
    for keys in (
        ("time_step", "dt"), ("steps", "time_steps"), ("newmark_beta",), ("newmark_gamma",),
        ("load_frequency_hz",), ("pulse_duration",), ("chirp_start_hz",), ("chirp_end_hz",), ("chirp_duration",),
    ):
        values = [src[key] for src in sources for key in keys if key in src]
        if len(values) < 2:
            continue
        if (
            not all(_finite_factor(v) for v in values)
            or (keys[0] == "steps" and not all(isinstance(v, (int, np.integer)) for v in values))
            or any(v != values[0] for v in values[1:])
        ):
            raise InputValidationError(f"Inconsistent Newmark declarations for {'/'.join(keys)}.")


def newmark_minimum_beta(gamma: float) -> float:
    """Keep the original stability bound and reject out-of-range coefficients."""
    try:
        return 0.25 * (gamma + 0.5) ** 2
    except OverflowError:
        return math.inf


def validate_load_function(params: dict[str, object]) -> None:
    source = global_load_source(params)
    if source == "load_factors":
        factors = params[source]
        if (
            not isinstance(factors, (list, tuple, np.ndarray))
            or (isinstance(factors, np.ndarray) and factors.ndim != 1)
            or not len(factors)
            or not all(_finite_factor(v) for v in factors)
        ):
            raise InputValidationError("Dynamic load_factors must be a non-empty sequence of finite numeric factors.")
        return
    if source == "load_table":
        table = params[source]
        if not isinstance(table, list) or not table:
            raise InputValidationError("Dynamic load_table must be a non-empty list.")
        previous = -math.inf
        for item in table:
            if not isinstance(item, dict) or set(item) != {"time", "factor"}:
                raise InputValidationError("Dynamic load_table entries must contain exactly time and factor.")
            if not _finite_factor(item["time"]) or not _finite_factor(item["factor"]):
                raise InputValidationError("Dynamic load_table values must be finite numbers.")
            time = float(item["time"])
            if time < 0 or time <= previous:
                raise InputValidationError("Dynamic load_table times must be non-negative and strictly increasing.")
            previous = time
        return
    raw_kind = params.get("load_function", "constant")
    if not isinstance(raw_kind, str):
        raise InputValidationError("Dynamic load_function must be a string.")
    kind = raw_kind.lower()
    supported = {"constant", "linear_ramp", "sine", "half_sine_pulse", "linear_chirp"}
    if kind not in supported:
        raise InputValidationError(
            f"Unsupported dynamic load_function {kind!r}; allowed: {', '.join(sorted(supported))}."
        )
    required = {
        "sine": ("load_frequency_hz",),
        "half_sine_pulse": ("pulse_duration",),
        "linear_chirp": ("chirp_start_hz", "chirp_end_hz", "chirp_duration"),
    }.get(kind, ())
    errors = []
    for key in required:
        if key not in params:
            errors.append(f"Dynamic load_function {kind!r} requires {key}.")
            continue
        if not _finite_factor(params[key]):
            errors.append(f"Dynamic parameter {key} must be finite and numeric.")
            continue
        value = float(cast(SupportsFloat, params[key]))
        allow_zero = key in {"load_frequency_hz", "chirp_start_hz"}
        if not np.isfinite(value) or value < 0.0 or (value == 0.0 and not allow_zero):
            qualifier = "non-negative" if allow_zero else "positive"
            errors.append(f"Dynamic parameter {key} must be finite and {qualifier}.")
    if errors:
        raise InputValidationError("\n".join(errors))


def normalized_load_histories(value: object, load_count: int | None = None) -> dict[str, list[Any]]:
    """Canonical JSON keys, with no lossy conversion of conflicting indices."""
    if value is None:
        return {}
    if not isinstance(value, dict):
        raise InputValidationError("load_factors_by_load must be an object keyed by load index.")
    histories = {}
    for raw_index, sequence in value.items():
        if isinstance(raw_index, (bool, np.bool_)) or not isinstance(raw_index, (int, np.integer, str)):
            raise InputValidationError(f"load_factors_by_load key {raw_index!r} must be an integer index.")
        try:
            index = int(raw_index)
        except ValueError as exc:
            raise InputValidationError(
                f"load_factors_by_load key {raw_index!r} must be an integer index."
            ) from exc
        key = str(index)
        if key != str(raw_index) or index < 0 or (load_count is not None and index >= load_count):
            domain = "non-negative indices" if load_count is None else f"0..{load_count - 1}"
            raise InputValidationError(f"load_factors_by_load index {raw_index!r} is outside {domain}.")
        if key in histories:
            raise InputValidationError(f"Duplicate load_factors_by_load index {key}.")
        histories[key] = sequence
    return histories


def serializable_load_controls(
    parameters: dict[str, Any], *, include_time_grid: bool = False
) -> dict[str, Any]:
    """Copy supported Python histories into JSON values without changing live inputs."""

    def number(value: Any) -> Any:
        if isinstance(value, np.integer):
            return int(value)
        if isinstance(value, Real) and not isinstance(value, (int, float)):
            return float(value)
        return value

    result = dict(parameters)
    if include_time_grid:
        # Keep JSON export and both restart identities on the same grid.
        # Explicit aliases and invalid inputs must never be overwritten.
        if "dt" not in result:
            result.setdefault("time_step", NEWMARK_DEFAULT_DT)
        if "time_steps" not in result:
            result.setdefault("steps", NEWMARK_DEFAULT_STEPS)
    factors = result.get("load_factors")
    if isinstance(factors, (list, tuple, np.ndarray)):
        validate_load_function(result)
        result["load_factors"] = [number(v) for v in factors]
    if result.get("load_factors_by_load") is not None:
        overrides = normalized_load_histories(result["load_factors_by_load"])
        result["load_factors_by_load"] = {
            k: [number(v) for v in values] if isinstance(values, list) else values
            for k, values in overrides.items()
        }
    if isinstance(result.get("load_table"), list):
        validate_load_function(result)
        result["load_table"] = [{k: number(v) for k, v in row.items()} for row in result["load_table"]]
    for key in (
        "load_frequency_hz", "pulse_duration", "chirp_start_hz", "chirp_end_hz", "chirp_duration",
        "time_step", "dt", "steps", "time_steps", "newmark_beta", "newmark_gamma",
    ):
        if key in result:
            result[key] = number(result[key])
    return result


def validate_per_load_factors(value: object, load_count: int) -> None:
    """Validate independent factor histories indexed by assembled load order."""
    for index, raw_factors in normalized_load_histories(value, load_count).items():
        if not isinstance(raw_factors, list) or not raw_factors:
            raise InputValidationError(
                f"load_factors_by_load[{index}] must be a non-empty list."
            )
        if not all(_finite_factor(factor) for factor in raw_factors):
            raise InputValidationError(
                f"load_factors_by_load[{index}] must contain finite scalar factors."
            )


def component_load_factors(
    value: object,
    load_count: int,
    step: int,
    fallback: float,
) -> list[float]:
    """Return one auditable factor per assembled load contribution."""
    histories = normalized_load_histories(value, load_count)
    factors: list[float] = []
    for index in range(load_count):
        sequence = histories.get(str(index))
        if sequence is None:
            factors.append(float(fallback))
            continue
        position = min(step, len(sequence) - 1)
        factors.append(float(sequence[position]))
    return factors


def _modal_targets(value: object) -> list[dict[str, float]]:
    if not isinstance(value, list) or len(value) != 2:
        raise InputValidationError("modal_damping_targets must contain exactly two targets.")
    targets: list[dict[str, float]] = []
    for index, item in enumerate(value):
        if not isinstance(item, dict) or set(item) != {"frequency_hz", "damping_ratio"}:
            raise InputValidationError(
                f"modal_damping_targets[{index}] must contain frequency_hz and damping_ratio."
            )
        frequency = _positive_float(item["frequency_hz"], f"modal_damping_targets[{index}].frequency_hz")
        ratio = _nonnegative_float(
            item["damping_ratio"], f"modal_damping_targets[{index}].damping_ratio"
        )
        targets.append({"frequency_hz": frequency, "damping_ratio": ratio})
    return targets


def _positive_float(value: object, name: str) -> float:
    result = _nonnegative_float(value, name)
    if result <= 0.0:
        raise InputValidationError(f"{name} must be positive.")
    return result


def _nonnegative_float(value: object, name: str) -> float:
    try:
        result = float(cast(SupportsFloat, value))
    except (TypeError, ValueError, OverflowError) as exc:
        raise InputValidationError(f"{name} must be a finite non-negative number.") from exc
    if not np.isfinite(result) or result < 0.0:
        raise InputValidationError(f"{name} must be a finite non-negative number.")
    return result
