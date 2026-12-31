"""Evidence status is independent of solver success, approval and release policy."""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable, Mapping
from typing import Any


INCOMPLETE = frozenset({"INCONCLUSIVE", "NOT_RUN", "NOT_APPLICABLE", "PENDING_REVIEW"})
STATUSES = INCOMPLETE | {"PASS", "WARNING", "FAIL"}
STATUS_FIELDS = ("status", "numerical_status", "automated_verdict", "execution_status", "run_verdict", "verdict")


def _identifier(row: Mapping[str, Any]) -> str | None:
    """A named plan has one exact key per row, regardless of the spelling used."""
    key = row.get("id", row.get("name"))
    if not isinstance(key, str) or not key or key != key.strip():
        return None
    if "name" in row and (not isinstance(row["name"], str) or row["name"] != key):
        return None
    return key


def aggregate_checks(
    checks: Iterable[Mapping[str, Any]],
    *,
    required: Iterable[str],
    optional: Iterable[str] = (),
) -> dict[str, Any]:
    """Compare keyed results to a plan supplied independently of the results.

    A failed check is never hidden. Optional absence is neutral, whereas an
    optional check that ran without a conclusion must remain visible.
    """
    if isinstance(required, str) or isinstance(optional, str):
        raise ValueError("Provide collections of check identifiers, not a single string.")
    required_ids = tuple(required)
    optional_ids = tuple(optional)
    planned = required_ids + optional_ids
    if (
        any(not isinstance(key, str) or not key or key.strip() != key for key in planned)
        or len(set(planned)) != len(planned)
    ):
        raise ValueError("Check identifiers must be nonempty and unique across the plan.")
    mandatory = set(required_ids)
    known = set(planned)
    seen: set[str] = set()
    invalid: list[str] = []
    failed: list[str] = []
    unresolved: list[str] = []
    warnings: list[str] = []
    # Resolve the full relation before assigning a status. An ambiguous row
    # supplies no requirement, even if a favourable duplicate occurs first.
    entries: dict[str, list[Mapping[str, Any]]] = {}
    for row in checks:
        key = _identifier(row)
        if key is None:
            invalid.append(f"id={row.get('id')!r}, name={row.get('name')!r}")
            continue
        entries.setdefault(key, []).append(row)
    for key, matches in entries.items():
        if key not in known or len(matches) != 1:
            invalid.append(key)
            continue
        row = matches[0]
        status = row.get("status")
        seen.add(key)
        if not isinstance(status, str) or status not in STATUSES:
            invalid.append(key)
        elif status == "FAIL":
            failed.append(key)
        elif any(row[field] not in (status, "COMPLETED", "SUCCESS") for field in STATUS_FIELDS if field in row):
            invalid.append(key)
        elif key in mandatory and status in INCOMPLETE:
            unresolved.append(key)
        elif status in {"WARNING", "INCONCLUSIVE", "PENDING_REVIEW"}:
            warnings.append(key)
    missing = sorted(mandatory - seen)
    if failed or invalid:
        verdict = "FAIL"
    elif missing or unresolved or not mandatory:
        verdict = "INCONCLUSIVE"
    elif warnings:
        verdict = "WARNING"
    else:
        verdict = "PASS"
    return {
        "status": verdict,
        "required": list(required_ids),
        "optional": list(optional_ids),
        "missing": missing,
        "unresolved": sorted(unresolved),
        "invalid": sorted(invalid),
        "failed": sorted(failed),
        "warnings": sorted(warnings),
    }


def audit_evidence(
    data: Mapping[str, Any],
    *,
    numerical_status: str | None,
    result_status: str | None = None,
    required_checks: Iterable[str] | None = None,
    optional_checks: Iterable[str] = (),
) -> dict[str, Any]:
    """Read legacy audit records, including compact summaries with omitted PASS rows.

    An explicit plan checks identity and multiplicity. Without one the legacy
    contract covers the submitted checks only, and cannot prove completeness.
    """
    checks = data.get("checks", [])
    if not isinstance(checks, list) or not all(isinstance(row, Mapping) for row in checks):
        raise ValueError("Audit checks must be a list of records.")
    counts: Counter[str] = Counter()
    for row in checks:
        status = row.get("status")
        counts[status if isinstance(status, str) and status in STATUSES else "INVALID"] += 1
    issues: list[str] = []
    plan = None
    if required_checks is not None:
        plan = aggregate_checks(
            checks,
            required=required_checks,
            optional=optional_checks,
        )
    elif optional_checks:
        raise ValueError("Optional audit checks require an explicit plan.")
    diagnostic = data.get("diagnostic", {})
    automatic = diagnostic.get("automatic_checks") if isinstance(diagnostic, Mapping) else None
    if data.get("detail") in {"summary", "diagnostic"} and automatic is not None:
        # Compact SolverAudit omits successful element checks. It must keep all issues.
        if not isinstance(automatic, Mapping) or any(
            key not in STATUSES or type(n) is not int or n < 0 for key, n in automatic.items()
        ):
            issues.append("invalid compact counts")
        else:
            for key, n in automatic.items():
                if key == "PASS":
                    if n < counts[key]:
                        issues.append("fewer declared successes than rows")
                    counts[key] = max(n, counts[key])
                elif n != counts[key]:
                    issues.append(f"inconsistent {key} count")
    if isinstance(diagnostic, Mapping) and "issue_checks" in diagnostic:
        reported = diagnostic["issue_checks"]
        if not isinstance(reported, list) or not all(isinstance(row, Mapping) for row in reported):
            issues.append("invalid diagnostic issue list")
        else:

            def issue_keys(rows: list[Mapping[str, Any]]) -> Counter[tuple[str, str]]:
                return Counter((str(row.get("name", row.get("id"))), str(row.get("status"))) for row in rows)

            if plan is not None and any(_identifier(row) is None for row in reported):
                issues.append("invalid diagnostic check identity")
            if issue_keys(reported) != issue_keys([row for row in checks if row.get("status") != "PASS"]):
                issues.append("diagnostic issues differ from audit rows")
    states = [data[k] for k in STATUS_FIELDS if k in data]
    states.extend(state for state in (numerical_status, result_status) if state is not None)
    if data.get("errors"):
        issues.append("nonempty error diagnostics")
    if data.get("warnings"):
        states.append("WARNING")
    if not all(isinstance(state, str) for state in states):
        raise ValueError("Numerical status must be text.")
    numerical = {state.upper() for state in states}
    if numerical & {"ERROR", "FAIL", "FAILED", "REJECTED"} or counts["INVALID"] or issues:
        status = "FAIL"
    elif counts["FAIL"] or (plan and plan["status"] == "FAIL"):
        status = "FAIL"
    elif (
        not numerical.issubset({"PASS", "SUCCESS", "COMPLETED", "WARNING"})
        or not counts.total()
        or (plan["status"] == "INCONCLUSIVE" if plan else any(counts[key] for key in INCOMPLETE))
    ):
        status = "INCONCLUSIVE"
    elif counts["WARNING"] or "WARNING" in numerical or (plan and plan["status"] == "WARNING"):
        status = "WARNING"
    else:
        status = "PASS"
    return {"status": status, "counts": dict(counts), "plan": plan, "issues": issues}
