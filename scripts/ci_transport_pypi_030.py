"""Verify Actions provenance and select the sealed 0.3.0 package bytes."""

import argparse
import hashlib
import json
from pathlib import Path, PureWindowsPath
import re
import subprocess

REPOSITORY = "emptiesvoid-cloud/QF_solver"
SOURCE = "593e6f339d1cc9b389c53a0d55e723ba4cd156b7"
TREE = "5c20d0556afb12e6458367ebaca2a6067fab78aa"
WORKFLOW = ".github/workflows/candidate-distribution-030.yml"
WHEEL = "qf_solver-0.3.0-py3-none-any.whl"
SDIST = "qf_solver-0.3.0.tar.gz"
ARTIFACT = f"distribution-windows-latest-py3.13-{SOURCE}"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def verify_provenance(run, artifact, run_id, artifact_id):
    """Check server-returned identities before downloading a cross-run artifact."""
    require(re.fullmatch(r"[1-9][0-9]*", run_id) and re.fullmatch(r"[1-9][0-9]*", artifact_id),
            "Run and artifact IDs must be positive integers")
    require(str(run.get("id")) == run_id and run.get("path") == WORKFLOW
            and run.get("event") in {"push", "pull_request"} and run.get("run_attempt") == 1
            and run.get("status") == "completed" and run.get("conclusion") == "success"
            and run.get("head_sha") == SOURCE, "Unapproved upstream run identity")
    repository = run.get("repository", {})
    head_repository = run.get("head_repository", {})
    require(repository.get("full_name") == REPOSITORY and head_repository.get("full_name") == REPOSITORY
            and repository.get("id") == head_repository.get("id") and repository.get("id"),
            "Upstream run is not from the approved repository")
    origin = artifact.get("workflow_run", {})
    require(str(artifact.get("id")) == artifact_id and artifact.get("name") == ARTIFACT
            and artifact.get("expired") is False
            and str(origin.get("id")) == run_id and origin.get("head_sha") == SOURCE
            and origin.get("repository_id") == repository["id"]
            and origin.get("head_repository_id") == repository["id"]
            and re.fullmatch(r"sha256:[0-9a-f]{64}", artifact.get("digest") or ""),
            "Artifact does not belong to the approved run or is unavailable")


def api(endpoint):
    result = subprocess.run(["gh", "api", f"repos/{REPOSITORY}/{endpoint}"],
                            check=True, capture_output=True, text=True, timeout=60)
    return json.loads(result.stdout)


def regular_file(root, relative):
    path = root / relative
    require(not root.is_symlink() and not any(p.is_symlink() for p in (path, *path.parents))
            and path.is_file() and path.resolve().is_relative_to(root.resolve()),
            f"Missing or unsafe upstream file: {relative}")
    return path


def select(upstream, output, contract):
    require((contract.get("source_sha"), contract.get("source_tree")) == (SOURCE, TREE),
            "Unexpected sealed source identity")
    require(contract.get("publish") is False, "Expected a staging-only contract")
    assets = contract.get("assets", {})
    require(set(assets) == {WHEEL, SDIST, "SHA256SUMS"}, "Unexpected sealed selection")
    report = json.loads(regular_file(upstream, "report.json").read_text(encoding="utf-8"))
    require((report.get("source_sha"), report.get("source_tree")) == (SOURCE, TREE),
            "Upstream report has a different source")
    payloads = {}
    for name in (WHEEL, SDIST):
        path = regular_file(upstream, Path("direct") / name)
        binding = assets[name]
        require(type(binding.get("bytes")) is int and path.stat().st_size == binding["bytes"],
                f"Unexpected size for {name}")
        data = path.read_bytes()
        digest = hashlib.sha256(data).hexdigest()
        require(digest == binding.get("sha256"), f"Unexpected digest for {name}")
        require(any(PureWindowsPath(item.get("path", "")).name == name
                    and item.get("sha256") == digest and item.get("bytes") == len(data)
                    for item in report.get("artifacts", [])), f"Unbound upstream report for {name}")
        payloads[name] = data
    checksums = "".join(f"{hashlib.sha256(payloads[n]).hexdigest()}  {n}\n" for n in (WHEEL, SDIST)).encode("ascii")
    require(assets["SHA256SUMS"] == {"bytes": len(checksums), "sha256": hashlib.sha256(checksums).hexdigest()},
            "Checksum manifest differs from the sealed contract")
    payloads["SHA256SUMS"] = checksums
    output.mkdir(parents=True, exist_ok=False)
    for name, data in payloads.items():
        (output / name).write_bytes(data)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    provenance = commands.add_parser("provenance")
    provenance.add_argument("--run-id", required=True)
    provenance.add_argument("--artifact-id", required=True)
    selection = commands.add_parser("select")
    selection.add_argument("--upstream", type=Path, required=True)
    selection.add_argument("--output", type=Path, required=True)
    selection.add_argument("--contract", type=Path, required=True)
    args = parser.parse_args()
    if args.command == "provenance":
        require(re.fullmatch(r"[1-9][0-9]*", args.run_id) and re.fullmatch(r"[1-9][0-9]*", args.artifact_id),
                "Run and artifact IDs must be positive integers")
        verify_provenance(api(f"actions/runs/{args.run_id}"), api(f"actions/artifacts/{args.artifact_id}"),
                          args.run_id, args.artifact_id)
    else:
        select(args.upstream, args.output, json.loads(args.contract.read_text(encoding="utf-8-sig")))


if __name__ == "__main__":
    main()
