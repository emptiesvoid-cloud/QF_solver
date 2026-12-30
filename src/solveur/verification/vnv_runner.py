"""Execute traceable comparisons against analytic or commercial references."""

from __future__ import annotations

import math
import shutil
from dataclasses import replace
from fractions import Fraction
from pathlib import Path
from typing import Any

from solveur.core.errors import InputValidationError
from solveur.core.evidence_status import aggregate_checks
from solveur.io.manifest import (
    command_line,
    discovered_file_entries,
    git_source_state,
    runtime_fingerprint,
    sha256,
    utc_timestamp,
    write_json_file,
)
from solveur.paths import project_root
from solveur.verification.vnv_comparison import metric_error, order_fit
from solveur.verification.vnv_evidence import bind_oracle, convergence_ids, observation_check, required_ids, source_check
from solveur.verification.vnv_report import write_vnv_report
from solveur.verification.vnv_schema import VnvResultLoader, VnvStudyLoader
from solveur.verification.vnv_types import VnvNormalizedResult, VnvQuantitySpec, VnvStudy, VnvStudyRun
from solveur.version import DISPLAY_NAME, __version__


class VnvStudyRunner:
    """Compare QF_solver to normalized references and create an auditable Markdown study."""

    def run(
        self, study_path: str | Path, output_dir: str | Path, *, oracle_sha256: str | None = None
    ) -> VnvStudyRun:
        study = VnvStudyLoader().load(study_path)
        required = required_ids(study)
        references: dict[str, str] = {}
        output = Path(output_dir).resolve()
        output.mkdir(parents=True, exist_ok=True)
        if any(output.iterdir()):
            raise InputValidationError("Use an empty V&V output directory to avoid mixing evidence from different runs.")
        comparisons: list[dict[str, Any]] = []
        checks: list[dict[str, Any]] = []
        loaded: list[tuple[str, str, VnvNormalizedResult]] = []
        comparison_by_quantity: dict[str, list[dict[str, Any]]] = {
            item.identifier: [] for item in study.quantities
        }
        artifacts: list[dict[str, Any]] = []
        observed_units: dict[str, str] = {}
        qf_inputs: set[str] = set()
        for index, level in enumerate(study.levels):
            qf = VnvResultLoader().load(level.qf_result, study=study, role="qf")
            reference = VnvResultLoader().load(level.reference_result, study=study, role="reference")
            if qf.source_sha256 == reference.source_sha256:
                raise InputValidationError("QF result and reference must be distinct inputs.")
            if qf.source_sha256 in qf_inputs:
                raise InputValidationError("Different mesh levels cannot reuse one normalized QF result.")
            qf_inputs.add(qf.source_sha256)
            loaded.extend(((level.identifier, "qf_result", qf), (level.identifier, "reference_result", reference)))
            references[level.identifier] = reference.source_sha256
            checks.append(source_check(level.identifier, level.characteristic_size, "qf", qf))
            checks.append(source_check(level.identifier, level.characteristic_size, "reference", reference))
            checks.extend(_visualization_checks(level.identifier, qf, reference))
            for spec in study.quantities:
                row = _compare(level.identifier, level.characteristic_size, spec, qf, reference)
                if observed_units.setdefault(spec.identifier, row["unit"]) != row["unit"]:
                    raise InputValidationError(f"Unit mismatch across levels for {spec.identifier!r}.")
                comparisons.append(row)
                comparison_by_quantity[spec.identifier].append(row)
                checks.append(
                    _check(
                        f"CMP-{level.identifier}-{spec.identifier}",
                        row["metric_value"],
                        row["limit"],
                        row["status"],
                        f"{spec.metric}, {row['metric_reason']}, metric unit={row['metric_unit']}",
                    )
                )
            level_artifacts = _copy_artifacts(output, level.identifier, qf, reference)
            artifacts.extend(level_artifacts)
            if _deformation_required(study, index):
                checks.extend(_deformation_checks(level.identifier, level_artifacts))
        linked = True
        if len(study.levels) > 1:
            sources = [result for _, role, result in loaded if role == "qf_result"]
            binding = observation_check(study, sources, artifacts)
            checks.append(binding)
            linked = binding["status"] == "PASS"
        convergence, convergence_checks = _convergence(study, comparison_by_quantity, linked=linked)
        checks.extend(convergence_checks)
        artifacts.extend(_copy_source_inputs(output, study, loaded))
        oracle, binding_check = bind_oracle(study, references, oracle_sha256)
        checks.append(binding_check)
        evidence = aggregate_checks(checks, required=required)
        automated_verdict = evidence["status"]
        owner_decision = str(study.validation["decision"])
        status = _overall_status(automated_verdict, owner_decision)
        run = VnvStudyRun(
            study,
            status,
            automated_verdict,
            owner_decision,
            comparisons,
            convergence,
            checks,
            artifacts,
            {
                "comparison": "comparison.json",
                "report": "study_report.md",
                "manifest": "vnv_manifest.json",
            },
            evidence=evidence,
            oracle=oracle,
        )
        plot_path = write_vnv_report(run, output / run.files["report"])
        if plot_path is not None:
            run.files["convergence_plot"] = plot_path.name
        write_json_file(output / run.files["comparison"], run.to_dict())
        _write_manifest(output, run, loaded)
        return run


def _compare(
    level: str,
    characteristic_size: float,
    spec: VnvQuantitySpec,
    qf: VnvNormalizedResult,
    reference: VnvNormalizedResult,
) -> dict[str, Any]:
    if spec.identifier not in qf.quantities or spec.identifier not in reference.quantities:
        raise InputValidationError(f"Quantity {spec.identifier!r} is missing from one normalized result.")
    qf_value = qf.quantities[spec.identifier]
    reference_value = reference.quantities[spec.identifier]
    if qf_value.unit != reference_value.unit or (spec.unit is not None and qf_value.unit != spec.unit):
        raise InputValidationError(
            f"Unit mismatch for {spec.identifier}: QF_solver={qf_value.unit!r}, "
            f"reference={reference_value.unit!r}, required={spec.unit!r}."
        )
    return {
        "level": level,
        "h": characteristic_size,
        "quantity": spec.identifier,
        "label": spec.label,
        "qf": qf_value.value,
        "reference": reference_value.value,
        "unit": qf_value.unit,
        "metric": spec.metric,
        "metric_unit": "1" if spec.metric == "relative_error" else qf_value.unit,
        "limit": spec.limit,
        **metric_error(qf_value.value, reference_value.value, spec),
    }


def _sample_error(row: dict[str, Any]) -> Fraction | float | None:
    """Retain the unrounded scalar metric for trend and regression."""
    if row.get("metric_value") is None or "qf" not in row:
        return row.get("metric_value")
    difference = abs(Fraction(row["qf"]) - Fraction(row["reference"]))
    if row["metric"] == "absolute_error":
        return difference
    return difference / Fraction(row["normalization"])


def _convergence(
    study: VnvStudy,
    rows_by_quantity: dict[str, list[dict[str, Any]]],
    *,
    linked: bool = True,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    records: list[dict[str, Any]] = []
    checks: list[dict[str, Any]] = []
    quantities = {item.identifier: item for item in getattr(study, "quantities", ())}
    for spec in study.convergence:
        rows = rows_by_quantity.get(spec.quantity, [])
        errors = [row.get("metric_value") for row in rows]
        sizes = [row["h"] for row in rows]
        # No regression, trend or claim about the finest mesh is possible
        # without the mapping between the measurements and the levels.
        samples = [_sample_error(row) if linked else None for row in rows]
        fit = order_fit(sizes, samples, getattr(spec, "error_resolution", 1.0e-15), spec.minimum_order)
        if not linked:
            fit["order_reason"] = "unverified_observations"
        finest = errors[-1] if linked and errors else None
        finest_status = "INCONCLUSIVE"
        if finest is not None and math.isfinite(finest) and finest >= 0:
            finest_status = "PASS" if finest <= spec.finest_error_limit else "FAIL"
            if spec.quantity in quantities:
                # The displayed error may have rounded to the limit.
                finest_spec = replace(quantities[spec.quantity], limit=spec.finest_error_limit)
                finest_status = metric_error(rows[-1]["qf"], rows[-1]["reference"], finest_spec)["status"]
        tag = f"CONV-{spec.quantity}"
        criteria = [_check(f"{tag}-finest", finest, spec.finest_error_limit, finest_status, "finest-mesh error")]
        if spec.require_monotonic:
            monotonic = fit["monotonic"]
            criteria.append(
                {
                    "id": f"{tag}-monotonic",
                    "value": monotonic,
                    "expected": True,
                    "status": "INCONCLUSIVE" if monotonic is None else ("PASS" if monotonic else "FAIL"),
                    "detail": f"non-increasing within metric resolution {fit['error_resolution']}",
                }
            )
        if spec.minimum_order is not None:
            order = fit["observed_order"]
            criteria.append(
                {
                    "id": f"{tag}-order",
                    "value": order,
                    "limit": spec.minimum_order,
                    "operator": "greater_equal",
                    "status": fit["order_status"],
                    "detail": f"{fit['order_reason']}, {fit['order_comparison']}",
                }
            )
        checks.extend(criteria)
        records.append(
            {
                "quantity": spec.quantity,
                "metric": rows[0]["metric"] if rows else None,
                "series": [{"level": row["level"], "h": row["h"], "error": row.get("metric_value")} for row in rows],
                "finest_error": finest,
                "finest_error_limit": spec.finest_error_limit,
                "minimum_order": spec.minimum_order,
                **fit,
                "status": aggregate_checks(criteria, required=convergence_ids(spec))["status"],
            }
        )
    return records, checks


def _observed_order(sizes: list[float], errors: list[float]) -> float | None:
    """Compatibility helper. Only complete and resolved samples have a slope."""
    return order_fit(sizes, errors, 1.0e-15)["observed_order"]


def _copy_artifacts(
    output: Path,
    level: str,
    qf: VnvNormalizedResult,
    reference: VnvNormalizedResult,
) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    for producer_role, result in (("qf", qf), ("reference", reference)):
        for key, source in sorted(result.artifacts.items()):
            if not source.is_file():
                raise InputValidationError(f"Declared V&V artifact does not exist: {source}")
            if source.stat().st_size == 0:
                raise InputValidationError(f"Declared V&V artifact is empty: {source}")
            digest = sha256(source)
            suffix = "".join(source.suffixes) or ".dat"
            destination = output / "artifacts" / level / f"{producer_role}_{key}{suffix}"
            destination.parent.mkdir(parents=True, exist_ok=True)
            if source.resolve() != destination.resolve():
                shutil.copy2(source, destination)
            if sha256(destination) != digest:
                raise InputValidationError(f"V&V artifact changed during comparison: {source}")
            records.append(
                {
                    "level": level,
                    "producer_role": producer_role,
                    "artifact_key": key,
                    "role": f"{producer_role}_{key}",
                    "path": destination.relative_to(output).as_posix(),
                    "size_bytes": destination.stat().st_size,
                    "sha256": digest,
                    "visualization": result.visualization,
                }
            )
    return records


def _copy_source_inputs(
    output: Path,
    study: VnvStudy,
    loaded: list[tuple[str, str, VnvNormalizedResult]],
) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    sources: list[tuple[str, str, str, Path, dict[str, Any]]] = [
        ("study", "control", "study_definition", study.source_path, {}),
    ]
    for level, role, result in loaded:
        producer = "qf" if role == "qf_result" else "reference"
        sources.append((level, producer, "normalized_result", result.source_path, result.visualization))
    expected = {study.source_path: study.source_sha256}
    expected.update({result.source_path: result.source_sha256 for _, _, result in loaded})
    for level, producer, key, source, visualization in sources:
        filename = "study.json" if key == "study_definition" else f"{level}_{producer}.json"
        destination = output / "inputs" / filename
        destination.parent.mkdir(parents=True, exist_ok=True)
        if source.resolve() != destination.resolve():
            shutil.copy2(source, destination)
        if sha256(destination) != expected[source]:
            raise InputValidationError(f"V&V input changed during comparison: {source}")
        records.append(
            {
                "level": level,
                "producer_role": producer,
                "artifact_key": key,
                "role": f"{producer}_{key}",
                "path": destination.relative_to(output).as_posix(),
                "size_bytes": destination.stat().st_size,
                "sha256": sha256(destination),
                "visualization": visualization,
            }
        )
    return records


def _deformation_required(study: VnvStudy, level_index: int) -> bool:
    if study.deformation_requirement == "none":
        return False
    if study.deformation_requirement == "all":
        return True
    return level_index == len(study.levels) - 1


def _deformation_checks(level: str, artifacts: list[dict[str, Any]]) -> list[dict[str, Any]]:
    available = {(item["producer_role"], item["artifact_key"]) for item in artifacts}
    checks = []
    for producer in ("qf", "reference"):
        for key in ("deformation_png", "deformation_vtu"):
            present = (producer, key) in available
            checks.append(
                {
                    "id": f"ART-{level}-{producer}-{key}",
                    "value": present,
                    "expected": True,
                    "status": "PASS" if present else "FAIL",
                    "detail": "visual and field deformation evidence",
                }
            )
    return checks


def _visualization_checks(
    level: str,
    qf: VnvNormalizedResult,
    reference: VnvNormalizedResult,
) -> list[dict[str, Any]]:
    qf_scale = float(qf.visualization["deformation_scale"])
    reference_scale = float(reference.visualization["deformation_scale"])
    # The historic visualization policy has a fixed, explicit floor.
    scale = metric_error(
        qf_scale, reference_scale, VnvQuantitySpec("scale", "scale", "relative_error", 1.0e-12, 1.0e-15, {})
    )
    checks = [
        _check(
            f"VIS-{level}-scale",
            scale["metric_value"],
            1.0e-12,
            scale["status"],
            f"QF={qf_scale:.6e}, reference={reference_scale:.6e}, {scale['metric_reason']}",
        )
    ]
    for key in ("field", "view"):
        matches = qf.visualization[key] == reference.visualization[key]
        detail = "visual comparison metadata must match"
        if key == "view":
            overlay = qf.visualization["undeformed_overlay"]
            expected_overlay = reference.visualization["undeformed_overlay"]
            matches = matches and overlay == expected_overlay
            detail += f", undeformed overlay QF={overlay}, reference={expected_overlay}"
        checks.append(
            {
                "id": f"VIS-{level}-{key}",
                "value": qf.visualization[key],
                "expected": reference.visualization[key],
                "status": "PASS" if matches else "FAIL",
                "detail": detail,
            }
        )
    return checks


def _check(identifier: str, value: float | None, limit: float, status: str, detail: str) -> dict[str, Any]:
    return {
        "id": identifier,
        "value": value,
        "limit": limit,
        "operator": "less_equal",
        "status": status,
        "detail": detail,
    }


def _overall_status(automated: str, owner_decision: str) -> str:
    if automated == "FAIL":
        return "FAIL"
    if owner_decision == "rejected":
        return "REJECTED"
    if automated != "PASS":
        return automated
    if owner_decision == "accepted":
        return "ACCEPTED"
    if owner_decision == "accepted_with_reservations":
        return "ACCEPTED_WITH_RESERVATIONS"
    return "PENDING_REVIEW"


def _write_manifest(
    output: Path,
    run: VnvStudyRun,
    loaded: list[tuple[str, str, VnvNormalizedResult]],
) -> None:
    source_inputs = [
        {
            "role": "study_definition",
            "path": str(run.study.source_path),
            "size_bytes": run.study.source_path.stat().st_size,
            "sha256": run.study.source_sha256,
        }
    ]
    for level, role, result in loaded:
        source_inputs.append(
            {
                "level": level,
                "role": role,
                "path": str(result.source_path),
                "producer": result.producer,
                "size_bytes": result.source_path.stat().st_size,
                "sha256": result.source_sha256,
            }
        )
    payload = {
        "manifest_schema_version": 2,
        "created_at_utc": utc_timestamp(),
        "solver": {"name": DISPLAY_NAME, "version": __version__},
        "study_id": run.study.identifier,
        "status": run.status,
        "automated_verdict": run.automated_verdict,
        "owner_decision": run.owner_decision,
        "source": git_source_state(project_root()),
        "runtime": runtime_fingerprint(),
        "command": command_line(),
        "source_inputs": source_inputs,
        "qf_observations": next((row["value"] for row in run.checks if row["id"] == "OBSERVATIONS"), []),
        "oracle_binding": run.oracle,
        "evidence_assessment": run.evidence,
        "files": discovered_file_entries(
            output,
            lambda relative: "vnv_artifact" if relative.startswith("artifacts/") else Path(relative).stem,
            exclude_names=(run.files["manifest"],),
        ),
    }
    write_json_file(output / run.files["manifest"], payload)
