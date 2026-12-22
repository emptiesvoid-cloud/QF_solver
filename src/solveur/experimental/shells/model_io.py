"""Lossless model data at the experimental boundary, with separate raw and semantic digests."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
import re
from typing import Any

from .catalog import FORMAT, ExperimentalShellError as Error
from .model import ExperimentalShellModel, PlateAction, PlateFrame, ShellRequest, Traction
from .schema import parse_document


def _action(load: PlateAction | Traction) -> dict:
    if isinstance(load, PlateAction):
        return {
            "type": load.kind,
            "coordinate_system": "plate",
            "support": "surface" if load.kind == "hct_sinusoidal_pressure" else "surface_and_natural_boundary",
            "spans": list(load.spans),
            "amplitude": load.amplitude,
        }
    common = {"element": load.element, "value": list(load.value), "coordinate_system": "global"}
    if load.edge is None:
        return {**common, "type": "surface_traction", "follower": False}
    return {**common, "type": "edge_traction", "edge": load.edge}


def _document(request: ShellRequest) -> dict:
    section = request.material
    choice = request.selection
    cells = []
    for cell in request.elements:
        entry = {"type": choice.formulation, "nodes": list(cell.nodes), "material": section.name}
        if cell.sector is not None:
            entry["sector"] = cell.sector
        cells.append(entry)
    doc: dict[str, Any] = {
        "format": FORMAT,
        "formulation": choice.formulation,
        "analysis": {"type": "linear_static", "method": "direct", "parameters": {}},
        "units": {"system": "SI"},
        "nodes": [list(x) for x in request.nodes],
        "materials": {section.name: {"type": "shell_isotropic", "E": section.E, "nu": section.nu, "t": section.t}},
        "elements": cells,
        "fixed_dofs": [{"node": r.node, "dofs": list(r.dofs)} for r in request.fixed_dofs],
        "loads": [{"node": f.node, "dof": f.dof, "value": f.value} for f in request.loads],
        "distributed_loads": [_action(load) for load in request.distributed_loads],
    }
    if request.hct3_free_order is not None:
        doc["analysis"]["parameters"]["hct3_free_order"] = request.hct3_free_order
    geo = request.geometry
    if isinstance(geo, PlateFrame):
        doc["geometry"] = {"surface": "plane", "origin": list(geo.origin), "axes": [list(a) for a in geo.axes]}
        doc["trace_constraints"] = [
            {
                "value": eq.value,
                "terms": [
                    {
                        "dof": address.dof,
                        "coefficient": coeff,
                        **({"edge": list(address.edge)} if address.edge is not None else {"node": address.node}),
                    }
                    for address, coeff in eq.terms
                ],
            }
            for eq in request.trace_constraints
        ]
    else:
        doc["stabilization"] = choice.stabilization
        doc["geometry"] = {
            "surface": geo.surface,
            "positive_face": "+d",
            "seams": [],
            "sectors": [
                {"id": s.name, "source": s.source, "directors": [[i, *d] for i, d in s.directors]} for s in geo.sectors
            ],
        }
    return doc


def _canonical(document: dict) -> bytes:
    return json.dumps(document, sort_keys=True, ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode(
        "utf-8"
    )


def _make_model(document: Any, source_sha256: str | None, source_bytes: bytes | None = None) -> ExperimentalShellModel:
    request = parse_document(document)
    digest = hashlib.sha256(_canonical(_document(request))).hexdigest()
    return ExperimentalShellModel(request, digest, source_sha256, source_bytes)


def experimental_model_from_dict(data: dict) -> ExperimentalShellModel:
    """Parse JSON-compatible data into a detached, immutable experimental request."""
    return _make_model(data, None)


def _unique(pairs: list[tuple[str, Any]]) -> dict:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise Error("DUPLICATE_KEY", f"$..{key}", "Repeated JSON key.")
        result[key] = value
    return result


def _forbid_constant(token: str) -> float:
    raise Error("NUMBER", "$", f"Non-finite JSON token {token}.")


def _binary64(token: str) -> float:
    result = float(token)
    if result == 0 and re.search("[1-9]", token.lower().split("e")[0]):
        raise Error("NUMBER", "$", "A nonzero number underflowed during binary64 conversion.")
    return result


def _decode_source(raw: bytes) -> Any:
    return json.loads(
        raw.decode("utf-8"), object_pairs_hook=_unique, parse_constant=_forbid_constant, parse_float=_binary64
    )


def load_experimental_model(path: str | Path) -> ExperimentalShellModel:
    """Read one UTF-8 envelope and retain its exact immutable source bytes."""
    try:
        raw = Path(path).read_bytes()
        document = _decode_source(raw)
    except Error:
        raise
    except (OSError, ValueError, RecursionError) as exc:
        raise Error("READ", "$", str(exc), stage="decode") from exc
    return _make_model(document, hashlib.sha256(raw).hexdigest(), raw)


def verified_document(model: ExperimentalShellModel) -> dict:
    """Revalidate both the resolved identity and data, including the sign of zero."""
    if type(model) is not ExperimentalShellModel:
        raise Error("WRONG_INTERFACE", "$", "Expected an experimental shell model.")
    try:
        doc = _document(model.request)
        parsed = _make_model(doc, None)
        if (
            parsed.request != model.request
            or parsed.resolved_id is not model.resolved_id
            or parsed.semantic_sha256 != model.semantic_sha256
            or (model.source_sha256 is not None and not re.fullmatch("[0-9a-f]{64}", model.source_sha256))
        ):
            raise Error("INTEGRITY", "$", "Model and sealed request disagree.", stage="integrity")
        if model.source_sha256 is None:
            if model.source_bytes is not None:
                raise Error("INTEGRITY", "$", "Memory input cannot claim file bytes.", stage="integrity")
        else:
            raw = model.source_bytes
            if type(raw) is not bytes or hashlib.sha256(raw).hexdigest() != model.source_sha256:
                raise Error("INTEGRITY", "$", "Missing or altered original source bytes.", stage="integrity")
            try:
                source = _make_model(_decode_source(raw), None)
            except (Error, UnicodeError, ValueError, RecursionError) as exc:
                raise Error("INTEGRITY", "$", "Original source is invalid.", stage="integrity") from exc
            if source.semantic_sha256 != model.semantic_sha256 or source.request != model.request:
                raise Error("INTEGRITY", "$", "Source bytes and physical request disagree.", stage="integrity")
        return doc
    except Error:
        raise
    except (AttributeError, TypeError, ValueError, OverflowError) as exc:
        raise Error("INTEGRITY", "$", "Invalid internal model.", stage="integrity") from exc


def save_experimental_model(model: ExperimentalShellModel, path: str | Path) -> None:
    """Write a canonical copy at a new path only. Execution consent is never persisted."""
    payload = _canonical(verified_document(model))
    try:
        with Path(path).open("xb") as stream:
            stream.write(payload)
    except OSError as exc:
        raise Error("WRITE", "$", str(exc), stage="encode") from exc
