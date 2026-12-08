"""Owner decisions for the frozen shell Newmark and damped FRF witnesses."""

import json
from functools import lru_cache
from importlib.resources import files
from typing import Any

from solveur.compatibility.mitc3_public_scope import model_sha256


@lru_cache(maxsize=1)
def _decisions() -> dict[tuple[str, str], dict[str, Any]]:
    resource = files("solveur.compatibility").joinpath("shell_dynamic_030_owner_promotions.json")
    document = json.loads(resource.read_bytes())
    return {(case["analysis"], case["method"]): case for case in document["cases"]}


def shell_dynamic_public_scope(model: Any) -> str | None:
    """Recognize the complete canonical model on its recorded route."""
    from solveur.core.model import FiniteElementModel

    if not isinstance(model, FiniteElementModel):
        return None
    record = _decisions().get((model.analysis.type, model.analysis.method))
    if record is None or record["status"] != "QUALIFIED_BOUNDED":
        return None
    try:
        fingerprint = model_sha256(model)
    except (TypeError, ValueError):
        return None
    return record["scope_id"] if fingerprint == record["loaded_model_sha256"] else None
