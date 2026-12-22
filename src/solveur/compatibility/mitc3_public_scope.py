"""Model-level Owner decision for the installed MITC3 four-frequency witness."""

import json
from functools import lru_cache
from importlib.resources import files
from typing import Any

from solveur.io.manifest import content_digest


@lru_cache(maxsize=1)
def _decision() -> dict[str, Any]:
    resource = files("solveur.compatibility").joinpath("mitc3_frf_030_owner_promotion.json")
    return json.loads(resource.read_bytes())


def model_fingerprint(model: Any) -> str:
    """Hash the full loaded model used by both the API and the CLI."""
    from solveur.io.model_writer import model_to_dict

    encoded = json.dumps(model_to_dict(model), sort_keys=True, separators=(",", ":"), allow_nan=False)
    return content_digest(encoded.encode("utf-8"))


# Compatibility name used by the frozen model-scope checks.
model_sha256 = model_fingerprint


def mitc3_public_scope(model: Any) -> str | None:
    """Return the approved scope ID only for the frozen input."""
    from solveur.core.model import FiniteElementModel

    if not isinstance(model, FiniteElementModel):
        return None
    settings = model.analysis
    if ((settings.type, settings.method) != ("harmonic_response", "direct_frequency")
            or settings.parameters.get("experimental_exact_mitc3_guard") is not True):
        return None
    record = _decision()
    if record["status"] != "QUALIFIED_BOUNDED":
        return None
    try:
        fingerprint = model_sha256(model)
    except (TypeError, ValueError):
        return None
    return record["scope_id"] if fingerprint == record["loaded_model_sha256"] else None
