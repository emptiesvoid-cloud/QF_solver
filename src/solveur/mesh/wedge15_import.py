"""Read-only, mesh-wide WEDGE15 import review. Never constructs a model.

The optional exact design is a single table in global node order. The
declared exporter rounds to the nearest multiple of a rational quantum
(ties to even), then to binary64. No best fit, snapping or solver callback.
"""
from __future__ import annotations

from fractions import Fraction
from hashlib import sha256
from itertools import combinations
import json
from math import isfinite, sqrt, ulp
from typing import Any

import numpy as np

from solveur.core.errors import InputValidationError
from solveur.elements.solid.wedge15_reference import EDGES
from solveur.mesh.wedge15 import connectivity, coordinates, incidence, integer, mesh_contract

Triple = tuple[Fraction, Fraction, Fraction]


def _exact(value: object) -> Fraction:
    if not isinstance(value, str) or not value.strip() or len(value) > 160:
        raise ValueError("use exact rational strings for the design and quantum")
    # Keep decimal exponents bounded before constructing an arbitrary-size integer.
    if "e" in value.lower() and abs(int(value.lower().split("e", 1)[1])) > 400:
        raise ValueError("unsupported exponent")
    return Fraction(value)


def _defects(x: list[Triple]) -> tuple[Fraction, Fraction, Fraction]:
    translation = max(abs(x[i + 3][k] - x[i][k] - x[3][k] + x[0][k]) for i in (1, 2) for k in range(3))
    midpoint = max(abs(x[h + 6][k] - (x[i][k] + x[j][k]) / 2)
                   for h, (i, j) in enumerate(EDGES) for k in range(3))
    a, b, c = [[x[i][k] - x[0][k] for k in range(3)] for i in (1, 2, 3)]
    triple = sum((a[i] * (b[j] * c[k] - b[k] * c[j])
                  for i, j, k in ((0, 1, 2), (1, 2, 0), (2, 0, 1))), Fraction(0))
    return translation, midpoint, triple / 2


def _quality(x: list[Triple], bound: Fraction) -> dict[str, Any]:
    spans = [[x[i][k] - x[j][k] for k in range(3)] for i, j in combinations(range(6), 2)]
    scale = max(abs(v) for row in spans for v in row)
    if not scale:
        raise ValueError("coincident corners")
    # Each entry of the 15 x 3 span matrix can change by at most 2*bound.
    # Weyl's bound with the Frobenius norm is conservative for shared vertices.
    array = np.array([[float(v / scale) for v in row] for row in spans])
    high, _, low = np.linalg.svd(array, compute_uv=False)
    uncertainty = 2 * sqrt(45) * float(bound / scale)
    margin = (low - uncertainty) / (high + uncertainty)
    if not isfinite(margin):
        raise ValueError("unresolved span matrix")
    return {"span_scale": str(scale), "bound_per_coordinate": str(bound),
            "normalized_uncertainty": uncertainty, "lower_ratio_estimate": float(margin),
            "resolved": bool(margin > sqrt(np.finfo(float).eps))}


def inspect_affine_import(
    nodes: Any, cells: Any, *, unit: str, design: list[list[str]] | None = None,
    quantum: str = "0", protected_nodes: tuple[int, ...] = (),
) -> dict[str, Any]:
    """Report A, B or C. Only A certifies the current *binary* geometry.

    Invalid numeric types, node references and units are input errors. A
    malformed provenance claim is classified C. Protected node IDs describe
    loads or supports to review. The return value contains no replacement mesh.
    """
    if not isinstance(unit, str) or not unit.strip():
        raise InputValidationError("WEDGE15_IMPORT: declare a length unit.")
    x = coordinates(nodes).copy()
    ids = [connectivity(c, len(x)) for c in cells]
    protected = sorted({integer(i, "protected node", len(x)) for i in protected_nodes})
    received = [(Fraction(float(a)), Fraction(float(b)), Fraction(float(c))) for a, b, c in x]
    record: dict[str, Any] = {
        "unit": unit, "original_hex": [[float(v).hex() for v in row] for row in x],
        "cells": [list(c) for c in ids], "protected_nodes": protected,
        "quantum": quantum, "source_supplied": design is not None, "rows": [],
        "classification": "C", "action": "refuse", "strict_binary": False, "moved_nodes": 0,
    }
    record["input_sha256"] = sha256(json.dumps(
        [unit, record["original_hex"], ids, protected], separators=(",", ":")).encode()).hexdigest()
    try:
        record["incidence"] = incidence(len(x), ids)
        if len(set(received)) != len(received):
            raise ValueError("coincident node identities in the input")
        for cell in ids:
            t, m, d = _defects([received[i] for i in cell])
            record["rows"].append(dict(translation=str(t), midpoint=str(m), corner_det=str(d)))
        try:
            mesh_contract(x, ids)
            record["strict_binary"] = True
        except ValueError as exc:
            record["strict_reason"] = str(exc)
        if design is None:
            if record["strict_binary"]:
                record.update(classification="A", action="keep_original", reason="binary geometry only")
            else:
                record["reason"] = "indeterminate design, strict input refused"
            return record
        q = _exact(quantum)
        if q < 0 or len(design) != len(x) or any(len(row) != 3 for row in design):
            raise ValueError("invalid design dimensions or precision")
        intent = [(_exact(a), _exact(b), _exact(c)) for a, b, c in design]
        record["source_rationals"] = [[str(v) for v in row] for row in intent]
        record["design_sha256"] = sha256(json.dumps(
            [unit, record["source_rationals"], quantum, ids], separators=(",", ":")).encode()).hexdigest()
        if len(set(intent)) != len(intent):
            raise ValueError("coincident design identities")
        deltas = [[received[i][k] - v for k, v in enumerate(row)] for i, row in enumerate(intent)]
        record["received_minus_design"] = [[str(v) for v in row] for row in deltas]
        record["affected_protected"] = [i for i in protected if any(deltas[i])]
        record["max_abs_delta"] = str(max(abs(v) for row in deltas for v in row))
        for i, row in enumerate(intent):
            for k, value in enumerate(row):
                exported = round(value / q) * q if q else value
                if float(exported) != x[i, k]:
                    raise ValueError(f"declared export disagrees at node {i}, axis {k}")
        for cell, row in zip(ids, record["rows"]):
            local = [intent[i] for i in cell]
            t, m, d = _defects(local)
            row.update(design_translation=str(t), design_midpoint=str(m), design_det=str(d))
            if t or m:
                raise ValueError("declared design is non-affine")
            if not np.finfo(float).tiny <= float(d) <= np.finfo(float).max:
                raise ValueError("design orientation or determinant range")
            if Fraction(row["corner_det"]) <= 0:
                raise ValueError("lost corner orientation in input")
            bound = q / 2 + max(Fraction(ulp(float(v))) / 2 for i in cell for v in x[i])
            row["quality"] = _quality(local, bound)
            if not row["quality"]["resolved"]:
                raise ValueError("indeterminate direction under declared uncertainty")
        if record["strict_binary"]:
            record.update(classification="A", action="keep_original", reason="consistent exact affine input")
        elif any(Fraction(row["translation"]) or Fraction(row["midpoint"]) for row in record["rows"]):
            record.update(classification="B", action="reexport_and_review",
                          reason="consistent affine design, binary input refused")
        else:
            record["reason"] = "strict range or quality refusal"
    except (ValueError, OverflowError, TypeError, ZeroDivisionError, np.linalg.LinAlgError) as exc:
        record["reason"] = str(exc)
    return record


def inspect_json_import(
    raw: bytes, *, unit: str, literals_are_design: bool = False,
    design: list[list[str]] | None = None, quantum: str = "0", protected_nodes: tuple[int, ...] = (),
) -> dict[str, Any]:
    """Inspect UTF-8 input without building a model or losing its decimal tokens.

    Decimal spellings can be explicit design data or a transport encoding
    for doubles. Only the caller can distinguish those meanings.
    """
    from solveur.io.json_reader import _reject_duplicate_keys

    if type(literals_are_design) is not bool or not isinstance(raw, bytes):
        raise InputValidationError("WEDGE15_IMPORT: expected bytes and a boolean interpretation.")
    if literals_are_design and (design is not None or quantum != "0"):
        raise InputValidationError("WEDGE15_IMPORT: conflicting source claims.")
    text = raw.decode("utf8")
    payload = json.loads(text, object_pairs_hook=_reject_duplicate_keys)
    tokens = json.loads(text, parse_float=str, parse_int=str, object_pairs_hook=_reject_duplicate_keys)
    if not isinstance(payload, dict) or not isinstance(payload.get("elements"), list) or "nodes" not in payload:
        raise InputValidationError("WEDGE15_IMPORT: expected nodes and elements.")
    units = payload.get("units", {})
    if not isinstance(units, dict) or units.get("length", unit) != unit:
        raise InputValidationError("WEDGE15_IMPORT: inconsistent length unit.")
    cells = []
    for item in payload["elements"]:
        if not isinstance(item, dict) or item.get("type") != "WEDGE15" or "nodes" not in item:
            raise InputValidationError("WEDGE15_IMPORT: expected only canonical prism cells.")
        cells.append(item["nodes"])
    report = inspect_affine_import(
        payload["nodes"], cells, unit=unit, protected_nodes=protected_nodes,
        design=tokens["nodes"] if literals_are_design else design, quantum=quantum,
    )
    report.update(file_sha256=sha256(raw).hexdigest(), coordinate_tokens=tokens["nodes"],
                  literals_are_design=literals_are_design)
    return report
