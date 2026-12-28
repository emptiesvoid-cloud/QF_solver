"""Reconcile complementary release inventories without granting execution credit.

The historical composition is a catalogue of scope, not a transferable receipt.
A draft must be reviewed against the current source, exact test dependencies and
resource provenance before a separate authenticated admission can use it.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path, PurePosixPath
import re

GROUPS = ("wp14", "mitc4", "engineering", "cli", "benchmark", "documentation")
INVENTORIES = ("engineering", "benchmark", "documentation")
SCHEMA = "qf-release-composition/1"
SHA = re.compile(r"[0-9a-f]{64}")
NODE = re.compile(r"(?P<path>tests/(?:[A-Za-z0-9_]+/)*test_[A-Za-z0-9_]+\.py)::[A-Za-z0-9_]+(?:::[A-Za-z0-9_]+)*(?:\[[^\r\n\x00]*\])?")
M2J = re.compile(r"(?i)(?:^|[^a-z0-9])m2[-_ ]?j(?:$|[^a-z0-9])")
CAPABILITIES = frozenset(("software", "mechanics", "documentation", "cli", "benchmark", "wp14", "mitc4"))


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def safe_path(root: Path, name: str) -> Path:
    if not isinstance(name, str):
        raise ValueError("missing dependency path")
    p = PurePosixPath(name)
    if not name or "\\" in name or p.is_absolute() or ".." in p.parts or ":" in name or p.as_posix() != name:
        raise ValueError(f"unsafe dependency path: {name}")
    root = root.resolve(strict=True)
    target = root.joinpath(*p.parts)
    if target.resolve() != target or not target.is_file():
        raise ValueError(f"missing or linked dependency: {name}")
    return target


def legacy_inventory(history: dict) -> dict:
    """Read the historical contract without interpreting historical PASS as current."""
    selected = history["select"]
    inventories = {
        "engineering": dict(history["extra"]),
        "benchmark": dict(history["benchmark"]),
        "documentation": dict(history["documentation"]),
    }
    groups = {name: list(selected.get(name, [])) for name in GROUPS}
    groups["mitc4"] = list(history["mitc4"])
    # CLI commands are a separate contract and must be specified for each candidate.
    return {"groups": groups, "inventory": inventories, "exclusions": list(history["exclusions"])}


def draft(history: dict, root: Path, source_tree: str, reference_nodes: list[str]) -> dict:
    """Create review inputs only. Unknown dependencies and capabilities remain unresolved."""
    old = legacy_inventory(history)
    ids = set().union(*(set(old["inventory"][k]) for k in INVENTORIES))
    ids.update(n for k in ("wp14", "engineering", "benchmark", "documentation") for n in old["groups"][k])
    nodes = {}
    for node in sorted(ids):
        match = NODE.fullmatch(node)
        if not match:
            raise ValueError(f"invalid node: {node}")
        path = match["path"]
        try:
            fingerprint = digest(safe_path(root, path))
        except ValueError:
            fingerprint = None
        nodes[node] = {"path": path, "sha256": fingerprint, "capabilities": [], "dependencies": {}}
    return {"schema": SCHEMA, "source_tree": source_tree, "reference_nodes": reference_nodes,
            **old, "nodes": nodes, "resources": {}, "dispositions": {}, "m2j": 0}


def reconcile(history: dict, candidate: dict, *, root: Path, wp14: Path | None = None) -> dict:
    """Check completeness and bytes; return review findings, never execution permission.

    Every historical inventory change needs a reason. Every current selected
    test must bind its module, declared dependencies and scientific capabilities.
    Resource rights and runtime dependency closure require independent review.
    """
    if candidate.get("schema") != SCHEMA or type(candidate.get("m2j")) is not int or candidate["m2j"] != 0:
        raise ValueError("invalid schema or M2-J credits")
    tree = candidate.get("source_tree")
    if not isinstance(tree, str) or not re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", tree):
        raise ValueError("invalid source tree")
    old = legacy_inventory(history)
    groups = candidate["groups"]
    if set(groups) != set(GROUPS) or any(not isinstance(groups[k], list) for k in GROUPS):
        raise ValueError("missing or unknown composition group")
    if any(len(groups[k]) != len(set(groups[k])) for k in GROUPS):
        raise ValueError("duplicate within group")
    selected = [n for k in ("wp14", "engineering", "benchmark", "documentation") for n in groups[k]]
    if len(selected) != len(set(selected)):
        raise ValueError("duplicate selected test")
    reference = candidate["reference_nodes"]
    if not isinstance(reference, list) or len(reference) != len(set(reference)):
        raise ValueError("invalid reference")
    # Any overlap requires an explicit candidate decision. Never count it twice.
    overlap = sorted(set(selected) & set(reference))
    issues = []
    renew = []
    inventories = candidate["inventory"]
    if set(inventories) != set(INVENTORIES):
        raise ValueError("invalid inventory sections")
    decisions = candidate["dispositions"]
    changes = []
    for key in INVENTORIES:
        prior, current = old["inventory"][key], inventories[key]
        for node in sorted(set(prior) | set(current)):
            if prior.get(node) != current.get(node):
                entry = key + ":" + node
                changes.append(entry)
                if not isinstance(decisions.get(entry), str) or not decisions[entry].strip():
                    issues.append("unreviewed inventory change: " + entry)
    if set(decisions) - set(changes):
        raise ValueError("disposition for unchanged or unknown entry")
    for key in INVENTORIES:
        allowed = set(inventories[key])
        if not set(groups[key]) <= allowed:
            raise ValueError("selected outside inventory: " + key)
        # Existing B_ and E_FAST classifications remain visible, including exclusions.
    for node in selected:
        match = NODE.fullmatch(node)
        if not match or M2J.search(node):
            raise ValueError("invalid or forbidden selected node: " + node)
        if not static_node_exists(root, node):
            raise ValueError("missing selected function: " + node)
        if "[" in node:
            issues.append("parameter collection must be authenticated: " + node)
        record = candidate["nodes"].get(node)
        if not isinstance(record, dict) or record.get("path") != match["path"]:
            raise ValueError("missing node binding: " + node)
        caps = record.get("capabilities")
        if not isinstance(caps, list) or len(caps) != len(set(caps)) or set(caps) - CAPABILITIES:
            raise ValueError("unknown or forbidden capability: " + node)
        if not caps:
            issues.append("unreviewed capabilities: " + node)
        if not record["dependencies"]:
            issues.append("dependency closure not reviewed: " + node)
        bindings = {record["path"]: record.get("sha256"), **record["dependencies"]}
        if record["path"] in record["dependencies"]:
            raise ValueError("duplicate module binding")
        valid = True
        for path, expected in bindings.items():
            try:
                actual = digest(safe_path(root, path))
            except ValueError:
                actual = None
            if not isinstance(expected, str) or not SHA.fullmatch(expected) or actual != expected:
                issues.append("unbound or changed dependency: " + path)
                valid = False
        # All selected cases need new execution or separately authenticated transfer.
        renew.append({"node": node, "dependencies_match": valid, "credit": "NONE"})
    resources = candidate["resources"]
    if set(resources) != REQUIRED_RESOURCES:
        issues.append("resource inventory must contain exactly the required entries")
    for name, record in resources.items():
        try:
            if name == "wp14_archive":
                actual = wp14_hash(root, wp14) if wp14 is not None and record["path"] is None else None
            else:
                actual = digest(safe_path(root, record["path"]))
        except (ValueError, KeyError):
            actual = None
        if actual != record.get("sha256") or actual is None:
            issues.append("unverified resource: " + name)
        elif record.get("state") != "REVIEWED":
            issues.append("resource bytes matched, independent review required: " + name)
    for node in overlap:
        issues.append("reference overlap requires disposition: " + node)
    for key in ("mitc4", "cli"):
        if not groups[key]:
            issues.append("missing command or observable catalogue: " + key)
    if M2J.search(json.dumps(groups, ensure_ascii=False)) or M2J.search(json.dumps(resources, ensure_ascii=False)):
        raise ValueError("M2-J in selected scope")
    if groups["cli"] != list(CLI_ROUTES):
        issues.append("CLI route contract differs from reviewed routes")
    if groups["mitc4"] != old["groups"]["mitc4"]:
        issues.append("MITC4 observable changes require independent review")
    for key in ("wp14", "engineering", "benchmark", "documentation"):
        if groups[key] != old["groups"][key]:
            issues.append("selection changed and requires independent review: " + key)
    return {"status": "REVIEW_ONLY", "source_tree": tree, "execution_credit": 0, "m2j_credits": 0,
            "groups": {k: len(groups[k]) for k in GROUPS}, "inventory_changes": changes,
            "renew_or_authenticate": renew, "issues": sorted(set(issues)),
            "limitations": ["Source tree and dependency closure must be independently authenticated",
                            "Historical outcomes and skips confer no current execution credit",
                            "Runtime, permissions, thresholds and budgets require separate admission"]}

REQUIRED_RESOURCES = frozenset(("wp14_archive", "wp14_manifest", "runtime_lock", "documentation_inputs", "cli_routes"))
WP_MANIFEST = "qualification/0_2_9/wp14/wp14_r23_recovered_evidence_manifest.json"


def wp14_hash(root: Path, path: Path) -> str:
    """Verify the original external archive without importing it into a Git checkout."""
    import zipfile

    if __package__:
        from .prepare_wp14_recovered_evidence import EXPECTED_ARCHIVE_SHA256, EXPECTED_MANIFEST_SHA256
    else:
        from prepare_wp14_recovered_evidence import EXPECTED_ARCHIVE_SHA256, EXPECTED_MANIFEST_SHA256

    if (path.is_symlink() or not path.is_file() or path.resolve().is_relative_to(root.resolve())
            or path.stat().st_size > 1024**2 or digest(path) != EXPECTED_ARCHIVE_SHA256):
        raise ValueError("wrong or non-external archive")
    manifest = read_json(safe_path(root, WP_MANIFEST), EXPECTED_MANIFEST_SHA256)
    expected = {entry["archive_path"]: entry for entry in manifest["files"]}
    with zipfile.ZipFile(path) as archive:
        names = archive.namelist()
        if len(expected) != len(manifest["files"]) or len(names) != len(expected) or set(names) != set(expected):
            raise ValueError("archive member mismatch")
        for name, entry in expected.items():
            if (archive.getinfo(name).file_size != entry["size_bytes"]
                    or hashlib.sha256(archive.read(name)).hexdigest() != entry["sha256"]):
                raise ValueError("archive payload mismatch")
    return EXPECTED_ARCHIVE_SHA256


CLI_ROUTES = (
    "compileall", "qf_solver.py verify --quick", "mitc4_solver.py verify --quick",
    "qf_solver.py verify-tet10",
)


def git(root: Path, *args: str) -> bytes:
    import subprocess

    return subprocess.check_output(["git", "--no-replace-objects", *args], cwd=root)


def git_inventory(root: Path, revision: str) -> tuple[str, dict[str, str]]:
    if not re.fullmatch(r"[0-9a-f]{40}", revision):
        raise ValueError("full Git commit required")
    if git(root, "rev-parse", "--verify", revision + "^{commit}").decode().strip() != revision:
        raise ValueError("not a commit")
    tree = git(root, "rev-parse", revision + "^{tree}").decode().strip()
    files = {}
    for entry in git(root, "ls-tree", "-r", "-z", revision, "--", "tests").split(b"\0"):
        if not entry:
            continue
        header, name = entry.split(b"\t", 1)
        mode, kind, oid = header.decode().split()
        if mode == "100644" and kind == "blob":
            files[name.decode("utf-8")] = oid
    return tree, files


def blob_id(path: Path) -> str:
    content = path.read_bytes()
    return hashlib.sha1(f"blob {len(content)}\0".encode() + content).hexdigest()


def static_node_exists(root: Path, node: str) -> bool:
    """Verify the declared function without importing tests or executing fixtures.

    Parameter IDs require a separate exact collection receipt.
    """
    import ast

    match = NODE.fullmatch(node)
    if not match:
        return False
    names = node.split("[", 1)[0].split("::")[1:]
    scope = ast.parse(safe_path(root, match["path"]).read_bytes()).body
    for name in names[:-1]:
        cls = next((n for n in scope if isinstance(n, ast.ClassDef) and n.name == name), None)
        if cls is None:
            return False
        scope = cls.body
    return any(isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name == names[-1] for n in scope)


def read_json(path: Path, expected: str | None = None) -> dict:
    if path.stat().st_size > 16 * 1024**2:
        raise ValueError("inventory exceeds size limit")
    raw = path.read_bytes()
    if expected is not None and (not SHA.fullmatch(expected) or hashlib.sha256(raw).hexdigest() != expected):
        raise ValueError("inventory digest mismatch")

    def unique(pairs):
        obj = {}
        for key, value in pairs:
            if key in obj:
                raise ValueError("duplicate JSON key")
            obj[key] = value
        return obj

    return json.loads(raw, object_pairs_hook=unique)


def main() -> None:
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("draft", "check"))
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--source", required=True, help="full frozen Git commit")
    parser.add_argument("--history", type=Path, required=True)
    parser.add_argument("--history-sha256", required=True)
    parser.add_argument("--reference", type=Path, required=True, help="current main-software-scope.json")
    parser.add_argument("--reference-sha256", required=True)
    parser.add_argument("--collection", type=Path, help="prospective reference collection")
    parser.add_argument("--dispositions", type=Path)
    parser.add_argument("--wp14-archive", type=Path, help="external original; never copied to Git")
    parser.add_argument("--candidate", type=Path)
    parser.add_argument("--output", type=Path, required=True, help="new file outside checkout")
    args = parser.parse_args()
    root = args.root.resolve(strict=True)
    out = args.output.resolve()
    if out.is_relative_to(root) or out.exists():
        raise ValueError("output must be a new file outside the checkout")
    history = read_json(args.history, args.history_sha256)
    reference = read_json(args.reference, args.reference_sha256)["profiles"]["quality-reference"]["nodeids"]
    tree, files = git_inventory(root, args.source)
    # Verify the reference catalogue against the source, too.
    ref_bytes = git(root, "show", args.source + ":.github/ci/main-software-scope.json")
    if hashlib.sha256(ref_bytes).hexdigest() != args.reference_sha256:
        raise ValueError("reference catalogue is not from source")
    if bool(args.collection) != bool(args.dispositions):
        raise ValueError("both collection and dispositions required")
    if args.collection is not None:
        from qf_cicd_release.contract import assemble

        plan, _, profiles = assemble(root, read_json(args.collection), read_json(args.dispositions))
        if plan["source"]["commit"] != args.source:
            raise ValueError("frozen reference differs from target")
        reference = profiles["quality-reference"]["nodeids"]
    if args.action == "draft":
        result = draft(history, root, tree, reference)
        result["groups"]["cli"] = list(CLI_ROUTES)
        result["resources"] = {name: {"path": None, "sha256": None, "state": "MISSING"}
                               for name in sorted(REQUIRED_RESOURCES)}
        for key, path in (("runtime_lock", "requirements/baseline-standard.txt"),
                          ("documentation_inputs", "requirements/baseline-docs.txt"),
                          ("wp14_manifest", WP_MANIFEST)):
            fingerprint = digest(safe_path(root, path))
            if fingerprint != hashlib.sha256(git(root, "show", args.source + ":" + path)).hexdigest():
                raise ValueError("resource differs from source")
            result["resources"][key] = dict(path=path, sha256=fingerprint, state="OBSERVED")
        if args.wp14_archive:
            result["resources"]["wp14_archive"] = dict(path=None, sha256=wp14_hash(root, args.wp14_archive),
                                                        state="OBSERVED")
        for node, record in result["nodes"].items():
            path = record["path"]
            if path not in files or blob_id(safe_path(root, path)) != files[path]:
                raise ValueError("node differs from source: " + node)
        historical_tree, historical_files = git_inventory(root, history["tests"])
        result["historical_test_tree"] = historical_tree
        result["changed_test_modules"] = sorted({
            record["path"] for record in result["nodes"].values()
            if historical_files.get(record["path"]) != files.get(record["path"])
        })
    else:
        if args.candidate is None:
            raise ValueError("check requires candidate")
        candidate = read_json(args.candidate)
        if candidate["source_tree"] != tree or candidate["reference_nodes"] != reference:
            raise ValueError("candidate identity or reference drift")
        for node in candidate["nodes"]:
            match = NODE.fullmatch(node)
            if not match or match["path"] not in files or blob_id(safe_path(root, match["path"])) != files[match["path"]]:
                raise ValueError("node differs from source: " + node)
        result = reconcile(history, candidate, root=root, wp14=args.wp14_archive)
        historical_tree, historical_files = git_inventory(root, history["tests"])
        result["historical_test_tree"] = historical_tree
        result["changed_test_modules"] = sorted({
            record["path"] for record in candidate["nodes"].values()
            if historical_files.get(record["path"]) != files.get(record["path"])
        })
        result["source_commit"] = args.source
    with out.open("x", encoding="utf-8", newline="\n") as f:
        json.dump(result, f, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False)
        f.write("\n")


if __name__ == "__main__":
    main()
