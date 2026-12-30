"""Analysis type and numerical method configuration."""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from typing import Any

from solveur.core.analyses.dynamic_controls import (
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
