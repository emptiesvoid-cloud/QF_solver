"""Spatial and field evidence for the two native TET4 benchmark importers."""
from __future__ import annotations

import hashlib
import math
from xml.etree import ElementTree as ET

import numpy as np

from solveur.core.evidence_status import STATUS_FIELDS
from solveur.verification.vnv_schema import _read_object


def _require(ok, reason):
    if not ok:
        raise ValueError(reason)


def _number(x):
    _require(type(x) in (float, int) and math.isfinite(x), "non-numeric or non-finite value")
    return float(x)


def _indices(row, n):
    _require(len(row) == len(set(row)) == 4 and
             all(type(j) is int and 0 <= j < n for j in row), "invalid TET4 indices")
    return tuple(row)


def _same(x, y):
    # The native VTU writer uses 12 significant digits. No coordinate search radius.
    return y == x or y == float(format(x, ".12g"))


def _one(parent, path):
    items = parent.findall(path)
    _require(len(items) == 1, f"missing or repeated {path}")
    return items[0]


def _array(node, count, components=1, *, real=False):
    types = ("Float64",) if real else ("Int32", "Int64", "UInt8", "UInt32", "UInt64")
    _require(node.get("format") == "ascii" and node.get("type") in types and
             node.get("NumberOfComponents", "1") == str(components) and not len(node),
             "unsupported VTU array")
    words = (node.text or "").split()
    _require(len(words) == count * components, "incomplete VTU array")
    values = list(map(float if real else int, words))
    if real:
        _require(all(map(math.isfinite, values)), "non-finite field")
    return values


def _index(nodes):
    # A packed or a full-precision coordinate must identify a unique source point.
    table = {}
    for i, point in enumerate(nodes):
        _require(len(point) == 3, "point dimension")
        key = tuple(float(format(_number(v), ".12g")) for v in point)
        _require(key not in table, "ambiguous point identity at writer precision")
        table[key] = i
    return table


def _match(nodes, cells, points, tets, *, digits=12):
    n = len(nodes)
    _require(len(points) == n and len(tets) == len(cells), "mesh counts disagree")
    table = _index(nodes)
    ids = []
    for p in points:
        key = tuple(float(format(x, ".12g")) for x in p)
        _require(key in table and all(
            x == y or float(format(x, f".{digits}g")) == y
            for x, y in zip(nodes[table[key]], p, strict=True)
        ),
                 "point coordinates disagree")
        ids.append(table[key])
    _require(len(set(ids)) == n, "duplicate point")
    lookup = {frozenset(c): i for i, c in enumerate(cells)}
    _require(len(lookup) == len(cells), "duplicate element")
    eids = []
    for tet in tets:
        mapped = [ids[j] for j in _indices(tet, n)]
        cell_key = frozenset(mapped)
        _require(cell_key in lookup, "connectivity differs")
        k = lookup[cell_key]
        perm = [cells[k].index(j) for j in mapped]
        _require(sum(a > b for i, a in enumerate(perm) for b in perm[i+1:]) % 2 == 0,
                 "reversed tetrahedron")
        eids.append(k)
    _require(len(set(eids)) == len(cells), "repeated cell")
    return ids, eids


def _gmsh41(a, b, nodes, cells):
    # Native benchmark generator: ASCII MSH 4.1, non-parametric nodes.
    # Do not initialize a Gmsh session when reading an archived study.
    def header(rows):
        blocks, count, low, high = map(int, rows[0].split())
        _require(0 < blocks <= len(rows) and 0 < count <= len(rows) and 0 < low <= high, "Gmsh section bounds")
        return blocks, count, low, high

    nb, n, lo, hi = header(a)
    _require(n == len(nodes), "Gmsh point count")
    labels: dict[int, int] = {}
    points: list[tuple[float, ...]] = []
    tets, seen = [], set()
    k = 1
    for _ in range(nb):
        dim, entity, parametric, size = map(int, a[k].split())
        k += 1
        _require(dim in range(4) and entity > 0 and not parametric and 0 <= size <= n,
                 "Gmsh node block")
        for j in range(size):
            tag = int(a[k+j])
            _require(tag > 0 and tag not in labels, "duplicate Gmsh node")
            labels[tag] = len(labels)
        k += size
        for j in range(size):
            x, y, z = map(float, a[k+j].split())
            points.append((x, y, z))
        k += size
    _require(k == len(a) and (len(labels), min(labels), max(labels)) == (n, lo, hi), "Gmsh node tags")
    nb, m, lo, hi = header(b)
    k = 1
    for _ in range(nb):
        dim, entity, kind, size = map(int, b[k].split())
        k += 1
        _require({15: 0, 1: 1, 2: 2, 4: 3}.get(kind) == dim and entity > 0 and 0 <= size <= m,
                 "unsupported Gmsh cell block")
        for j in range(size):
            tag, *vertices = map(int, b[k+j].split())
            _require(tag > 0 and tag not in seen and len(set(vertices)) == len(vertices) == dim+1,
                     "Gmsh cell tags")
            seen.add(tag)
            indices = [labels[t] for t in vertices]
            if kind == 4:
                tets.append(indices)
        k += size
    _require(k == len(b) and (len(seen), min(seen), max(seen)) == (m, lo, hi), "Gmsh element tags")
    _match(nodes, cells, points, tets, digits=16)


def _gmsh(raw, nodes, cells):
    # ASCII Gmsh 2.2 and the native 4.1 writer. Tags need not be consecutive.
    lines = raw.decode().splitlines()
    def block(tag):
        _require(lines.count("$" + tag) == lines.count("$End" + tag) == 1, "mesh section")
        return lines[lines.index("$" + tag)+1:lines.index("$End" + tag)]
    if block("MeshFormat") == ["4.1 0 8"]:
        return _gmsh41(block("Nodes"), block("Elements"), nodes, cells)
    _require(block("MeshFormat") == ["2.2 0 8"], "unsupported Gmsh encoding")
    a, b = block("Nodes"), block("Elements")
    _require(int(a[0]) == len(a)-1 and int(b[0]) == len(b)-1, "Gmsh counts")
    labels: dict[int, int] = {}
    points: list[tuple[float, ...]] = []
    elements, seen = [], set()
    for line in a[1:]:
        label, x, y, z = line.split()
        tag = int(label)
        _require(tag > 0 and tag not in labels, "duplicate Gmsh node")
        labels[tag] = len(points)
        points.append(tuple(map(float, (x, y, z))))
    for line in b[1:]:
        tag, kind, ntags, *rest = map(int, line.split())
        _require(tag > 0 and tag not in seen and ntags >= 0, "Gmsh element identity")
        seen.add(tag)
        _require(kind in (1, 2, 4, 15), "non-TET4 volume or unknown cell")
        if kind == 4:
            elements.append([labels[k] for k in rest[ntags:]])
    _match(nodes, cells, points, elements)


def _field(raw, nodes, cells):
    n, m = len(nodes), len(cells)
    doc = ET.fromstring(raw)
    _require(doc.tag == "VTKFile" and doc.get("type") == "UnstructuredGrid", "VTU type")
    piece = _one(_one(doc, "UnstructuredGrid"), "Piece")
    _require(int(piece.attrib["NumberOfPoints"]) == n and int(piece.attrib["NumberOfCells"]) == m,
             "model and VTU counts disagree")
    coordinates = _one(_one(piece, "Points"), "DataArray")
    _require(coordinates.get("Unit", "m") == coordinates.get("unit", "m") == "m", "VTU point unit")
    xyz = _array(coordinates, n, 3, real=True)
    conn = _one(piece, "Cells")
    def ints(name, count):
        return _array(_one(conn, f"DataArray[@Name='{name}']"), count)
    _require(ints("types", m) == [10]*m and ints("offsets", m) == list(range(4, 4*m+1, 4)),
             "VTU cell type or offsets")
    data = ints("connectivity", 4*m)
    ids, eids = _match(nodes, cells, [xyz[i:i+3] for i in range(0, 3*n, 3)],
                        [data[i:i+4] for i in range(0, 4*m, 4)])
    for path, kind, order in (("PointData", "node", ids), ("CellData", "element", eids)):
        _require(len(piece.findall(path)) <= 1, "duplicate attribute block")
        for a in piece.findall(path + "/DataArray"):
            key = a.get("Name", "").lower().replace("_", "")
            if key in {kind+"id", kind+"ids", "globalids", "pointid", "cellid", "globalnodeid", "globalelementid"}:
                _require(_array(a, len(order)) == order, "conflicting VTU identifiers")
    u = _one(_one(piece, "PointData"), "DataArray[@Name='Displacement']")
    _require(u.get("Unit", "m") == u.get("unit", "m") == "m", "VTU displacement unit")
    values = _array(u, n, 3, real=True)
    vectors = np.empty((n, 3))
    vectors[ids] = np.asarray(values).reshape(n, 3)
    return vectors


def _verify(qf, digests, torsion):
    def binary(role):
        raw = qf.artifacts[role].read_bytes()
        _require(hashlib.sha256(raw).hexdigest() == digests[role], "artifact changed")
        return raw

    def record(role):
        obj, digest = _read_object(qf.artifacts[role], role)
        _require(digest == digests[role], "changed source JSON")
        _require(obj.get("units_system", "SI") == "SI" and obj.get("length_unit", "m") == "m",
                 "incompatible units")
        units = obj.get("units", {})
        _require(units == "SI" or (isinstance(units, dict) and
                 all(units.get(k, "m") == "m" for k in ("length", "displacement", "coordinates"))),
                 "source length or displacement unit")
        _require(obj.get("run_id", qf.producer["run_id"]) == qf.producer["run_id"], "source run")
        return obj

    model = record("source_model")
    nodes, elems = model["nodes"], model["elements"]
    n, m = len(nodes), len(elems)
    _require(isinstance(nodes, list) and isinstance(elems, list) and n >= 4 and m > 0, "empty mesh")
    _require(qf.units_system == "SI" and (qf.mesh["nodes"], qf.mesh["elements"], qf.mesh["dofs"])
             == (n, m, 3*n), "normalized counts or units disagree")
    for key, count in (("node_ids", n), ("element_ids", m)):
        if key in model:
            _require(model[key] == list(range(count)) and all(type(v) is int for v in model[key]), key)
    cells = []
    for i, elem in enumerate(elems):
        _require(elem["type"] == "TET4" and all(type(elem.get(k, i)) is int and elem.get(k, i) == i
                 for k in ("id", "element_id")), "element identity")
        cells.append(_indices(elem["nodes"], n))
    _index(nodes)
    vectors = _field(binary("deformation_vtu"), nodes, cells)
    if "source_mesh" in digests and digests["source_mesh"] != digests["source_model"]:
        _gmsh(binary("source_mesh"), nodes, cells)
    elif torsion:
        raise ValueError("torsion mesh unavailable")
    if "source_summary" in digests:
        summary = record("source_summary")
        bench = "BM-SOL-TET4-TORSION-001" if torsion else "BM-SOL-CANTILEVER-001"
        _require(summary["benchmark"]["identifier"] == bench, "summary family")
        rows = summary["metrics"]["torsion_h_convergence" if torsion else "tet4_h_convergence"]
        labels = [r["level"] for r in rows]
        _require(all(type(i) is int and i > 0 for i in labels) and len(set(labels)) == len(labels),
                 "ambiguous benchmark levels")
        label = "h" if torsion else "tet4_h"
        matches = [r for r in rows if f"{bench}/{label}{r['level']}.json" == qf.diagnostics["source_result_path"]]
        _require(len(matches) == 1, "summary and result path")
        row = matches[0]
        for key, count in (("node_count", n), ("element_count", m)):
            _require(type(row.get(key, count)) is int and row.get(key, count) == count, "summary counts")
        _require(_number(row["mesh_size"]) == qf.mesh["characteristic_size"], "summary refinement")
        _require(_number(row["twist_angle" if torsion else "tip_uz"]) ==
                 qf.quantities["end_twist" if torsion else "tip_uz"].value, "summary quantity")
    source = record("source_result")
    for block in (source, source.get("diagnostics", {})):
        _require(isinstance(block, dict), "source diagnostics")
        for key in STATUS_FIELDS:
            if key in block:
                _require(block[key] in ("ok", "OK", "SUCCESS", "PASS"), "unsuccessful source")
    for key, role in (("source_model_sha256", "source_model"), ("source_vtu_sha256", "deformation_vtu"),
                      ("source_mesh_sha256", "source_mesh")):
        if key in source:
            _require(role in digests and source[key] == digests[role], "source identity differs")
    for key, count in (("ndof", 3*n), ("node_count", n), ("element_count", m)):
        _require(type(source.get(key, count)) is int and source.get(key, count) == count, key)
    if "displacements" in source:
        rows = source["displacements"]
        _require(len(rows) == n, "missing nodal result")
        seen = set()
        for row in rows:
            i = row["node"]
            _require(type(i) is int and 0 <= i < n and i not in seen and all(
                     type(row.get(k, i)) is int and row.get(k, i) == i for k in ("node_id", "id")),
                     "nodal identifier")
            seen.add(i)
            for k, label in enumerate(("UX", "UY", "UZ")):
                x = _number(row["dofs"][label])
                _require(_same(x, vectors[i, k]), "JSON/VTU displacement mismatch")
                vectors[i, k] = x
    else:
        _require("status" in source, "missing source result")
    xyz = np.asarray(nodes, dtype=float)
    x = xyz[:, 0]
    stations, counts = np.unique(x, return_counts=True)
    if len(stations) >= 2 and np.all(counts == counts[0]) and counts[0] >= 3:
        # Structured witness: independently observable uniform axial step.
        h = (stations[-1] - stations[0]) / (len(stations)-1)
        declared = qf.mesh["characteristic_size"]
        uniform = (np.allclose(np.diff(stations), h, rtol=32*np.finfo(float).eps, atol=0)
                   and math.isclose(h, declared, rel_tol=32*np.finfo(float).eps))
        # Subtraction of a large origin can destroy small station differences.
        # Require exact forward reconstruction and a resolved local step.
        generated = (max(math.ulp(v) for v in stations) < declared*math.sqrt(np.finfo(float).eps)
                     and all(xi == stations[0] + i*declared for i, xi in enumerate(stations)))
        _require(uniform or generated, "axial step does not match refinement")
    else:
        raise ValueError("unverified nominal generator size on non-layered mesh")
    end = np.isclose(x, x.max())
    value: np.floating
    if torsion:
        y, z = xyz[end, 1], xyz[end, 2]
        uy, uz = vectors[end, 1], vectors[end, 2]
        quantity, unit = "end_twist", "rad"
        numerator: np.float64 = np.sum(y*uz-z*uy)
        denominator: np.float64 = np.sum(y*y+z*z)
        value = numerator / denominator
    else:
        quantity, unit = "tip_uz", "m"
        value = np.mean(vectors[end, 2])
    q = qf.quantities[quantity]
    # For a status-only primary, a pure end rotation can be checked in
    # the forward direction without relaxing the scalar comparison.
    reproduced = (torsion and "displacements" not in source
                  and all(_same(-q.value*zi, vi) and _same(q.value*yi, wi)
                          for yi, zi, vi, wi in zip(y, z, uy, uz, strict=True)))
    _require(q.unit == unit and math.isfinite(value) and (_same(value, q.value) or reproduced),
             "extracted quantity")


def binding_issue(qf, digests, torsion):
    try:
        _verify(qf, digests, torsion)
    except (ValueError, KeyError, TypeError, AttributeError, IndexError, ArithmeticError, ET.ParseError) as exc:
        return f"unresolved model/field evidence ({exc})"
    return None
