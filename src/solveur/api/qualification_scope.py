"""Read the public qualification scope of a JSON input without solving it."""

from __future__ import annotations

import json
from functools import lru_cache
from hashlib import sha256
from importlib.resources import files
from pathlib import Path
from typing import Any

from solveur.compatibility import preflight_model
from solveur.compatibility.mitc3_public_scope import model_sha256
from solveur.core.errors import InputValidationError
from solveur.io.json_reader import JsonModelReader


@lru_cache(maxsize=1)
def _scordelis_lo_decision() -> dict[str, Any]:
    resource = files("solveur.compatibility").joinpath(
        "mitc4_static_scordelis_lo_030_owner_promotion.json"
    )
    return json.loads(resource.read_bytes())


def qualification_scope(path: str | Path) -> dict[str, Any]:
    """Report model-level scopes and any separately qualified observations.

    Observation records identify the signed quantities covered by archived
    evidence. The model-level route and verdict continue to describe the
    full model. This query does not certify the outputs of a new solve.
    """
    source = Path(path)
    try:
        raw = source.read_bytes()
    except OSError as exc:
        raise InputValidationError(f"Cannot read model input {source}: {exc}") from exc
    decision = _scordelis_lo_decision()
    exact_input = sha256(raw).hexdigest() == decision["input_json_sha256"]
    reader = JsonModelReader()
    # Parse the very bytes that matched. Only the pinned, validated JSON uses this path.
    model = reader.from_dict(json.loads(raw)) if exact_input else reader.read(source)
    report = preflight_model(model)
    result: dict[str, Any] = {
        "route_status": report.status,
        "qualified_scope": report.qualified_scope,
        "verdict": "QUALIFIED_BOUNDED" if report.qualified_scope else "NOT_QUALIFIED_BY_SCOPE",
    }
    if (
        exact_input
        and report.status == "EXPERIMENTAL_ROUTE"
        and report.qualified_scope is None
        and decision["status"] == "QUALIFIED_BOUNDED"
        and (model.analysis.type, model.analysis.method)
        == (decision["analysis"], decision["method"])
        and model_sha256(model) == decision["loaded_model_sha256"]
    ):
        result["observable_qualification"] = {
            "scope_id": decision["scope_id"],
            "verdict": decision["status"],
            "evidence_kind": "ARCHIVED_NATIVE",
            "analysis": decision["analysis"],
            "method": decision["method"],
            "backend": decision["backend"],
            "scope": decision["scope"],
            "input_json_sha256": decision["input_json_sha256"],
            "loaded_model_sha256": decision["loaded_model_sha256"],
            "exclusions": list(decision["exclusions"]),
            "observations": [dict(row) for row in decision["observations"]],
        }
    return result
