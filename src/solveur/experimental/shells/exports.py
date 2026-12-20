"""A bounded JSON representation of direct recovery observations."""

from __future__ import annotations

from dataclasses import asdict
import csv
import io
import json
import math
import xml.etree.ElementTree as ET

import numpy as np

from .model_io import _canonical
from .recovery_archive import ArchivedState


def recovery_json(state: ArchivedState, fields, store):
    """Serialize direct fields, including frames, masks and the source chain.

    This format does not certify the underlying values or create nodal averages.
    """
    if _canonical(asdict(store.scope)) != _canonical(state.scope):
        raise ValueError("Mixed recovery scope")
    rows = []
    # Consecutive fields often share a frame; keep only the most recent one.
    last_frame_ref = None
    last_frame = None
    for field in fields:
        if field.scope != store.scope:
            raise ValueError("Mixed field scope")
        row = asdict(field)
        if field.site.frame != last_frame_ref:
            last_frame_ref = field.site.frame
            last_frame = store.json(last_frame_ref)
        row["frame_record"] = last_frame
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
        # A low-level inspection has no model or external authority to validate a PASS.
        "purpose": "DIAGNOSTIC_ONLY",
        "validated": False,
        "source_decision": state.result["decision"],
        "decision": "NOT_RUN" if state.result["decision"] == "PASS" else state.result["decision"],
        "warnings": state.result["warnings"],
        "fields": rows,
    }
    return json.dumps(doc, ensure_ascii=False, allow_nan=False, sort_keys=True, separators=(",", ":")).encode("utf-8")


def _vtu(points, cells, point_arrays):
    root = ET.Element("VTKFile", type="UnstructuredGrid", version="0.1", byte_order="LittleEndian")
    grid = ET.SubElement(root, "UnstructuredGrid")
    piece = ET.SubElement(grid, "Piece", NumberOfPoints=str(len(points)), NumberOfCells=str(len(cells)))
    pdata = ET.SubElement(piece, "PointData")
    for name, vtk_type, values in point_arrays:
        item = ET.SubElement(pdata, "DataArray", type=vtk_type, Name=name, NumberOfComponents="1", format="ascii")
        item.text = " ".join(str(v) for v in values)
    pts = ET.SubElement(piece, "Points")
    arr = ET.SubElement(pts, "DataArray", type="Float64", NumberOfComponents="3", format="ascii")
    arr.text = " ".join(repr(float(v)) for point in points for v in point)
    table = ET.SubElement(piece, "Cells")
    conn, offsets, types = [], [], []
    for cell, kind in cells:
        conn.extend(cell)
        offsets.append(len(conn))
        types.append(kind)
    for name, typ, values in (("connectivity", "Int64", conn), ("offsets", "Int64", offsets),
                              ("types", "UInt8", types)):
        item = ET.SubElement(table, "DataArray", type=typ, Name=name, format="ascii")
        item.text = " ".join(map(str, values))
    return ET.tostring(root, encoding="utf-8", xml_declaration=True)


def native_export_bundle(recovered, *, campaign_registry=None, attestation_id=None):
    """Export JSON, CSV and two linked VTUs without recalculation or smoothing.

    ``mesh.vtu`` represents the original mesh. ``samples.vtu`` uses one vertex
    per scalar field component, with field_id/component/present arrays linked
    to the CSV and JSON records. Missing values use a zero fill only behind a
    zero presence mask and an explicit CSV/JSON reason; the fill is not a value.
    HCT edge and slope DOFs are retained as DOFs in JSON, never
    labelled as physical translations. CSV missing values are empty.
    """
    from .recovery import RecoveredNativeRun

    if not isinstance(recovered, RecoveredNativeRun):
        raise TypeError("A RecoveredNativeRun is required")
    run = recovered.source
    from .public_results import _accepted_run
    assembly = _accepted_run(run, campaign_registry=campaign_registry, attestation_id=attestation_id)
    req = assembly.model.request
    recovered.verify_fields()
    original = assembly.store
    source_u = original.values(run.result.system.lifted_solution)
    records, samples, values, field_ids, components, masks = [], [], [], [], [], []
    csvbuf = io.StringIO(newline="")
    columns = ("field_id", "component", "name", "parent", "kind", "site_index", "face", "sector", "x_m", "y_m",
               "z_m", "unit", "value_frame", "site_frame_sha256", "diagnostic", "present", "value",
               "unavailable_reason")
    writer = csv.DictWriter(csvbuf, fieldnames=columns, lineterminator="\n")
    writer.writeheader()
    # Consecutive fields often share a frame; keep only the most recent one.
    last_frame_ref = None
    last_frame = None
    for number, field in enumerate(recovered.result.fields):
        site = field.site
        if site.frame != last_frame_ref:
            last_frame_ref = site.frame
            last_frame = recovered.store.json(last_frame_ref)
        raw = None if field.value is None else recovered.store.values(field.value)
        vals = [None] if raw is None else np.asarray(raw).reshape(-1).tolist()
        record = {"field_id": number, "field": asdict(field), "frame": last_frame,
                  "present": raw is not None, "values": None if raw is None else raw.tolist()}
        records.append(record)
        for component, value in enumerate(vals):
            if value is not None and not math.isfinite(value):
                raise ValueError("Nonfinite field")
            writer.writerow(dict(field_id=number, component=component, name=field.name, parent=site.parent,
                                 kind=site.kind, site_index=site.index, face=site.face or "", sector=site.sector or "",
                                 x_m=repr(site.position[0]), y_m=repr(site.position[1]), z_m=repr(site.position[2]),
                                 unit=field.value.unit if field.value else "",
                                 value_frame=field.value.frame if field.value else "",
                                 site_frame_sha256=site.frame.sha256,
                                 diagnostic=int(field.diagnostic), present=int(value is not None),
                                 value=repr(value) if value is not None else "",
                                 unavailable_reason=field.unavailable_reason or ""))
            samples.append(site.position)
            values.append(repr(value) if value is not None else "0.0")
            field_ids.append(number)
            components.append(component)
            masks.append(int(value is not None))
    reactions = [{"address": asdict(item.address), "origin_m": item.origin, "value_ref": asdict(item.value),
                  "values": original.values(item.value).tolist()} for item in run.result.reactions]
    by_node = [dict() for _ in req.nodes]
    for address, value in zip(assembly.plan.addresses, source_u, strict=True):
        if address.node is not None:
            by_node[address.node][address.dof] = float(value)
    nodal = []
    for node, dofs in enumerate(by_node):
        if req.selection.plate:
            axes = np.asarray(req.geometry.axes)
            translation = np.asarray([dofs["UX"], dofs["UY"], dofs["w"]]) @ axes
            vx, vy = dofs["gx"] - dofs["px"], dofs["gy"] - dofs["py"]
            rotation = np.asarray([-vy, vx, dofs["RZ"]]) @ axes
            slopes = [dofs["px"], dofs["py"]]
        else:
            translation = [dofs[k] for k in ("UX", "UY", "UZ")]
            rotation = [dofs[k] for k in ("RX", "RY", "RZ")]
            slopes = None
        nodal.append({"node": node, "translation_global_m": np.asarray(translation).tolist(),
                      "rotation_global_rad": np.asarray(rotation).tolist(), "hct3_slopes_plate": slopes})
    checks = []
    for check in run.result.checks:
        item = asdict(check)
        for key in ("lower", "upper", "limit"):
            if item[key] is not None:
                item[key] = str(item[key])
        checks.append(item)
    averages = {} if req.selection.plate else {mode: recovered.nodal_averages(
        mode, campaign_registry=campaign_registry, attestation_id=attestation_id) for mode in ("center", "corner")}
    average_csv = io.StringIO(newline="")
    aw = csv.DictWriter(average_csv, fieldnames=("node", "mode", "status", "present", "parents", "locations",
                                                "axes", "values"), lineterminator="\n")
    aw.writeheader()
    for mode, group in averages.items():
        for row in group:
            aw.writerow({"node": row["node"], "mode": mode, "status": json.dumps(row["status"]),
                         "present": int(row["values"] is not None), "parents": json.dumps(row["parents"]),
                         "locations": json.dumps(row["locations"]), "axes": json.dumps(row.get("axes")),
                         "values": json.dumps(row["values"]) if row["values"] is not None else ""})
    energy = [{"parent": parent, "mechanisms_J": dict(mechanisms), "total_J": total,
               "method": "one half signed element matrix work; includes stabilization"}
              for parent, mechanisms, total in run.element_energies(
                  campaign_registry=campaign_registry, attestation_id=attestation_id)]
    doc = {"format": "qf.experimental.shell.native-recovery/1", "scope": asdict(original.scope),
           "source_result": asdict(run.seal), "source_lifted": asdict(run.result.system.lifted_solution),
           "recovery_digest": recovered.digest, "decision": run.decision, "warnings": run.result.warnings,
           "model": assembly.model.to_dict(), "addresses": [asdict(x) for x in assembly.plan.addresses],
           "lifted_dofs": source_u.tolist(), "nodal_kinematics": nodal, "reactions": reactions, "fields": records,
           "checks": checks, "qualification": "NONE",
           "component_conventions": {"membrane_strain": ["xx", "yy", "engineering_xy"],
                                     "curvature": ["xx", "yy", "engineering_xy"],
                                     "shear_strain": ["x", "y"], "membrane_force": ["xx", "yy", "xy"],
                                     "bending_moment": ["xx", "yy", "xy"], "shear_force": ["x", "y"],
                                     "face_stress": ["xx", "yy", "xy"], "U": ["x", "y"],
                                     "p": ["x", "y"], "g": ["x", "y"], "v": ["x", "y"],
                                     "RX_RY": ["RX", "RY"], "eps": ["xx", "yy", "engineering_xy"],
                                     "chi": ["xx", "yy", "engineering_xy"], "N": ["xx", "yy", "xy"],
                                     "M": ["xx", "yy", "xy"], "Q": ["x", "y"]},
           "unavailable": ([{"field": "face_stress", "reason": "HCT3 face recovery not implemented"}]
                           if req.selection.plate else []),
           "nodal_averages": averages,
           "element_energies": energy,
           "sampling": "direct by parent and site; no averaging or extrapolation",
           "vtu_sample_link": "field_id and component identify a scalar CSV/JSON value; present is the mask; "
                              "a value with present=0 is fill only, never a recovered zero"}
    nodes = req.nodes
    cells = [(element.nodes, 5 if len(element.nodes) == 3 else 9) for element in req.elements]
    node_arrays = [("node_id", "Int64", list(range(len(nodes))))]
    for mode, group in averages.items():
        node_arrays.append((mode + "_available", "UInt8", [int(row["values"] is not None) for row in group]))
    mesh = _vtu(nodes, cells, node_arrays)
    sample_cells = [((i,), 1) for i in range(len(samples))]
    point_arrays = [("field_id", "Int64", field_ids), ("component", "Int64", components),
                    ("present", "UInt8", masks), ("value", "Float64", values)]
    return {"recovery.json": json.dumps(doc, sort_keys=True, ensure_ascii=False, allow_nan=False,
                                        separators=(",", ":")).encode("utf-8"),
            "fields.csv": csvbuf.getvalue().encode("utf-8"), "nodal_averages.csv": average_csv.getvalue().encode("utf-8"),
            "mesh.vtu": mesh,
            "samples.vtu": _vtu(samples, sample_cells, point_arrays)}
