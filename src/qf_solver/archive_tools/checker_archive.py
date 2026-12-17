"""Exact-worker archive checks from J34B producer 51b324f3, research/j33i/archive.py."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any


def validate_checker_artifacts(
    correction_dir: Path,
    decision: dict[str, Any],
    actual_files: set[str],
    *,
    solve_failed: bool,
    expected_archive_name: str,
    contract_name: str,
    request_schema: str,
    result_schema: str,
) -> str | None:
    """Fail closed unless exact-worker records are bound to this correction."""
    worker_files = {"checker-request.json", "checker-result.json"}
    report = decision.get("complementary_report")
    status = decision.get("complementary_decision")
    if solve_failed or report is None:
        if (
            not solve_failed
            and report is None
            and status == "INCONCLUSIVE"
            and decision.get("stop_reason") == "MAX_COMPLEMENTARY_CHECKS"
            and not actual_files & worker_files
        ):
            return None
        if actual_files & worker_files or status not in {None, "NOT_CALLED"}:
            return "has unbound checker artifacts"
        return None
    if not isinstance(report, dict):
        return "has an invalid checker report"
    if status not in {"PASS", "FAIL", "INCONCLUSIVE"}:
        return "has an invalid complementary decision"

    request_path = correction_dir / "checker-request.json"
    result_path = correction_dir / "checker-result.json"
    if not request_path.is_file():
        return "lacks its checker request"
    if status in {"PASS", "FAIL"} and not result_path.is_file():
        return "lacks its exact checker result"

    try:
        request_raw = request_path.read_bytes()
        request = json.loads(request_raw)
        identity = decision.get("identity")
        if not isinstance(request, dict) or (
            request.get("schema") != request_schema
            or request.get("iteration_id") != decision.get("iteration_id")
            or request.get("contract_sha256") != decision.get("contract_sha256")
            or request.get("archive_sha256") != decision.get("system_archive_sha256")
            or request.get("identity") != identity
            or Path(str(request.get("archive_path", ""))).name != expected_archive_name
            or Path(str(request.get("contract_path", ""))).name != contract_name
        ):
            return "checker request identity mismatch"

        if status in {"PASS", "FAIL"}:
            if (
                report.get("schema") != result_schema
                or report.get("iteration_id") != decision.get("iteration_id")
                or report.get("contract_sha256") != decision.get("contract_sha256")
                or report.get("archive_sha256") != decision.get("system_archive_sha256")
                or report.get("identity") != identity
                or report.get("status") != status
                or report.get("request_sha256") != hashlib.sha256(request_raw).hexdigest()
            ):
                return "checker report identity or decision mismatch"
        elif (
            report.get("schema") != result_schema
            or report.get("request_sha256") != hashlib.sha256(request_raw).hexdigest()
            or report.get("status") != "INCONCLUSIVE"
            or not isinstance(report.get("reason"), str)
            or report.get("iteration_id") != decision.get("iteration_id")
            or report.get("contract_sha256") != decision.get("contract_sha256")
            or report.get("archive_sha256") != decision.get("system_archive_sha256")
            or report.get("identity") != identity
        ):
            return "inconclusive checker report is incomplete or unbound"

        if result_path.is_file():
            result = json.loads(result_path.read_text(encoding="utf-8"))
            if not isinstance(result, dict) or (
                result.get("schema") != result_schema
                or result.get("request_sha256") != hashlib.sha256(request_raw).hexdigest()
                or result.get("iteration_id") != decision.get("iteration_id")
                or result.get("contract_sha256") != decision.get("contract_sha256")
                or result.get("archive_sha256") != decision.get("system_archive_sha256")
                or result.get("identity") != identity
                or result.get("status") not in {"PASS", "FAIL", "INCONCLUSIVE"}
            ):
                return "checker result identity mismatch"
            if result.get("status") != status:
                return "checker result decision mismatch"
            if status in {"PASS", "FAIL"} and any(
                report.get(field) != result.get(field)
                for field in (
                    "schema",
                    "request_sha256",
                    "iteration_id",
                    "contract_sha256",
                    "archive_sha256",
                    "identity",
                    "status",
                    "reason",
                    "threshold_hex",
                    "relative_squared_hex",
                    "relative_l2_display",
                    "verifier_seconds",
                    "stored_terms",
                    "dimension",
                )
            ):
                return "checker report differs from its archived result"
    except (OSError, ValueError, TypeError, AttributeError):
        return "checker artifacts cannot be decoded"
    return None
