"""Synthetic release-gate checks; no authentication or upload."""

import hashlib

import pytest

from scripts import ci_verify_pypi_030 as checks


def engineering_fixture():
    run = {
        "id": 123, "head_sha": checks.SOURCE, "head_branch": "main", "path": ".github/workflows/quality.yml",
        "repository": {"full_name": checks.REPOSITORY}, "event": "workflow_dispatch", "run_attempt": 1,
        "status": "completed", "conclusion": "success",
    }
    jobs = [
        {
            "name": name, "run_id": 123, "run_attempt": 1, "head_sha": checks.SOURCE, "status": "completed",
            "conclusion": "success", "steps": [{"name": step, "conclusion": "success"} for step in sorted(steps)],
        }
        for name, steps in checks.REQUIRED_STEPS.items()
    ]
    return run, {"total_count": len(jobs), "jobs": jobs}


def test_engineering_gate_requires_exact_run_and_actual_steps():
    run, jobs = engineering_fixture()
    checks.verify_engineering(123, run, jobs)
    with pytest.raises(ValueError, match="exact accepted source"):
        checks.verify_engineering(123, run | {"head_sha": "6cb31140536f2126c8ae3b875711f276e87e88d0"}, jobs)
    with pytest.raises(ValueError, match="exact accepted source"):
        checks.verify_engineering(123, run | {"event": "pull_request"}, jobs)
    with pytest.raises(ValueError, match="incomplete"):
        checks.verify_engineering(123, run, jobs | {"total_count": 4})
    original = jobs["jobs"][0]["conclusion"]
    jobs["jobs"][0]["conclusion"] = "skipped"
    with pytest.raises(ValueError, match="did not succeed"):
        checks.verify_engineering(123, run, jobs)
    jobs["jobs"][0]["conclusion"] = original
    jobs["jobs"][0]["steps"][0]["conclusion"] = "skipped"
    with pytest.raises(ValueError, match="unexecuted"):
        checks.verify_engineering(123, run, jobs)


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
