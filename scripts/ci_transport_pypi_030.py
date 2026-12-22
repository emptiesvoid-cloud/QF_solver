"""Verify and stage sealed 0.3.0 bytes from the pinned private Git checkout."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess

REPOSITORY = "emptiesvoid-cloud/QF_solver"
PRIVATE_REPOSITORY = "emptiesvoid-cloud/qf0212-pypi-staging-private"
# Owner-controlled private staging, independently checked against Git blobs.
PRIVATE_COMMIT = "cd9f225b0ad9efcca2253bf603fe643afed5e5fc"
PRIVATE_TREE = "c69911587d1b6795fa5caf95cad4ba055e177ec3"
PRIVATE_DIRECTORY = "qf030-sealed"
PRIVATE_MANIFEST = "manifest.json"
SOURCE = "593e6f339d1cc9b389c53a0d55e723ba4cd156b7"
TREE = "5c20d0556afb12e6458367ebaca2a6067fab78aa"
WHEEL = "qf_solver-0.3.0-py3-none-any.whl"
SDIST = "qf_solver-0.3.0.tar.gz"
ASSETS = {
    WHEEL: (2219195, "5c388de1b5b6bd64c88d81d039f3ded4fe942b204b373e472ad240b4b659d5e4"),
    SDIST: (1775767, "94296d929b38c3de974e9ba6e3b58d34a7db142e8ce4fc6b6fdf2382c76c7f4c"),
}
SUMS = "SHA256SUMS"
SUMS_SHA256 = "797234e4dfb1d7fd2aecadb49cc9ce449380f0702580813a9b020734e1c6c19a"


def require(condition: object, message: str) -> None:
    if not condition:
        raise ValueError(message)


def verify_contract(contract: dict) -> None:
    expected = {name: {"bytes": size, "sha256": digest} for name, (size, digest) in ASSETS.items()}
    expected[SUMS] = {"bytes": 188, "sha256": SUMS_SHA256}
    require(contract.get("source_sha") == SOURCE and contract.get("source_tree") == TREE
            and contract.get("publish") is False and contract.get("assets") == expected,
            "Unexpected sealed contract")


def verify_payload(name: str, data: bytes) -> None:
    size, digest = ASSETS[name]
    require(isinstance(data, bytes) and len(data) == size and hashlib.sha256(data).hexdigest() == digest,
            "Sealed package size or digest differs")


def checksum_manifest() -> bytes:
    data = "".join(f"{ASSETS[name][1]}  {name}\n" for name in (WHEEL, SDIST)).encode("ascii")
    require(len(data) == 188 and hashlib.sha256(data).hexdigest() == SUMS_SHA256,
            "Unexpected checksum manifest")
    return data


def write_selected(output: Path, payloads: dict[str, bytes]) -> dict:
    require(set(payloads) == set(ASSETS), "Unexpected package selection")
    for name in ASSETS:
        verify_payload(name, payloads[name])
    files = {**payloads, SUMS: checksum_manifest()}
    require(not output.exists() and not output.is_symlink(), "Output directory must be new")
    output.mkdir(parents=True, exist_ok=False)
    for name, data in files.items():
        with (output / name).open("xb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
    return {"status": "PASS_EXACT_SELECTED_ASSETS", "source_sha": SOURCE, "source_tree": TREE,
            "files": {name: {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
                      for name, data in files.items()}}


def regular_bytes(root: Path, relative: str, limit: int) -> bytes:
    path = root / relative
    require(not Path(relative).is_absolute() and ".." not in Path(relative).parts
            and not any(p.is_symlink() for p in (path, *path.parents))
            and path.is_file() and path.resolve().is_relative_to(root.resolve())
            and path.stat().st_size <= limit, "Missing or unsafe private staging file")
    with path.open("rb") as stream:
        data = stream.read(limit + 1)
    require(len(data) <= limit, "Private staging file exceeds its limit")
    return data


def prepare(source: Path, output: Path, contract: dict) -> dict:
    """Prepare a local copy of the sealed originals for Owner-controlled staging."""
    verify_contract(contract)
    payloads = {name: regular_bytes(source, name, size) for name, (size, _) in ASSETS.items()}
    return write_selected(output, payloads)


def git(root: Path, *args: str) -> bytes:
    return subprocess.run(["git", "--no-replace-objects", "-C", str(root), *args],
                          capture_output=True, check=True, timeout=30).stdout


def unique_json(raw: bytes) -> dict:
    def pairs(items):
        result = {}
        for key, value in items:
            require(key not in result, "Duplicate private manifest field")
            result[key] = value
        return result

    return json.loads(raw, object_pairs_hook=pairs)


def verify_private_pin(expected_sha: str) -> None:
    require(isinstance(PRIVATE_COMMIT, str) and re.fullmatch(r"[0-9a-f]{40}", PRIVATE_COMMIT)
            and isinstance(PRIVATE_TREE, str) and re.fullmatch(r"[0-9a-f]{40}", PRIVATE_TREE)
            and expected_sha == PRIVATE_COMMIT, "Private staging identity is not pinned or differs")


def verify_private_checkout(root: Path, expected_sha: str, git_read=git) -> dict[str, bytes]:
    verify_private_pin(expected_sha)
    require(not any(p.is_symlink() for p in (root, *root.parents)) and root.is_dir(),
            "Unsafe private checkout root")
    top = Path(git_read(root, "rev-parse", "--show-toplevel").decode().strip()).resolve()
    head = git_read(root, "rev-parse", "--verify", "HEAD^{commit}").decode().strip()
    tree = git_read(root, "rev-parse", "--verify", "HEAD^{tree}").decode().strip()
    origin = git_read(root, "remote", "get-url", "origin").decode().strip()
    require(top == root.resolve() and head == PRIVATE_COMMIT and tree == PRIVATE_TREE
            and origin in {f"git@github.com:{PRIVATE_REPOSITORY}.git",
                           f"ssh://git@github.com/{PRIVATE_REPOSITORY}.git"},
            "Private repository, commit, tree or SSH origin differs")
    directory = root / PRIVATE_DIRECTORY
    require(not directory.is_symlink() and directory.is_dir()
            and {p.name for p in directory.iterdir()} == {*ASSETS, PRIVATE_MANIFEST},
            "Private staging selection differs")
    payloads = {}
    manifest_raw = None
    for name in (*ASSETS, PRIVATE_MANIFEST):
        relative = f"{PRIVATE_DIRECTORY}/{name}"
        entry = git_read(root, "ls-tree", "-z", "HEAD", "--", relative)
        records = entry.split(b"\0")
        require(len(records) == 2 and records[1] == b"", "Missing or duplicate committed file")
        metadata, filename = records[0].split(b"\t", 1)
        mode, kind, oid = metadata.decode().split()
        require(mode == "100644" and kind == "blob" and filename.decode() == relative,
                "Private staging entry is not a regular Git blob")
        limit = ASSETS[name][0] if name in ASSETS else 16384
        data = regular_bytes(root, relative, limit)
        blob_id = hashlib.sha1(f"blob {len(data)}\0".encode() + data, usedforsecurity=False).hexdigest()
        require(blob_id == oid, "Private checkout bytes differ from committed blob")
        if name == PRIVATE_MANIFEST:
            manifest_raw = data
        else:
            verify_payload(name, data)
            payloads[name] = data
    manifest = unique_json(manifest_raw)
    require(type(manifest.get("schema_version")) is int and manifest == {
        "schema_version": 1, "profile": "QF030_SEALED_DISTRIBUTIONS",
        "source_sha": SOURCE, "source_tree": TREE,
        "assets": {name: {"bytes": size, "sha256": digest} for name, (size, digest) in ASSETS.items()},
    }, "Private manifest differs from sealed source or assets")
    return payloads


def verify_context(expected_sha: str, env: dict) -> None:
    require(re.fullmatch(r"[0-9a-f]{40}", expected_sha) and env.get("GITHUB_SHA") == expected_sha
            and env.get("GITHUB_WORKFLOW_SHA") == expected_sha
            and env.get("GITHUB_WORKFLOW_REF") == (
                f"{REPOSITORY}/.github/workflows/publish-pypi-030.yml@refs/heads/main")
            and env.get("GITHUB_REPOSITORY") == REPOSITORY
            and env.get("GITHUB_EVENT_NAME") == "workflow_dispatch"
            and env.get("GITHUB_REF") == "refs/heads/main"
            and env.get("GITHUB_RUN_ATTEMPT") == "1"
            and env.get("GITHUB_ACTOR") == "emptiesvoid-cloud"
            and env.get("GITHUB_TRIGGERING_ACTOR") == "emptiesvoid-cloud",
            "Unapproved workflow context")


def verify_transport_mode(expected_sha: str, private_sha: str, env: dict) -> None:
    """Require the isolated, non-publishing job before accessing private staging."""
    verify_context(expected_sha, env)
    verify_private_pin(private_sha)
    require(env.get("GITHUB_JOB") == "transport-check"
            and env.get("CONFIRM_TRANSPORT_CHECK") == "true"
            and env.get("CONFIRM_STAGE") == "false" and env.get("CONFIRM_PUBLISH") == "false"
            and not env.get("EXPECTED_TAG_OBJECT_SHA") and not env.get("ENGINEERING_RUN_ID"),
            "Transport verification must be exclusive and have no release inputs")


def stage(root: Path, output: Path, contract: dict, env: dict, expected_sha: str, private_sha: str,
          git_read=git) -> dict:
    verify_context(expected_sha, env)
    verify_contract(contract)
    payloads = verify_private_checkout(root, private_sha, git_read)
    return write_selected(output, payloads)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    local = commands.add_parser("prepare")
    local.add_argument("--source", type=Path, required=True)
    local.add_argument("--output", type=Path, required=True)
    local.add_argument("--contract", type=Path, required=True)
    pin = commands.add_parser("check-private-pin")
    pin.add_argument("--private-sha", required=True)
    mode = commands.add_parser("check-transport-mode")
    mode.add_argument("--private-sha", required=True)
    mode.add_argument("--expected-workflow-sha", required=True)
    verify = commands.add_parser("verify-transport")
    verify.add_argument("--private-root", type=Path, required=True)
    verify.add_argument("--private-sha", required=True)
    verify.add_argument("--expected-workflow-sha", required=True)
    verify.add_argument("--contract", type=Path, required=True)
    remote = commands.add_parser("stage")
    remote.add_argument("--private-root", type=Path, required=True)
    remote.add_argument("--private-sha", required=True)
    remote.add_argument("--output", type=Path, required=True)
    remote.add_argument("--contract", type=Path, required=True)
    remote.add_argument("--expected-workflow-sha", required=True)
    remote.add_argument("--confirm-stage-exact-assets", action="store_true", required=True)
    args = parser.parse_args()
    try:
        if args.command == "check-private-pin":
            verify_private_pin(args.private_sha)
            print("Private staging commit matches the reviewed pin.")
            return
        if args.command in {"check-transport-mode", "verify-transport"}:
            verify_transport_mode(args.expected_workflow_sha, args.private_sha, os.environ)
            if args.command == "check-transport-mode":
                print("Exclusive transport verification context matches.")
                return
            verify_contract(unique_json(args.contract.read_bytes()))
            payloads = verify_private_checkout(args.private_root, args.private_sha)
            print(json.dumps({"status": "PASS_EXACT_PRIVATE_TRANSPORT",
                              "files": {name: {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
                                        for name, data in payloads.items()}}, indent=2, sort_keys=True))
            return
        contract = unique_json(args.contract.read_bytes())
        if args.command == "prepare":
            result = prepare(args.source, args.output, contract)
        else:
            result = stage(args.private_root, args.output, contract, os.environ, args.expected_workflow_sha,
                           args.private_sha)
    except (OSError, ValueError, TypeError, KeyError, subprocess.SubprocessError):
        parser.exit(1, "FAIL_CLOSED: sealed asset preparation or verification failed.\n")
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
