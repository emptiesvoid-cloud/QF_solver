"""Software-only checks for the sealed private PyPI transport gate."""

import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import yaml

from scripts import ci_transport_pypi_030 as transport


class TransportTests(unittest.TestCase):
    def setUp(self):
        self.payloads = {transport.WHEEL: b"wheel", transport.SDIST: b"sdist"}
        self.assets = {name: (len(data), hashlib.sha256(data).hexdigest())
                       for name, data in self.payloads.items()}
        sums = "".join(f"{self.assets[name][1]}  {name}\n"
                       for name in (transport.WHEEL, transport.SDIST)).encode()
        for item in (patch.object(transport, "ASSETS", self.assets),
                     patch.object(transport, "SUMS_SHA256", hashlib.sha256(sums).hexdigest())):
            item.start()
            self.addCleanup(item.stop)
        self.contract = {
            "source_sha": transport.SOURCE, "source_tree": transport.TREE, "publish": False,
            "assets": {**{name: {"bytes": size, "sha256": digest}
                          for name, (size, digest) in self.assets.items()},
                       transport.SUMS: {"bytes": 188, "sha256": transport.SUMS_SHA256}},
        }
        sha = "a" * 40
        self.env = {
            "GITHUB_SHA": sha, "GITHUB_WORKFLOW_SHA": sha, "GITHUB_REPOSITORY": transport.REPOSITORY,
            "GITHUB_WORKFLOW_REF": (
                f"{transport.REPOSITORY}/.github/workflows/publish-pypi-030.yml@refs/heads/main"),
            "GITHUB_EVENT_NAME": "workflow_dispatch", "GITHUB_REF": "refs/heads/main",
            "GITHUB_RUN_ATTEMPT": "1", "GITHUB_ACTOR": "emptiesvoid-cloud",
            "GITHUB_TRIGGERING_ACTOR": "emptiesvoid-cloud",
        }
        self.manifest = {
            "schema_version": 1, "profile": "QF030_SEALED_DISTRIBUTIONS",
            "source_sha": transport.SOURCE, "source_tree": transport.TREE,
            "assets": {name: {"bytes": size, "sha256": digest} for name, (size, digest) in self.assets.items()},
        }

    def checkout(self, root):
        folder = root / transport.PRIVATE_DIRECTORY
        folder.mkdir(parents=True)
        for name, data in self.payloads.items():
            (folder / name).write_bytes(data)
        (folder / transport.PRIVATE_MANIFEST).write_text(json.dumps(self.manifest), encoding="utf-8")

    def fake_git(self, root, *args):
        if args == ("rev-parse", "--show-toplevel"):
            return str(root.resolve()).encode()
        if args == ("rev-parse", "--verify", "HEAD^{commit}"):
            return transport.PRIVATE_COMMIT.encode()
        if args == ("rev-parse", "--verify", "HEAD^{tree}"):
            return transport.PRIVATE_TREE.encode()
        if args == ("remote", "get-url", "origin"):
            return f"git@github.com:{transport.PRIVATE_REPOSITORY}.git".encode()
        if args[:4] == ("ls-tree", "-z", "HEAD", "--"):
            relative = args[4]
            data = (root / relative).read_bytes()
            oid = hashlib.sha1(f"blob {len(data)}\0".encode() + data, usedforsecurity=False).hexdigest()
            return f"100644 blob {oid}\t{relative}\0".encode()
        raise AssertionError(args)

    def test_prepare_preserves_bytes_and_checks_contract(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self.checkout(root)
            result = transport.prepare(root / transport.PRIVATE_DIRECTORY, root / "prepared", self.contract)
            self.assertEqual(result["status"], "PASS_EXACT_SELECTED_ASSETS")
            for name, data in self.payloads.items():
                self.assertEqual((root / "prepared" / name).read_bytes(), data)
            self.assertEqual((root / "prepared" / transport.SUMS).read_bytes(), transport.checksum_manifest())
            (root / transport.PRIVATE_DIRECTORY / transport.WHEEL).write_bytes(b"wrong")
            with self.assertRaises(ValueError):
                transport.prepare(root / transport.PRIVATE_DIRECTORY, root / "rejected", self.contract)

    def test_stage_requires_exact_context_and_asset_bytes(self):
        transport_env = {**self.env, "GITHUB_JOB": "transport-check", "CONFIRM_TRANSPORT_CHECK": "true",
                         "CONFIRM_STAGE": "false", "CONFIRM_PUBLISH": "false",
                         "EXPECTED_TAG_OBJECT_SHA": "", "ENGINEERING_RUN_ID": ""}
        transport.verify_transport_mode("a" * 40, transport.PRIVATE_COMMIT, transport_env)
        for key, value in (("GITHUB_JOB", "stage"), ("CONFIRM_TRANSPORT_CHECK", "false"),
                           ("CONFIRM_STAGE", "true"), ("CONFIRM_PUBLISH", "true"),
                           ("EXPECTED_TAG_OBJECT_SHA", "b" * 40), ("ENGINEERING_RUN_ID", "123")):
            with self.subTest(key=key), self.assertRaises(ValueError):
                transport.verify_transport_mode("a" * 40, transport.PRIVATE_COMMIT,
                                                {**transport_env, key: value})
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "checkout"
            self.checkout(root)
            result = transport.stage(root, root.parent / "selected", self.contract, self.env, "a" * 40,
                                     transport.PRIVATE_COMMIT, self.fake_git)
            self.assertEqual(result["status"], "PASS_EXACT_SELECTED_ASSETS")
            for key, value in (("GITHUB_REF", "refs/heads/other"), ("GITHUB_RUN_ATTEMPT", "2"),
                               ("GITHUB_WORKFLOW_SHA", "b" * 40), ("GITHUB_ACTOR", "other"),
                               ("GITHUB_WORKFLOW_REF", "other/workflow")):
                with self.subTest(key=key), self.assertRaises(ValueError):
                    transport.stage(root, root.parent / "rejected", self.contract, {**self.env, key: value},
                                    "a" * 40, transport.PRIVATE_COMMIT, self.fake_git)
            with self.assertRaises(ValueError):
                transport.stage(root, root.parent / "rejected", self.contract, self.env, "a" * 40,
                                "b" * 40, self.fake_git)
            (root / transport.PRIVATE_DIRECTORY / transport.WHEEL).write_bytes(b"wrong")
            with self.assertRaises(ValueError):
                transport.stage(root, root.parent / "rejected", self.contract, self.env, "a" * 40,
                                transport.PRIVATE_COMMIT, self.fake_git)
            self.assertFalse((root.parent / "rejected").exists())

    def test_private_checkout_rejects_wrong_repository_commit_and_symlinks(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "checkout"
            self.checkout(root)
            for command in (("remote", "get-url", "origin"), ("rev-parse", "--verify", "HEAD^{commit}"),
                            ("rev-parse", "--verify", "HEAD^{tree}")):
                def wrong_git(path, *args):
                    return b"wrong" if args == command else self.fake_git(path, *args)
                with self.subTest(command=command), self.assertRaises(ValueError):
                    transport.verify_private_checkout(root, transport.PRIVATE_COMMIT, wrong_git)
            original = Path.is_symlink
            with patch.object(Path, "is_symlink", lambda p: p == root / transport.PRIVATE_DIRECTORY or original(p)):
                with self.assertRaises(ValueError):
                    transport.verify_private_checkout(root, transport.PRIVATE_COMMIT, self.fake_git)

    def test_private_manifest_and_git_blob_bindings(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "checkout"
            self.checkout(root)
            manifest = root / transport.PRIVATE_DIRECTORY / transport.PRIVATE_MANIFEST
            manifest.write_text(json.dumps({**self.manifest, "source_sha": "b" * 40}), encoding="utf-8")
            with self.assertRaises(ValueError):
                transport.verify_private_checkout(root, transport.PRIVATE_COMMIT, self.fake_git)
            manifest.write_text(json.dumps(self.manifest), encoding="utf-8")

            def wrong_blob(path, *args):
                data = self.fake_git(path, *args)
                return data.replace(b"100644 blob", b"120000 blob") if args[0] == "ls-tree" else data

            with self.assertRaises(ValueError):
                transport.verify_private_checkout(root, transport.PRIVATE_COMMIT, wrong_blob)
            with self.assertRaises(ValueError):
                transport.unique_json(b'{"schema_version":1,"schema_version":1}')

    def test_publication_requires_final_owner_approval_of_same_artifact(self):
        workflow = Path(__file__).resolve().parents[2] / ".github/workflows/publish-pypi-030.yml"
        jobs = yaml.safe_load(workflow.read_text(encoding="utf-8"))["jobs"]
        stage, authorize, publish = (jobs[name] for name in ("stage", "authorize", "publish"))
        transport_check = jobs["transport-check"]
        self.assertEqual(transport_check["environment"]["name"], "pypi-030")
        self.assertIn("inputs.confirm_transport_check == true", transport_check["if"])
        self.assertIn("inputs.confirm_transport_check != true", stage["if"])
        self.assertNotIn("PYPI_API_TOKEN", str(transport_check))
        self.assertFalse(any("upload-artifact" in step.get("uses", "") or
                             "gh-action-pypi-publish" in step.get("uses", "")
                             for step in transport_check["steps"]))
        private_checkouts = [step for step in transport_check["steps"]
                             if step.get("with", {}).get("repository") == transport.PRIVATE_REPOSITORY]
        self.assertEqual(len(private_checkouts), 1)
        self.assertIs(private_checkouts[0]["with"]["ssh-strict"], True)
        self.assertIs(private_checkouts[0]["with"]["persist-credentials"], False)
        self.assertEqual(private_checkouts[0]["env"]["GIT_CONFIG_VALUE_0"], "false")
        self.assertEqual(stage["environment"]["name"], "pypi-030")
        self.assertEqual(authorize["environment"]["name"], "pypi-030")
        self.assertEqual(authorize["needs"], "stage")
        self.assertEqual(publish["needs"], ["stage", "authorize"])
        self.assertEqual(publish["environment"]["name"], "pypi")
        self.assertIn("needs.authorize.outputs.artifact_id == needs.stage.outputs.artifact_id", publish["if"])
        checkout = next(step for step in stage["steps"] if step.get("name") == "Check out the exact private staging commit")
        self.assertTrue(checkout["uses"].startswith("actions/checkout@"))
        self.assertEqual(checkout["with"]["repository"], transport.PRIVATE_REPOSITORY)
        self.assertIs(checkout["with"]["ssh-strict"], True)
        self.assertIs(checkout["with"]["persist-credentials"], False)
        self.assertIn("ssh-known-hosts", checkout["with"])
        config = checkout["env"]
        self.assertEqual(config, {"GIT_CONFIG_COUNT": "1", "GIT_CONFIG_KEY_0": "core.autocrlf",
                                  "GIT_CONFIG_VALUE_0": "false"})
        with tempfile.TemporaryDirectory() as directory:
            env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_CONFIG_")}
            subprocess.run(["git", "init", "-q", directory], env=env, check=True, capture_output=True)
            subprocess.run(["git", "-C", directory, "config", "--local", "core.autocrlf", "true"],
                           env=env, check=True, capture_output=True)
            actual = subprocess.check_output(["git", "-C", directory, "config", "--get", "core.autocrlf"],
                                             env=env | config, text=True).strip()
            self.assertEqual(actual, "false")
        download = next(step for step in publish["steps"] if step.get("uses", "").startswith("actions/download-artifact@"))
        self.assertIn("needs.authorize.outputs.artifact_id", download["with"]["artifact-ids"])
        for job in (stage, authorize):
            self.assertNotIn("PYPI_API_TOKEN", str(job))
        self.assertIn("PYPI_API_TOKEN", str(publish))


if __name__ == "__main__":
    unittest.main()
