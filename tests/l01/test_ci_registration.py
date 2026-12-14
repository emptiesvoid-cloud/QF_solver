"""Synthetic CI identity, authorization and preflight refusals; no FEM."""
import copy
import hashlib
import hmac
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import l01_ci_manifest as manifest  # noqa: E402
import l01_ci_preflight as preflight  # noqa: E402
import development_autonomous as controller  # noqa: E402
import l01_ci_smoke as smoke  # noqa: E402


def git(root, *args):
    return subprocess.check_output(["git", *args], cwd=root, text=True, stderr=subprocess.STDOUT).strip()


@pytest.fixture
def proposal(tmp_path):
    root = tmp_path / "repo"
    root.mkdir()
    git(root, "init", "-b", "main")
    git(root, "config", "user.name", "L01 synthetic")
    git(root, "config", "user.email", "l01-synthetic@example.invalid")
    for path in (manifest.REGISTRY, manifest.WORKFLOW, ".github/workflows/quality.yml", ".github/workflows/docs-tests.yml"):
        target = root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        if path == manifest.REGISTRY:
            shutil.copyfile(ROOT / manifest.REGISTRY, target)
        else:
            target.write_text("name: synthetic\n", encoding="utf-8")
    (root / "base.txt").write_text("base\n")
    git(root, "add", ".")
    git(root, "commit", "-m", "base")
    git(root, "checkout", "-b", "feature")
    (root / "feature.txt").write_text("feature\n")
    git(root, "add", ".")
    git(root, "commit", "-m", "head")
    head = git(root, "rev-parse", "HEAD")
    git(root, "checkout", "main")
    (root / "base.txt").write_text("updated base\n")
    git(root, "add", ".")
    git(root, "commit", "-m", "updated base")
    base = git(root, "rev-parse", "HEAD")
    git(root, "merge", "--no-ff", "feature", "-m", "synthetic merge")
    merge = git(root, "rev-parse", "HEAD")
    event = {"number": 183, "repository": {"full_name": "emptiesvoid-cloud/QF_solver"},
             "pull_request": {"base": {"ref": "0.3.0", "sha": base},
                              "head": {"sha": head, "repo": {"full_name": "emptiesvoid-cloud/QF_solver"}}}}
    runtime = {"event": "pull_request", "repository": "emptiesvoid-cloud/QF_solver", "ref": "refs/pull/183/merge",
               "sha": merge, "run_id": "123", "run_attempt": "1"}
    wheels = {}
    for cell in manifest.CELLS:
        wheels[cell] = {}
        for label in ("direct", "from-sdist"):
            path = tmp_path / cell / label / manifest.WHEEL_NAME
            path.parent.mkdir(parents=True)
            path.write_bytes(f"synthetic {cell} {label}".encode())
            wheels[cell][label] = path
    cell = manifest.CELLS[0]
    data = manifest.prepare(root, event, runtime, wheels)
    return root, event, runtime, wheels[cell]["direct"], wheels[cell]["from-sdist"], data


def test_ci_registration_accepts_exact_synthetic_identity(proposal):
    root, event, runtime, direct, rebuilt, data = proposal
    assert manifest.verify(root, event, runtime, data, direct, rebuilt, manifest.CELLS[0]) == data
    assert len(data["registry"]["cases"]) == 8
    assert len(data["wheels"]) == 8
    assert data["registry"]["limits"]["suite_seconds_both_wheels"] == 600


def test_ci_registration_rejects_wrong_checkout_and_wheel(proposal, tmp_path):
    root, event, runtime, direct, rebuilt, data = proposal
    with pytest.raises((ValueError, subprocess.SubprocessError)):
        manifest.identity(root / "tests", event, runtime)
    rebuilt.write_bytes(b"changed wheel")
    with pytest.raises(ValueError, match="differs"):
        manifest.verify(root, event, runtime, data, direct, rebuilt, manifest.CELLS[0])


def test_ci_registration_rejects_wrong_node_and_synthetic_signature(proposal):
    root, event, runtime, direct, rebuilt, data = proposal
    altered = copy.deepcopy(data)
    altered["registry"]["cases"]["tet4_uniaxial"] = "tests/l01/wrong.py::test_wrong"
    with pytest.raises(ValueError, match="differs"):
        manifest.verify(root, event, runtime, altered, direct, rebuilt, manifest.CELLS[0])
    raw = json.dumps(data, sort_keys=True).encode()
    secret = "synthetic-test-only-key-with-32-characters"
    signature = hmac.new(secret.encode(), raw, hashlib.sha256).hexdigest()
    assert manifest.authenticate_manifest(raw, secret, signature) == data
    with pytest.raises(ValueError, match="authentication failed"):
        manifest.authenticate_manifest(raw + b" ", secret, signature)


def test_ci_preflight_refuses_unregistered_node_and_low_space(tmp_path):
    with pytest.raises(ValueError, match="unregistered"):
        preflight.command(sys.executable, "tests/l01/wrong.py::test_wrong", tmp_path)
    class Usage:
        free = 1024**3 - 1
    with pytest.raises(ValueError, match="insufficient free disk"):
        preflight.free_disk([tmp_path], usage=lambda path: Usage())


def test_ci_controller_preserves_native_guards_and_refuses_skipped_junit(tmp_path):
    assert controller.native_guards({})["QF_SOLVER_NO_NATIVE_EXECUTION"] == "UNSET"
    assert controller.native_guards({"QF_SOLVER_NO_NATIVE_EXECUTION": "1"})["QF_SOLVER_NO_NATIVE_EXECUTION"] == "ACTIVE"
    assert controller.native_guards({"WPC01_SPATIAL_NO_FEM_TEST": "1"})["WPC01_SPATIAL_NO_FEM_TEST"] == "ACTIVE"
    node = manifest.CASES["invalid_connectivity"]
    junit = tmp_path / "junit.xml"
    junit.write_text('<testsuite><testcase name="test_rejects_bad_connectivity"/></testsuite>', encoding="utf-8")
    assert controller._junit_ok(junit, node)
    junit.write_text('<testsuite><testcase name="test_rejects_bad_connectivity"><skipped/></testcase></testsuite>',
                     encoding="utf-8")
    assert not controller._junit_ok(junit, node)


def test_ci_solver_environment_does_not_inherit_signing_secrets(tmp_path, monkeypatch):
    monkeypatch.setenv("QF_CI_L01_AUTH_SECRET", "synthetic-only-secret")
    monkeypatch.setenv("QF_CI_L01_MANIFEST_SIGNATURE", "synthetic-only-signature")
    monkeypatch.setenv("QF_SOLVER_NO_NATIVE_EXECUTION", "1")
    env = preflight.environment(tmp_path, manifest.registry(ROOT))
    assert "QF_CI_L01_AUTH_SECRET" not in env and "QF_CI_L01_MANIFEST_SIGNATURE" not in env
    assert controller.native_guards(env) == controller.native_guards(dict(os.environ))
    assert all(env[name] == "1" for name in manifest.THREADS)


def test_ci_smoke_waits_for_zombie_pid_to_disappear(monkeypatch):
    class Zombie:
        def status(self):
            return smoke.psutil.STATUS_ZOMBIE
    monkeypatch.setattr(smoke.psutil, "Process", lambda pid: Zombie())
    ticks = iter((0, 0, 6))
    assert not smoke.gone(123, clock=lambda: next(ticks), sleep=lambda delay: None)
    def missing(pid):
        raise smoke.psutil.NoSuchProcess(pid)
    monkeypatch.setattr(smoke.psutil, "Process", missing)
    ticks = iter((0, 0))
    assert smoke.gone(123, clock=lambda: next(ticks), sleep=lambda delay: None)
