"""Validate and render the controlled QF Solver capability registry."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
import subprocess
from typing import Any

try:
    from scripts.git_tools import git_command
except ImportError:
    from git_tools import git_command  # type: ignore[no-redef]


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_REGISTRY = ROOT / "qualification" / "capability_registry.json"
DEFAULT_DOCUMENT = ROOT / "docs" / "verification" / "0_2_6" / "capability_coverage.md"
DEFAULT_HISTORICAL_SNAPSHOTS = ROOT / "qualification" / "historical_inventory_snapshots.json"
ACTIVE_V2_REGISTRY = ROOT / "qualification" / "0_2_7" / "capability_registry_v2.json"
CONSOLIDATED_028_REGISTRY = ROOT / "qualification" / "0_2_8" / "consolidated_registry.json"
WP05_GYRO_CONTRACT = ROOT / "qualification" / "0_2_11" / "wp05_gyroscopic_contract.json"
WP06_CAMPBELL_CONTRACT = ROOT / "qualification" / "0_2_11" / "wp06_campbell_contract.json"
EXPERIMENTAL_ELEMENTS = ROOT / "qualification" / "0_3_3" / "experimental_elements.json"
REQUIRED_FIELDS = {
    "CAPABILITY_ID", "DOMAIN", "ELEMENT", "ANALYSIS", "MATERIAL_PHYSICS",
    "PRESENT_IN_CODE", "PUBLIC", "MATURITY", "TESTS", "VNV_LEVEL",
    "026_GATE_OR_WP", "EVIDENCE", "LAST_VERIFIED_SHA", "LIMITATIONS", "STATUS",
}
VNV_LEVELS = {"L0", "L1", "L2", "L3"}
STATUSES = {
    "PRESENT_DEFERRED", "PRESENT_PARTIALLY_MAPPED", "PRESENT_REQUALIFICATION_PENDING",
    "PRESENT_QUALIFIED_BOUNDED",
    "PRESENT_GAP_RECORDED", "OPEN_QUALIFICATION", "EXPERIMENTAL_NOT_QUALIFIED",
    "RESEARCH_DEFERRED", "EXPERIMENTAL_DEFERRED", "NOT_IN_RELEASE_SCOPE",
}
ELEMENT_PATTERN = re.compile(r'^\s*"([A-Z][A-Z0-9]*)": ElementSpec', re.MULTILINE)
ROUTE_PATTERN = re.compile(r'model\.analysis\.type == "([a-z_]+)"')

# Each source sentinel is deliberately narrow: it detects an implemented public
# family or route without attempting to infer maturity from source code.
SOURCE_SENTINELS = {
    "ELE-BEAM2": [("src/solveur/elements/registry.py", '"BEAM2"')],
    "ELE-MITC3": [("src/solveur/elements/registry.py", '"MITC3"')],
    "ELE-MITC4": [("src/solveur/elements/registry.py", '"MITC4"')],
    "ELE-TET4": [("src/solveur/elements/registry.py", '"TET4"')],
    "ELE-TET10": [("src/solveur/elements/registry.py", '"TET10"')],
    "ELE-HEX8": [("src/solveur/elements/registry.py", '"HEX8"')],
    "ELE-HEX20": [("src/solveur/elements/registry.py", '"HEX20"')],
    "ELE-DISCRETE": [("src/solveur/elements/discrete.py", "class")],
    "INF-RBE-CONSTRAINTS": [("src/solveur/core/rbe.py", "Rbe2Definition")],
    "ANA-STATIC": [("src/solveur/core/router.py", '"linear_static"')],
    "ANA-MODAL": [("src/solveur/core/router.py", '"modal"')],
    "ANA-NEWMARK": [("src/solveur/core/router.py", '"transient_dynamic"')],
    "ANA-HARMONIC": [("src/solveur/core/router.py", '"harmonic_response"')],
    "ANA-BUCKLING": [("src/solveur/core/router.py", '"linear_buckling"')],
    "ANA-NONLINEAR-LOAD": [("src/solveur/core/router.py", '"nonlinear_static"')],
    "ANA-GEOMETRIC-NONLINEAR": [("src/solveur/core/router.py", '"geometric_nonlinear_static"')],
    "ANA-ARC-LENGTH": [("src/solveur/core/nonlinear/solver.py", "arc_length")],
    "MAT-ELASTIC": [("src/solveur/materials/solid.py", "SolidMaterial")],
    "MAT-ORTHOTROPIC-LAMINATE": [("src/solveur/materials", "")],
    "MAT-J2-SMALL": [("src/solveur/materials/solid.py", "VonMisesElastoplasticMaterial")],
    "MAT-TL-ELASTIC": [("src/solveur/core/analyses/geometric_nonlinear.py", "TotalLagrangian")],
    "MAT-FINITE-J2": [("src/solveur/elements/solid/total_lagrangian_j2.py", "TotalLagrangianJ2")],
    "MAT-COUPLED-NL": [("src/solveur/core/assembly/nonlinear.py", "TotalLagrangianJ2")],
    "CON-FRICTIONLESS": [("src/solveur/contact/solver.py", "Frictionless")],
    "CON-FRICTION": [("src/solveur/contact/support.py", "friction_coefficient")],
    "INF-MESH-GMSH": [("src/solveur/io/gmsh_importer.py", "")],
    "INF-LOADS-BC": [("src/solveur/core/model.py", "loads")],
    "INF-POST": [("src/solveur/post/stress.py", "")],
    "INF-SPARSE-SCIPY": [("src/solveur/core/assembly", "")],
    "INF-PETSC-SLEPC": [("src/solveur/large/solver.py", "PETSc")],
    "INF-DIAGNOSTICS-FAILURES": [("src/solveur/core/nonlinear/solver.py", "failure")],
    "INF-PERF-SCALING": [("src/solveur/large/profiling.py", "")],
    "INF-EXTERNAL-CORRELATION": [("src/solveur/verification/code_aster_j2.py", "")],
}


def load_registry(path: Path = DEFAULT_REGISTRY) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def load_historical_snapshots(path: Path = DEFAULT_HISTORICAL_SNAPSHOTS) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def _sentinel_exists(path_text: str, token: str) -> bool:
    path = ROOT / path_text
    return path.exists() and (not token or token in path.read_text(encoding="utf-8"))


def _current_source(path_text: str) -> str:
    return (ROOT / path_text).read_text(encoding="utf-8")


def _revision_source(revision: str, path_text: str) -> str:
    completed = subprocess.run(
        [git_command(), "show", f"{revision}:{path_text}"],
        cwd=ROOT,
        capture_output=True,
        check=False,
        text=True,
    )
    if completed.returncode:
        raise RuntimeError(f"Cannot read historical source {revision}:{path_text}: {completed.stderr.strip()}")
    return completed.stdout


def _revision_available(revision: str) -> bool:
    completed = subprocess.run(
        [git_command(), "cat-file", "-e", f"{revision}^{{commit}}"],
        cwd=ROOT,
        capture_output=True,
        check=False,
    )
    return completed.returncode == 0


def _element_names(source: str) -> set[str]:
    return set(ELEMENT_PATTERN.findall(source))


def _analysis_routes(source: str) -> set[str]:
    return set(ROUTE_PATTERN.findall(source))


def _technical_only_current_elements() -> set[str]:
    """Return element families added after the legacy 0.2.6 inventory.

    The legacy audit remains authoritative for the 0.2.6 public inventory, but
    the 0.2.7 foundation may contain a technical, non-public kernel.  Derive
    that exception from the active v2 registry instead of weakening the legacy
    source-sentinel check or adding the new element to the old release record.
    """

    try:
        active = json.loads(ACTIVE_V2_REGISTRY.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        active = {}
    public_anchors = set(active.get("public_capability_ids", []))
    technical_only = {
        record["element_family"]
        for record in active.get("records", [])
        if record.get("record_kind") == "combination"
        and record.get("historical_origin", {}).get("legacy_capability_id") not in public_anchors
    }
    # 0.2.8 records internal feasibility kernels separately from the public
    # 46-combination registry. Presence in the implementation is not
    # sufficient to make a kernel public.
    try:
        consolidated = json.loads(CONSOLIDATED_028_REGISTRY.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        consolidated = {}
    technical_only.update(
        row["element_family"]
        for row in consolidated.get("internal_research_kernels", [])
        if row.get("public_registered") is False and row.get("element_family")
    )
    return technical_only


def _prospective_analysis_routes() -> tuple[set[str], list[str]]:
    """Read explicitly versioned current routes without rewriting the legacy registry."""

    contracts = (
        (WP05_GYRO_CONTRACT, "WP05", "rotating_modal", "ANA-ROTATING-MODAL-WP05"),
        (WP06_CAMPBELL_CONTRACT, "WP06", "campbell", "ANA-CAMPBELL-WP06"),
    )
    routes: set[str] = set()
    errors: list[str] = []
    for path, work_package, analysis, capability_id in contracts:
        if not path.exists():
            continue
        try:
            contract = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as error:
            errors.append(f"{work_package} prospective analysis-route record unavailable: {error}.")
            continue
        record = contract.get("prospective_analysis_route_registration")
        expected = {
            "analysis": analysis,
            "capability_id": capability_id,
            "maturity": "EXPERIMENTAL",
            "qualification_status": "NOT_FORMALLY_QUALIFIED",
            "legacy_registry": "qualification/capability_registry.json",
            "legacy_registry_modified": False,
        }
        if not isinstance(record, dict) or any(record.get(key) != value for key, value in expected.items()):
            errors.append(
                f"{work_package} {analysis} route must remain prospectively registered as EXPERIMENTAL and "
                "NOT_FORMALLY_QUALIFIED without changing the legacy registry."
            )
            continue
        if not record.get("scope"):
            errors.append(f"{work_package} prospective {analysis} route registration must state its bounded scope.")
            continue
        routes.add(analysis)
    return routes, errors


def _experimental_elements() -> tuple[set[str], list[str]]:
    """Check current, bounded registrations separately from the 0.2.6 baseline."""
    def unique(pairs):
        if len(pairs) != len(dict(pairs)):
            raise ValueError("Duplicate experimental element field.")
        return dict(pairs)

    try:
        record = json.loads(EXPERIMENTAL_ELEMENTS.read_text(encoding="utf-8"), object_pairs_hook=unique)
    except (OSError, ValueError) as error:
        return set(), [f"Experimental element inventory unavailable: {error}."]
    expected = {
        "family": "WEDGE15", "nodes": 15, "dofs": ["UX", "UY", "UZ"],
        "maturity": "EXPERIMENTAL", "qualification": "NOT_FORMALLY_QUALIFIED",
        "geometry": "AFFINE_CLASS_A", "method": "direct", "mass": "none",
        "analyses": ["linear_static"], "materials": ["isotropic_3d"],
        "faces": ["TRI6", "TRI6", "QUAD8", "QUAD8", "QUAD8"],
        "legacy_capability_refs": [],
    }
    if record != {"version": "0.3.3", "experimental_elements": [expected]}:
        return set(), ["Missing or inconsistent experimental WEDGE15 registration."]
    return {"WEDGE15"}, []


def validate_registry(registry: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    rows = registry.get("capabilities", [])
    identifiers = [row.get("CAPABILITY_ID") for row in rows]
    if len(identifiers) != len(set(identifiers)):
        errors.append("Duplicate CAPABILITY_ID in capability registry.")
    by_id = {row.get("CAPABILITY_ID"): row for row in rows}
    for row in rows:
        capability_id = row.get("CAPABILITY_ID", "<missing>")
        missing = REQUIRED_FIELDS - row.keys()
        if missing:
            errors.append(f"{capability_id}: missing required fields: {', '.join(sorted(missing))}.")
            continue
        if row["VNV_LEVEL"] not in VNV_LEVELS:
            errors.append(f"{capability_id}: invalid VNV_LEVEL {row['VNV_LEVEL']!r}.")
        if row["STATUS"] not in STATUSES:
            errors.append(f"{capability_id}: invalid STATUS {row['STATUS']!r}.")
        if row["PRESENT_IN_CODE"] and not (row["TESTS"] or row["026_GATE_OR_WP"] or row["LIMITATIONS"]):
            errors.append(f"{capability_id}: implemented capability has no test, gate or limitation justification.")
    for capability_id in registry.get("public_capability_ids", []):
        if capability_id not in by_id:
            errors.append(f"Public capability orphaned from registry: {capability_id}.")
        elif not by_id[capability_id].get("PUBLIC"):
            errors.append(f"Public capability is not marked PUBLIC: {capability_id}.")
    for combination in registry.get("public_analysis_combinations", []):
        element = combination.get("element")
        analysis = combination.get("analysis")
        if element not in by_id or analysis not in by_id:
            errors.append(f"Public element/analysis combination is orphaned: {element} / {analysis}.")
    retired = {row["CAPABILITY_ID"] for row in registry.get("retired_capabilities", [])}
    for capability_id in registry.get("historical_capability_ids", []):
        if capability_id not in by_id and capability_id not in retired:
            errors.append(f"Historical capability silently removed: {capability_id}.")
    for capability_id, sentinels in SOURCE_SENTINELS.items():
        if all(_sentinel_exists(path, token) for path, token in sentinels) and capability_id not in by_id:
            errors.append(f"Implemented capability is unregistered: {capability_id}.")
    current_elements = _element_names(_current_source("src/solveur/elements/registry.py"))
    registered_elements = {
        row["ELEMENT"] for row in rows if row.get("DOMAIN") == "ELEMENT" and row.get("ELEMENT") in current_elements
    }
    technical_only_elements = _technical_only_current_elements()
    experimental, issues = _experimental_elements()
    errors.extend(issues)
    for element in sorted(experimental - current_elements):
        errors.append(f"Experimental element missing from source: {element}.")
    for element in sorted(experimental & (registered_elements | technical_only_elements)):
        errors.append(f"Conflicting experimental element registration: {element}.")
    for element in sorted(current_elements - registered_elements - technical_only_elements - experimental):
        errors.append(f"Public element family is unregistered: {element}.")
    current_routes = _analysis_routes(_current_source("src/solveur/core/router.py"))
    prospective_routes, prospective_errors = _prospective_analysis_routes()
    errors.extend(prospective_errors)
    registered_routes = {row["ANALYSIS"] for row in rows if row.get("DOMAIN") == "ANALYSIS"} | prospective_routes
    for route in sorted(current_routes - registered_routes):
        errors.append(f"Public analysis route is unregistered: {route}.")
    try:
        snapshots = load_historical_snapshots()["snapshots"]
    except (OSError, KeyError, json.JSONDecodeError) as error:
        errors.append(f"Historical inventory snapshots unavailable: {error}.")
        snapshots = []
    snapshots_by_tag = {snapshot.get("tag"): snapshot for snapshot in snapshots}
    release_tags = {release.get("tag") for release in registry.get("historical_releases", [])}
    for tag in sorted(set(snapshots_by_tag) - release_tags):
        errors.append(f"Historical inventory snapshot is not registered: {tag}.")
    for release in registry.get("historical_releases", []):
        snapshot = snapshots_by_tag.get(release.get("tag"))
        if snapshot is None:
            errors.append(f"Historical inventory snapshot missing for {release.get('tag')!r}.")
            continue
        if release.get("sha") != snapshot.get("sha"):
            errors.append(f"Historical release SHA changed unexpectedly for {release['tag']}.")
        historical_elements = set(snapshot.get("elements", []))
        historical_routes = set(snapshot.get("analysis_routes", []))
        if historical_elements != set(release["elements"]):
            errors.append(f"Historical element inventory changed unexpectedly for {release['tag']}.")
        if historical_routes != set(release["analysis_routes"]):
            errors.append(f"Historical analysis inventory changed unexpectedly for {release['tag']}.")
        if _revision_available(release["sha"]):
            source_paths = snapshot.get("source_paths", {})
            try:
                observed_elements = _element_names(_revision_source(release["sha"], source_paths["elements"]))
                observed_routes = _analysis_routes(_revision_source(release["sha"], source_paths["analysis_routes"]))
            except (KeyError, RuntimeError) as error:
                errors.append(f"Cannot verify historical snapshot {release['tag']}: {error}")
            else:
                if observed_elements != historical_elements:
                    errors.append(f"Historical source disagrees with controlled element snapshot for {release['tag']}.")
                if observed_routes != historical_routes:
                    errors.append(f"Historical source disagrees with controlled analysis snapshot for {release['tag']}.")
        for element in sorted(historical_elements - current_elements):
            errors.append(f"Historical element family removed without retirement evidence: {element} from {release['tag']}.")
        for route in sorted(historical_routes - current_routes):
            errors.append(f"Historical analysis route removed without retirement evidence: {route} from {release['tag']}.")
    return errors


def render_document(registry: dict[str, Any]) -> str:
    rows = registry["capabilities"]
    counts = {level: sum(row["VNV_LEVEL"] == level for row in rows) for level in sorted(VNV_LEVELS)}
    g05_gaps = (
        "The G05-B family campaign covers TET4, TET10, HEX8, HEX20, BEAM2, MITC3/MITC3+, MITC4 and discrete; "
        "refinement policies are OWNER_APPROVED_BOUNDED and the Owner closed G05 as PASS_WITH_LIMITATIONS."
    )
    lines = [
        "# Capability Coverage Register",
        "",
        "This generated view is derived from `qualification/capability_registry.json`, the controlled source of truth. "
        "Code presence is never interpreted as qualification.",
        "",
        "## Baseline",
        "",
        f"- Registry: `{registry['registry_id']}`",
        f"- Historical qualified source: `{registry['historical_baseline']['qualified_source_sha']}`",
        f"- Capability count: {len(rows)}; public mappings: {len(registry['public_capability_ids'])}",
        f"- Public element-analysis combinations: {len(registry['public_analysis_combinations'])}",
        f"- V&V distribution: L0={counts['L0']}, L1={counts['L1']}, L2={counts['L2']}, L3={counts['L3']}",
        "",
        "## Maturity Meaning",
        "",
        "- **L0**: code/inventory only. **L1**: executable smoke or route evidence. **L2**: quantitative verification. "
        "**L3**: bounded qualification backed by recorded evidence.",
        "- `EXPERIMENTAL`, `RESEARCH`, and `NOT_IN_RELEASE_SCOPE` remain visible even when code and historical tests exist.",
        "",
        "## Capability To Gate Matrix",
        "",
        "| ID | Domain | Element | Analysis | Maturity | V&V | 0.2.6 gate/WP | Status |",
        "| --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for row in rows:
        lines.append(
            f"| `{row['CAPABILITY_ID']}` | {row['DOMAIN']} | {row['ELEMENT']} | {row['ANALYSIS']} | "
            f"{row['MATURITY']} | {row['VNV_LEVEL']} | `{row['026_GATE_OR_WP']}` | {row['STATUS']} |"
        )
    lines.extend([
        "",
        "## Element x Analysis Coverage",
        "",
        "| Family | Static | Modal | Newmark | Harmonic | Buckling | Load-control | Geometric | 0.2.6 gap |",
        "| --- | --- | --- | --- | --- | --- | --- | --- |",
        "| BEAM2 | code/tests | G05-B verified | G05-B verified | G05-B verified | n/a | n/a | n/a | G05 bounded; other scopes separate |",
        "| MITC3 | READY corpus | G05-B verified | G05-B verified | G05-B verified | n/a | n/a | n/a | external deck pending |",
        "| MITC4 | READY corpus | G05-B verified | G05-B verified | G05-B verified | n/a | n/a | n/a | external deck pending |",
        "| TET4 | READY corpus | G05-B verified | G05-B verified | G05-B verified | READY/planned | READY | bounded evidence | external coverage bounded |",
        "| TET10 | READY/planned | G05-B verified | G05-B verified | G05-B verified | planned | READY/planned | research route | external deck pending |",
        "| HEX8 | READY/planned | G05-B verified | G05-B verified | G05-B verified | planned | READY/planned | bounded evidence | external deck pending |",
        "| HEX20 | READY/planned | G05-B verified | G05-B verified | G05-B verified | planned | READY/planned | research route | external deck pending |",
        "| Discrete | READY/planned | G05-B verified | G05-B verified | G05-B verified | n/a | n/a | n/a | G05 bounded; other scopes separate |",
        "",
        "## G05-B Integration And Open Gaps",
        "",
        "- `G05-B` is supplemented by an all-family campaign with MOD 14, DYN 32 and HAR 12 controlled cases. The Owner closed `026-G05` as `PASS_WITH_LIMITATIONS`.",
        "- The family campaign executes MOD 14, DYN 32 time-level cases and HAR 12 across all eight requested family rows. See `0_2_6_g05_family_coverage.md`; external correlation remains bounded.",
        f"- {g05_gaps}",
        "- The modal mesh, Newmark time-refinement, and harmonic frequency-refinement policies are `OWNER_APPROVED_BOUNDED`; their closeout is recorded in `owner_decisions.json`.",
        "",
        "## Historical Continuity",
        "",
        "All capabilities tracked from 0.2.5a0 remain represented. No historical capability is silently retired. "
        "Historical tests that have not yet been mapped into a 0.2.6 READY case are recorded as explicit gaps, rather than treated as lost evidence or a current qualification claim.",
        "",
        "| Capability | Historical reference | Current maturity | Continuity assessment |",
        "| --- | --- | --- | --- |",
    ])
    for row in rows:
        reference = "0.2.5 recorded" if row["LAST_VERIFIED_SHA"] == registry["historical_baseline"]["qualified_source_sha"] else "0.2.6 supplemental/current"
        gap = "explicit 0.2.6 mapping gap" if "GAP" in row["STATUS"] else "present; no silent maturity downgrade"
        lines.append(f"| `{row['CAPABILITY_ID']}` | {reference} | {row['MATURITY']} | {gap} |")
    lines.extend([
        "",
        "No capability is removed, renamed, or retired in this foundation registry. Any future removal must enter `retired_capabilities` with a rationale and retained evidence reference; the audit otherwise fails.",
        "",
        "| Release | SHA | Element inventory | Analysis routes |",
        "| --- | --- | --- | --- |",
    ])
    for release in registry["historical_releases"]:
        lines.append(
            f"| `{release['tag']}` | `{release['sha']}` | {', '.join(release['elements'])} | "
            f"{', '.join(release['analysis_routes'])} |"
        )
    lines.extend([
        "",
        "The audit validates a versioned historical inventory snapshot and, when the historical Git object is available, cross-checks the recorded source paths. "
        "It fails if the recorded inventory changes, if a released family or route disappears without a retirement record, or if the current source adds an element family or analysis route without a registry entry.",
        "",
        "## Anti-Forgetting Contract",
        "",
        "`scripts/audit_capability_registry.py --check` fails on duplicate IDs, missing required fields, orphan public claims, unregistered source sentinels, silent historical removal, or an implemented capability lacking a test, gate, or limitation justification. "
        "It intentionally does not require L3 for every capability.",
    ])
    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--registry", type=Path, default=DEFAULT_REGISTRY)
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--write-document", action="store_true")
    arguments = parser.parse_args()
    registry = load_registry(arguments.registry)
    errors = validate_registry(registry)
    if errors:
        print("\n".join(errors))
        return 1
    if arguments.write_document:
        DEFAULT_DOCUMENT.write_text(render_document(registry), encoding="utf-8")
    print(f"Capability registry PASS: {len(registry['capabilities'])} entries.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
