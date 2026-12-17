"""A bounded JSON representation of direct recovery observations."""

from __future__ import annotations

from dataclasses import asdict
import json

from .model_io import _canonical
from .recovery_archive import ArchivedState


def recovery_json(state: ArchivedState, fields, store):
    """Serialize direct fields, including frames, masks and the source chain.

    This format does not certify the underlying values or create nodal averages.
    """
    if _canonical(asdict(store.scope)) != _canonical(state.scope):
        raise ValueError("Mixed recovery scope")
    rows = []
    for field in fields:
        if field.scope != store.scope:
            raise ValueError("Mixed field scope")
        row = asdict(field)
        row["frame_record"] = store.json(field.site.frame)
        if field.value is None:
            row["present"] = False
            row["values"] = None
        else:
            row["present"] = True
            row["values"] = store.values(field.value).tolist()
        rows.append(row)
    doc = {
        "format": "qf.experimental.shell.direct-recovery/1",
        "scope": state.scope,
        "source_result": state.refs["result"],
        "source_solution": state.result["solution"],
        "source_lifted": state.lifted_ref,
        "decision": state.result["decision"],
        "warnings": state.result["warnings"],
        "fields": rows,
    }
    return json.dumps(doc, ensure_ascii=False, allow_nan=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
