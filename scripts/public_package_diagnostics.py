"""Identify inherited scan findings without granting distribution clearance."""

from __future__ import annotations

import ast
import hashlib
import re
from typing import Any

if __package__:
    from scripts.review_vocabulary import FORBIDDEN_TERMS
else:
    from review_vocabulary import FORBIDDEN_TERMS  # type: ignore[no-redef]


_CONSUMER = "src/qf_solver/archive_tools/archive_consumer.py"
_J2 = "src/solveur/verification/j2_multifamily_performance.py"
_BINDINGS: dict[str, dict[str, Any]] = {
    _CONSUMER: {
        "sha256": "3e1d754d684f837aa9a166e67b0609a04869594e50f0c4bcb2053c0307052b95",
        "identifier": "review_vocabulary", "line": 0, "occurrences": 1,
        "meaning": "Description of a readable decimal in the historical contract",
    },
    _J2: {
        "sha256": "dc85f9432e915e87140a05498cff3de15f3400ea95e2ae301727ef72dc096e89",
        "identifier": "internal_workflow", "line": 27, "occurrences": 1,
        "value": "codex/wp13-r2-multifamily", "meaning": "Historical execution branch guard",
    },
}


def _j2_guard_uses_value(payload: bytes, value: str) -> bool:
    """Require the literal assignment and the comparison that enforces it."""
    tree = ast.parse(payload)
    assignments = [
        node for node in tree.body if isinstance(node, ast.Assign)
        and any(isinstance(target, ast.Name) and target.id == "EXPECTED_BRANCH" for target in node.targets)
    ]
    guards = [
        node for node in ast.walk(tree) if isinstance(node, ast.If)
        and isinstance(node.test, ast.Compare)
        and isinstance(node.test.left, ast.Name) and node.test.left.id == "branch"
        and len(node.test.ops) == 1 and isinstance(node.test.ops[0], ast.NotEq)
        and len(node.test.comparators) == 1 and isinstance(node.test.comparators[0], ast.Name)
        and node.test.comparators[0].id == "EXPECTED_BRANCH"
        and any(isinstance(child, ast.Raise) for child in node.body)
    ]
    return (len(assignments) == 1 and isinstance(assignments[0].value, ast.Constant)
            and assignments[0].value.value == value and len(guards) == 1)


def diagnose_inherited_findings(
    payloads: dict[str, bytes], scan: dict[str, Any], source_names: dict[str, str],
) -> dict[str, Any]:
    """Match findings to exact source bytes for one source or archive scan.

    The raw scan remains authoritative and unchanged. Matching records describe
    the findings for independent review and never grant publication approval.
    `source_names` maps each scanned path to its original source path.
    """
    findings = scan.get("findings")
    if not isinstance(findings, list) or scan.get("status") != ("FAIL" if findings else "PASS"):
        raise ValueError("Inconsistent raw scan result.")
    matched, unexpected = [], []
    seen: set[tuple[str, str, int]] = set()
    for finding in findings:
        path, identifier, line = finding.get("path"), finding.get("identifier"), finding.get("line")
        original = source_names.get(path)
        binding = _BINDINGS.get(original or "")
        key = (original or "", str(identifier), line)
        valid = (binding is not None and path in payloads and key not in seen
                 and identifier == binding["identifier"] and line == binding["line"]
                 and hashlib.sha256(payloads[path]).hexdigest() == binding["sha256"])
        if valid and binding is not None:
            content = payloads[path].decode("utf-8")
            if original == _CONSUMER:
                count = sum(content.casefold().count(term) for term in FORBIDDEN_TERMS)
                valid = count == binding["occurrences"]
            else:
                value = binding["value"]
                count = len(re.findall(re.escape(value), content))
                valid = (count == binding["occurrences"] and _j2_guard_uses_value(payloads[path], value))
        if valid and binding is not None:
            seen.add(key)
            matched.append({"path": path, "source_path": original, **binding})
        else:
            unexpected.append(finding)
    for path, original in sorted(source_names.items()):
        binding = _BINDINGS.get(original)
        if binding is None:
            continue
        expected_key = (original, binding["identifier"], binding["line"])
        if expected_key not in seen:
            unexpected.append({"path": path, "identifier": "inherited_binding_not_matched",
                               "line": binding["line"]})
    return {
        "technical_status": "FAIL" if unexpected else "MATCHED" if matched else "NO_FINDINGS",
        "distribution_decision": "HOLD_INDEPENDENT_REVIEW" if matched or unexpected else "NO_FINDINGS",
        "raw_scan_status": scan["status"], "matched": matched, "unexpected": unexpected,
        "publication_authorized": False,
    }
