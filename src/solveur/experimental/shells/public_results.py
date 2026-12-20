"""Bounded public HCT3 recovery and linked export, without another solve."""
from __future__ import annotations

import csv
import hashlib
import json
import math
from pathlib import Path
import xml.etree.ElementTree as ET

from .catalog import ExperimentalShellError, require_release_family
from .model_io import experimental_model_from_dict, verified_document


def _accepted_run(run, *, campaign_registry=None, attestation_id=None):
    from .results import NativeRun

    if type(run) is not NativeRun:
        raise ExperimentalShellError("NATIVE_RESULT_TYPE", "$.result", "A native run is required.", stage="recovery")
    run.verify()
    if run.decision != "PASS":
        raise ExperimentalShellError("NUMERICAL_GUARD_REFUSED", "$.result", "The native decision is adverse.", stage="recovery")
    assembly = run.solution.reduction.assembly
    verified_document(assembly.model)
    require_release_family(assembly.model.request.selection, "recovery")
    if not assembly.model.request.selection.plate:
        if campaign_registry is None:
            raise ExperimentalShellError("INDEPENDENT_ATTESTATION_REQUIRED", "$.result", "An approved campaign registry is required.", stage="recovery")
        from .campaign_authority import load_campaign_authority
        from .model_io import _canonical
        authority = load_campaign_authority(assembly.model, campaign_registry, attestation_id)
        refs = {ref.role: ref for ref in assembly.store.inventory()}
        if (authority.approved.scope != assembly.plan.scope or "director_source" not in refs
                or assembly.store.bytes(refs["director_source"]) != authority.approved.source_record):
            raise ExperimentalShellError("CAMPAIGN_ATTESTATION_REFUSED", "$.result", "Wrong director source.", stage="recovery")
        references = [ref for ref in assembly.store.inventory() if ref.role == "authority"]
        if len(references) != 1 or _canonical(assembly.store.json(references[0])) != _canonical(authority.verify(assembly.model)):
            raise ExperimentalShellError("CAMPAIGN_ATTESTATION_REFUSED", "$.result", "Result authority does not match the approved registry.", stage="recovery")
    elif campaign_registry is not None or attestation_id is not None:
        raise ExperimentalShellError("AUTHORITY_NOT_APPLICABLE", "$.authority", "Campaign authority is MITC4D only.", stage="recovery")
    return assembly


def recover_experimental_shell(result, *, mode, parents=None, campaign_registry=None, attestation_id=None):
    """Recover center or corner traces for explicit parents from one sealed HCT3 run.

    ``parents=None`` means all parents. HCT3's three one-sided center traces
    and all incident corner traces remain distinct; no averaging is performed.
    """
    assembly = _accepted_run(result, campaign_registry=campaign_registry, attestation_id=attestation_id)
    if mode not in ("ELEMENT_CENTER", "ELEMENT_CORNER"):
        raise ExperimentalShellError("RECOVERY_MODE", "$.mode", "Select ELEMENT_CENTER or ELEMENT_CORNER.", stage="recovery")
    cells = assembly.plan.cells
    if parents is not None and type(parents) not in (tuple, list):
        raise ExperimentalShellError("RECOVERY_PARENTS", "$.parents", "Specify a list or tuple of indices.", stage="recovery")
    selected = tuple(range(len(cells))) if parents is None else tuple(parents)
    if (not selected or any(type(p) is not int or p < 0 or p >= len(cells) for p in selected)
            or len(set(selected)) != len(selected)):
        raise ExperimentalShellError("RECOVERY_PARENTS", "$.parents", "Specify unique valid parent indices.", stage="recovery")
    sites = [(parent, i) for parent in selected for i, site in enumerate(cells[parent].sites) if site.kind == mode]
    if not sites:
        raise ExperimentalShellError("RECOVERY_MODE", "$.mode", "No matching sealed sites.", stage="recovery")
    if assembly.model.request.selection.plate:
        return result.recover(sites)
    return result.recover(sites, campaign_registry=campaign_registry, attestation_id=attestation_id)


def save_experimental_result(result, path, *, format, campaign_registry=None, attestation_id=None):
    """Write a new directory of linked JSON, CSV or VTU files and read it back.

    Each format includes recovery JSON and a provenance manifest. CSV includes
    the field tables; VTU includes both linked grids and both field tables.
    Existing paths are never overwritten.
    """
    from .exports import native_export_bundle
    from .recovery import RecoveredNativeRun

    if type(result) is not RecoveredNativeRun:
        raise ExperimentalShellError("NATIVE_RESULT_TYPE", "$.result", "Recover a native run first.", stage="export")
    run = result.source
    assembly = _accepted_run(run, campaign_registry=campaign_registry, attestation_id=attestation_id)
    if format not in ("json", "csv", "vtu"):
        raise ExperimentalShellError("EXPORT_FORMAT", "$.format", "Select json, csv or vtu.", stage="export")
    outputs = {"recovery.json"}
    if format in ("csv", "vtu"):
        outputs.update(("fields.csv", "nodal_averages.csv"))
    if format == "vtu":
        outputs.update(("mesh.vtu", "samples.vtu"))
    bundle = (native_export_bundle(result) if assembly.model.request.selection.plate else
              native_export_bundle(result, campaign_registry=campaign_registry, attestation_id=attestation_id))
    model = assembly.model
    refs = [ref for ref in assembly.store.inventory() if ref.role == "original"]
    if model.source_sha256 is None:
        if refs:
            raise ExperimentalShellError("INTEGRITY", "$.result", "Memory input has unexpected source bytes.", stage="export")
    elif len(refs) != 1 or assembly.store.bytes(refs[0]) != model.source_bytes:
        raise ExperimentalShellError("INTEGRITY", "$.result", "Original source bytes are not bound to assembly.", stage="export")
    manifest = {"format": "qf.experimental.shell.public-export/1", "requested_format": format,
                "resolved_id": model.resolved_id.value, "semantic_sha256": model.semantic_sha256,
                "source_sha256": model.source_sha256, "source_kind": "memory" if model.source_sha256 is None else "file",
                "result_sha256": run.seal.sha256, "decision": run.decision, "qualification": "NONE",
                "files": {name: hashlib.sha256(bundle[name]).hexdigest() for name in sorted(outputs)}}
    if not model.request.selection.plate:
        from .campaign_authority import APPROVED_REGISTRIES
        registry_sha = hashlib.sha256(Path(campaign_registry).read_bytes()).hexdigest()
        approval = APPROVED_REGISTRIES.get(registry_sha)
        expected_campaign = {"campaign": "M2-J", "issuer": "M2-I1-BIS-D",
                             "registry_sha256": registry_sha, "attestation_id": attestation_id,
                             "owner_approval": approval}
        references = [ref for ref in assembly.store.inventory() if ref.role == "authority"]
        if (not approval or len(references) != 1
                or assembly.store.json(references[0]).get("campaign_authority") != expected_campaign):
            raise ExperimentalShellError("CAMPAIGN_ATTESTATION_REFUSED", "$.authority", "Registry changed before export.", stage="export")
        manifest["campaign_authority"] = expected_campaign
    destination = Path(path)
    try:
        destination.mkdir()
        for name in sorted(outputs):
            with (destination / name).open("xb") as stream:
                stream.write(bundle[name])
        with (destination / "provenance.json").open("x", encoding="utf-8", newline="\n") as stream:
            json.dump(manifest, stream, sort_keys=True, ensure_ascii=False, allow_nan=False, indent=2)
            stream.write("\n")
        _readback(destination, manifest, model)
    except OSError as exc:
        raise ExperimentalShellError("WRITE", "$", str(exc), stage="export") from exc
    return manifest


def _readback(path, manifest, model):
    """Independently reopen the output, including linked CSV/VTU identities."""
    with (path / "provenance.json").open(encoding="utf-8") as stream:
        if json.load(stream) != manifest:
            raise ExperimentalShellError("EXPORT_READBACK", "$", "Provenance manifest differs.", stage="export")
    for name, digest in manifest["files"].items():
        if hashlib.sha256((path / name).read_bytes()).hexdigest() != digest:
            raise ExperimentalShellError("EXPORT_READBACK", "$", "Export bytes changed.", stage="export")
    with (path / "recovery.json").open(encoding="utf-8") as stream:
        document = json.load(stream)
    copy = experimental_model_from_dict(document["model"])
    if (copy.semantic_sha256 != model.semantic_sha256 or document["scope"]["semantic_sha256"] != model.semantic_sha256
            or document["decision"] != manifest["decision"] or document["qualification"] != "NONE"):
        raise ExperimentalShellError("EXPORT_READBACK", "$", "Result identity mismatch.", stage="export")
    if "fields.csv" in manifest["files"]:
        with (path / "fields.csv").open(encoding="utf-8", newline="") as stream:
            rows = list(csv.DictReader(stream))

        def flatten(value):
            if isinstance(value, list):
                return [item for child in value for item in flatten(child)]
            return [value]

        expected = []
        for field in document["fields"]:
            values = flatten(field["values"]) if field["present"] else [None]
            expected.extend((field["field_id"], component, value) for component, value in enumerate(values))
        if len(rows) != len(expected):
            raise ExperimentalShellError("EXPORT_READBACK", "$", "Field row count differs.", stage="export")
        for row, (index, component, value) in zip(rows, expected, strict=True):
            present = value is not None
            same = (int(row["field_id"]) == index and int(row["component"]) == component
                    and bool(int(row["present"])) == present)
            if present:
                actual = float(row["value"])
                same = same and actual == value and (actual != 0 or math.copysign(1, actual) == math.copysign(1, value))
            else:
                same = same and row["value"] == ""
            if not same:
                raise ExperimentalShellError("EXPORT_READBACK", "$", "Field links, values or masks differ.", stage="export")
        if "samples.vtu" in manifest["files"]:
            piece = ET.parse(path / "samples.vtu").getroot().find("./UnstructuredGrid/Piece")
            mesh = ET.parse(path / "mesh.vtu").getroot().find("./UnstructuredGrid/Piece")
            if (piece is None or mesh is None or int(piece.attrib["NumberOfPoints"]) != len(rows)
                    or int(mesh.attrib["NumberOfPoints"]) != len(model.request.nodes)
                    or int(mesh.attrib["NumberOfCells"]) != len(model.request.elements)):
                raise ExperimentalShellError("EXPORT_READBACK", "$", "VTU sample count differs.", stage="export")
            arrays = {a.attrib.get("Name"): (a.text or "").split() for a in piece.findall("./PointData/DataArray")}
            if ([int(x) for x in arrays.get("field_id", [])] != [int(row["field_id"]) for row in rows]
                    or [int(x) for x in arrays.get("component", [])] != [int(row["component"]) for row in rows]
                    or [int(x) for x in arrays.get("present", [])] != [int(row["present"]) for row in rows]
                    or [float(x) for x in arrays.get("value", [])] != [float(row["value"]) if row["present"] == "1" else 0.0 for row in rows]):
                raise ExperimentalShellError("EXPORT_READBACK", "$", "VTU field links or masks differ.", stage="export")
