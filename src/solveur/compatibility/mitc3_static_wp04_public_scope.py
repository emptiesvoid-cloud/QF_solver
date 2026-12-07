"""Model-level Owner decision for the three factorized MITC3 WP04 witnesses."""

import json
from functools import lru_cache
from importlib.resources import files
from typing import Any

from solveur.compatibility.mitc3_public_scope import model_sha256
from solveur.experimental.mitc3_factorized_static import OPTION


@lru_cache(maxsize=1)
def _decision() -> dict[str, Any]:
    resource = files("solveur.compatibility").joinpath("mitc3_static_wp04_030_owner_promotion.json")
    return json.loads(resource.read_bytes())


def mitc3_static_wp04_public_scope(model: Any) -> str | None:
    """Return a scope only for an exact approved model loaded by the CLI or API."""
    from solveur.core.model import FiniteElementModel

    if not isinstance(model, FiniteElementModel):
        return None
    settings = model.analysis
    if (settings.type, settings.method) != ("linear_static", "direct"):
        return None
    record = _decision()
    if (
        record["status"] != "QUALIFIED_BOUNDED"
        or settings.parameters.get(OPTION) is not True
        or settings.parameters != record["parameters"]
    ):
        return None
    try:
        fingerprint = model_sha256(model)
    except (TypeError, ValueError):
        return None
    return next(
        (case["scope_id"] for case in record["cases"] if fingerprint == case["loaded_model_sha256"]),
        None,
    )
