"""Regression tests for the Git-based routing and identity checks."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch


sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
import development_ci as ci  # noqa: E402


class ScopeTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        scope_root = patch.object(ci, "ROOT", self.root)
        scope_root.start()
        self.addCleanup(scope_root.stop)
        self.git("init", "--initial-branch=main")
        self.git("config", "user.name", "CI fixture")
        self.git("config", "user.email", "ci@example.invalid")
        self.git("config", "core.autocrlf", "false")
        self.write("README.md", "# Initial\n")
        self.write("pyproject.toml", '[project]\nversion = "1.0.0"\n')
        self.write("src/solveur/materials/law.py", "VALUE = 1\n")
        self.base = self.commit("base")

    def git(self, *args):
        completed = subprocess.run(["git", *args], cwd=self.root, capture_output=True, text=True)
        if completed.returncode:
            self.fail(f"git {args[0]} failed: {completed.stderr}{completed.stdout}")
        return completed.stdout.strip()

    def write(self, name, content):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8", newline="\n")

    def commit(self, message):
        self.git("add", "--all")
        self.git("commit", "-m", message)
        return self.git("rev-parse", "HEAD")

    def test_docs_claim_checks_packaging_and_rejects_mixed_scope(self):
        self.write("README.md", "# Revised\n")
        docs = self.commit("documentation")
        self.assertEqual(ci.inspect(self.base, docs, branch="docs/edit")["profiles"], ["documentation", "packaging"])
        self.write("src/solveur/materials/law.py", "VALUE = 2\n")
        mixed = self.commit("material change too")
        with self.assertRaisesRegex(ci.ScopeError, "docs/ claim refused"):
            ci.inspect(self.base, mixed, branch="docs/edit")
        plan = ci.inspect(self.base, mixed)
        self.assertEqual(plan["profiles"], ["documentation", "packaging", "software", "solids"])
        self.assertTrue(plan["witness"])

    def test_rename_checks_both_old_and_new_paths(self):
        (self.root / "docs").mkdir()
        self.git("mv", "src/solveur/materials/law.py", "docs/source.md")
        new = self.commit("move code into docs")
        plan = ci.inspect(self.base, new)
        self.assertEqual(set(plan["files"]), {"docs/source.md", "src/solveur/materials/law.py"})
        with self.assertRaisesRegex(ci.ScopeError, "docs/ claim refused"):
            ci.inspect(self.base, new, branch="docs/edit")

    def test_out_of_scope_and_type_changes_fail_closed(self):
        self.write("unknown/file.txt", "surprise\n")
        new = self.commit("unclassified")
        with self.assertRaisesRegex(ci.ScopeError, "unclassified"):
            ci.inspect(self.base, new)
        self.git("reset", "--hard", self.base)
        self.git("update-index", "--chmod=+x", "README.md")
        self.git("commit", "-m", "executable documentation")
        with self.assertRaisesRegex(ci.ScopeError, "non-executable"):
            ci.inspect(self.base, self.git("rev-parse", "HEAD"))

    def test_release_version_change_has_composed_checks(self):
        self.write("pyproject.toml", '[project]\nversion = "1.0.1"\n')
        target = self.commit("candidate metadata")
        self.assertEqual(ci.inspect(self.base, target)["profiles"], ["packaging", "release", "software"])
        self.assertIn("release", ci.inspect(self.base, self.base, branch="release/candidate")["profiles"])

    def test_public_facades_route_numerical_contracts_without_fem_admission(self):
        for path in ("src/solveur/api/public.py", "qf_solver.py"):
            self.assertTrue(set(ci.MECHANICS) <= ci.classify(path))
        for path in ("src/solveur/compat/mitc4/cli.py", "mitc4_solver.py"):
            self.assertIn("structures", ci.classify(path))
        self.write("src/solveur/api/public.py", "VALUE = 1\n")
        target = self.commit("public facade")
        plan = ci.inspect(self.base, target)
        self.assertEqual(set(plan["mechanics"]), set(ci.MECHANICS))
        self.assertFalse(plan["witness"])

    def test_event_requires_ordered_parents_and_checks_the_integrated_tree(self):
        self.git("checkout", "-b", "docs/edit")
        self.write("README.md", "# PR edit\n")
        head = self.commit("head")
        self.git("checkout", "main")
        self.write("CHANGELOG.md", "# Changes\n")
        base = self.commit("base advanced")
        self.git("merge", "--no-ff", "docs/edit", "-m", "synthetic merge")
        merged = self.git("rev-parse", "HEAD")
        event = {
            "number": 7,
            "repository": {"full_name": "example/repo", "default_branch": "main"},
            "pull_request": {
                "number": 7, "base": {"sha": base, "ref": "main", "repo": {"full_name": "example/repo"}},
                "head": {"sha": head, "ref": "docs/edit"},
            },
        }
        with tempfile.TemporaryDirectory() as event_dir:
            path = Path(event_dir) / "event.json"
            env = {
                "GITHUB_EVENT_PATH": str(path), "GITHUB_REPOSITORY": "example/repo",
                "GITHUB_EVENT_NAME": "pull_request", "GITHUB_REF": "refs/pull/7/merge",
                "GITHUB_SHA": merged, "GITHUB_RUN_ID": "42", "GITHUB_RUN_ATTEMPT": "1",
            }
            path.write_text(json.dumps(event), encoding="utf-8")
            with patch.object(ci.os, "environ", dict(os.environ) | env):
                plan = ci.event_plan()
                self.assertEqual(plan["identity"]["parents"], [base, head])
                self.assertEqual(list(plan["files"]), ["README.md"])
                self.assertFalse(plan["owner"])
                event["pull_request"]["base"]["sha"] = self.base
                path.write_text(json.dumps(event), encoding="utf-8")
                with self.assertRaisesRegex(ci.ScopeError, "merge parents"):
                    ci.event_plan()


if __name__ == "__main__":
    unittest.main()
