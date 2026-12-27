"""Closed, software-only QF 0.3.1 CI checks using local doubles."""
from __future__ import annotations

import ast
import hashlib
import hmac
import importlib.util
import io
import json
import contextlib
import sys
import tarfile
import tempfile
import tomllib
import unittest
import zipfile
from pathlib import Path
from unittest import mock

import coverage

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from scripts.qf_cicd_031 import (  # noqa: E402 - import from the checkout after setting its root
    coverage_gate, fast_runner, identity, preflight, release_checks, snapshot, workflow_scan,
)

A, B, M, T = "a" * 40, "b" * 40, "c" * 40, "d" * 40
H = "e" * 64
REPO = "emptiesvoid-cloud/QF_solver"


class FastTests(unittest.TestCase):
    def setUp(self):
        self.parent = Path(tempfile.gettempdir()).resolve()
        self.temp = tempfile.TemporaryDirectory(prefix="qf-031-fast-test-", dir=self.parent)
        self.root = Path(self.temp.name)

    def tearDown(self):
        target = self.root.resolve()
        if target.parent != self.parent or not target.name.startswith("qf-031-fast-test-"):
            raise RuntimeError("refusing cleanup outside the designated temporary parent")
        self.temp.cleanup()

    @staticmethod
    def pr():
        payload = {"number": 123, "action": "opened", "repository": {"full_name": REPO},
                   "pull_request": {"number": 123,
                       "base": {"ref": "working_0.3.1", "sha": A, "repo": {"full_name": REPO}},
                       "head": {"sha": B, "repo": {"full_name": REPO}}}}
        runtime = {"repository": REPO, "sha": M, "attempt": "1", "run_id": "42",
                   "event": "pull_request", "ref": "refs/pull/123/merge"}
        return payload, runtime

    @staticmethod
    def push():
        payload = {"repository": {"full_name": REPO}, "ref": "refs/heads/working_0.3.1",
                   "before": A, "after": M}
        runtime = {"repository": REPO, "sha": M, "attempt": "1", "run_id": "43",
                   "event": "push", "ref": "refs/heads/working_0.3.1"}
        return payload, runtime

    def workflow_maps(self):
        base = {".github/workflows/old.yml": b"name: historical\non:\n  push:\n    branches: [main]\n  pull_request:\n    branches: [main]\n"}
        candidate = dict(base)
        candidate[workflow_scan.FAST_PATH] = (ROOT / workflow_scan.FAST_PATH).read_bytes()
        return base, candidate

    def coverage_fixture(self):
        source = self.root / "source"
        evidence = self.root / "evidence"
        source.mkdir()
        evidence.mkdir()
        py = source / "unit.py"
        py.write_text("def f(x):\n    if x:\n        return 1\n    return 0\n", encoding="utf-8")
        config = self.root / "coverage.ini"
        config.write_text("[run]\nbranch = True\nsource =\n    " + source.as_posix() + "\n", encoding="utf-8")
        inventory = {"unit.py": coverage_gate.digest(py)}
        inv = hashlib.sha256(json.dumps(inventory, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
        expected = {"repository": REPO, "source_commit": A, "source_tree": T, "event": "pull_request",
                    "run_id": 42, "run_attempt": 1, "coverage_version": coverage.__version__,
                    "coverage_config_sha256": coverage_gate.digest(config),
                    "dependency_lock_sha256": H, "source_inventory_sha256": inv}
        arcs = [
            [(-1, 1), (1, -1), (-1, 2), (2, 3), (3, -1)],
            [(-1, 2), (2, 4), (4, -1)],
        ]
        receipts = []
        for name, entries in zip(("part-a", "part-b"), arcs):
            path = evidence / (".coverage." + name)
            data = coverage.CoverageData(basename=str(path))
            data.add_arcs({str(py): entries})
            data.write()
            receipts.append({"partition": name, "identity": dict(expected), "complete": True,
                             "results": [{"nodeid": name, "outcome": "PASS"}],
                             "coverage_file": path.name, "coverage_sha256": coverage_gate.digest(path)})
        catalogue = {"partitions": {"part-a": ["part-a"], "part-b": ["part-b"]}, "optional_skips": {}}
        return catalogue, receipts, expected, evidence, source, inventory, config

    def artifacts(self):
        readme = self.root / "README.md"
        text = "QF Solver · validation\n"
        readme.write_text(text, encoding="utf-8")
        metadata = ("Metadata-Version: 2.1\nName: qf-solver\nVersion: 0.3.1\n\n" + text).encode("utf-8")
        wheel = self.root / "qf_solver-0.3.1-py3-none-any.whl"
        with zipfile.ZipFile(wheel, "w") as archive:
            archive.writestr("qf_solver-0.3.1.dist-info/METADATA", metadata)
        sdist = self.root / "qf_solver-0.3.1.tar.gz"
        with tarfile.open(sdist, "w:gz") as archive:
            info = tarfile.TarInfo("qf_solver-0.3.1/PKG-INFO")
            info.size = len(metadata)
            archive.addfile(info, io.BytesIO(metadata))
        items = [{"name": p.name, "kind": k, "bytes": p.stat().st_size, "sha256": release_checks.sha(p)}
                 for p, k in ((wheel, "wheel"), (sdist, "sdist"))]
        return {"version": "0.3.1", "distribution": {"artifacts": items}}, readme, wheel

    def test_pr_event_identity_is_admitted(self):
        payload, runtime = self.pr()
        result = identity.validate_event(payload, runtime, head=M, tree=T, parents=[A, B])
        self.assertEqual((result["event"], result["pr"]), ("pull_request", 123))

    def test_product_python_sources_parse_without_execution(self):
        source = ROOT / "src/solveur"
        paths = sorted(source.rglob("*.py"))
        self.assertGreater(len(paths), 0)
        self.assertLessEqual(len(paths), 2000)
        for path in paths:
            self.assertFalse(path.is_symlink())
            self.assertLessEqual(path.stat().st_size, 4 * 1024**2)
            ast.parse(path.read_bytes(), filename=str(path), feature_version=(3, 12))

    def test_product_metadata_is_readable_without_importing_product(self):
        project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]
        self.assertEqual(project["name"], "qf-solver")
        self.assertRegex(project["version"], r"^[0-9]+\.[0-9]+\.[0-9]+$")
        self.assertEqual(project["readme"], "README.md")
        self.assertTrue((ROOT / project["readme"]).is_file())

    def test_push_merge_identity_is_admitted(self):
        payload, runtime = self.push()
        result = identity.validate_event(payload, runtime, head=M, tree=T, parents=[A, B])
        self.assertEqual((result["event"], result["before"]), ("push", A))

    def test_wrong_parent_and_branch_are_rejected(self):
        payload, runtime = self.pr()
        with self.assertRaises(identity.IdentityError):
            identity.validate_event(payload, runtime, head=M, tree=T, parents=[B, A])
        payload["pull_request"]["base"]["ref"] = "main"
        with self.assertRaises(identity.IdentityError):
            identity.validate_event(payload, runtime, head=M, tree=T, parents=[A, B])

    def test_attempt_two_and_wrong_event_are_rejected(self):
        payload, runtime = self.pr()
        runtime["attempt"] = "2"
        with self.assertRaises(identity.IdentityError):
            identity.validate_event(payload, runtime, head=M, tree=T, parents=[A, B])
        payload, runtime = self.push()
        runtime["event"] = "pull_request"
        with self.assertRaises(identity.IdentityError):
            identity.validate_event(payload, runtime, head=M, tree=T, parents=[A, B])

    def test_new_feature_push_does_not_trigger_a_workflow(self):
        base, candidate = self.workflow_maps()
        result = workflow_scan.plan(base, candidate, event="push", target="ci/qf-031-release-infrastructure", new_branch=True)
        self.assertEqual(result["triggered"], [])

    def test_open_pr_triggers_only_fast_ci(self):
        base, candidate = self.workflow_maps()
        result = workflow_scan.plan(base, candidate, event="pull_request", target="working_0.3.1")
        self.assertEqual([x["path"] for x in result["triggered"]], [workflow_scan.FAST_PATH])

    def test_synchronize_reports_legacy_job_skipped_by_exact_guard(self):
        base, candidate = self.workflow_maps()
        raw = (ROOT / workflow_scan.LEGACY_SYNTHETIC).read_bytes()
        base[workflow_scan.LEGACY_SYNTHETIC] = raw
        candidate[workflow_scan.LEGACY_SYNTHETIC] = raw
        result = workflow_scan.plan(base, candidate, event="pull_request", target="working_0.3.1",
                                    pr_action="synchronize")
        row = next(item for item in result["triggered"] if item["path"] == workflow_scan.LEGACY_SYNTHETIC)
        self.assertEqual(row["expected_job"], "SKIPPED_BY_EXACT_BASE_GUARD")
        changed = raw.replace(b"base.ref == 'main'", b"base.ref != 'main'")
        self.assertNotEqual(changed, raw)
        base[workflow_scan.LEGACY_SYNTHETIC] = candidate[workflow_scan.LEGACY_SYNTHETIC] = changed
        with self.assertRaises(workflow_scan.ScanError):
            workflow_scan.plan(base, candidate, event="pull_request", target="working_0.3.1",
                               pr_action="synchronize")

    def test_development_push_triggers_only_fast_ci(self):
        base, candidate = self.workflow_maps()
        result = workflow_scan.plan(base, candidate, event="push", target="working_0.3.1")
        self.assertEqual([x["path"] for x in result["triggered"]], [workflow_scan.FAST_PATH])

    def test_additional_possible_workflow_is_refused(self):
        base, candidate = self.workflow_maps()
        candidate[".github/workflows/other.yml"] = b"name: extra\non: [pull_request]\n"
        with self.assertRaises(workflow_scan.ScanError):
            workflow_scan.plan(base, candidate, event="pull_request", target="working_0.3.1")

    def test_default_branch_indirect_listener_is_refused(self):
        listener = {".github/workflows/indirect.yml": b"name: extra\non: [workflow_run]\n"}
        with self.assertRaises(workflow_scan.ScanError):
            workflow_scan.inspect_default(listener, "pull_request")
        listener = {".github/workflows/create.yml": b"name: extra\non: [create]\n"}
        with self.assertRaises(workflow_scan.ScanError):
            workflow_scan.inspect_default(listener, "push")

    def test_ambiguous_yaml_and_wildcard_are_refused(self):
        with self.assertRaises(workflow_scan.ScanError):
            workflow_scan.parse_workflow(b"on: [push]\non: [pull_request]\n")
        doc = workflow_scan.parse_workflow(b"on:\n  push:\n    branches: ['working_*']\n")
        with self.assertRaises(workflow_scan.ScanError):
            workflow_scan.event_matches(doc, "push", "working_0.3.1")

    def test_fast_guard_refuses_solver_imports_and_children(self):
        path = self.root / "unreviewed.py"
        path.write_text("import solveur\n", encoding="utf-8")
        with self.assertRaises(ValueError):
            fast_runner.source_guard(path)
        with self.assertRaises(RuntimeError):
            fast_runner.audit_guard("subprocess.Popen", ())

    def test_existing_historical_workflow_cannot_change(self):
        base, candidate = self.workflow_maps()
        candidate[".github/workflows/old.yml"] += b"\n# changed\n"
        with self.assertRaises(workflow_scan.ScanError):
            workflow_scan.plan(base, candidate, event="pull_request", target="working_0.3.1")

    def test_development_profile_admits_a_product_delta_without_executing_it(self):
        with mock.patch.object(preflight, "git", side_effect=["", "src/solveur/example.py\n"]):
            self.assertEqual(preflight.check_changed_paths(self.root, A, B, "development"),
                             ["src/solveur/example.py"])
        with mock.patch.object(preflight, "git", side_effect=["", "src/solveur/example.py\n"]):
            with self.assertRaises(preflight.PreflightError):
                preflight.check_changed_paths(self.root, A, B, "infrastructure")
        with mock.patch.object(preflight, "git", side_effect=["", ".github/ci/main-software-scope.json\n"]):
            with self.assertRaises(preflight.PreflightError):
                preflight.check_changed_paths(self.root, A, B, "development")

    def test_reference_catalogue_cannot_be_silently_reduced(self):
        canonical = {"nodeids": ["test-a", "test-b"],
                     "partitions": {"one": ["test-a"], "two": ["test-b"]},
                     "optional_skips": {"test-b": "reviewed omission"}}
        supplied = {"partitions": {"one": ["test-a"], "two": ["test-b"]},
                    "optional_skips": {"test-b": "reviewed omission"}}
        preflight.check_reference_catalogue(supplied, canonical)
        supplied["partitions"].pop("two")
        with self.assertRaises(preflight.PreflightError):
            preflight.check_reference_catalogue(supplied, canonical)
        supplied["partitions"]["two"] = ["test-b"]
        supplied["optional_skips"]["test-b"] = "different reason"
        with self.assertRaises(preflight.PreflightError):
            preflight.check_reference_catalogue(supplied, canonical)

    def test_fast_workflow_budget_and_permissions_are_sealed(self):
        raw = (ROOT / workflow_scan.FAST_PATH).read_bytes()
        workflow_scan.validate_fast(raw)
        with self.assertRaises(workflow_scan.ScanError):
            workflow_scan.validate_fast(raw.replace(b"timeout-minutes: 10", b"timeout-minutes: 11"))

    def test_main_seven_protected_contexts_are_preserved(self):
        intent = json.loads((ROOT / preflight.INTENT).read_text(encoding="utf-8-sig"))
        rows = [{"context": name, "integration_id": 15368} for name in intent["main_required_checks"]]
        rules = [{"type": "deletion"}, {"type": "non_fast_forward"},
                 {"type": "pull_request", "parameters": {"required_review_thread_resolution": True,
                                                            "require_extra_approval_for_unattributed_changes": True}},
                 {"type": "required_status_checks", "parameters": {
                    "required_status_checks": rows, "strict_required_status_checks_policy": True}}]
        preflight.check_main_rules(rules, intent)
        rows.pop()
        with self.assertRaises(preflight.PreflightError):
            preflight.check_main_rules(rules, intent)

    def test_required_skipped_or_mismatched_check_is_not_pass(self):
        rows = [{"name": "required", "app_id": 15368, "commit": M, "event": "push",
                 "attempt": 1, "conclusion": "skipped", "actually_executed": False}]
        with self.assertRaises(preflight.PreflightError):
            preflight.check_required_results(["required"], rows, commit=M, event="push", attempt=1)
        rows[0].update(conclusion="success", actually_executed=True, attempt=2)
        with self.assertRaises(preflight.PreflightError):
            preflight.check_required_results(["required"], rows, commit=M, event="push", attempt=1)

    def test_planned_budget_cannot_exceed_remaining(self):
        budget = {"limits": {"attempts": 2, "wall_seconds": 600},
                  "used": {"attempts": 1, "wall_seconds": 150},
                  "planned": {"attempts": 1, "wall_seconds": 450}}
        self.assertEqual(preflight.check_budget(budget)["wall_seconds"], 0)
        budget["planned"]["wall_seconds"] = 451
        with self.assertRaises(preflight.PreflightError):
            preflight.check_budget(budget)
        budget["planned"].pop("wall_seconds")
        with self.assertRaises(preflight.PreflightError):
            preflight.check_budget(budget)
    def test_release_intent_preserves_thresholds_and_zero_fem(self):
        intent = json.loads((ROOT / preflight.INTENT).read_text(encoding="utf-8-sig"))
        preflight.check_intent(intent)
        intent["reference"]["global_branch_coverage_min_percent"] = 79
        with self.assertRaises(preflight.PreflightError):
            preflight.check_intent(intent)

    def test_fast_intent_rejects_global_fem(self):
        intent = json.loads((ROOT / preflight.INTENT).read_text(encoding="utf-8-sig"))
        intent["fast"]["global_solver_calls"] = 1
        with self.assertRaises(preflight.PreflightError):
            preflight.check_intent(intent)

    def test_combines_all_raw_coverage_before_threshold(self):
        c, r, e, evidence, source, inventory, config = self.coverage_fixture()
        result = coverage_gate.combine_and_check(c, r, e, evidence, source, inventory, ["unit.py"], config)
        self.assertEqual(result["status"], "PASS")
        self.assertEqual(result["partitions"], ["part-a", "part-b"])

    def test_incomplete_campaign_is_refused_before_combine(self):
        c, r, e, evidence, source, inventory, config = self.coverage_fixture()
        with self.assertRaises(coverage_gate.EvidenceError):
            coverage_gate.combine_and_check(c, r[:1], e, evidence, source, inventory, ["unit.py"], config)

    def test_allowed_omission_requires_exact_reason(self):
        c, r, e, evidence, _, _, _ = self.coverage_fixture()
        c["optional_skips"]["part-b"] = "optional fixture absent"
        r[1]["results"][0].update(outcome="SKIPPED", reason="optional fixture absent")
        self.assertEqual(len(coverage_gate.validate_receipts(c, r, e, evidence)), 2)
        r[1]["results"][0]["reason"] = "different reason"
        with self.assertRaises(coverage_gate.EvidenceError):
            coverage_gate.validate_receipts(c, r, e, evidence)

    def test_receipt_wrong_event_or_digest_is_refused(self):
        c, r, e, evidence, _, _, _ = self.coverage_fixture()
        r[1]["identity"]["event"] = "push"
        with self.assertRaises(coverage_gate.EvidenceError):
            coverage_gate.validate_receipts(c, r, e, evidence)
        r[1]["identity"]["event"] = "pull_request"
        r[1]["coverage_sha256"] = "0" * 64
        with self.assertRaises(coverage_gate.EvidenceError):
            coverage_gate.validate_receipts(c, r, e, evidence)

    def test_duplicate_or_not_run_result_is_refused(self):
        c, r, e, evidence, _, _, _ = self.coverage_fixture()
        r[0]["results"][0]["outcome"] = "NOT_RUN"
        with self.assertRaises(coverage_gate.EvidenceError):
            coverage_gate.validate_receipts(c, r, e, evidence)

    def test_candidate_metadata_and_artifact_digests(self):
        proposed, readme, wheel = self.artifacts()
        self.assertEqual(release_checks.check_artifacts(proposed, self.root, readme)["status"], "PASS")
        wheel.write_bytes(wheel.read_bytes() + b"changed")
        with self.assertRaises(release_checks.ReleaseError):
            release_checks.check_artifacts(proposed, self.root, readme)

    def test_late_readme_is_refused(self):
        proposed, readme, _ = self.artifacts()
        readme.write_text("changed after sealing\n", encoding="utf-8")
        with self.assertRaises(release_checks.ReleaseError):
            release_checks.check_artifacts(proposed, self.root, readme)

    def test_old_release_version_is_rejected(self):
        proposed, readme, _ = self.artifacts()
        proposed["version"] = "0.3.0"
        with self.assertRaises(release_checks.ReleaseError):
            release_checks.check_artifacts(proposed, self.root, readme)

    def test_snapshot_schema_and_source_mismatch(self):
        example = json.loads((ROOT / snapshot.EXAMPLE).read_text(encoding="utf-8-sig"))
        schema = json.loads((ROOT / snapshot.SCHEMA).read_text(encoding="utf-8-sig"))
        release_checks.validate_snapshot(example, schema, expected_version="0.3.1")
        with self.assertRaises(release_checks.ReleaseError):
            release_checks.validate_snapshot(example, schema, expected_version="0.3.1", expected_commit=A)

    def test_source_and_governance_snapshot_are_distinct(self):
        files = {path: (ROOT / path).read_bytes() for path in (snapshot.INTENT, snapshot.EXAMPLE, snapshot.SCHEMA)}
        def fake_git(_root, *args):
            if args[0] == "rev-parse" and args[1] == "--verify":
                return args[2].split("^")[0].encode()
            if args[0] == "rev-parse":
                return T.encode()
            return files[args[1].split(":", 1)[1]]
        with mock.patch.object(snapshot, "git", side_effect=fake_git):
            result = snapshot.build(self.root, A, B)
        self.assertEqual(result["identity"]["candidate_commit"], A)
        self.assertEqual(result["identity"]["governance_commit"], B)
        self.assertEqual(result["phase"], "DRAFT")

    def test_historical_manifest_authenticator_is_not_weakened(self):
        path = ROOT / "scripts/ci_verify_pr_identity.py"
        spec = importlib.util.spec_from_file_location("historical_identity", path)
        self.assertIsNotNone(spec)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        raw, key = b'{"fixture":true}', "x" * 32
        signature = hmac.new(key.encode(), raw, hashlib.sha256).hexdigest()
        self.assertEqual(module.authenticate_manifest(raw, key, signature), {"fixture": True})
        with self.assertRaises(ValueError):
            module.authenticate_manifest(raw + b" ", key, signature)

    def test_historical_p0_checker_still_enforces_its_threshold(self):
        path = ROOT / "scripts/check_p0_coverage.py"
        spec = importlib.util.spec_from_file_location("historical_p0", path)
        self.assertIsNotNone(spec)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        report = self.root / "p0.json"
        report.write_text(json.dumps({"files": {name: {"summary": {"percent_covered": 90.0}}
                                                  for name in module.P0_MODULES}}), encoding="utf-8")
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(module.main(str(report)), 0)
            report.write_text(json.dumps({"files": {name: {"summary": {"percent_covered": 89.9}}
                                                      for name in module.P0_MODULES}}), encoding="utf-8")
            self.assertEqual(module.main(str(report)), 1)

    def test_reference_thresholds_cannot_be_lowered(self):
        c, r, e, evidence, source, inventory, config = self.coverage_fixture()
        with self.assertRaises(coverage_gate.EvidenceError):
            coverage_gate.combine_and_check(c, r, e, evidence, source, inventory, ["unit.py"], config, global_min=79)


if __name__ == "__main__":
    unittest.main(verbosity=2)
