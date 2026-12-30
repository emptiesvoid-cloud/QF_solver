"""Reconcile a release catalogue without running tests or granting admission.

Collections are externally produced, source-bound inventories of exact pytest
nodeids. Historical selections remain the authority for their original scope.
The output is a proposal and requires independent review and authentication.
"""
from __future__ import annotations

import argparse
import ast
import copy
import hashlib
import json
import re
import subprocess
from pathlib import Path, PurePosixPath

NODE = re.compile(r"(tests/(?:[A-Za-z0-9_]+/)*test_[A-Za-z0-9_]+\.py)(?:::[A-Za-z0-9_]+)+(?:\[[^\r\n\x00]*\])?")
SCHEMA = "qf-release-catalogue/1"


def canonical(value: object) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode("utf-8")


def digest(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def git(root: Path, *args: str) -> bytes:
    return subprocess.check_output(["git", "--no-replace-objects", *args], cwd=root)


def identity(root: Path) -> dict:
    # Refuse dirty tracked inputs and untracked files. Ignored build output is
    # not a source input and must never be imported by the collector.
    if git(root, "status", "--porcelain=v1", "--untracked-files=all"):
        raise ValueError("catalogue requires a clean source checkout")
    return {key: git(root, "rev-parse", expr).decode().strip()
            for key, expr in (("commit", "HEAD"), ("tree", "HEAD^{tree}"), ("src", "HEAD:src"))}


def path_of(node: str) -> str:
    match = NODE.fullmatch(node)
    if not match:
        raise ValueError(f"invalid nodeid: {node!r}")
    return match[1]


def module_digest(root: Path, name: str) -> str:
    path = PurePosixPath(name)
    if path.is_absolute() or ".." in path.parts or path.as_posix() != name:
        raise ValueError(f"unsafe module path: {name}")
    target = root.joinpath(*path.parts)
    if target.is_symlink() or root.resolve() not in target.resolve().parents:
        raise ValueError(f"unsafe module: {name}")
    return digest(target.read_bytes())


def changed_tests(root: Path, prior: str) -> set[str]:
    """Include new modules even if no earlier profile ever mentioned them."""
    if not re.fullmatch("[a-f0-9]{40}", prior):
        raise ValueError("invalid test baseline")
    git(root, "merge-base", "--is-ancestor", prior, "HEAD")
    changed = git(root, "diff", "--no-renames", "--name-only", "-z", prior, "HEAD", "--", "tests")
    return {p for p in changed.decode().split("\0")
            if re.fullmatch(r"tests/(?:.*/)?(?:test_[^/]+|[^/]+_test)\.py", p)}


def functions(root: Path, name: str) -> list[str]:
    """Enumerate explicit functions. Dynamic suites need an independently reviewed adapter."""
    module_digest(root, name)
    tree = ast.parse((root / name).read_bytes())
    targets = []
    for obj in tree.body:
        cls = isinstance(obj, ast.ClassDef)
        for fn in obj.body if cls else [obj]:
            if isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)) and fn.name.startswith("test_"):
                node = name + "::" + (obj.name + "::" if cls else "") + fn.name
                path_of(node)
                targets.append(node)
    if not targets or len(set(targets)) != len(targets):
        raise ValueError("missing or ambiguous test functions: " + name)
    return targets


def check_serial(scope: dict, serial: dict) -> None:
    """Verify all profile-based selections against their original R11 pins."""
    for stage in serial["stages"]:
        selection = stage["selection"]
        if not selection.get("profile"):
            continue
        profile = scope["profiles"][selection["profile"]]
        nodes = (profile["partitions"][selection["partition"]]
                 if selection.get("partition") else profile["nodeids"])
        if (len(nodes) != selection["count"]
                or digest(json.dumps(nodes, separators=(",", ":"), ensure_ascii=False).encode())
                != selection["ordered_json_sha256"]
                or digest(("\n".join(sorted(nodes)) + "\n").encode()) != selection["sorted_lf_sha256"]):
            raise ValueError(f"historical selection mismatch: {stage['stage']}")


def build_catalogue(root: Path, historical_scope: dict, serial: dict,
                    collection: dict, dispositions: dict) -> dict:
    """Build a review proposal from exact source-bound collection observations.

    Collection contains identity, modules {path: {sha256, nodeids}}, and a
    collection_status of COMPLETE. Dispositions map each newly collected
    node to {profile, partition, reason} or {exclude: reason}. Historical
    nodeids may never disappear. Changed parameter IDs therefore require a
    new independently reviewed baseline instead of an implicit rewrite.
    """
    check_serial(historical_scope, serial)
    source = identity(root)
    if collection.get("identity") != source or collection.get("collection_status") != "COMPLETE":
        raise ValueError("collection is incomplete or bound to another source")
    profiles = copy.deepcopy(historical_scope["profiles"])
    if not profiles:
        raise ValueError("empty historical scope")
    modules = collection["modules"]
    if not isinstance(modules, dict) or not modules:
        raise ValueError("missing module collections")
    old_nodes: set[str] = set()
    required = changed_tests(root, serial["tests"]["commit"])
    for name, profile in profiles.items():
        nodes = profile["nodeids"]
        pins = profile["module_sha256"]
        if len(set(nodes)) != len(nodes) or {path_of(n) for n in nodes} != set(pins):
            raise ValueError(f"{name}: invalid historical inventory")
        old_nodes.update(nodes)
        parts = profile.get("partitions")
        if parts is not None:
            flattened = [n for part in parts.values() for n in part]
            if len(flattened) != len(nodes) or set(flattened) != set(nodes):
                raise ValueError(f"{name}: invalid historical partitions")
        if not set(profile.get("optional_skips", {})) <= set(nodes):
            raise ValueError(f"{name}: invalid historical omissions")
        required.update(path for path, pin in pins.items() if module_digest(root, path) != pin)

    # Every explicitly supplied observation must match the source, including
    # modules not present in the baseline. No implicit guessing of parameters.
    observed: set[str] = set()
    for path, row in sorted(modules.items()):
        if module_digest(root, path) != row["sha256"]:
            raise ValueError(f"collection module digest differs: {path}")
        nodes = row["nodeids"]
        if not isinstance(nodes, list) or not nodes or len(set(nodes)) != len(nodes):
            raise ValueError(f"invalid collection for {path}")
        if any(path_of(n) != path for n in nodes):
            raise ValueError(f"collection path differs: {path}")
        targets = functions(root, path)
        if (type(row.get("functions")) is not int or row["functions"] != len(targets)
                or set(targets) != {n.split("[", 1)[0] for n in nodes}):
            raise ValueError(f"incomplete test functions: {path}")
        observed.update(nodes)
    if not required <= set(modules):
        raise ValueError(f"changed module collection missing: {sorted(required - set(modules))}")
    expected_old = {n for n in old_nodes if path_of(n) in modules}
    if not expected_old <= observed:
        raise ValueError(f"historical nodeids missing: {sorted(expected_old - observed)}")
    new_nodes = observed - old_nodes
    if set(dispositions) != new_nodes:
        raise ValueError("new node dispositions do not cover the collection exactly")

    # Keep baseline order and partitions unchanged, appending only reviewed
    # additions in their collected order. Exclusions remain visible.
    for path, row in sorted(modules.items()):
        for node in row["nodeids"]:
            if node not in new_nodes:
                continue
            decision = dispositions[node]
            if set(decision) == {"exclude"} and isinstance(decision["exclude"], str) and decision["exclude"].strip():
                continue
            if set(decision) == {"separate_profile", "reason"}:
                if (not isinstance(decision["reason"], str) or not decision["reason"].strip()
                        or node not in collection.get("separate_profiles", {}).get(decision["separate_profile"], [])):
                    raise ValueError(f"invalid separate profile disposition: {node}")
                continue
            if (set(decision) != {"profile", "partition", "reason"}
                    or not isinstance(decision["reason"], str) or not decision["reason"].strip()):
                raise ValueError(f"invalid disposition: {node}")
            name, partition = decision["profile"], decision["partition"]
            if name not in profiles:
                raise ValueError(f"unknown profile: {name}")
            profile = profiles[name]
            parts = profile.get("partitions")
            if (parts is None and partition is not None) or (parts is not None and partition not in parts):
                raise ValueError(f"unknown partition: {node}")
            profile["nodeids"].append(node)
            if parts is not None:
                parts[partition].append(node)
    separate = {}
    separate_seen = set()
    for name, nodes in collection.get("separate_profiles", {}).items():
        if (not isinstance(nodes, list) or not nodes or len(set(nodes)) != len(nodes)
                or not set(nodes) <= new_nodes or set(nodes) & separate_seen
                or any(dispositions[n].get("separate_profile") != name for n in nodes)):
            raise ValueError(f"invalid separate profile: {name}")
        separate_seen.update(nodes)
        separate[name] = {"state": "PROPOSAL_REQUIRES_REVIEW", "nodeids": nodes,
                          "module_sha256": {p: module_digest(root, p) for p in sorted({path_of(n) for n in nodes})}}
    for profile in profiles.values():
        profile["state"] = "PROPOSAL_REQUIRES_REVIEW"
        profile["module_sha256"] = {path: module_digest(root, path)
                                    for path in sorted({path_of(n) for n in profile["nodeids"]})}
    # P0 is a second coverage selection, not an exemption from reference
    # execution. Only explicitly named existing reference cases may be added.
    p0 = collection.get("p0_supplement", [])
    reasons = collection.get("p0_reasons", {})
    if (not isinstance(p0, list) or len(p0) != len(set(p0)) or not isinstance(reasons, dict)
            or set(reasons) != set(p0) or not all(isinstance(r, str) and r.strip() for r in reasons.values())):
        raise ValueError("invalid P0 supplement or reasons")
    if p0:
        reference = profiles["quality-reference"]
        target = profiles["quality-p0"]
        if not set(p0) <= set(reference["nodeids"]) or set(p0) & set(target["nodeids"]):
            raise ValueError("P0 supplement must be an exact subset of reference outside P0")
        if any(path_of(n) not in modules for n in p0) or "partitions" in target:
            raise ValueError("P0 supplement must have observed modules and an unpartitioned target")
        target["nodeids"].extend(p0)
        target["module_sha256"].update({path_of(n): module_digest(root, path_of(n)) for n in p0})
    # This inventory identifies review obligations. It cannot establish the
    # transitive absence of M2-J execution or authorize any credits.
    risk = {}
    marked = {}
    for name, profile in profiles.items():
        for node in profile["nodeids"]:
            path = path_of(node)
            if path not in marked:
                raw = (root / path).read_bytes()
                marked[path] = bool(re.search(rb"m2[-_ ]?j\b|\bm2j\b", raw, re.I)
                                    or re.search(r"(?:^|/)test_m2_i6_", path))
            if marked[path]:
                risk.setdefault(path, {"sha256": module_digest(root, path), "profiles": {}})
                risk[path]["profiles"].setdefault(name, []).append(node)
    return {
        "schema": SCHEMA, "state": "PROPOSAL_REQUIRES_REVIEW",
        "identity": source, "historical_scope_sha256": digest(canonical(historical_scope)),
        "historical_serial_sha256": digest(canonical(serial)),
        "collection_sha256": digest(canonical(collection)),
        "dispositions_sha256": digest(canonical(dispositions)),
        "profiles": profiles, "separate_profiles": separate, "dispositions": dispositions, "p0_supplement": p0,
        "p0_reasons": reasons, "m2j": {"credits": 0, "state": "TRANSITIVE_REVIEW_REQUIRED",
                                      "identified_modules": risk},
    }


def verify_catalogue(candidate: dict, root: Path, historical_scope: dict, serial: dict,
                     collection: dict, dispositions: dict) -> None:
    if candidate != build_catalogue(root, historical_scope, serial, collection, dispositions):
        raise ValueError("catalogue differs from independently reconstructed proposal")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("root", "scope", "serial", "collection", "dispositions"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--verify", type=Path)
    args = parser.parse_args()
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("duplicate JSON key")
            result[key] = value
        return result

    def read(path: Path) -> dict:
        return json.loads(path.read_bytes(), object_pairs_hook=unique)
    inputs = (args.root.resolve(), read(args.scope), read(args.serial),
              read(args.collection), read(args.dispositions))
    if args.verify:
        verify_catalogue(read(args.verify), *inputs)
        print("PASS_PROPOSAL_RECONCILIATION_NO_AUTHORIZATION")
    else:
        print(json.dumps(build_catalogue(*inputs), indent=2, ensure_ascii=False, allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
