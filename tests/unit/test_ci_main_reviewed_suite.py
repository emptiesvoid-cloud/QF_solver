"""Synthetic tests for the main CI launch boundary."""

import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from scripts import ci_main_reviewed_suite as guard

RUNNER = Path(guard.__file__).resolve()
MODULE = "tests/unit/test_reviewed_dummy.py"
NODE = MODULE + "::test_dummy"
REFERENCE = [
    "-m", "pytest", "tests/unit", "tests/integration", "-m", "not evidence",
    "--cov=solveur", "--cov-branch", "--cov-fail-under=80",
]


def write_scope(root, test_source, *, node=NODE, state="REVIEWED_SOFTWARE_ONLY"):
    # The supervised temporary directory can live below the real checkout.
    # Make the dummy project independent of the enclosing pytest configuration.
    (root / "pytest.ini").write_text("[pytest]\n", encoding="utf-8")
    path = root / MODULE
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(test_source, encoding="utf-8")
    entry = {
        "state": state,
        "fem_operations": 0,
        "nodeids": [node],
        "review": "synthetic fixture only",
        "module_sha256": {node.split("::")[0]: hashlib.sha256(path.read_bytes()).hexdigest()},
    }
    scope = root / guard.SCOPE
    scope.parent.mkdir(parents=True, exist_ok=True)
    scope.write_text(json.dumps({"schema": "qf-main-software-scope-v1", "profiles": {"quality-reference": entry}}))
    return hashlib.sha256(scope.read_bytes()).hexdigest()


def test_automatic_main_profiles_and_bounds():
    assert guard.automatic_main_profile("quality-reference", {"event": "pull_request", "base_ref": "main"})
    assert guard.automatic_main_profile("docs-packaging", {"event": "push", "ref": "refs/heads/main"})
    assert not guard.automatic_main_profile("docs-packaging", {"event": "push", "ref": "refs/heads/0.3.0"})
    assert not guard.automatic_main_profile("quality-reference", {"event": "workflow_dispatch", "ref": "refs/heads/main"})
    limits = {"seconds": 120, "memory_bytes": 4 * 1024**3, "pids": 256, "cpu_quota_us": 200000, "cpu_period_us": 100000}
    guard.check_limits("docs-packaging", limits)
    for key in ("seconds", "memory_bytes", "pids", "cpu_quota_us"):
        with pytest.raises(ValueError, match="ceilings"):
            guard.check_limits("docs-packaging", limits | {key: limits[key] + 1})


@pytest.mark.parametrize("kind", ["digest", "pending", "source", "mechanical", "coverage"])
def test_guard_refuses_before_launch(tmp_path, kind):
    kwargs = {}
    if kind == "pending":
        kwargs["state"] = "PENDING_REVIEW"
    if kind == "mechanical":
        kwargs["node"] = "tests/unit/test_hex8_campaign.py::test_example"
    digest = write_scope(tmp_path, "raise AssertionError('must never import')\n", **kwargs)
    args = REFERENCE.copy()
    if kind == "digest":
        digest = "0" * 64
    if kind == "source":
        (tmp_path / MODULE).write_text("raise RuntimeError('changed')\n", encoding="utf-8")
    if kind == "coverage":
        args.remove("--cov-fail-under=80")
    with pytest.raises(ValueError):
        guard.planned_args(tmp_path, "quality-reference", args, {"reviewed_software_scope_sha256": digest})


@pytest.mark.parametrize(
    ("source", "args", "expected"),
    [
        ("def test_dummy():\n    assert 2 + 2 == 4\n", [], 0),
        ("def test_dummy():\n    assert False\n", [], 1),
        ("import pytest\n@pytest.mark.skip\ndef test_dummy():\n    assert False\n", [], 1),
        ("def test_dummy():\n    assert False\n", ["-k", "nonexistent"], 4),
    ],
)
def test_exact_suite_status(tmp_path, source, args, expected):
    digest = write_scope(tmp_path, source)
    env = os.environ | {"PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1"}
    result = subprocess.run(
        [sys.executable, "-B", RUNNER, "quality-reference", digest, *args],
        cwd=tmp_path, env=env, capture_output=True, text=True, timeout=30, check=False,
    )
    assert result.returncode == expected, result.stdout + result.stderr


def test_exact_suite_preserves_coverage_failure(tmp_path):
    target = tmp_path / "covered_dummy.py"
    target.write_text(
        "def choose(flag):\n    if flag:\n        return 1\n    return 0\n\ndef other():\n    return 7\n",
        encoding="utf-8",
    )
    digest = write_scope(tmp_path, "import covered_dummy\n\ndef test_dummy():\n    assert covered_dummy.choose(True) == 1\n")
    result = subprocess.run(
        [sys.executable, "-B", RUNNER, "quality-reference", digest,
         "-p", "pytest_cov", "--cov=covered_dummy", "--cov-branch", "--cov-fail-under=80"],
        cwd=tmp_path, env=os.environ | {
            "PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1", "PYTHONPATH": str(tmp_path),
            "COVERAGE_FILE": str(tmp_path / ".coverage"),
        },
        capture_output=True, text=True, timeout=30, check=False,
    )
    assert result.returncode == 1
    assert "Required test coverage of 80% not reached" in result.stdout, result.stdout + result.stderr
