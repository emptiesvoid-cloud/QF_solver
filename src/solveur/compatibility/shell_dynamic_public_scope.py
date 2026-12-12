"""Owner decisions for frozen shell witnesses."""

import json
from functools import lru_cache
from importlib.resources import files
from typing import Any

from solveur.compatibility.mitc3_public_scope import model_sha256


@lru_cache(maxsize=1)
def _decisions() -> dict[tuple[str, str], dict[str, str]]:
    resources = files("solveur.compatibility")
    dynamic = json.loads(resources.joinpath("shell_dynamic_030_owner_promotions.json").read_bytes())
    lot07 = json.loads(resources.joinpath("mitc4_static_lot07_030_owner_promotion.json").read_bytes())
    lot07_t2 = json.loads(resources.joinpath("mitc4_static_lot07_t2_030_owner_promotion.json").read_bytes())
    membrane = json.loads(resources.joinpath("mitc3_static_membrane_030_owner_promotion.json").read_bytes())
    scopes_by_route: dict[tuple[str, str], dict[str, str]] = {}
    for case in (*dynamic["cases"], lot07, lot07_t2, membrane):
        if case["status"] == "QUALIFIED_BOUNDED":
            route = case["analysis"], case["method"]
            scopes_by_route.setdefault(route, {})[case["loaded_model_sha256"]] = case["scope_id"]
    return scopes_by_route


def shell_dynamic_public_scope(model: Any) -> str | None:
    """Recognize the complete canonical model on its recorded route."""
    from solveur.core.model import FiniteElementModel

    if not isinstance(model, FiniteElementModel):
        return None
    scopes = _decisions().get((model.analysis.type, model.analysis.method))
    if scopes is None:
        return None
    try:
        fingerprint = model_sha256(model)
    except (TypeError, ValueError):
        return None
    return scopes.get(fingerprint)
