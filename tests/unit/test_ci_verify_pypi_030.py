"""Synthetic release-gate checks; no authentication or upload."""

import hashlib
import io
import json
import zipfile
from types import SimpleNamespace

import pytest

from scripts import ci_verify_pypi_030 as checks
from scripts import ci_release_engineering_030 as admission


WORKFLOW_SHA = "1" * 40
SCOPE_SHA = "2" * 64


def engineering_fixture():
    run = {
        "id": 123, "head_sha": WORKFLOW_SHA, "head_branch": "main", "path": checks.ENGINEERING_WORKFLOW,
        "repository": {"full_name": checks.REPOSITORY}, "event": "workflow_dispatch", "run_attempt": 1,
        "head_repository": {"full_name": checks.REPOSITORY},
        "status": "completed", "conclusion": "success",
    }
    jobs = [
        {
            "id": i, "name": name, "run_id": 123, "run_attempt": 1, "head_sha": WORKFLOW_SHA,
            "status": "completed", "conclusion": "success",
            "steps": [{"name": step, "conclusion": "success"} for step in sorted(
                steps | {"Verify exact release source", "Verify bounded engineering receipt"}
            )],
        }
        for i, (name, steps) in enumerate(checks.REQUIRED_STEPS.items(), 1)
    ]
    result = {"exit_code": 0, "timed_out": False, "violation": None, "scratch_exhausted": False,
              "artifact_budget_exceeded": False, "remaining_processes": 0}
    proof = {
        "kind": "bounded_engineering_execution", "schema_version": 1, "repository": checks.REPOSITORY,
        "workflow_path": checks.ENGINEERING_WORKFLOW, "workflow_sha": WORKFLOW_SHA, "run_id": 123,
        "run_attempt": 1, "event": "workflow_dispatch", "ref": "refs/heads/main",
        "source_sha": checks.SOURCE, "source_tree": checks.SOURCE_TREE, "scope_sha256": SCOPE_SHA,
        "jobs": {job["name"]: {
            "job_id": job["id"], "source_sha": checks.SOURCE, "source_tree": checks.SOURCE_TREE,
            "scope_sha256": SCOPE_SHA, "supervisors": {name: result.copy() for name in checks.REQUIRED_STEPS[job["name"]]},
        } for job in jobs},
    }
    return run, {"total_count": len(jobs), "jobs": jobs}, proof


def test_engineering_gate_requires_exact_run_and_actual_steps(tmp_path, monkeypatch):
    run, jobs, receipt = engineering_fixture()

    def verify(record, listing, proof=receipt):
        checks.verify_engineering(123, record, listing, workflow_sha=WORKFLOW_SHA,
                                  scope_sha256=SCOPE_SHA, receipt=proof)

    verify(run, jobs)
    with pytest.raises(ValueError, match="exact reviewed workflow"):
        verify(run | {"head_sha": checks.SOURCE}, jobs)
    with pytest.raises(ValueError, match="exact reviewed workflow"):
        verify(run | {"event": "pull_request"}, jobs)
    with pytest.raises(ValueError, match="receipt identity"):
        verify(run, jobs, receipt | {"kind": "identity_preflight_only"})
    with pytest.raises(ValueError, match="receipt identity"):
        verify(run, jobs, receipt | {"source_tree": "4" * 40})
    with pytest.raises(ValueError, match="receipt identity"):
        verify(run, jobs, receipt | {"scope_sha256": "3" * 64})
    with pytest.raises(ValueError, match="incomplete"):
        verify(run, jobs | {"total_count": 4})
    original = jobs["jobs"][0]["conclusion"]
    jobs["jobs"][0]["conclusion"] = "skipped"
    with pytest.raises(ValueError, match="did not succeed"):
        verify(run, jobs)
    jobs["jobs"][0]["conclusion"] = original
    jobs["jobs"][0]["steps"][0]["conclusion"] = "skipped"
    with pytest.raises(ValueError, match="unexecuted"):
        verify(run, jobs)
    jobs["jobs"][0]["steps"][0]["conclusion"] = "success"
    proof = receipt["jobs"][jobs["jobs"][0]["name"]]
    with pytest.raises(ValueError, match="exact job checkout"):
        proof["job_id"] = 88
        verify(run, jobs)
    proof["job_id"] = jobs["jobs"][0]["id"]
    next(iter(proof["supervisors"].values()))["timed_out"] = True
    with pytest.raises(ValueError, match="bounded supervisor"):
        verify(run, jobs)
    scope = tmp_path / "engineering_scope.json"
    scope.write_text('{"state":"PROPOSED_NOT_AUTHORIZED"}', encoding="utf-8")
    monkeypatch.setattr(checks, "ENGINEERING_SCOPE", scope)
    with pytest.raises(ValueError, match="awaiting an exact Owner-approved contract"):
        checks.reviewed_scope_digest()
    valid_scope = {
        "state": "OWNER_APPROVED", "source_sha": checks.SOURCE, "source_tree": checks.SOURCE_TREE,
        "m2_j_operations": 0, "runs": 1, "run_attempt": 1,
        "limits": {"memory_bytes": 4 * 1024**3, "pids": 64, "cpu_quota_us": 200000,
                   "cpu_period_us": 100000, "artifact_bytes": 16 * 1024**2},
        "jobs": {job: {step: {"command": ["python", "fixture"], "operations": [step],
                               "seconds": 1000, "scratch_bytes": 1024}
                       for step in steps} for job, steps in checks.REQUIRED_STEPS.items()},
        "total_workload_seconds": 6000,
    }

    def write_scope():
        scope.write_text(json.dumps(valid_scope), encoding="utf-8")

    write_scope()
    assert checks.reviewed_scope_digest() == hashlib.sha256(scope.read_bytes()).hexdigest()
    valid_scope["limits"]["memory_bytes"] += 1
    write_scope()
    with pytest.raises(ValueError, match="resource envelope"):
        checks.reviewed_scope_digest()
    valid_scope["limits"]["memory_bytes"] -= 1
    valid_scope["limits"]["pids"] = 65
    write_scope()
    with pytest.raises(ValueError, match="resource envelope"):
        checks.reviewed_scope_digest()
    valid_scope["limits"]["pids"] = 64
    first = next(iter(next(iter(valid_scope["jobs"].values())).values()))
    first["seconds"] = 1001
    valid_scope["total_workload_seconds"] = 6001
    write_scope()
    with pytest.raises(ValueError, match="total time"):
        checks.reviewed_scope_digest()
    scope.write_text('{"state":"PROPOSED_NOT_AUTHORIZED"}', encoding="utf-8")
    with pytest.raises(ValueError, match="awaiting an exact Owner-approved contract"):
        admission.check_admission(tmp_path, tmp_path, {}, {}, {})
    monkeypatch.setattr(admission, "reviewed_scope_digest", lambda: SCOPE_SHA)
    with pytest.raises(ValueError, match="authorized first dispatch"):
        admission.check_admission(tmp_path, tmp_path, {}, {}, {"GITHUB_EVENT_NAME": "push"})

    governance = tmp_path / "governance"
    candidate = tmp_path / "candidate"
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
        "GITHUB_RUN_ATTEMPT": "1", "GITHUB_RUN_ID": "123", "GITHUB_SHA": WORKFLOW_SHA,
        "GITHUB_WORKFLOW_SHA": WORKFLOW_SHA,
    }
    admission_manifest = {"run_id": 123, "run_attempt": 1, "engineering": {
        "workflow_sha": WORKFLOW_SHA, "workflow_sha256": hashlib.sha256(workflow_blob).hexdigest(),
        "source_sha": checks.SOURCE, "source_tree": checks.SOURCE_TREE, "scope_sha256": SCOPE_SHA,
        "m2_j_operations": 0,
    }}
    event = {"inputs": {"execute_engineering": "true"}}
    admitted = admission.check_admission(governance, candidate, event, admission_manifest, runtime)
    assert admitted["kind"] == "engineering_admission_only" and admitted["source_sha"] == checks.SOURCE
    with pytest.raises(ValueError, match="authorized first dispatch"):
        admission.check_admission(governance, candidate, event, admission_manifest, runtime | {"GITHUB_RUN_ATTEMPT": "2"})

    original = engineering_fixture()[2]
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w") as archive:
        archive.writestr(checks.RECEIPT_NAME, json.dumps(original))
    payload = stream.getvalue()
    artifact = {"name": "qf030-engineering-receipt-123-attempt-1", "id": 800, "expired": False,
                "size_in_bytes": len(payload), "digest": "sha256:" + hashlib.sha256(payload).hexdigest()}
    monkeypatch.setattr(checks, "api", lambda path: {"total_count": 1, "artifacts": [artifact]})
    monkeypatch.setattr(checks.subprocess, "check_output", lambda argv: payload)
    assert checks.read_receipt(123) == original
    with pytest.raises(ValueError, match="exactly one"):
        checks.read_receipt(124)
    artifact["digest"] = "sha256:" + "0" * 64
    with pytest.raises(ValueError, match="differ from GitHub"):
        checks.read_receipt(123)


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
