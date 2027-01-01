"""One explicit fixture for the authenticated approved-fem worker only.

No test is discovered, added, or selected here. The entry point in the
release controller has already bound the science checkout and plan digest.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import sys


MODULE = "tests/integration/test_wedge15_pilot.py"
SHA256 = "315895bbbe5780554437f562084e3070553298ac2a7c46ffa02b213ff3436a93"
NODES = frozenset(MODULE + "::test_" + name for name in (
    "free_kernel", "body_and_faces", "affine_patch", "pure_bending_work", "contract_refusals",
))


def require(ok, label):
    if not ok:
        raise ValueError(label)


class Fixture:
    def __init__(self, source, stage, nodes, omissions):
        spec = stage["selection"]
        require(stage["stage"] == spec["partition"] == "approved-fem"
                and spec["profile"] == "quality-reference", "stage")
        data = json.dumps(nodes, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode()
        require(hashlib.sha256(data).hexdigest() == spec["ordered_json_sha256"]
                and len(nodes) == len(set(nodes)) == spec["count"], "selection")
        require({n for n in nodes if n.split("::")[0] == MODULE} == NODES
                and not (set(omissions) & NODES), "pilot membership")
        self.path = source / MODULE
        require(self.path.resolve(strict=True) == self.path
                and hashlib.sha256(self.path.read_bytes()).hexdigest() == SHA256, "fixture identity")
        self.active = None
        self.seen = set()

    def pytest_configure(self, config):
        require(not config.option.collectonly, "collection only")
        config.pluginmanager.register(self.permit(), "qf_innovation033_admission")

    def permit(self):
        class Permit:
            def authorized_node(inner):
                node = self.active
                require(node in NODES and node not in self.seen, "unbound or repeated fixture")
                self.seen.add(node)
                return node
        return Permit()

    def pytest_runtest_logstart(self, nodeid, location):
        require(self.active is None, "overlap")
        if nodeid in NODES:
            require(Path(location[0]).resolve(strict=True) == self.path, "fixture origin")
            self.active = nodeid

    def pytest_runtest_logfinish(self, nodeid, location):
        if nodeid in NODES:
            require(self.active == nodeid, "fixture completion")
            self.active = None


def run_approved(source, stage, nodes, omissions, scratch):
    """Preserve historical coverage, assertions, collection, IPC and receipt hooks."""
    import pytest
    from ci_031_r6_worker import ordinary_assertion
    from ci_main_reviewed_suite import ExactSuite, PartitionEvidence

    fixture = Fixture(source, stage, nodes, omissions)

    class CallFailures:
        @pytest.hookimpl(hookwrapper=True)
        def pytest_runtest_makereport(self, item, call):
            result = yield
            report = result.get_result()
            report.qf_call_assertion = report.failed and ordinary_assertion(item, call, report)

    plugins = [CallFailures(), ExactSuite(nodes, omissions), PartitionEvidence(scratch), fixture]
    if sys.platform == "linux":
        from ci_031_ipc import SpawnEvidence
        plugins.append(SpawnEvidence(scratch))
    args = ["-q", "--tb=short", "--durations=20", "-p", "no:cacheprovider",
            f"--junitxml={scratch / 'junit.xml'}", "-p", "pytest_cov", "--cov=solveur",
            "--cov-branch", "--cov-config=pyproject.toml", "--cov-report=", "--cov-fail-under=0"]
    code = int(pytest.main([*nodes, *args], plugins=plugins))
    if not code:
        require(fixture.seen == NODES and fixture.active is None, "missing pilot")
    return code
