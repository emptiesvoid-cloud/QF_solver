"""Read-only admission of complete, identity-bound coverage receipts.

No solveur code is imported or executed. Coverage data are combined before
thresholds; raw data and receipts remain unmodified. Authenticating receipt
producers and authorizing scientific work remain separate responsibilities.
"""
from __future__ import annotations

import hashlib
import json
import tempfile
from pathlib import Path

import coverage


class EvidenceError(ValueError):
    """Incomplete, inconsistent or failing evidence."""


IDENTITY_FIELDS = ("repository", "source_commit", "source_tree", "event", "run_id",
                   "run_attempt", "coverage_version", "coverage_config_sha256",
                   "dependency_lock_sha256", "source_inventory_sha256")


def digest(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def validate_receipts(catalogue: dict, receipts: list[dict], expected: dict, evidence_root: Path) -> list[Path]:
    partitions = catalogue.get("partitions")
    optional = catalogue.get("optional_skips", {})
    if not isinstance(partitions, dict) or not partitions or not isinstance(optional, dict):
        raise EvidenceError("catalogue partitions or omissions are missing")
    all_nodes = []
    for name, nodes in partitions.items():
        if not isinstance(name, str) or not isinstance(nodes, list) or not nodes or not all(isinstance(n, str) for n in nodes):
            raise EvidenceError("partition catalogue is invalid")
        all_nodes.extend(nodes)
    if len(all_nodes) != len(set(all_nodes)):
        raise EvidenceError("catalogue contains duplicate nodeids")
    if any(node not in set(all_nodes) or not isinstance(reason, str) or not reason for node, reason in optional.items()):
        raise EvidenceError("optional omission is not bound to a known case and reason")
    if not isinstance(receipts, list) or len(receipts) != len(partitions):
        raise EvidenceError("campaign incomplete: missing or extra partition receipt")
    if any(field not in expected or expected[field] in (None, "") for field in IDENTITY_FIELDS):
        raise EvidenceError("expected identity is incomplete")
    if expected["coverage_version"] != coverage.__version__:
        raise EvidenceError("coverage version differs from runtime")
    seen, files = set(), []
    evidence_root = evidence_root.resolve(strict=True)
    for receipt in receipts:
        name = receipt.get("partition")
        if name not in partitions or name in seen:
            raise EvidenceError("partition missing, duplicate or unexpected")
        seen.add(name)
        identity = receipt.get("identity", {})
        if any(identity.get(field) != expected[field] for field in IDENTITY_FIELDS):
            raise EvidenceError(f"{name}: identity does not match the event")
        if receipt.get("complete") is not True:
            raise EvidenceError(f"{name}: incomplete or interrupted partition")
        results = receipt.get("results")
        if not isinstance(results, list):
            raise EvidenceError(f"{name}: terminal results missing")
        ids = [row.get("nodeid") for row in results if isinstance(row, dict)]
        if len(ids) != len(results) or len(ids) != len(set(ids)) or set(ids) != set(partitions[name]):
            raise EvidenceError(f"{name}: missing, extra or duplicate test result")
        for row in results:
            if row.get("outcome") == "PASS":
                continue
            if row.get("outcome") == "SKIPPED" and optional.get(row["nodeid"]) == row.get("reason") and row.get("reason"):
                continue
            raise EvidenceError(f"{name}: required case not passed or omission not authorized")
        rel = receipt.get("coverage_file")
        if not isinstance(rel, str) or not rel or Path(rel).is_absolute() or ".." in Path(rel).parts:
            raise EvidenceError(f"{name}: invalid coverage path")
        path = (evidence_root / rel).resolve(strict=True)
        if evidence_root not in path.parents or not path.is_file() or path.stat().st_size > 128 * 1024**2:
            raise EvidenceError(f"{name}: coverage file outside evidence or too large")
        if digest(path) != receipt.get("coverage_sha256"):
            raise EvidenceError(f"{name}: coverage digest mismatch")
        data = coverage.CoverageData(basename=str(path))
        data.read()
        if not data.has_arcs() or not data.measured_files():
            raise EvidenceError(f"{name}: missing branch coverage data")
        files.append(path)
    return files


def combine_and_check(catalogue: dict, receipts: list[dict], expected: dict, evidence_root: Path,
                      source_root: Path, source_inventory: dict[str, str], p0_modules: list[str], config_path: Path,
                      *, global_min: int = 80, p0_min: int = 90) -> dict:
    if type(global_min) is not int or type(p0_min) is not int or global_min < 80 or p0_min < 90:
        raise EvidenceError("coverage thresholds cannot be lowered")
    if not p0_modules or len(set(p0_modules)) != len(p0_modules):
        raise EvidenceError("P0 module list missing or duplicated")
    files = validate_receipts(catalogue, receipts, expected, evidence_root)
    config_path = config_path.resolve(strict=True)
    if not config_path.is_file() or digest(config_path) != expected["coverage_config_sha256"]:
        raise EvidenceError("coverage configuration digest mismatch")
    source_root = source_root.resolve(strict=True)
    paths = [p for p in source_root.rglob("*.py") if p.is_file()]
    if any(p.is_symlink() for p in paths):
        raise EvidenceError("source inventory contains a symlink")
    found = {p.relative_to(source_root).as_posix(): digest(p) for p in paths}
    if not found or found != source_inventory:
        raise EvidenceError("source inventory differs from the frozen source")
    inventory_digest = hashlib.sha256(json.dumps(source_inventory, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    if expected["source_inventory_sha256"] != inventory_digest:
        raise EvidenceError("source inventory digest mismatch")
    for path in files:
        data = coverage.CoverageData(basename=str(path))
        data.read()
        for name in data.measured_files():
            resolved = Path(name).resolve(strict=True)
            if source_root not in resolved.parents or resolved.relative_to(source_root).as_posix() not in source_inventory:
                raise EvidenceError("coverage contains a file outside the frozen source inventory")
    temp_parent = Path(tempfile.gettempdir()).resolve()
    temporary = tempfile.TemporaryDirectory(prefix="qf-coverage-031-", dir=temp_parent)
    try:
        folder = Path(temporary.name).resolve()
        if folder.parent != temp_parent or not folder.name.startswith("qf-coverage-031-"):
            raise EvidenceError("unsafe temporary coverage directory")
        cov = coverage.Coverage(data_file=str(folder / ".coverage"), config_file=str(config_path))
        if not cov.get_option("run:branch"):
            raise EvidenceError("coverage configuration must measure branches")
        combined = cov.get_data()
        for path in files:
            part = coverage.CoverageData(basename=str(path))
            part.read()
            combined.update(part)
        combined.write()
        output = folder / "coverage.json"
        cov.json_report(outfile=str(output), ignore_errors=False)
        report = json.loads(output.read_text(encoding="utf-8"))
        totals = report["totals"]
        total = totals["num_statements"] + totals["num_branches"]
        covered = totals["covered_lines"] + totals["covered_branches"]
        if total <= 0 or covered * 100 < total * global_min:
            raise EvidenceError(f"combined global coverage below {global_min}%: {covered}/{total}")
        p0 = {}
        for module in p0_modules:
            matches = [item["summary"] for name, item in report["files"].items()
                       if name.replace("\\", "/").endswith(module)]
            if len(matches) != 1:
                raise EvidenceError("P0 module coverage missing or ambiguous: " + module)
            item = matches[0]
            denominator = item["num_statements"] + item["num_branches"]
            numerator = item["covered_lines"] + item["covered_branches"]
            if denominator <= 0 or numerator * 100 < denominator * p0_min:
                raise EvidenceError(f"P0 coverage below {p0_min}%: {module}")
            p0[module] = {"covered": numerator, "total": denominator}
        return {"status": "PASS", "covered": covered, "total": total, "p0": p0,
                "partitions": sorted(catalogue["partitions"]),
                "scope": "combined compatible supplied receipts; producer authentication remains separate"}
    finally:
        if Path(temporary.name).resolve().parent != temp_parent:
            raise EvidenceError("refusing cleanup outside temporary directory")
        temporary.cleanup()
