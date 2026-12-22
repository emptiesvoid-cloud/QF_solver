"""Synthetic bounded engineering and publication gates. No scientific execution."""

import hashlib
import io
import json
import zipfile
from types import SimpleNamespace

import pytest

from scripts import ci_verify_pypi_030 as checks
from scripts import ci_release_engineering_030 as admission

WORKFLOW_SHA = "1" * 40


def engineering_fixture():
    scope_sha = checks.reviewed_scope_digest()
    workflow_digest = "2" * 64
    run = {
        "id": 123, "head_sha": WORKFLOW_SHA, "head_branch": "main", "path": checks.ENGINEERING_WORKFLOW,
        "repository": {"full_name": checks.REPOSITORY}, "event": "workflow_dispatch", "run_attempt": 1,
        "head_repository": {"full_name": checks.REPOSITORY}, "status": "completed", "conclusion": "success",
        "actor": {"login": "emptiesvoid-cloud"}, "triggering_actor": {"login": "emptiesvoid-cloud"},
    }
    job = {
        "id": 1, "name": checks.ENGINEERING_JOB, "run_id": 123, "run_attempt": 1, "head_sha": WORKFLOW_SHA,
        "status": "completed", "conclusion": "success",
        "steps": [{"name": step, "conclusion": "success"} for step in sorted(checks.ADMISSION_STEPS)],
    }
    receipt = checks.accepted_local_receipt(WORKFLOW_SHA, 123, workflow_digest)
    return run, {"total_count": 1, "jobs": [job]}, receipt, scope_sha


def test_scope_is_narrow_and_cannot_be_substituted(tmp_path, monkeypatch):
    assert checks.reviewed_scope_digest() == checks.SCOPE_SHA256
    scope = json.loads(checks.ENGINEERING_SCOPE.read_bytes())
    assert set(scope["evidence"]) == {
        "wp14", "mitc4", "tet10", "compileall", "docs_selected", "docs_overlay", "packaging_selected",
    }
    assert scope["m2_j_operations"] == 0
    assert scope["claims"]["G03"] == "UNCLEARED"
    assert scope["claims"]["HCT3"] == "EXPERIMENTAL"
    assert scope["claims"]["MITC4D_N_D"] == "RESEARCH"
    assert scope["omissions"]["engineering_pytest"] == "NOT_RUN"
    assert len(scope["omissions"]["controlled_benchmarks"]["nodes"]) == 24
    assert len(scope["omissions"]["documentation_skipped"]) == 4
    altered = tmp_path / "engineering_scope.json"
    altered.write_text(json.dumps(scope | {"m2_j_operations": 1}), encoding="utf-8")
    monkeypatch.setattr(checks, "ENGINEERING_SCOPE", altered)
    with pytest.raises(ValueError, match="reviewed bounded contract"):
        checks.reviewed_scope_digest()
    # Re-pin only in this synthetic test to exercise the internal checks too.
    for field in ("memory_bytes", "pids", "max_workload_seconds", "max_cpu_seconds"):
        modified = json.loads(json.dumps(scope))
        modified["limits"][field] += 1
        altered.write_text(json.dumps(modified), encoding="utf-8")
        monkeypatch.setattr(checks, "SCOPE_SHA256", hashlib.sha256(altered.read_bytes()).hexdigest())
        with pytest.raises(ValueError, match="resource envelope"):
            checks.reviewed_scope_digest()
    modified = json.loads(json.dumps(scope))
    modified["claims"]["G03"] = "CLEARED"
    altered.write_text(json.dumps(modified), encoding="utf-8")
    monkeypatch.setattr(checks, "SCOPE_SHA256", hashlib.sha256(altered.read_bytes()).hexdigest())
    with pytest.raises(ValueError, match="scientific limitations"):
        checks.reviewed_scope_digest()


def test_engineering_gate_requires_exact_run_and_actual_steps():
    # The Owner-approved scope accepts a local index, so the actual GitHub
    # steps are admission and upload. Historical execution/transfer claims
    # are rejected instead of being treated as required GitHub executions.
    run, jobs, receipt, scope_sha = engineering_fixture()

    def verify(record=run, listing=jobs, proof=receipt):
        checks.verify_engineering(123, record, listing, workflow_sha=WORKFLOW_SHA, workflow_sha256="2" * 64,
                                  scope_sha256=scope_sha, receipt=proof)

    verify()
    assert receipt["local_evidence_approval"]["provenance"] == "LOCAL_UNATTESTED"
    assert receipt["local_evidence_approval"]["execution_on_github"] is False
    with pytest.raises(ValueError, match="exact reviewed workflow"):
        verify(record=run | {"head_sha": checks.SOURCE})
    with pytest.raises(ValueError, match="exact reviewed workflow"):
        verify(record=run | {"event": "pull_request"})
    with pytest.raises(ValueError, match="identity or local acceptance"):
        verify(proof=receipt | {"source_tree": "4" * 40})
    with pytest.raises(ValueError, match="incomplete"):
        verify(listing=jobs | {"total_count": 4})
    jobs["jobs"][0]["conclusion"] = "skipped"
    with pytest.raises(ValueError, match="did not succeed"):
        verify()
    jobs["jobs"][0]["conclusion"] = "success"
    jobs["jobs"][0]["steps"][0]["conclusion"] = "skipped"
    with pytest.raises(ValueError, match="unexecuted"):
        verify()
    jobs["jobs"][0]["steps"][0]["conclusion"] = "success"
    forged = receipt | {"local_evidence_approval": receipt["local_evidence_approval"] | {"execution_on_github": True}}
    with pytest.raises(ValueError, match="identity or local acceptance"):
        verify(proof=forged)
    forged = receipt | {"local_evidence_approval": receipt["local_evidence_approval"] | {"index_sha256": "0" * 64}}
    with pytest.raises(ValueError, match="identity or local acceptance"):
        verify(proof=forged)
    with pytest.raises(ValueError, match="identity or local acceptance"):
        verify(proof=receipt | {"kind": "bounded_engineering_execution"})
    with pytest.raises(ValueError, match="identity or local acceptance"):
        verify(proof=receipt | {"scope_sha256": "3" * 64})
    with pytest.raises(ValueError, match="identity or local acceptance"):
        verify(proof=receipt | {"jobs": {"claimed": {"job_id": 88, "timed_out": True}}})
    with pytest.raises(ValueError, match="identity or local acceptance"):
        verify(proof=receipt | {"local_evidence_approval": receipt["local_evidence_approval"] | {"claims": "full_scientific_qualification"}})
    jobs["jobs"][0]["id"] = 0
    with pytest.raises(ValueError, match="did not succeed"):
        verify()
    jobs["jobs"][0]["id"] = 1
    jobs["jobs"][0]["steps"].append(jobs["jobs"][0]["steps"][0].copy())
    with pytest.raises(ValueError, match="unexecuted"):
        verify()


def test_admission_is_identity_only_and_requires_distinct_workflow(tmp_path, monkeypatch):
    governance, candidate = tmp_path / "governance", tmp_path / "candidate"
    scope_sha = checks.reviewed_scope_digest()
    git_answers = {
        (governance, "rev-parse", "HEAD"): WORKFLOW_SHA,
        (candidate, "rev-parse", "--show-toplevel"): str(candidate),
        (candidate, "rev-parse", "HEAD"): checks.SOURCE,
        (candidate, "rev-parse", "HEAD^{tree}"): checks.SOURCE_TREE,
        (candidate, "status", "--porcelain=v1", "--untracked-files=all"): "",
        (governance, "merge-base", "--is-ancestor", checks.SOURCE, WORKFLOW_SHA): "",
    }
    monkeypatch.setattr(admission, "git", lambda root, *argv: git_answers[(root, *argv)])
    workflow_blob = b"name: reviewed engineering workflow\n"
    monkeypatch.setattr(admission, "subprocess", SimpleNamespace(
        check_output=lambda args, cwd: workflow_blob,
        run=lambda args, cwd, capture_output, check: SimpleNamespace(returncode=1),
    ))
    runtime = {
        "GITHUB_ACTIONS": "true", "GITHUB_REPOSITORY": checks.REPOSITORY, "GITHUB_EVENT_NAME": "workflow_dispatch",
        "GITHUB_REF": "refs/heads/main", "GITHUB_WORKFLOW_REF": f"{checks.REPOSITORY}/{checks.ENGINEERING_WORKFLOW}@refs/heads/main",
        "GITHUB_ACTOR": "emptiesvoid-cloud", "GITHUB_TRIGGERING_ACTOR": "emptiesvoid-cloud",
        "GITHUB_JOB": "identity-preflight", "GITHUB_RUN_ATTEMPT": "1", "GITHUB_RUN_ID": "123",
        "GITHUB_SHA": WORKFLOW_SHA, "GITHUB_WORKFLOW_SHA": WORKFLOW_SHA,
    }
    manifest = {"run_id": 123, "run_attempt": 1, "engineering": {
        "workflow_sha": WORKFLOW_SHA, "workflow_sha256": hashlib.sha256(workflow_blob).hexdigest(),
        "source_sha": checks.SOURCE, "source_tree": checks.SOURCE_TREE,
        "scope_sha256": scope_sha, "m2_j_operations": 0, "local_evidence_approval": checks.local_evidence_approval(),
    }}
    event = {"inputs": {"execute_engineering": "true"}}
    admitted = admission.check_admission(governance, candidate, event, manifest, runtime)
    assert admitted["kind"] == "owner_accepted_local_evidence"
    assert admitted["local_evidence_approval"]["execution_on_github"] is False
    with pytest.raises(ValueError, match="authorized first dispatch"):
        admission.check_admission(governance, candidate, event, manifest, runtime | {"GITHUB_RUN_ATTEMPT": "2"})
    with pytest.raises(ValueError, match="outside the signed admission"):
        admission.check_admission(governance, candidate, event, manifest | {"engineering": {}}, runtime)
    altered = manifest["engineering"] | {"local_evidence_approval": checks.local_evidence_approval() | {"index_sha256": "0" * 64}}
    with pytest.raises(ValueError, match="outside the signed admission"):
        admission.check_admission(governance, candidate, event, manifest | {"engineering": altered}, runtime)
    git_answers[(governance, "rev-parse", "HEAD")] = checks.SOURCE
    with pytest.raises(ValueError, match="distinct reviewed workflow"):
        admission.check_admission(governance, candidate, event, manifest, runtime)


def test_receipt_requires_github_artifact_identity(monkeypatch):
    original = engineering_fixture()[2]
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w") as archive:
        archive.writestr(checks.RECEIPT_NAME, json.dumps(original))
    payload = stream.getvalue()
    artifact = {"name": "qf030-engineering-receipt-123-attempt-1", "id": 800, "expired": False,
                "size_in_bytes": len(payload), "digest": "sha256:" + hashlib.sha256(payload).hexdigest(),
                "workflow_run": {"id": 123, "head_sha": WORKFLOW_SHA, "head_branch": "main"}}
    monkeypatch.setattr(checks, "api", lambda path: {"total_count": 1, "artifacts": [artifact]})
    monkeypatch.setattr(checks.subprocess, "check_output", lambda argv: payload)
    assert checks.read_receipt(123, WORKFLOW_SHA) == original
    with pytest.raises(ValueError, match="exactly one"):
        checks.read_receipt(124, WORKFLOW_SHA)
    with pytest.raises(ValueError, match="another workflow run"):
        checks.read_receipt(123, "4" * 40)
    artifact["digest"] = "sha256:" + "0" * 64
    with pytest.raises(ValueError, match="differ from GitHub"):
        checks.read_receipt(123, WORKFLOW_SHA)


def test_owner_acceptance_uses_project_manifest_authentication():
    from scripts.ci_verify_pr_identity import authenticate_manifest
    import hmac

    raw = checks.canonical_json({"engineering": {"local_evidence_approval": checks.local_evidence_approval()}})
    synthetic_key = "synthetic-test-key-" * 3
    signature = hmac.new(synthetic_key.encode(), raw, hashlib.sha256).hexdigest()
    assert authenticate_manifest(raw, synthetic_key, signature)["engineering"]["local_evidence_approval"] == checks.local_evidence_approval()
    with pytest.raises(ValueError, match="authentication failed"):
        authenticate_manifest(raw + b" ", synthetic_key, signature)


def test_receipt_writer_uses_fixed_exclusive_path(tmp_path):
    receipt = engineering_fixture()[2]
    target = tmp_path / checks.RECEIPT_NAME
    with pytest.raises(ValueError, match="fixed runner temporary path"):
        admission.write_receipt(tmp_path / "other.json", receipt, tmp_path)
    admission.write_receipt(target, receipt, tmp_path)
    assert json.loads(target.read_bytes()) == receipt
    with pytest.raises(FileExistsError):
        admission.write_receipt(target, receipt, tmp_path)


def test_publisher_requires_same_reviewed_workflow(tmp_path, monkeypatch):
    monkeypatch.setattr(checks.subprocess, "check_output", lambda *args, **kwargs: WORKFLOW_SHA + "\n")
    runtime = {
        "GITHUB_ACTIONS": "true", "GITHUB_REPOSITORY": checks.REPOSITORY,
        "GITHUB_EVENT_NAME": "workflow_dispatch", "GITHUB_REF": "refs/heads/main", "GITHUB_RUN_ATTEMPT": "1",
        "GITHUB_ACTOR": "emptiesvoid-cloud", "GITHUB_TRIGGERING_ACTOR": "emptiesvoid-cloud",
        "GITHUB_WORKFLOW_REF": f"{checks.REPOSITORY}/{checks.PUBLISH_WORKFLOW}@refs/heads/main",
        "GITHUB_SHA": WORKFLOW_SHA, "GITHUB_WORKFLOW_SHA": WORKFLOW_SHA,
    }
    checks.verify_publisher_context(runtime, tmp_path, WORKFLOW_SHA)
    with pytest.raises(ValueError, match="same reviewed main commit"):
        checks.verify_publisher_context(runtime, tmp_path, "5" * 40)


def test_publisher_rejects_extra_files_and_changed_package_bytes(tmp_path, monkeypatch):
    packages = {}
    for name in checks.PACKAGES:
        raw = name.encode()
        (tmp_path / name).write_bytes(raw)
        packages[name] = (len(raw), hashlib.sha256(raw).hexdigest())
    monkeypatch.setattr(checks, "PACKAGES", packages)
    checks.verify_packages(tmp_path)
    extra = tmp_path / "SHA256SUMS"
    extra.write_bytes(b"not a PyPI upload")
    with pytest.raises(ValueError, match="exactly"):
        checks.verify_packages(tmp_path)
    extra.unlink()
    name = next(iter(packages))
    (tmp_path / name).write_bytes(b"x" * packages[name][0])
    with pytest.raises(ValueError, match="unexpected package bytes"):
        checks.verify_packages(tmp_path)
