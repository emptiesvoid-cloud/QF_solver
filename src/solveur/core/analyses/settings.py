"""Analysis type and numerical method configuration."""

from __future__ import annotations

import math
from dataclasses import dataclass, field, replace
from numbers import Real
from typing import Any

import numpy as np

from solveur.core.analyses.dynamic_controls import (
    rayleigh_damping_definition,
    normalized_load_histories, validate_load_function, validate_newmark_declarations,
)
from solveur.core.errors import InputValidationError
from solveur.core.analyses.residual_flexibility_config import residual_flexibility_config

DEFAULT_METHODS = {
    "linear_static": "direct",
    "modal": "eigsh",
    "nonlinear_static": "newton_raphson",
    "geometric_nonlinear_static": "newton_raphson",
    "linear_buckling": "eigsh",
    "transient_dynamic": "newmark",
    "harmonic_response": "direct_frequency",
    "rotating_modal": "dense_qep",
    "campbell": "complex_mac_hungarian",
}

SUPPORTED_METHODS = {
    "linear_static": ("auto", "direct", "spsolve", "cg", "conjugate_gradient", "gmres", "bicgstab", "minres"),
    "modal": ("eigh", "eigsh", "lanczos", "lobpcg"),
    "nonlinear_static": ("newton_raphson", "modified_newton", "newton_line_search", "arc_length"),
    "geometric_nonlinear_static": ("newton_raphson",),
    "linear_buckling": ("eigsh",),
    "transient_dynamic": ("newmark", "newmark_average_acceleration", "modal_newmark"),
    "harmonic_response": ("direct_frequency", "harmonic_direct", "modal_superposition"),
    "rotating_modal": ("dense_qep",),
    "campbell": ("complex_mac_hungarian",),
}

DYNAMIC_ANALYSIS_TYPES = {"modal", "transient_dynamic", "harmonic_response"}


HARMONIC_DAMPING_KEYS = frozenset({
    "damping_model", "rayleigh_alpha", "rayleigh_beta", "modal_damping_targets",
    "reduced_damping_model", "reduced_damping_projection", "modal_damping_ratios",
})


def _harmonic_numeric_errors(parameters: dict[str, Any]) -> tuple[str, ...]:
    """Reject booleans and non-finite modal ratios without a modal basis."""
    for key in ("rayleigh_alpha", "rayleigh_beta"):
        if key in parameters and (isinstance(parameters[key], (bool, np.bool_)) or not isinstance(parameters[key], Real)):
            return (f"{key} must be a finite non-negative real number.",)
    targets = parameters.get("modal_damping_targets")
    if isinstance(targets, (list, tuple)):
        for target in targets:
            if isinstance(target, dict) and any(
                isinstance(target.get(key), (bool, np.bool_)) or not isinstance(target.get(key), Real)
                for key in ("frequency_hz", "damping_ratio")
            ):
                return ("Modal Rayleigh targets must be real numbers.",)
    if "modal_damping_ratios" in parameters:
        try:
            values = np.asarray(parameters["modal_damping_ratios"], dtype=object)
            if values.ndim > 1 or values.size == 0:
                return ("Modal damping ratios must be a finite non-negative scalar or vector.",)
            for value in values.flat:
                if isinstance(value, (bool, np.bool_)) or not isinstance(value, Real):
                    return ("Modal damping ratios must be finite non-negative real numbers.",)
                if not math.isfinite(float(value)) or float(value) < 0:
                    return ("Modal damping ratios must be finite non-negative real numbers.",)
        except (TypeError, ValueError, OverflowError):
            return ("Modal damping ratios must be finite non-negative real numbers.",)
    return ()


def _physical_harmonic_damping_errors(parameters: dict[str, Any]) -> tuple[str, ...]:
    if "damping_model" in parameters and parameters["damping_model"] is None:
        return ("An explicit damping_model must be 'rayleigh'.",)
    if "modal_damping_targets" in parameters and parameters["modal_damping_targets"] is None:
        return ("Explicit modal_damping_targets must contain two Rayleigh calibration targets.",)
    numeric_errors = _harmonic_numeric_errors(parameters)
    if numeric_errors:
        return numeric_errors
    try:
        rayleigh_damping_definition(parameters)
    except InputValidationError as exc:
        return (str(exc),)
    return ()


def harmonic_damping_route_errors(
    analysis_type: str, method: str | None, parameters: dict[str, Any],
) -> tuple[str, ...]:
    """Reject explicit damping prescriptions that the selected harmonic route cannot use."""
    if analysis_type != "harmonic_response":
        return ()
    if method in {"direct_frequency", "harmonic_direct"}:
        incompatible = sorted(
            {"reduced_damping_model", "reduced_damping_projection", "modal_damping_ratios"}.intersection(parameters)
        )
        errors = []
        if incompatible:
            errors.append(
                "Direct harmonic analysis cannot use reduced/modal damping settings: "
                + ", ".join(incompatible) + ". Use modal_superposition or specify physical Rayleigh damping."
            )
        return tuple(errors) or _physical_harmonic_damping_errors(parameters)
    # Reduced conflicts are checked at solver entry and mode counts on the basis.
    # Preserve construction of intermediate Python settings, whose parameters
    # may be edited before solve. The reduced resolver checks conflicts.
    return ()


def reduced_harmonic_damping_errors(parameters: dict[str, Any]) -> tuple[str, ...]:
    """Check route conflicts without requiring a modal basis or assembling a system."""
    model = parameters.get("reduced_damping_model", "rayleigh_physical_projected")
    if not isinstance(model, str) or model.strip().lower() not in {"rayleigh_physical_projected", "prescribed_modal"}:
        return ("reduced_damping_model must be 'rayleigh_physical_projected' or 'prescribed_modal'.",)
    if model.strip().lower() == "prescribed_modal":
        if "reduced_damping_projection" in parameters:
            return ("reduced_damping_projection applies only to physical Rayleigh damping.",)
        conflicts = sorted({"rayleigh_alpha", "rayleigh_beta", "modal_damping_targets", "damping_model"}.intersection(parameters))
        if conflicts:
            return ("Prescribed modal damping cannot be combined with physical Rayleigh settings: "
                    + ", ".join(conflicts) + ".",)
        numeric_errors = _harmonic_numeric_errors(parameters)
        if numeric_errors:
            return numeric_errors
        if parameters.get("modal_damping_ratios") is None:
            return ("prescribed_modal damping requires modal_damping_ratios.",)
        return ()
    if "modal_damping_ratios" in parameters:
        return ("modal_damping_ratios require reduced_damping_model='prescribed_modal'.",)
    return _physical_harmonic_damping_errors(parameters)


def reduced_damping_projection_errors(
    analysis_type: str,
    method: str | None,
    parameters: dict[str, Any],
) -> tuple[str, ...]:
    """Validate the opt-in reduced damping projection at every model entry."""
    if "reduced_damping_projection" not in parameters:
        return ()
    errors: list[str] = []
    if analysis_type != "harmonic_response":
        errors.append("analysis.reduced_damping_projection is supported only for harmonic_response.")
    elif method != "modal_superposition":
        errors.append("analysis.reduced_damping_projection requires method='modal_superposition'.")
    if analysis_type == "harmonic_response" and method == "modal_superposition":
        projection = parameters["reduced_damping_projection"]
        if not isinstance(projection, str) or projection not in {"legacy_direct", "rayleigh_structured"}:
            errors.append("analysis.reduced_damping_projection must be 'legacy_direct' or 'rayleigh_structured'.")
        reduced_model = parameters.get("reduced_damping_model", "rayleigh_physical_projected")
        if not isinstance(reduced_model, str) or reduced_model.strip().lower() != "rayleigh_physical_projected":
            errors.append("analysis.reduced_damping_projection requires physical Rayleigh damping.")
        if "modal_damping_ratios" in parameters:
            errors.append("analysis.reduced_damping_projection cannot be combined with modal_damping_ratios.")
        damping_model = parameters.get("damping_model")
        if damping_model is not None and (
            not isinstance(damping_model, str) or damping_model.strip().lower() != "rayleigh"
        ):
            errors.append("analysis.reduced_damping_projection requires damping_model='rayleigh'.")
    return tuple(errors)


@dataclass(frozen=True)
class AnalysisSettings:
    """Requested analysis family, method and method parameters."""

    type: str = "linear_static"
    method: str = "direct"
    parameters: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_raw(cls, raw: str | dict[str, Any] | None) -> "AnalysisSettings":
        if raw is None:
            return cls()
        if isinstance(raw, str):
            analysis_type = raw.lower()
            return cls(type=analysis_type, method=DEFAULT_METHODS.get(analysis_type, "direct"))
        analysis_type = str(raw.get("type", "linear_static")).lower()
        method = str(raw.get("method", DEFAULT_METHODS.get(analysis_type, "direct"))).lower()
        parameters = dict(raw.get("parameters", {}))
        if analysis_type == "harmonic_response":
            duplicates = sorted(HARMONIC_DAMPING_KEYS.intersection(parameters).intersection(raw))
            if duplicates:
                raise InputValidationError("Declare harmonic damping settings only once: " + ", ".join(duplicates) + ".")
        if analysis_type != "transient_dynamic" and "load_factors_by_load" in parameters and "load_factors_by_load" in raw:
            raise InputValidationError("Declare load_factors_by_load only once in analysis or analysis.parameters.")
        if analysis_type == "transient_dynamic":
            validate_newmark_declarations(raw, parameters)
            for key in ("load_function", "load_table", "load_factors", "load_factors_by_load"):
                if key in parameters and key in raw:
                    raise InputValidationError(f"Declare {key} only once in analysis or analysis.parameters.")
        for key, value in raw.items():
            if key not in {"type", "method", "parameters"}:
                parameters[key] = value
        if parameters.get("load_factors_by_load") is not None:
            parameters["load_factors_by_load"] = normalized_load_histories(parameters["load_factors_by_load"])
        settings = cls(type=analysis_type, method=method, parameters=parameters)
        settings.validate()
        return settings

    def validate(self) -> None:
        if self.type == "transient_dynamic":
            validate_load_function(self.parameters)
            if "load_factors_by_load" in self.parameters and self.parameters["load_factors_by_load"] is None:
                raise InputValidationError("load_factors_by_load must be an object keyed by load index.")
        if self.type not in SUPPORTED_METHODS:
            raise ValueError(f"Unsupported analysis type {self.type!r}.")
        if self.method not in SUPPORTED_METHODS[self.type]:
            allowed = ", ".join(SUPPORTED_METHODS[self.type])
            raise ValueError(f"Unsupported method {self.method!r} for {self.type}; allowed: {allowed}.")
        if "modal_validation_policy" in self.parameters:
            modal_route = (
                self.type == "modal"
                or (self.type, self.method)
                in {
                    ("harmonic_response", "modal_superposition"),
                    ("transient_dynamic", "modal_newmark"),
                }
            )
            policy = self.parameters["modal_validation_policy"]
            if not modal_route:
                raise ValueError(
                    "analysis.modal_validation_policy is supported only for modal, "
                    "harmonic_response/modal_superposition, or transient_dynamic/modal_newmark."
                )
            if not isinstance(policy, str) or policy not in {"strict", "allow_inconclusive"}:
                raise ValueError(
                    "analysis.modal_validation_policy must be 'strict' or 'allow_inconclusive'."
                )
        damping_errors = harmonic_damping_route_errors(self.type, self.method, self.parameters)
        if damping_errors:
            raise ValueError(" ".join(damping_errors))
        projection_errors = reduced_damping_projection_errors(self.type, self.method, self.parameters)
        if projection_errors:
            raise ValueError(" ".join(projection_errors))
        residual_flexibility_config(self.parameters, analysis_type=self.type, method=self.method)
        mass_formulation = self.parameters.get("mass_formulation")
        if self.type in DYNAMIC_ANALYSIS_TYPES and mass_formulation is not None:
            normalized = str(mass_formulation).strip().lower()
            if normalized != "consistent":
                raise ValueError(
                    "Only mass_formulation='consistent' is supported for finite elements; "
                    "lumped element mass remains outside the qualified scope; explicit "
                    "concentrated_masses are handled separately as experimental entities."
                )
        if self.type == "transient_dynamic" and "postprocess_mode" in self.parameters:
            postprocess_mode = str(self.parameters["postprocess_mode"]).lower()
            if postprocess_mode not in {"full", "summary"}:
                raise ValueError("transient_dynamic postprocess_mode must be 'full' or 'summary'.")

    def with_overrides(self, *, analysis_type: str | None = None, method: str | None = None) -> "AnalysisSettings":
        next_type = (analysis_type or self.type).lower()
        next_method = (method or (DEFAULT_METHODS[next_type] if next_type != self.type else self.method)).lower()
        updated = replace(
            self,
            type=next_type,
            method=next_method,
        )
        updated.validate()
        return updated


def available_methods() -> dict[str, tuple[str, ...]]:
    """Return supported methods grouped by analysis type."""
    return SUPPORTED_METHODS.copy()
