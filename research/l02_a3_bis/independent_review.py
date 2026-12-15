"""Read-only arithmetic review of archived L02-A3 cell metrics.

This module deliberately does not import the solver, assembler, campaign code,
or any quadrature implementation.  It treats each cell's serialized metrics as
the observations, recalculates Q8/Q12 relative differences and refinement
orders using Decimal arithmetic, and reports the provenance limits clearly.

Run with no arguments to inspect the registered A3 and A3-bis campaign paths,
or pass one or more ``--campaign`` paths.  The report is written to stdout;
the campaign trees are read only.  Historical Q8 replay is opt-in because the
separate campaign review already performs that replay for newly returned cells.
"""

from __future__ import annotations

import argparse
import json
import math
from decimal import Decimal, localcontext
from pathlib import Path
from typing import Any


DEFAULT_CAMPAIGNS = (
    ("A3", Path(r"E:\qf_l02_a3_20261214\campaign")),
    ("A3-bis", Path(r"E:\qf_l02_a3_bis_20261214\campaign")),
)
RELATIVE_ERROR_KEYS = {
    "e_u": "displacement_relative_l2",
    "e_E": "energy_error_relative",
    "e_s": "scalar_energy_relative_error",
    "e_sigma": "stress_error_relative",
    "strain": "strain_error_relative",
}
Q8_Q12_KEYS = tuple(RELATIVE_ERROR_KEYS.values())
ORDER_KEYS = tuple(RELATIVE_ERROR_KEYS)
ZERO_FLOOR = Decimal("1e-30")
DEFAULT_PRECISION = 60


def _read_json(path: Path) -> Any:
    with path.open("r", encoding="utf-8") as stream:
        return json.load(stream)


def _decimal(value: Any, *, context: str) -> Decimal:
    """Convert a JSON number to Decimal without silently accepting bad data.

    JSON floats are first parsed as binary64, matching the serialized numeric
    values used by the campaign.  Decimal.from_float then exposes that exact
    binary value for the independent arithmetic below.
    """
    if isinstance(value, bool):
        raise ValueError(f"{context}: boolean is not a numeric metric")
    if isinstance(value, Decimal):
        result = value
    elif isinstance(value, float):
        if not math.isfinite(value):
            raise ValueError(f"{context}: non-finite metric")
        result = Decimal.from_float(value)
    elif isinstance(value, int):
        result = Decimal(value)
    else:
        raise ValueError(f"{context}: expected JSON number, got {type(value).__name__}")
    if not result.is_finite():
        raise ValueError(f"{context}: non-finite metric")
    return result


def _metric_difference(q8: Any, q12: Any, *, context: str) -> Decimal:
    a = _decimal(q8, context=f"{context} Q8")
    b = _decimal(q12, context=f"{context} Q12")
    with localcontext() as ctx:
        ctx.prec = DEFAULT_PRECISION
        return abs(a - b) / max(abs(b), ZERO_FLOOR)


def _close_decimal(actual: Decimal, recorded: Any) -> bool:
    expected = _decimal(recorded, context="recorded Q8/Q12 difference")
    tolerance = max(Decimal("1e-30"), abs(expected) * Decimal("1e-12"))
    return abs(actual - expected) <= tolerance


def _decimal_text(value: Decimal) -> str:
    return str(value)


def _case_names(manifest: dict[str, Any]) -> list[str]:
    nodeids = manifest.get("nodeids")
    if isinstance(nodeids, dict) and nodeids:
        return sorted(nodeids)
    cases = manifest.get("cases")
    if isinstance(cases, list):
        names = [entry.get("case") for entry in cases if isinstance(entry, dict)]
        return sorted(name for name in names if isinstance(name, str))
    return [f"{family}-{level}" for level in (1, 2, 3) for family in ("TET4", "TET10", "HEX8", "HEX20")]


def _summary_cases(campaign: Path) -> dict[str, dict[str, Any]]:
    for candidate in (campaign / "summary" / "summary.json", campaign / "summary.json"):
        if candidate.is_file():
            payload = _read_json(candidate)
            rows = payload.get("cases", []) if isinstance(payload, dict) else []
            return {row["case"]: row for row in rows if isinstance(row, dict) and isinstance(row.get("case"), str)}
    return {}


def _cell_record(campaign: Path, case: str, summary: dict[str, Any]) -> dict[str, Any]:
    cell_dir = campaign / case
    receipt_path = cell_dir / "receipt.json"
    metrics_path = cell_dir / "metrics.json"
    native_path = cell_dir / "native-result.json"
    errors: list[str] = []
    receipt = _read_json(receipt_path) if receipt_path.is_file() else None
    metrics = _read_json(metrics_path) if metrics_path.is_file() else None
    native = _read_json(native_path) if native_path.is_file() else None

    summary_state = summary.get("state") if summary else None
    receipt_state = receipt.get("state") if isinstance(receipt, dict) else None
    native_status = native.get("status") if isinstance(native, dict) else None
    if isinstance(summary_state, str):
        state = summary_state
    elif isinstance(receipt_state, str):
        state = receipt_state
    elif isinstance(metrics, dict) and isinstance(native_status, str):
        state = "RETURNED_NATIVE" if native_status.upper() == "PASS" else f"NATIVE_{native_status.upper()}"
    elif receipt is not None:
        state = "RECEIPT_ONLY"
    else:
        state = "MISSING"

    record: dict[str, Any] = {
        "case": case,
        "state": state,
        "attempts": summary.get("attempts")
        if summary
        else (receipt.get("attempts") if isinstance(receipt, dict) else None),
        "api_status": summary.get("api_status") if summary else native_status,
        "receipt_present": receipt is not None,
        "metrics_present": metrics is not None,
        "native_result_present": native is not None,
        "errors": errors,
    }

    if not isinstance(metrics, dict):
        if state == "RETURNED_NATIVE":
            errors.append("cell is marked returned but metrics.json is absent")
        return record

    q8 = metrics.get("order_8")
    q12 = metrics.get("order_12")
    if not isinstance(q8, dict) or not isinstance(q12, dict):
        errors.append("metrics.json lacks order_8/order_12 objects")
        return record

    if q8.get("quadrature_order") != 8 or q12.get("quadrature_order") != 12:
        errors.append("quadrature_order tags do not match Q8/Q12")

    differences: dict[str, str] = {}
    checks: dict[str, bool] = {}
    recorded_differences = metrics.get("quadrature_relative_difference", {})
    for key in Q8_Q12_KEYS:
        if key not in q8 or key not in q12:
            errors.append(f"missing Q8/Q12 metric {key}")
            continue
        recomputed = _metric_difference(q8[key], q12[key], context=f"{case}.{key}")
        differences[key] = _decimal_text(recomputed)
        recorded = recorded_differences.get(key) if isinstance(recorded_differences, dict) else None
        if recorded is None:
            checks[key] = False
            errors.append(f"saved quadrature difference lacks {key}")
        else:
            checks[key] = _close_decimal(recomputed, recorded)
            if not checks[key]:
                errors.append(f"saved Q8/Q12 difference disagrees for {key}")

    record["errors_q8"] = {label: q8.get(metric) for label, metric in RELATIVE_ERROR_KEYS.items()}
    record["errors_q12"] = {label: q12.get(metric) for label, metric in RELATIVE_ERROR_KEYS.items()}
    record["q8_q12_relative_difference_decimal"] = differences
    record["q8_q12_saved_value_agrees"] = checks
    record["mesh_sha256"] = metrics.get("mesh_sha256")
    if summary and isinstance(summary.get("errors"), dict):
        record["summary_errors"] = summary["errors"]
    return record


def _historical_q8_replay(campaign: Path, case: str, metrics: dict[str, Any]) -> dict[str, Any]:
    """Replay Q8 postprocessing on an archived displacement, without solving.

    This imports only the frozen independent field-error postprocessor and its
    analytic manufactured-solution oracle.  The archived coordinates,
    connectivity and supports are checked against the campaign's frozen mesh
    before the displacement is integrated.
    """
    import importlib
    import sys

    try:
        import numpy as np
    except ImportError as exc:  # pragma: no cover - depends on runtime packaging
        return {"state": "UNAVAILABLE", "reason": f"NumPy unavailable: {exc}"}

    primary_path = campaign / case / "primary.npz"
    family_root = campaign / "frozen" / "research" / "l02_a3" / "family"
    if not primary_path.is_file():
        return {"state": "UNAVAILABLE", "reason": "primary.npz is absent"}
    if not family_root.is_dir():
        return {"state": "UNAVAILABLE", "reason": "frozen historical field-error source is absent"}

    family, level_text = case.rsplit("-", 1)
    mesh_path = (
        family_root
        / "experiments"
        / "wp12_vv3d_adaptive"
        / "prepared_20261029"
        / f"mesh_{family.lower()}_l{level_text}.json"
    )
    if not mesh_path.is_file():
        return {"state": "UNAVAILABLE", "reason": "frozen mesh is absent"}

    # Avoid reusing a same-named package loaded from another campaign.  This
    # keeps the source origin explicit when comparing A3 to A3-bis in-process.
    for module_name in tuple(sys.modules):
        if module_name == "experiments" or module_name.startswith("experiments."):
            del sys.modules[module_name]
    sys.path.insert(0, str(family_root))
    try:
        postprocessor = importlib.import_module("experiments.wp12_vv3d_adaptive.field_error_draft")
        oracle = importlib.import_module("experiments.wp12_vv3d_adaptive.oracle")
        expected_prefix = family_root.resolve()
        for module in (postprocessor, oracle):
            if not Path(module.__file__).resolve().is_relative_to(expected_prefix):
                raise RuntimeError("historical module resolved outside the campaign's frozen source tree")

        mesh = _read_json(mesh_path)
        with np.load(primary_path, allow_pickle=False) as archive:
            displacement = archive["displacements"]
            coordinates = archive["coordinates"]
            fixed = archive["fixed"]
            connectivity = archive["connectivity"]
            expected_connectivity = np.asarray(mesh["connectivity_zero_based"])
            expected_coordinates = (
                np.asarray(mesh["nodes_integer"], dtype=float) / mesh["integer_coordinate_denominator"]
            )
            expected_fixed = np.asarray(mesh["fixed_node_ids_all_components"])
            if not np.array_equal(connectivity, expected_connectivity):
                raise ValueError("primary connectivity differs from frozen mesh")
            if not np.array_equal(coordinates, expected_coordinates):
                raise ValueError("primary coordinates differ from frozen mesh")
            if not np.array_equal(fixed, expected_fixed):
                raise ValueError("primary supports differ from frozen mesh")
            if np.max(np.abs(displacement[fixed]), initial=0) != 0:
                raise ValueError("archived displacement violates fixed supports")
            observed = postprocessor.integrated_errors(mesh, displacement.tolist(), order=8)

        observed["scalar_energy_relative_error"] = (
            abs(observed["scalar_energy_j"] - oracle.exact_energy_j()) / oracle.exact_energy_j()
        )
        recorded = metrics["order_8"]
        comparison_keys = (
            "displacement_relative_l2",
            "energy_error_relative",
            "strain_error_relative",
            "stress_error_relative",
            "scalar_energy_j",
            "scalar_energy_relative_error",
        )
        relative_differences: dict[str, str] = {}
        agrees: dict[str, bool] = {}
        for key in comparison_keys:
            replayed = _decimal(observed[key], context=f"{case} replay {key}")
            archived = _decimal(recorded[key], context=f"{case} archived Q8 {key}")
            denominator = max(abs(archived), ZERO_FLOOR)
            with localcontext() as ctx:
                ctx.prec = DEFAULT_PRECISION
                difference = abs(replayed - archived) / denominator
            relative_differences[key] = _decimal_text(difference)
            agrees[key] = difference <= Decimal("1e-9")
        return {
            "state": "REPLAYED_Q8",
            "method": "frozen independent field_error_draft.integrated_errors(order=8)",
            "solver_or_assembler_imported": False,
            "solve_model_called": False,
            "historical_source": str(postprocessor.__file__),
            "replayed_q8": observed,
            "relative_difference_vs_archived_q8": relative_differences,
            "agrees_with_archived_q8": agrees,
        }
    except Exception as exc:
        return {"state": "REPLAY_ERROR", "reason": f"{type(exc).__name__}: {exc}"}
    finally:
        try:
            sys.path.remove(str(family_root))
        except ValueError:
            pass


def _order(coarse: Any, fine: Any, *, precision: int) -> Decimal:
    coarse_d = _decimal(coarse, context="coarse-level error")
    fine_d = _decimal(fine, context="fine-level error")
    if coarse_d <= 0 or fine_d <= 0:
        raise ValueError("observed order requires strictly positive errors")
    with localcontext() as ctx:
        ctx.prec = precision
        return (coarse_d / fine_d).ln() / Decimal(2).ln()


def _orders_for_family(
    family: str,
    cells: dict[str, dict[str, Any]],
    thresholds: dict[str, Any],
    *,
    precision: int,
) -> dict[str, Any]:
    result: dict[str, Any] = {}
    order_limits = thresholds.get(family)
    e_u_limit = order_limits[4] if isinstance(order_limits, list) and len(order_limits) > 4 else None
    e_e_limit = order_limits[5] if isinstance(order_limits, list) and len(order_limits) > 5 else None
    for coarse_level, fine_level in ((1, 2), (2, 3)):
        coarse_name = f"{family}-{coarse_level}"
        fine_name = f"{family}-{fine_level}"
        edge = f"{coarse_level}->{fine_level}"
        coarse = cells.get(coarse_name)
        fine = cells.get(fine_name)
        if not coarse or not fine or not coarse.get("metrics_present") or not fine.get("metrics_present"):
            missing = [
                name
                for name, row in ((coarse_name, coarse), (fine_name, fine))
                if not row or not row.get("metrics_present")
            ]
            result[edge] = {"state": "NOT_AVAILABLE", "missing_metrics": missing}
            continue

        edge_result: dict[str, Any] = {"state": "OBSERVED", "method": "ln(error_coarse/error_fine)/ln(2)"}
        for label in ORDER_KEYS:
            metric = RELATIVE_ERROR_KEYS[label]
            q8_order = _order(coarse["errors_q8"][label], fine["errors_q8"][label], precision=precision)
            q12_order = _order(coarse["errors_q12"][label], fine["errors_q12"][label], precision=precision)
            edge_result.setdefault("orders_q8", {})[label] = _decimal_text(q8_order)
            edge_result.setdefault("orders_q12", {})[label] = _decimal_text(q12_order)
        for label, limit in (("e_u", e_u_limit), ("e_E", e_e_limit)):
            if limit is not None:
                value = Decimal(edge_result["orders_q12"][label])
                edge_result.setdefault("order_limits_q12", {})[label] = limit
                edge_result.setdefault("order_limit_passes_q12", {})[label] = value >= _decimal(
                    limit, context=f"{family} {label} order limit"
                )
        result[edge] = edge_result
    return result


def review_campaign(
    campaign: Path,
    *,
    label: str | None = None,
    precision: int = DEFAULT_PRECISION,
    replay_q8: bool = False,
) -> dict[str, Any]:
    campaign = campaign.expanduser().resolve()
    campaign_label = label or campaign.name
    result: dict[str, Any] = {
        "campaign": campaign_label,
        "path": str(campaign),
        "present": campaign.is_dir(),
        "independence": {
            "level": "historical_q8_postprocess_replay_plus_decimal_metric_recalculation",
            "solver_or_assembler_imported": False,
            "solve_model_called": False,
            "q8_field_integrals_recomputed_from_archived_displacement": replay_q8,
            "q12_field_integrals_recomputed": False,
            "metrics_are_inputs": True,
            "runtime_identity_claim": "UNATTESTED; no explicit runtime identity evidence is asserted",
        },
    }
    if not campaign.is_dir():
        result.update(
            {"state": "MISSING_CAMPAIGN", "cells": [], "orders": {}, "errors": ["campaign path does not exist"]}
        )
        return result

    errors: list[str] = []
    manifest_path = campaign / "manifest.json"
    if not manifest_path.is_file():
        result.update({"state": "INVALID", "cells": [], "orders": {}, "errors": ["manifest.json is absent"]})
        return result
    manifest = _read_json(manifest_path)
    names = _case_names(manifest)
    if len(names) not in (6, 12) or len(set(names)) != len(names):
        errors.append(f"manifest enumerates {len(names)} distinct cells; expected a 6-cell or 12-cell campaign")
    summary_rows = _summary_cases(campaign)
    cells = {case: _cell_record(campaign, case, summary_rows.get(case, {})) for case in names}
    if replay_q8:
        for case, record in cells.items():
            metrics_path = campaign / case / "metrics.json"
            if not metrics_path.is_file() or not (campaign / case / "primary.npz").is_file():
                continue
            metrics = _read_json(metrics_path)
            record["historical_q8_replay"] = _historical_q8_replay(campaign, case, metrics)
            replay = record["historical_q8_replay"]
            if replay.get("state") == "REPLAY_ERROR":
                record.setdefault("errors", []).append(f"historical Q8 replay failed: {replay['reason']}")
            elif replay.get("state") == "REPLAYED_Q8" and not all(replay["agrees_with_archived_q8"].values()):
                record.setdefault("errors", []).append("historical Q8 replay disagrees with archived Q8 metrics")
    for case, record in cells.items():
        errors.extend(f"{case}: {message}" for message in record.get("errors", []))

    family_names = ("TET4", "TET10", "HEX8", "HEX20")
    thresholds = manifest.get("thresholds", {}) if isinstance(manifest, dict) else {}
    orders = {family: _orders_for_family(family, cells, thresholds, precision=precision) for family in family_names}
    result.update(
        {
            "state": "REVIEWED"
            if len(names) in (6, 12) and not errors
            else ("REVIEWED_WITH_ERRORS" if len(names) in (6, 12) else "INVALID"),
            "manifest_schema": manifest.get("schema"),
            "manifest_sha256": _sha256_file(manifest_path),
            "cells_expected": len(names),
            "cells_read": len(cells),
            "cells": list(cells.values()),
            "orders": orders,
            "thresholds": thresholds,
            "decimal_precision": precision,
            "errors": errors,
        }
    )
    return result


def _sha256_file(path: Path) -> str:
    import hashlib

    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _jsonable(value: Any) -> Any:
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, Path):
        return str(value)
    if isinstance(value, dict):
        return {str(key): _jsonable(item) for key, item in value.items()}
    if isinstance(value, (tuple, list)):
        return [_jsonable(item) for item in value]
    return value


def compare_campaign_reviews(baseline: dict[str, Any], candidate: dict[str, Any]) -> dict[str, Any]:
    """Compare cell states and stored Q8/Q12 errors between campaign reviews."""
    base_cells = {row["case"]: row for row in baseline.get("cells", [])}
    candidate_cells = {row["case"]: row for row in candidate.get("cells", [])}
    comparisons: list[dict[str, Any]] = []
    state_transitions: list[dict[str, Any]] = []
    for case in sorted(set(base_cells) | set(candidate_cells)):
        before = base_cells.get(case)
        after = candidate_cells.get(case)
        before_state = before.get("state") if before else "MISSING"
        after_state = after.get("state") if after else "MISSING"
        row: dict[str, Any] = {
            "case": case,
            "baseline_state": before_state,
            "candidate_state": after_state,
            "state_changed": before_state != after_state,
        }
        if before_state != after_state:
            state_transitions.append(row.copy())
        errors: dict[str, Any] = {}
        if before and after:
            for quadrature in ("errors_q8", "errors_q12"):
                before_values = before.get(quadrature, {})
                after_values = after.get(quadrature, {})
                differences = {}
                for key in sorted(set(before_values) & set(after_values)):
                    a = _decimal(before_values[key], context=f"{case} baseline {quadrature}.{key}")
                    b = _decimal(after_values[key], context=f"{case} candidate {quadrature}.{key}")
                    with localcontext() as ctx:
                        ctx.prec = DEFAULT_PRECISION
                        differences[key] = _decimal_text(b - a)
                errors[quadrature] = differences
        row["candidate_minus_baseline_errors"] = errors
        comparisons.append(row)
    return {
        "baseline_campaign": baseline.get("campaign"),
        "candidate_campaign": candidate.get("campaign"),
        "cells_compared": len(comparisons),
        "state_transitions": state_transitions,
        "cells": comparisons,
    }


def aggregate_campaign_cells(campaigns: list[dict[str, Any]], *, precision: int) -> dict[str, Any]:
    """Merge the six A3 and six A3-bis states into a single 12-cell cohort.

    When both campaigns contain metrics for a case, the later campaign takes
    precedence.  Otherwise the available metrics are retained.  This supports
    A3-bis manifests that intentionally register only six new cases.
    """
    selected: dict[str, dict[str, Any]] = {}
    sources: dict[str, str] = {}
    for campaign in campaigns:
        label = campaign.get("campaign", "unknown")
        for row in campaign.get("cells", []):
            case = row.get("case")
            if not isinstance(case, str):
                continue
            previous = selected.get(case)
            if previous is None or row.get("metrics_present") or not previous.get("metrics_present"):
                selected[case] = dict(row)
                sources[case] = label

    expected_names = {f"{family}-{level}" for level in (1, 2, 3) for family in ("TET4", "TET10", "HEX8", "HEX20")}
    thresholds = next((campaign.get("thresholds") for campaign in campaigns if campaign.get("thresholds")), {})
    orders = {
        family: _orders_for_family(family, selected, thresholds, precision=precision)
        for family in ("TET4", "TET10", "HEX8", "HEX20")
    }
    cells = []
    for case in sorted(selected):
        row = dict(selected[case])
        row["metrics_source_campaign"] = sources[case]
        cells.append(row)
    return {
        "state": "COMPLETE" if expected_names.issubset(selected) else "PARTIAL",
        "cells_expected": 12,
        "cells_aggregated": len(selected),
        "missing_cells": sorted(expected_names - set(selected)),
        "source_campaigns": [campaign.get("campaign") for campaign in campaigns],
        "cells": cells,
        "orders": orders,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--campaign",
        action="append",
        type=Path,
        help="campaign root to inspect; repeat to audit more than one (defaults to A3 and A3-bis)",
    )
    parser.add_argument("--precision", type=int, default=DEFAULT_PRECISION, help="Decimal precision for logarithms")
    parser.add_argument(
        "--replay-q8", action="store_true", help="replay historical Q8 over available primary.npz files"
    )
    args = parser.parse_args(argv)
    if args.precision < 20:
        parser.error("--precision must be at least 20")

    campaigns = (
        [(path, label) for label, path in DEFAULT_CAMPAIGNS]
        if not args.campaign
        else [(path, None) for path in args.campaign]
    )
    campaign_reports = [
        review_campaign(
            path,
            label=label,
            precision=args.precision,
            replay_q8=args.replay_q8,
        )
        for path, label in campaigns
    ]
    report = {
        "schema": "l02-a3-independent-arithmetic-review-v1",
        "review_method": (
            "read-only campaign data; archived-displacement historical Q8 replay; Decimal Q8/Q12 differences and observed orders; no solver imports"
            if args.replay_q8
            else "read-only campaign metrics; Decimal Q8/Q12 differences and observed orders; no solver imports"
        ),
        "campaigns": campaign_reports,
    }
    if len(campaign_reports) >= 2:
        report["campaign_comparison"] = compare_campaign_reviews(campaign_reports[0], campaign_reports[1])
        report["merged_cohort"] = aggregate_campaign_cells(campaign_reports, precision=args.precision)
    print(json.dumps(_jsonable(report), indent=2, sort_keys=True))
    campaigns_reviewed = all(item.get("state") == "REVIEWED" for item in report["campaigns"])
    cohort_complete = report.get("merged_cohort", {}).get("state", "COMPLETE") == "COMPLETE"
    return 0 if campaigns_reviewed and cohort_complete else 2


if __name__ == "__main__":
    raise SystemExit(main())
