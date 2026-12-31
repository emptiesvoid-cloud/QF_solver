"""Bind V&V comparisons to their declared scope and an optional external review pin."""

from __future__ import annotations

from collections import Counter
import hashlib
import json
import re
from typing import Any

from solveur.core.errors import InputValidationError
from solveur.core.evidence_status import INCOMPLETE, STATUS_FIELDS
from solveur.verification.vnv_schema import _json_number, _read_object, _unique_pairs
from solveur.verification.vnv_types import VnvConvergenceSpec, VnvNormalizedResult, VnvStudy


def convergence_ids(spec: VnvConvergenceSpec) -> list[str]:
    keys = [f"CONV-{spec.quantity}-finest"]
    if spec.require_monotonic:
        keys.append(f"CONV-{spec.quantity}-monotonic")
    if spec.minimum_order is not None:
        keys.append(f"CONV-{spec.quantity}-order")
    return keys


def required_ids(study: VnvStudy) -> list[str]:
    """Build the full inventory from the study before looking at any result."""
    keys = ["REFERENCE"]
    if len(study.levels) > 1:
        keys.append("OBSERVATIONS")
    for index, level in enumerate(study.levels):
        tag = level.identifier
        keys.extend(f"SOURCE-{tag}-{role}" for role in ("qf", "reference"))
        keys.extend(f"VIS-{tag}-{name}" for name in ("scale", "field", "view"))
        keys.extend(f"CMP-{tag}-{item.identifier}" for item in study.quantities)
        if study.deformation_requirement == "all" or (
            study.deformation_requirement == "finest" and index == len(study.levels) - 1
        ):
            keys.extend(
                f"ART-{tag}-{role}-deformation_{extension}"
                for role in ("qf", "reference")
                for extension in ("png", "vtu")
            )
    for spec in study.convergence:
        keys.extend(convergence_ids(spec))
    if len(set(keys)) != len(keys):
        raise InputValidationError("Ambiguous V&V check identifiers in the study.")
    return keys


def source_check(level: str, h: float, role: str, result: VnvNormalizedResult) -> dict[str, Any]:
    """Honor explicit upstream refusals. Unmarked legacy files supply only data."""
    if "characteristic_size" in result.mesh and result.mesh["characteristic_size"] != h:
        raise InputValidationError(f"Mesh size does not match study level {level!r} for {role}.")
    declared = {key: result.diagnostics[key] for key in STATUS_FIELDS if key in result.diagnostics}
    states = []
    for value in declared.values():
        if not isinstance(value, str):
            raise InputValidationError("Invalid source status in V&V diagnostics.")
        states.append(value.upper())
    if result.diagnostics.get("errors") or any(s in {"FAIL", "FAILED", "ERROR", "REJECTED"} for s in states):
        outcome = "FAIL"
    elif any(s in INCOMPLETE or s not in {"PASS", "COMPLETED", "SUCCESS", "WARNING"} for s in states):
        outcome = "INCONCLUSIVE"
    elif "WARNING" in states or result.diagnostics.get("warnings"):
        outcome = "WARNING"
    else:
        outcome = "PASS"
    return {
        "id": f"SOURCE-{level}-{role}",
        "status": outcome,
        "value": declared,
        "detail": "Source diagnostics and level consistency only. No execution attestation.",
    }


def _source_field(result: VnvNormalizedResult, key: str) -> str | None:
    values = [block[key] for block in (result.producer, result.diagnostics) if key in block]
    if not values:
        return None
    if any(not isinstance(v, str) or not v or v != v.strip() or v != values[0] for v in values):
        raise InputValidationError(f"Invalid or conflicting QF observation field {key!r}.")
    if key.endswith("_sha256") and not re.fullmatch(r"[a-f0-9]{64}", values[0]):
        raise InputValidationError(f"Invalid QF observation digest {key!r}.")
    return str(values[0])


def _source_payload(
    result: VnvNormalizedResult, level: str, digests: dict[str, str], issues: list[str]
) -> tuple[str | None, str | None]:
    """Bind the primary result and, for imported benchmark records, its field payload."""
    primary = _source_field(result, "source_result_sha256")
    if "source_result" in digests:
        if primary is not None and primary != digests["source_result"]:
            raise InputValidationError("QF result digest differs from its source artifact.")
        primary = digests["source_result"]
    expected_benchmark = {
        "VNV-TET4-CANTILEVER-ANALYTIC-001": "BM-SOL-CANTILEVER-001",
        "VNV-TET4-TORSION-ANALYTIC-001": "BM-SOL-TET4-TORSION-001",
    }.get(result.case_id)
    if "source_manifest" not in digests:
        if expected_benchmark:
            issues.append(f"{level} missing benchmark manifest")
        return primary, None

    # Some benchmark result JSON files contain only a status. Their field
    # payload lives in a separate VTU identified by the same manifest row.
    manifest, digest = _read_object(result.artifacts["source_manifest"], "QF source manifest")
    if digest != digests["source_manifest"]:
        raise InputValidationError("Source manifest changed during observation binding.")
    if expected_benchmark and (
        manifest.get("benchmark_id") != expected_benchmark
        or result.producer["run_id"] != f"{expected_benchmark}-{level}"
    ):
        issues.append(f"{level} benchmark identity differs from source run")
    if "benchmark_id" not in manifest:
        return primary, None
    benchmark_id = manifest["benchmark_id"]
    if not isinstance(benchmark_id, str) or not benchmark_id.strip():
        raise InputValidationError("Invalid benchmark identifier.")
    levels = manifest.get("levels")
    if not isinstance(levels, list) or not all(isinstance(item, dict) for item in levels):
        raise InputValidationError("Invalid benchmark source inventory.")
    matches = [item for item in levels if item.get("id") == level]
    if len(matches) != 1:
        raise InputValidationError("Ambiguous benchmark observation.")
    entry = matches[0]
    source = entry.get("source_result_sha256")
    if not isinstance(source, str) or not re.fullmatch(r"[a-f0-9]{64}", source):
        raise InputValidationError("Missing or invalid benchmark result digest.")
    if primary is not None and source != primary:
        raise InputValidationError("Benchmark source result digest differs from the declared level.")
    for key in ("source_mesh", "source_model", "source_setup"):
        names = (key + "_sha256", key.removeprefix("source_") + "_sha256")
        expected = [entry[name] for name in names if name in entry]
        role = key.removeprefix("source_")
        declared = bool(expected) or key in entry or role in entry
        if key == "source_model" and benchmark_id in {
            "BM-SOL-CANTILEVER-001", "BM-SOL-TET4-TORSION-001"
        }:
            declared = True
        if key in ("source_mesh", "source_model") and declared and key not in digests:
            issues.append(f"{level} benchmark {role} missing from observation")
        if key in digests and (not expected or any(value != digests[key] for value in expected)):
            raise InputValidationError(f"Benchmark {key} digest differs from the declared level.")
    field = entry.get("source_vtu_sha256")
    if not isinstance(field, str) or not re.fullmatch(r"[a-f0-9]{64}", field):
        raise InputValidationError("Missing or invalid benchmark field digest.")
    # Both benchmark importers copy this VTU byte for byte. A declared
    # hash alone cannot disambiguate repeated status-only JSON files.
    payload = digests.get("deformation_vtu")
    if payload is None:
        issues.append(f"{level} benchmark field missing from observation")
    elif payload != field:
        raise InputValidationError("Benchmark field digest differs from the observed VTU.")
    if benchmark_id in {"BM-SOL-CANTILEVER-001", "BM-SOL-TET4-TORSION-001"}:
        from solveur.verification.vnv_field_support import binding_issue

        if expected_benchmark and (
            digests.get("source_summary") is None
            or manifest.get("benchmark_summary_sha256") != digests.get("source_summary")
            or not isinstance(result.diagnostics.get("source_result_path"), str)
            or not isinstance(manifest.get("benchmark_source"), str)
            or not manifest["benchmark_source"]
            or "/" in manifest["benchmark_source"]
            or chr(92) in manifest["benchmark_source"]
            or entry.get("source_result") != (
                manifest["benchmark_source"] + "/" + result.diagnostics["source_result_path"].rsplit("/", 1)[-1]
            )
        ):
            issues.append(f"{level} unavailable or contradictory benchmark summary or run path")
        issue = binding_issue(result, digests, benchmark_id == "BM-SOL-TET4-TORSION-001")
        if issue:
            issues.append(f"{level} {issue}")
    return source, payload


def _support_number(token: str) -> int | float:
    """Compare integral coordinates consistently after the V&V binary64 read."""
    value = _json_number(token)
    return int(value) if value.is_integer() else value


def _tet4_support(nodes: list[Any], cells: list[Any]) -> list[Any] | None:
    """Identify a linear tetrahedral mesh independently of numbering and material tags."""
    if not all(
        isinstance(node, list) and len(node) == 3 and all(type(x) in (float, int) for x in node)
        for node in nodes
    ):
        return None
    # Compare incidence on the sorted node list, preserving coincident nodes
    # individually. No equivalence under a coordinate tolerance is assumed.
    order = sorted(range(len(nodes)), key=nodes.__getitem__)
    rank = {old: new for new, old in enumerate(order)}
    connectivity = []
    for item in cells:
        cell = item.get("nodes")
        if not isinstance(cell, list) or len(cell) != 4 or any(type(i) is not int or i not in rank for i in cell):
            return None
        connectivity.append(sorted(rank[i] for i in cell))
    return [[nodes[i] for i in order], sorted(connectivity)]


def _support_digest(result: VnvNormalizedResult, key: str, digest: str) -> str | None:
    """Bind recognizable content independently of JSON layout and producer labels."""
    path = result.artifacts[key]
    try:
        raw = path.read_bytes()
    except OSError as exc:
        raise InputValidationError(f"Cannot read QF {key} {path}: {exc}") from exc
    if hashlib.sha256(raw).hexdigest() != digest:
        raise InputValidationError(f"QF {key} changed during observation binding.")
    if not raw.removeprefix(b"\xef\xbb\xbf").lstrip().startswith(b"{"):
        if key == "source_mesh" and b"$Nodes" in raw and b"$Elements" in raw:
            return digest
        return None

    try:
        data = json.loads(raw, object_pairs_hook=_unique_pairs, parse_float=_support_number, parse_constant=_json_number)
    except (ValueError, RecursionError) as exc:
        raise InputValidationError(f"Malformed QF {key} {path}: {exc}") from exc
    if key in ("source_mesh", "source_model"):
        # h is defined by the study protocol, not necessarily by edge lengths.
        nodes = data.get("nodes")
        if not isinstance(nodes, list) or not nodes:
            return None
        for name in ("elements", "cells", "connectivity", "segments"):
            cells = data.get(name)
            if isinstance(cells, list) and cells:
                # A material, region name or element label is not a refinement.
                # Compare the same connectivity representation in either role.
                if all(isinstance(c, dict) and str(c.get("type", "")).upper() == "TET4" for c in cells):
                    data = _tet4_support(nodes, cells)
                    if data is None:
                        return None
                else:
                    data = [nodes, cells]
                break
        else:
            return None
    content = json.dumps(data, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(content.encode("ascii")).hexdigest()


def observation_check(
    study: VnvStudy, sources: list[VnvNormalizedResult], artifacts: list[dict[str, Any]]
) -> dict[str, Any]:
    """Require observed refinement evidence, independently of reference agreement."""
    files: dict[str, dict[str, str]] = {}
    for entry in artifacts:
        if entry["producer_role"] == "qf":
            files.setdefault(entry["level"], {})[entry["artifact_key"]] = entry["sha256"]
    runs = Counter(qf.producer["run_id"] for qf in sources)
    seen: set[tuple[str, ...]] = set()
    issues: list[str] = []
    mesh_fields: dict[str, set[str | None]] = {}
    records = []
    for level, qf in zip(study.levels, sources, strict=True):
        tag = level.identifier
        digests = files.get(tag, {})
        run = qf.producer["run_id"]
        observed = qf.mesh.get("characteristic_size")
        if _source_field(qf, "level_id") not in (None, tag) or _source_field(qf, "run_id") != run:
            raise InputValidationError(f"Contradictory QF observation at level {tag!r}.")
        if observed is None:
            issues.append(f"{tag} missing observed mesh size")
        elif observed != level.characteristic_size:
            raise InputValidationError(f"Mesh size does not match study level {tag!r} for qf.")
        mesh = digests.get("source_mesh")
        model = digests.get("source_model")
        for role, actual in (("mesh", mesh), ("model", model)):
            claimed = _source_field(qf, f"source_{role}_sha256")
            if claimed is not None:
                if actual is None:
                    issues.append(f"{tag} declared source {role} digest without its artifact")
                elif claimed != actual:
                    raise InputValidationError(f"Unmatched source {role} digest at {tag!r}.")
        observation = _source_field(qf, "observation_id")
        mesh_id = _source_field(qf, "mesh_id")
        primary, field = _source_payload(qf, tag, digests, issues)
        keys: list[tuple[str, ...]] = []
        if runs[run] > 1:
            if not observation or not mesh:
                issues.append(f"{tag} shared run without a separate observation and mesh artifact")
            else:
                keys.append(("observation", run, observation))
                if field is not None:
                    keys.append(("batch mesh", run, mesh))
        if mesh_id:
            keys.append(("mesh", mesh_id))
        # A new producer label or primary JSON layout cannot turn the
        # same mesh and field into independent refinement evidence.
        support = _support_digest(qf, "source_mesh", mesh) if mesh else None
        model_support = _support_digest(qf, "source_model", model) if model else None
        if model and not model_support and not support:
            issues.append(f"{tag} no recognizable mesh in supplied model or mesh")
        raw_result = digests.get("source_result")
        content = _support_digest(qf, "source_result", raw_result) if raw_result else None
        if mesh:
            previous = mesh_fields.setdefault(mesh, set())
            if previous and (field is None or None in previous or field in previous):
                issues.append(f"{tag} reused mesh without a distinct verified field")
            previous.add(field)
        # A model and a mesh may describe the same level. Count that support
        # once here, but compare both roles against every other level.
        for geometry in dict.fromkeys((support, model_support)):
            if geometry:
                keys.append(("mesh geometry", geometry))
        if primary:
            keys.append(("source payload", primary, field or ""))
        if content:
            keys.append(("result content and field", content, field or ""))
        for key in keys:
            if key in seen:
                issues.append(f"{tag} reused {key[0]}")
            seen.add(key)
        records.append({
            "level": tag, "case_id": qf.case_id, "run_id": run, "observation_id": observation,
            "observed_h": observed, "mesh": qf.mesh, "mesh_id": mesh_id, "mesh_sha256": mesh,
            "mesh_support_sha256": support, "model_sha256": model,
            "model_support_sha256": model_support, "result_content_sha256": content,
            "qf_sha256": qf.source_sha256, "source_result_sha256": primary, "source_vtu_sha256": field,
            "units_system": qf.units_system,
            "quantities": {k: {"value": v.value, "unit": v.unit} for k, v in qf.quantities.items()},
        })
    return {
        "id": "OBSERVATIONS", "status": "INCONCLUSIVE" if issues else "PASS", "value": records,
        "detail": ". ".join(issues) or "Distinct normalized observations with matching reported mesh sizes.",
    }


def bind_oracle(
    study: VnvStudy, references: dict[str, str], expected_sha256: str | None
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Check a reviewer-provided protocol/reference pin without self-certifying it."""
    if expected_sha256 is not None and (
        not isinstance(expected_sha256, str) or not re.fullmatch(r"[a-f0-9]{64}", expected_sha256)
    ):
        raise InputValidationError("Expected a lowercase SHA-256 oracle digest.")
    payload = {
        "protocol": "qf-vnv-reference-v1",
        "study_sha256": study.source_sha256,
        "reference_sha256": references,
    }
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("ascii")
    digest = hashlib.sha256(encoded).hexdigest()
    if expected_sha256 is not None:
        if digest != expected_sha256:
            status, scope = "FAIL", "digest_mismatch"
        elif study.reference.get("verification") == "unverified":
            status, scope = "INCONCLUSIVE", "reference_marked_unverified"
        else:
            status, scope = "PASS", "matched_external_digest"
    elif study.require_oracle:
        status, scope = "INCONCLUSIVE", "review_digest_missing"
    else:
        status, scope = "PASS", "declared_data_only"
    binding = {
        **payload,
        "sha256": digest,
        "expected_sha256": expected_sha256,
        "scope": scope,
        "status": status,
    }
    check = {
        "id": "REFERENCE",
        "status": status,
        "value": digest,
        "expected": expected_sha256,
        "detail": f"{scope}. Digest identity alone does not establish physical validity or independence.",
    }
    return binding, check
