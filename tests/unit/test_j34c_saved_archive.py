"""Test the file-only layout and identity checks for the J34C reader."""

import hashlib
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from research.j33 import inspect_saved_archive as replay
from research.j33.archive_consumer import validate_j33q_artifacts


class SavedArchiveTests(unittest.TestCase):
    def test_preserves_official_failure_after_offline_pass(self):
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            archived = root / "moved-result"
            archived.mkdir()
            (archived / "summary.json").write_bytes(b"{}")
            contract = root / "renamed-contract.json"
            contract.write_bytes(b"{}")
            entry = {"official_status": "PYTEST_FAILED", "expected_file_count": 1, "expected_bytes": 2}
            with patch.dict(replay.CASES, {"fixture": entry}), patch.object(
                replay, "validate_j33q_artifacts", return_value=(True, [], {"summary": {"maximum_accepted_p": 0.15}})
            ) as validate:
                outcome = replay.inspect_archive("fixture", archived, contract)
            self.assertEqual(outcome["offline_status"], "PASS_OFFLINE_ARCHIVE_REPLAY_ONLY")
            self.assertEqual(outcome["official_status_preserved"], "PYTEST_FAILED")
            self.assertEqual(outcome["mechanical_balances"], "NOT_RECOMPUTED")
            self.assertEqual(validate.call_args.args[1]["contract_path"], contract.name)

    def test_refuses_missing_or_extra_members_before_validation(self):
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            (root / "summary.json").write_bytes(b"{}")
            for count, size in ((2, 4), (0, 0), (1, 1)):
                with self.subTest(count=count, size=size):
                    with self.assertRaisesRegex(ValueError, "historical"):
                        replay._check_archive_layout(root, count, size)

    def test_refuses_same_size_summary_tampering(self):
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            (root / "summary.json").write_bytes(b"[]")
            entry = {"artifact_root": "historical/result", "summary_sha256": hashlib.sha256(b"{}").hexdigest()}
            ok, errors, _ = validate_j33q_artifacts(root, entry, root)
            self.assertFalse(ok)
            self.assertIn("J33Q summary SHA-256 mismatch", errors)
