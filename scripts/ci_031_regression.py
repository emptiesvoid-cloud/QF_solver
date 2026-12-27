"""Non-mechanical regression checks for signed controls and the actual pytest evidence adapter."""
from __future__ import annotations

import copy
import os
import sys
from pathlib import Path
import tempfile
import unittest

from ci_031_checks import COMMANDS, DOCUMENTATION, ENGINEERING, VERIFY_ALL, WP14, extended
from ci_031_contract import (GOVERNANCE, OWNER, REPOSITORY, ROOT, SCIENCE, canonical, contract, digest, git, save)
from ci_031_doubles import supervision
from ci_031_results import terminal
from ci_031_transport import WORKFLOW, context
from ci_031_worker import run_tests


def extended_double():
    import re
    spec = dict(head="a"*40, run_id=13, separate_budget_sha256="b"*64, catalogues={})
    files = {"stdout.log": b"synthetic"}
    evidence = dict(science=SCIENCE, tree=contract()["source"]["tree"], run_id=13, attempt=1,
                    producer=spec["head"], m2j_credits=0, budget_sha256=spec["separate_budget_sha256"],
                    groups={}, outcomes={}, generated={}, engineering_docs=True, evidence_enabled=True)
    for k, names in COMMANDS.items():
        evidence["groups"][k] = [
            dict(name=n, status="PASS", exit_code=0, attempt=1, elapsed_seconds=1,
                 supervisor="COMPLETED_WITHIN_LIMITS", log="stdout.log", log_sha256=digest(files["stdout.log"]))
            for n in names]
    for k in ("engineering", "mitc4", "benchmark", "documentation"):
        evidence["outcomes"][k] = {"node": "PASS"}
        spec["catalogues"][k] = digest(canonical(["node"]))
    for n in ("docs_manifest.json", "review_readiness.json"):
        files[n] = b'{"fixture":true}'
        evidence["generated"][n] = digest(files[n])
    history = git(ROOT, "show", SCIENCE + ":.github/workflows/quality.yml").decode()
    nodes = re.findall(r"^ +(tests/verification/\S+::\S+)$", history, re.MULTILINE)
    evidence.update(wp14_cases=dict.fromkeys(nodes, "PASS"), recovered_evidence=True,
                    archive_sha256="0393475ea1e78dcae2725b4dfcd649a6353c7094a6735efbfe16033a5df58a42",
                    manifest_sha256="c1f6136f031288438d94fd00fa9a4c8a8d4a429d11aee9c576e0c85ec8ce8836")
    files["verify-all.json"] = canonical(dict(profile="engineering", status="PASS", scope="tet4-linear-static",
        passed_command_count=5, command_count=5, commands=[dict(command=["python", *c], return_code=0) for c in VERIFY_ALL]))
    return spec, files, evidence


class Checks(unittest.TestCase):
    def test_budget_hash_is_bound(self):
        import ci_031_admission as a
        binding = contract()["binding"]
        old = binding["historical_budget_sha256"]
        self.assertRegex(old, "^[a-f0-9]{64}$")
        for value in (old[:60], "0" * 64, old + "0000"):
            changed = binding | {"historical_budget_sha256": value}
            with self.assertRaisesRegex(ValueError, "historical budget"):
                a.verify({"qf_031": changed}, changed, "reference", "")

    def test_strict_extended_evidence(self):
        spec, files, controls = extended_double()
        accepted = files | {"controls.json": canonical(controls)}
        extended(accepted, spec, [WP14, ENGINEERING, DOCUMENTATION])
        for bad in ({"verify-all.json": b'{"status":"SKIPPED"}'}, {"stdout.log": b""}, {"docs_manifest.json": b"{}"}):
            with self.assertRaises((ValueError, KeyError)):
                extended(accepted | bad, spec, COMMANDS)
        for group in COMMANDS:
            failed = copy.deepcopy(controls)
            failed["groups"][group][0]["status"] = "NOT_RUN"
            with self.assertRaises(ValueError):
                extended(files | {"controls.json": canonical(failed)}, spec, COMMANDS)
        controls["wp14_cases"].popitem()
        with self.assertRaises(ValueError):
            extended(files | {"controls.json": canonical(controls)}, spec, COMMANDS)

    def test_transport_is_exclusive(self):
        stage = contract()["staging"]
        ref = "refs/heads/main"
        env = dict(GITHUB_REF=ref, GITHUB_EVENT_NAME="workflow_dispatch", GITHUB_ACTIONS="true",
                   GITHUB_ACTOR=OWNER, GITHUB_TRIGGERING_ACTOR=OWNER, GITHUB_REPOSITORY=REPOSITORY,
                   GITHUB_JOB="transport-031", GITHUB_RUN_ATTEMPT="1", GITHUB_RUN_ID="11",
                   GITHUB_WORKFLOW_REF=f"{REPOSITORY}/{WORKFLOW}@{ref}", GITHUB_SHA="a"*40,
                   GITHUB_WORKFLOW_SHA="a"*40, PRIVATE_STAGING_SHA=stage["commit"], CONFIRM_TRANSPORT_CHECK="true",
                   CONFIRM_STAGE="false", CONFIRM_PUBLISH="false", EXPECTED_TAG_OBJECT_SHA="", ENGINEERING_RUN_ID="")
        context(env, "a"*40, stage)
        old = "refs/heads/" + GOVERNANCE
        with self.assertRaises(ValueError):
            context(env | {"GITHUB_REF": old, "GITHUB_WORKFLOW_REF": f"{REPOSITORY}/{WORKFLOW}@{old}"}, "a"*40, stage)
        for key in ["CONFIRM_STAGE", "CONFIRM_PUBLISH", "PRIVATE_STAGING_SHA", "GITHUB_RUN_ATTEMPT", "GITHUB_REF"]:
            with self.assertRaises(ValueError):
                context(env | {key: "true"}, "a"*40, stage)

    def test_only_ordinary_call_assertions_defer(self):
        original = Path.cwd()
        with tempfile.TemporaryDirectory() as name:
            folder = Path(name)
            try:
                os.chdir(folder)
                path = Path("tests/documentation/test_docs_generation.py")
                path.parent.mkdir(parents=True)
                path.write_text(
                    "def test_leaf():\n    assert 2 == 3\n"
                    "def test_second():\n    assert 'a' == 'b'\n"
                    "def test_safety():\n    raise FloatingPointError('stop')\n"
                    "def test_limit():\n    assert 0.1 <= 1e-8\n"
                    "def test_status():\n    status = 'FAIL'\n    assert status == 'PASS'\n"
                    "def test_manual():\n    raise AssertionError('stop')\n"
                    "def helper():\n    assert False\n"
                    "def test_indirect():\n    helper()\n", encoding="utf-8")
                stage = contract()["stages"][7]
                for label in ("leaf", "safety", "limit", "status", "manual", "indirect"):
                    nodes = [path.as_posix() + "::test_" + label]
                    if label == "leaf":
                        nodes.append(path.as_posix() + "::test_second")
                    output = folder / label
                    output.mkdir()
                    self.assertEqual(run_tests(nodes, {}, stage["stage"], output), 1)
                    save(output / "supervisor.json", supervision(stage) | {"exit_code": 1})
                    if label == "leaf":
                        self.assertEqual(terminal(stage, output, nodes, {}, {}, status=1)["failed"], nodes)
                    else:
                        with self.assertRaisesRegex(ValueError, "non-deferrable"):
                            terminal(stage, output, nodes, {}, {}, status=1)
            finally:
                os.chdir(original)
                sys.modules.pop("test_docs_generation", None)

    def test_executed_gmsh_leaf_keeps_fail_and_guards(self):
        node = ("tests/unit/test_code_aster_tet10_dynamic.py::"
                "test_tet10_dynamic_qf_modal_model_is_structural_and_finite")
        stage = contract()["stages"][4]
        optional = {node: "optional Gmsh dependency is not installed"}
        with tempfile.TemporaryDirectory() as name:
            folder = Path(name)
            save(folder / "supervisor.json", supervision(stage) | {"exit_code": 1})
            (folder / "junit.xml").write_text(
                '<testsuite><testcase classname="tests.unit.test_code_aster_tet10_dynamic" '
                'name="' + node.split("::")[1] + '"><failure/></testcase></testsuite>', encoding="utf-8")
            row = dict(nodeid=node, outcome="FAIL", seconds=1, failure="ordinary assertion", call_assertion=True)
            data = folder / "node-results.jsonl"
            data.write_bytes(canonical(row) + b"\n")
            self.assertEqual(terminal(stage, folder, [node], optional, {}, status=1)["failed"], [node])
            with self.assertRaisesRegex(ValueError, "non-deferrable"):
                terminal(stage, folder, [node], {node: "unreviewed"}, {}, status=1)
            data.write_bytes(canonical(row | {"call_assertion": False}) + b"\n")
            with self.assertRaisesRegex(ValueError, "non-deferrable"):
                terminal(stage, folder, [node], optional, {}, status=1)

    def test_real_pytest_adapter(self):
        original = Path.cwd()
        with tempfile.TemporaryDirectory() as name:
            folder = Path(name)
            try:
                os.chdir(folder)
                Path("src/solveur").mkdir(parents=True)
                Path("src/solveur/__init__.py").write_text("value=1\n")
                Path("pyproject.toml").write_text('[tool.coverage.run]\nbranch=true\nsource=["solveur"]\n'
                    '[tool.coverage.report]\nfail_under=80\n[tool.pytest.ini_options]\npythonpath=["src"]\n')
                Path("test_fixture.py").write_text('import pytest\nfrom solveur import value\n'
                    'def test_a():assert value == 1\n@pytest.mark.skip(reason="synthetic")\ndef test_b():pass\n')
                stage = contract()["stages"][0]
                nodes = ["test_fixture.py::test_a", "test_fixture.py::test_b"]
                optional = {nodes[1]: "synthetic"}
                before = {k: os.environ.get(k) for k in ("COVERAGE_FILE", "PYTEST_DISABLE_PLUGIN_AUTOLOAD")}
                try:
                    os.environ.update(COVERAGE_FILE=str(folder/".coverage"), PYTEST_DISABLE_PLUGIN_AUTOLOAD="1")
                    self.assertEqual(run_tests(nodes, optional, "software", folder), 0)
                finally:
                    for key, value in before.items():
                        if value is None:
                            os.environ.pop(key, None)
                        else:
                            os.environ[key] = value
                save(folder / "supervisor.json", supervision(stage))
                self.assertEqual(terminal(stage, folder, nodes, optional, {})["skipped"], optional)
                self.assertGreater((folder / ".coverage").stat().st_size, 0)
            finally:
                os.chdir(original)


if __name__ == "__main__":
    unittest.main()
