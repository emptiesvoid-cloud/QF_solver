"""Strict structural reader for qf.experimental.shell/1. No v1 coercion or defaults."""

from __future__ import annotations

from fractions import Fraction
import math
import re
from typing import Any

from .catalog import FORMAT, ExperimentalShellError as Error, Selection, resolve_selection
from .input_geometry import check_geometry
from .model import (
    Address,
    Cell,
    DirectorAtlas,
    Edge,
    NodalForce,
    PlateAction,
    PlateFrame,
    Restraint,
    Section,
    Sector,
    ShellRequest,
    TraceEquation,
    Traction,
    Vector,
)


def _mapping(value: Any, path: str) -> dict:
    if type(value) is not dict or any(type(key) is not str for key in value):
        raise Error("OBJECT", path, "Expected a JSON object with string keys.")
    return value


def _object(value: Any, path: str, *fields: str) -> dict:
    obj = _mapping(value, path)
    for name in fields:
        if name not in obj:
            raise Error("REQUIRED", f"{path}.{name}", "Missing field.")
    for name in obj:
        if name not in fields:
            raise Error("UNKNOWN_FIELD", f"{path}.{name}", "This field is not supported.")
    return obj


def _array(value: Any, path: str, *, size: int | None = None, required: bool = False) -> list:
    if type(value) is not list:
        raise Error("ARRAY", path, "Expected a JSON array.")
    if (size is not None and len(value) != size) or (required and not value):
        raise Error("CARDINALITY", path, f"Expected {size if size is not None else 'one or more'} entries.")
    return value


def _name(value: Any, path: str) -> str:
    if type(value) is not str or not value or value.strip() != value or not value.isprintable():
        raise Error("IDENTIFIER", path, "Expected a non-empty, unpadded identifier.")
    return value


def _number(value: Any, path: str) -> float:
    if type(value) not in (int, float):
        raise Error("NUMBER", path, "Expected a finite JSON number.")
    try:
        converted = float(value)
    except OverflowError as exc:
        raise Error("NUMBER", path, "Outside binary64 range.") from exc
    if not math.isfinite(converted) or (type(value) is int and converted != value):
        raise Error("NUMBER", path, "Non-finite or inexact integer conversion.")
    return converted


def _index(value: Any, size: int, path: str) -> int:
    if type(value) is not int or not 0 <= value < size:
        raise Error("INDEX", path, f"Expected an integer index in [0, {size}).")
    return value


def _vector(value: Any, path: str) -> Vector:
    x, y, z = _array(value, path, size=3)
    return _number(x, path + "[0]"), _number(y, path + "[1]"), _number(z, path + "[2]")


def _edge(value: Any, count: int, path: str) -> Edge:
    a, b = _array(value, path, size=2)
    a, b = _index(a, count, path + "[0]"), _index(b, count, path + "[1]")
    if a >= b:
        raise Error("EDGE", path, "Edge endpoints must be in strictly increasing order.")
    return a, b


def _section(data: Any) -> Section:
    materials = _mapping(data, "$.materials")
    if len(materials) != 1:
        raise Error("SECTION", "$.materials", "One homogeneous section is required.")
    name = _name(next(iter(materials)), "$.materials")
    path = f"$.materials.{name}"
    value = _object(materials[name], path, "type", "E", "nu", "t")
    if value["type"] != "shell_isotropic":
        raise Error("SECTION", path + ".type", "Expected shell_isotropic.")
    e, nu, t = (_number(value[k], f"{path}.{k}") for k in ("E", "nu", "t"))
    if not (e > 0 and t > 0 and -1 < nu < 0.5):
        raise Error("SECTION", path, "Require E > 0, t > 0 and -1 < nu < 0.5.")
    return Section(name, e, nu, t)


def _cells(data: Any, choice: Selection, count: int, section: Section) -> tuple[Cell, ...]:
    cells = []
    fields = ("type", "nodes", "material") if choice.plate else ("type", "nodes", "material", "sector")
    for i, data_cell in enumerate(_array(data, "$.elements", required=True)):
        path = f"$.elements[{i}]"
        cell = _object(data_cell, path, *fields)
        if cell["type"] != choice.formulation:
            raise Error("MIXED_IDENTITY", path + ".type", "Element and root formulations must match exactly.")
        if cell["material"] != section.name:
            raise Error("SECTION", path + ".material", "Unknown section.")
        indices = _array(cell["nodes"], path + ".nodes", size=3 if choice.plate else 4)
        ids = tuple(_index(n, count, f"{path}.nodes[{j}]") for j, n in enumerate(indices))
        if len(set(ids)) != len(ids):
            raise Error("REPEATED_NODE", path + ".nodes", "Cell corners must be distinct.")
        sector = None if choice.plate else _name(cell["sector"], path + ".sector")
        cells.append(Cell(ids, sector))
    return tuple(cells)


def _geometry(data: Any, choice: Selection, count: int) -> PlateFrame | DirectorAtlas:
    path = "$.geometry"
    if choice.plate:
        obj = _object(data, path, "surface", "origin", "axes")
        if obj["surface"] != "plane":
            raise Error("UNDECLARED_SURFACE", path + ".surface", "QF-HCT3 requires one plane.")
        axes = _array(obj["axes"], path + ".axes", size=3)
        x, y, z = (_vector(a, f"{path}.axes[{i}]") for i, a in enumerate(axes))
        return PlateFrame(_vector(obj["origin"], path + ".origin"), (x, y, z))
    obj = _object(data, path, "surface", "positive_face", "sectors", "seams")
    if obj["surface"] not in ("plane", "smooth", "warped"):
        raise Error("UNDECLARED_SURFACE", path + ".surface", "Expected plane, smooth or warped.")
    if obj["positive_face"] != "+d":
        raise Error("FACE", path + ".positive_face", "Declare the positive director face +d.")
    sectors: list[Sector] = []
    names: set[str] = set()
    for i, entry in enumerate(_array(obj["sectors"], path + ".sectors", required=True)):
        sp = f"{path}.sectors[{i}]"
        sector = _object(entry, sp, "id", "source", "directors")
        name = _name(sector["id"], sp + ".id")
        if name in names:
            raise Error("DUPLICATE_ID", sp + ".id", "Repeated sector.")
        names.add(name)
        source = _name(sector["source"], sp + ".source")
        if not re.fullmatch(r"(analytic|cad|table):[A-Za-z0-9._/-]+/v[1-9][0-9]*", source):
            raise Error("MISSING_DIRECTOR", sp + ".source", "Declare a versioned analytic, cad or table source.")
        table: dict[int, Vector] = {}
        for j, item in enumerate(_array(sector["directors"], sp + ".directors", required=True)):
            dp = f"{sp}.directors[{j}]"
            row = _array(item, dp, size=4)
            vertex = _index(row[0], count, dp + "[0]")
            if vertex in table:
                raise Error("DUPLICATE_DIRECTOR", dp, "Duplicate vertex in this sector.")
            table[vertex] = _vector(row[1:], dp)
        sectors.append(Sector(name, source, tuple(table.items())))
    if _array(obj["seams"], path + ".seams"):
        raise Error("UNRESOLVED_FOLD", path + ".seams", "Only one smooth sheet without joints is covered.")
    return DirectorAtlas(obj["surface"], tuple(sectors))


def _restraints(data: Any, choice: Selection, count: int) -> tuple[tuple[Restraint, ...], set[Address]]:
    fixed: set[Address] = set()
    restraints = []
    for i, entry in enumerate(_array(data, "$.fixed_dofs")):
        path = f"$.fixed_dofs[{i}]"
        row = _object(entry, path, "node", "dofs")
        node = _index(row["node"], count, path + ".node")
        dofs = _array(row["dofs"], path + ".dofs", required=True)
        for dof in dofs:
            if dof not in choice.nodal_dofs:
                raise Error("DOF", path + ".dofs", "Unsupported nodal degree of freedom.")
            address = Address(dof, node=node)
            if address in fixed:
                raise Error("DUPLICATE_RESTRAINT", path, "Repeated fixed degree of freedom.")
            fixed.add(address)
        restraints.append(Restraint(node, tuple(dofs)))
    return tuple(restraints), fixed


def _equations(
    data: Any, count: int, choice: Selection, edges: set[Edge], fixed: set[Address]
) -> tuple[TraceEquation, ...]:
    result = []
    left_sides = set()
    for i, entry in enumerate(_array(data, "$.trace_constraints")):
        path = f"$.trace_constraints[{i}]"
        row = _object(entry, path, "terms", "value")
        terms: dict[Address, float] = {}
        for j, item in enumerate(_array(row["terms"], path + ".terms", required=True)):
            tp = f"{path}.terms[{j}]"
            term = _mapping(item, tp)
            if term.get("dof") == "m":
                _object(term, tp, "dof", "edge", "coefficient")
                edge = _edge(term["edge"], count, tp + ".edge")
                if edge not in edges:
                    raise Error("EDGE", tp + ".edge", "No such mesh edge.")
                address = Address("m", edge=edge)
            else:
                _object(term, tp, "dof", "node", "coefficient")
                if term["dof"] not in choice.nodal_dofs:
                    raise Error("DOF", tp + ".dof", "Unknown plate token.")
                address = Address(term["dof"], node=_index(term["node"], count, tp + ".node"))
            if address in fixed or address in terms:
                raise Error("TRACE_CONFLICT", tp, "Repeated address or overlap with a fixed value.")
            coefficient = _number(term["coefficient"], tp + ".coefficient")
            if coefficient == 0:
                raise Error("ZERO_COEFFICIENT", tp + ".coefficient", "A term must be nonzero.")
            terms[address] = coefficient
        # A different order, sign or common scalar is still the same left side.
        # Compare represented coefficients exactly, before any rank computation.
        pivot = min(terms, key=lambda a: (a.dof, a.node, a.edge))
        divisor = Fraction(terms[pivot])
        key = frozenset((a, Fraction(c) / divisor) for a, c in terms.items())
        if key in left_sides:
            raise Error("TRACE_CONFLICT", path, "Repeated trace equation.")
        left_sides.add(key)
        result.append(TraceEquation(tuple(terms.items()), _number(row["value"], path + ".value")))
    return tuple(result)


def _nodal(data: Any, choice: Selection, count: int) -> tuple[NodalForce, ...]:
    forces = []
    for i, entry in enumerate(_array(data, "$.loads")):
        path = f"$.loads[{i}]"
        if choice.plate:
            raise Error("PLATE_LOAD", path, "Use a plate law with all work-conjugate columns.")
        row = _object(entry, path, "node", "dof", "value")
        if row["dof"] not in ("UX", "UY", "UZ"):
            raise Error("LOAD_DOF", path + ".dof", "Only nodal forces are covered.")
        forces.append(
            NodalForce(_index(row["node"], count, path + ".node"), row["dof"], _number(row["value"], path + ".value"))
        )
    return tuple(forces)


def _distributed(data: Any, choice: Selection, count: int) -> tuple[PlateAction | Traction, ...]:
    result: list[PlateAction | Traction] = []
    for i, entry in enumerate(_array(data, "$.distributed_loads")):
        path = f"$.distributed_loads[{i}]"
        row = _mapping(entry, path)
        kind = row.get("type")
        if choice.plate:
            _object(row, path, "type", "support", "coordinate_system", "amplitude", "spans")
            if i or kind not in ("hct_sinusoidal_pressure", "hct_quadratic_patch", "hct_cubic_patch"):
                raise Error("PLATE_LOAD", path, "Only one documented analytic plate law is supported.")
            wave = kind == "hct_sinusoidal_pressure"
            support = "surface" if wave else "surface_and_natural_boundary"
            if row["support"] != support or row["coordinate_system"] != "plate":
                raise Error("PLATE_LOAD", path, "Wrong support or frame.")
            spans = _array(row["spans"], path + ".spans", size=2)
            a, b = (_number(x, path + ".spans") for x in spans)
            amplitude = _number(row["amplitude"], path + ".amplitude")
            if (a, b) != (1.0, 0.8) or amplitude != (-1.0 if wave else 1e-4):
                raise Error("PLATE_LOAD", path, "Unverified span or coefficient.")
            result.append(PlateAction(kind, amplitude, (a, b)))
        else:
            if kind not in ("surface_traction", "edge_traction") or row.get("coordinate_system") != "global":
                raise Error("TRACTION", path, "Expected a global dead surface or edge traction.")
            fields = ("type", "coordinate_system", "element", "value")
            edge = None
            if kind == "surface_traction":
                _object(row, path, *fields, "follower")
                if row["follower"] is not False:
                    raise Error("TRACTION", path + ".follower", "Only dead loads are supported.")
            else:
                _object(row, path, *fields, "edge")
                edge = _index(row["edge"], 4, path + ".edge")
            result.append(
                Traction(_index(row["element"], count, path + ".element"), edge, _vector(row["value"], path + ".value"))
            )
    return tuple(result)


def parse_document(data: Any) -> ShellRequest:
    """Consume only JSON types. No historical defaults, expression evaluation or adjacent files."""
    doc = _mapping(data, "$")
    if doc.get("format") != FORMAT:
        raise Error("FORMAT", "$.format", f"Expected {FORMAT}.")
    choice = resolve_selection(doc)
    specific = "trace_constraints" if choice.plate else "stabilization"
    _object(
        doc,
        "$",
        "format",
        "formulation",
        "units",
        "analysis",
        "nodes",
        "elements",
        "materials",
        "geometry",
        "fixed_dofs",
        "loads",
        "distributed_loads",
        specific,
    )
    units = _object(doc["units"], "$.units", "system")
    if units["system"] != "SI":
        raise Error("UNITS", "$.units.system", "SI is required.")
    analysis = _object(doc["analysis"], "$.analysis", "type", "method", "parameters")
    if analysis["type"] != "linear_static" or analysis["method"] != "direct":
        raise Error("ANALYSIS", "$.analysis", "Only explicit linear_static/direct is a structural target.")
    parameters = _mapping(analysis["parameters"], "$.analysis.parameters")
    order = None
    for key, value in parameters.items():
        path = f"$.analysis.parameters.{key}"
        if not choice.plate or key != "hct3_free_order":
            raise Error("UNKNOWN_FIELD", path, "This field is not supported.")
        if type(value) is not str or value != "geometric_reverse_v1":
            raise Error("ORDER", path, "Expected the supported HCT3 ordering strategy.")
        order = value
    nodes = tuple(_vector(v, f"$.nodes[{i}]") for i, v in enumerate(_array(doc["nodes"], "$.nodes", required=True)))
    section = _section(doc["materials"])
    cells = _cells(doc["elements"], choice, len(nodes), section)
    geometry = _geometry(doc["geometry"], choice, len(nodes))
    edges = check_geometry(nodes, cells, geometry)
    restraints, fixed = _restraints(doc["fixed_dofs"], choice, len(nodes))
    traces = _equations(doc["trace_constraints"], len(nodes), choice, edges, fixed) if choice.plate else ()
    return ShellRequest(
        choice,
        nodes,
        cells,
        section,
        geometry,
        restraints,
        _nodal(doc["loads"], choice, len(nodes)),
        _distributed(doc["distributed_loads"], choice, len(cells)),
        traces,
        order,
    )
