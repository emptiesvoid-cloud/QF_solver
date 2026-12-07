"""Model-level Owner decision for the installed MITC3 Newmark witness."""

import json
from functools import lru_cache
from importlib.resources import files
from typing import Any

from solveur.compatibility.mitc3_public_scope import model_sha256


@lru_cache(maxsize=1)
def _decision() -> dict[str, Any]:
    resource = files("solveur.compatibility").joinpath("mitc3_newmark_030_owner_promotion.json")
    return json.loads(resource.read_bytes())


def mitc3_newmark_public_scope(model: Any) -> str | None:
    """Match only the approved direct Newmark model."""
    from solveur.core.model import FiniteElementModel

    if not isinstance(model, FiniteElementModel):
        return None
    settings = model.analysis
    if (settings.type, settings.method) != ("transient_dynamic", "newmark"):
        return None
    record = _decision()
    if record["status"] != "QUALIFIED_BOUNDED":
        return None
    try:
        fingerprint = model_sha256(model)
    except (TypeError, ValueError):
        return None
    return record["scope_id"] if fingerprint == record["loaded_model_sha256"] else None
