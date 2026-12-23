"""Build a DRAFT external snapshot from immutable Git objects, never authorizing publication."""
from __future__ import annotations

import hashlib
import json
import re
import subprocess
from pathlib import Path

from jsonschema import Draft202012Validator

INTENT = ".github/release-data/0.3.1/release-intent.json"
EXAMPLE = ".github/release-data/0.3.1/release-snapshot.example.json"
SCHEMA = ".github/release-data/0.3.1/release-snapshot.schema.json"
OID = re.compile(r"^(?:[0-9a-f]{40}|[0-9a-f]{64})$")


class SnapshotError(ValueError):
    """Snapshot input does not match the governed release."""


def git(root: Path, *args: str) -> bytes:
    result = subprocess.run(["git", "-C", str(root), *args], stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE, check=False, timeout=30)
    if result.returncode:
        raise SnapshotError("Git object unavailable: " + " ".join(args))
    return result.stdout


def build(root: Path, candidate_commit: str, governance_commit: str) -> dict:
    if not OID.fullmatch(candidate_commit) or not OID.fullmatch(governance_commit):
        raise SnapshotError("full candidate and governance commit IDs are required")
    for value in (candidate_commit, governance_commit):
        actual = git(root, "rev-parse", "--verify", value + "^{commit}").decode().strip()
        if actual != value:
            raise SnapshotError("commit object does not resolve exactly")
    raw_intent = git(root, "show", governance_commit + ":" + INTENT)
    intent = json.loads(raw_intent)
    example = json.loads(git(root, "show", governance_commit + ":" + EXAMPLE))
    schema = json.loads(git(root, "show", governance_commit + ":" + SCHEMA))
    if intent.get("repository") != "emptiesvoid-cloud/QF_solver" or intent.get("version") != example.get("version"):
        raise SnapshotError("intent and example repository/version do not match")
    if intent.get("branches") != example.get("branches"):
        raise SnapshotError("intent and snapshot branches differ")
    example["phase"] = "DRAFT"
    example["intent"]["repository_path"] = INTENT
    example["intent"]["blob_sha256"] = hashlib.sha256(raw_intent).hexdigest()
    example["identity"]["candidate_commit"] = candidate_commit
    example["identity"]["candidate_tree"] = git(root, "rev-parse", candidate_commit + "^{tree}").decode().strip()
    example["identity"]["governance_commit"] = governance_commit
    Draft202012Validator(schema).validate(example)
    return example
