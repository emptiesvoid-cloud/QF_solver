"""Exercise signed GitHub admission through the release supervisors using doubles."""
from __future__ import annotations

import hashlib
import hmac
import importlib
import json
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

from scripts import ci_main_reviewed_suite as reviewed
from scripts import ci_release_compatibility as wp13
from scripts.ci_verify_pr_identity import load_approved_manifest
from tests.unit.test_ci_verify_pr_identity import _commit, _git, _repo, _workflow_hashes


PYTHON_MINOR = f"{sys.version_info.major}.{sys.version_info.minor}"
LIMITS = {"seconds": 1, "memory_bytes": 64 * 1024**2, "pids": 2,
          "cpu_quota_us": 100000, "cpu_period_us": 100000}
STORAGE = 64 * 1024**2
ARTIFACTS = 4 * 1024**2
REPO = "emptiesvoid-cloud/QF_solver"


def _scope(root, release):
    partitions = {key: [node] for key, node in zip(
        release.REVIEWED_LIMITS, sorted(reviewed.RELEASE_CAMPAIGN_EXCEPTIONS) + [
            "tests/unit/test_demo.py::test_a", "tests/unit/test_demo.py::test_b"],
        strict=True,
    )}
    profiles = {}
    for profile, targets in reviewed.TARGETS.items():
        if profile == "quality-reference":
            lots = partitions
        elif profile == "docs-packaging":
            lots = {name: [f"{targets[0]}::test_{name.split('-')[1]}"]
                    for name in ("packaging-software", "packaging-tet4")}
        else:
            lots = {profile: [f"{targets[0]}::test_example"]}
        nodes = [node for lot in lots.values() for node in lot]
        modules = {}
        for module in {node.split("::")[0] for node in nodes}:
            path = root / module
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(b"# Synthetic admission fixture only.\n")
            modules[module] = hashlib.sha256(path.read_bytes()).hexdigest()
        profiles[profile] = {
            "state": "REVIEWED_RELEASE_CI", "mechanical_accounting": "PARTIAL", "review": "fixture",
            "module_sha256": modules, "nodeids": nodes, "partitions": lots,
        }
    scope_path = root / reviewed.SCOPE
    scope_path.parent.mkdir(parents=True)
    scope_path.write_bytes(json.dumps({"schema": "qf-main-release-scope-v1", "profiles": profiles}).encode())
    return profiles, hashlib.sha256(scope_path.read_bytes()).hexdigest()


@pytest.mark.parametrize(("event_name", "attempt"), [("pull_request", 1), ("push", 1), ("push", 2)])
def test_signed_release_admission(tmp_path, monkeypatch, event_name, attempt):
    monkeypatch.syspath_prepend(str(Path(wp13.__file__).parent))
    bounded = importlib.import_module("ci_run_bounded_step")
    release = importlib.import_module("ci_main_release_reference")
    root, before = _repo(tmp_path)
    _git(root, "config", "core.autocrlf", "false")
    _git(root, "checkout", "-b", "feature")
    scopes, scope_hash = _scope(root, release)
    wp13_entry = Path(wp13.__file__).read_bytes().replace(b"\r\n", b"\n")
    (root / "scripts").mkdir()
    (root / "scripts/ci_release_compatibility.py").write_bytes(wp13_entry)
    head = _commit(root, "reviewed test scope")
    _git(root, "checkout", "main")
    _git(root, "merge", "--no-ff", "--no-edit", "feature")
    sha = _git(root, "rev-parse", "HEAD")
    tree = _git(root, "rev-parse", "HEAD^{tree}")
    event = {"repository": {"full_name": REPO}}
    pr_ref = "refs/pull/42/merge"
    if event_name == "pull_request":
        ref = pr_ref
        event.update(number=42, pull_request={
            "head": {"sha": head, "repo": {"full_name": REPO}}, "base": {"sha": before, "ref": "main"},
        })
        event_identity = {"pr": 42, "base_ref": "main", "head": head, "base": before, "merge_tree": tree}
    else:
        ref = "refs/heads/main"
        event.update(ref=ref, before=before, after=sha)
        event_identity = {"before": before, "tree": tree}

    commands = {
        profile: ["-m", "pytest", *targets] for profile, targets in reviewed.TARGETS.items()
    }
    commands["quality-reference"].extend(("--cov=solveur", "--cov-branch", "--cov-fail-under=80"))
    commands["quality-p0"][:0] = ["-m", "coverage", "run", "--rcfile=.coveragerc-p0"]
    storage = {"release_scratch_bytes": STORAGE, "release_artifact_bytes": ARTIFACTS}
    plans = {
        name: {"python_args": args, "python_minor": PYTHON_MINOR, "limits": LIMITS,
               "reviewed_software_scope_sha256": scope_hash, **storage}
        for name, args in commands.items()
    }
    plans["quality-reference"]["release_partitions"] = {
        name: {"limits": LIMITS, "scratch_bytes": STORAGE, "artifact_bytes": ARTIFACTS}
        for name in scopes["quality-reference"]["partitions"]
    }
    plans["docs-packaging"]["release_partitions"] = {
        name: {"limits": LIMITS, **storage} for name in scopes["docs-packaging"]["partitions"]
    }
    for platform in ("linux", "win32"):
        plans[f"quality-wp13-{platform}-{PYTHON_MINOR}"] = {
            "python_args": wp13.WP13, "limits": LIMITS, **storage, "selection_sha256": "fixture-wp13",
            "entry_sha256": hashlib.sha256(wp13_entry).hexdigest(),
        }
    manifest = {
        "event": event_name, "repository": REPO, "ref": ref, "sha": sha, "parents": [before, head],
        "workflow_sha256": _workflow_hashes(root, sha), "run_id": 500, "run_attempt": attempt,
        "profiles": plans, **event_identity,
    }
    event_path = tmp_path / "event.json"
    event_path.write_text(json.dumps(event), encoding="utf-8")
    for name, value in {
        "GITHUB_ACTIONS": "true", "GITHUB_EVENT_NAME": event_name, "GITHUB_REPOSITORY": REPO,
        "GITHUB_REF": ref, "GITHUB_SHA": sha, "GITHUB_RUN_ID": "500", "GITHUB_RUN_ATTEMPT": str(attempt),
        "GITHUB_EVENT_PATH": str(event_path), "RUNNER_TEMP": str(tmp_path),
    }.items():
        monkeypatch.setenv(name, value)
    monkeypatch.chdir(root)
    monkeypatch.delenv("QF_APPROVED_IDENTITY_MANIFEST", raising=False)

    def sign():
        key = "test-fixture-key-for-admission-only"
        raw = json.dumps(manifest)
        monkeypatch.setenv("QF_APPROVED_IDENTITY_MANIFEST_JSON", raw)
        monkeypatch.setenv("QF_MANIFEST_AUTH_SECRET", key)
        monkeypatch.setenv("QF_MANIFEST_SIGNATURE", hmac.new(key.encode(), raw.encode(), hashlib.sha256).hexdigest())

    calls = []

    def supervised(command, *, env, cwd=None, check=False):
        assert (cwd or Path.cwd()) == root and not check
        assert not any(key.startswith(("QF_APPROVED_", "QF_MANIFEST_")) for key in env)
        assert command[command.index("--seconds") + 1] == "1"
        assert command[command.index("--memory-bytes") + 1] == str(LIMITS["memory_bytes"])
        calls.append(command[command.index("--") + 2:])
        if "quality-p0" in command:
            folder = Path(command[command.index("--artifact-directory") + 1])
            folder.mkdir()
            (folder / ".coverage").touch()
        return SimpleNamespace(returncode=0)

    subprocess_double = SimpleNamespace(run=supervised, CalledProcessError=subprocess.CalledProcessError)
    monkeypatch.setattr(release, "subprocess", subprocess_double)
    monkeypatch.setattr(bounded, "subprocess", subprocess_double)
    monkeypatch.setattr(release, "combine_reports", lambda _, __, partitions, ___, status: (
        status if partitions == scopes["quality-reference"]["partitions"] else 2
    ))
    monkeypatch.setattr(wp13, "subprocess", subprocess_double)
    monkeypatch.setattr(wp13, "load_nodeids", lambda: (["fixture"], "fixture-wp13"))

    def run(profile, args=None):
        argv = ["ci_run_bounded_step", "--profile", profile, "--", *(commands[profile] if args is None else args)]
        monkeypatch.setattr(bounded, "sys", SimpleNamespace(
            platform="linux", executable=sys.executable, version_info=sys.version_info, stderr=sys.stderr,
        ))
        with monkeypatch.context() as invocation:
            invocation.setattr(sys, "argv", argv)
            return bounded.main()

    sign()
    assert load_approved_manifest(root) == manifest
    for name, count in (("quality-reference", 6), ("quality-p0", 1), ("docs-tests", 1), ("docs-packaging", 2)):
        calls.clear()
        assert run(name) == 0
        assert len(calls) == count
        assert all("scripts.ci_main_reviewed_suite" in command and scope_hash in command for command in calls)
        if count > 1:
            assert {command[command.index("--release-partition") + 1] for command in calls} == set(
                scopes[name]["partitions"]
            )
    calls.clear()
    for platform, args in (("linux", []), ("win32", ["--capacity-mib"])):
        monkeypatch.setattr(wp13, "sys", SimpleNamespace(
            argv=["ci_release_compatibility", *args], platform=platform, executable=sys.executable,
            version_info=sys.version_info, stderr=sys.stderr,
        ))
        assert wp13.main() == 0
    assert calls == [["-B", *wp13.WP13]]

    calls.clear()
    assert run("docs-tests", [*commands["docs-tests"], "-x"]) == 1
    with monkeypatch.context() as rejected:
        rejected.setenv("GITHUB_RUN_ATTEMPT", str(attempt + 1))
        assert run("quality-reference") == 1
        assert wp13.main() == 125
    with monkeypatch.context() as rejected:
        rejected.setenv("GITHUB_EVENT_NAME", "workflow_dispatch")
        assert run("docs-tests") == 1
        assert wp13.main() == 125
    plans["quality-reference"].pop("release_partitions")
    sign()
    assert run("quality-reference") == 1
    plans["docs-tests"]["limits"] = {**LIMITS, "seconds": 181}
    sign()
    assert run("docs-tests") == 1
    plans["docs-tests"]["limits"] = LIMITS
    manifest.update(event="workflow_dispatch", ref="refs/heads/main", tree=tree)
    with monkeypatch.context() as dispatch:
        dispatch.setenv("GITHUB_EVENT_NAME", "workflow_dispatch")
        dispatch.setenv("GITHUB_REF", "refs/heads/main")
        sign()
        assert load_approved_manifest(root) == manifest
        assert run("docs-tests") == 1
        assert wp13.main() == 125
    assert not calls
