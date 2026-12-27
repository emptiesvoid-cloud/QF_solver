import sys
import unittest
from email import policy
from email.parser import BytesParser
from pathlib import Path


sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
from run_development_checks import utf8_description  # noqa: E402


class PackageMetadataTests(unittest.TestCase):
    def test_description_retains_unicode_in_unlabelled_utf8_metadata(self):
        description = "QF Solver · 8 m × 1 m · Réponse"
        message = BytesParser(policy=policy.default).parsebytes(
            b"Metadata-Version: 2.4\r\nDescription-Content-Type: text/markdown\r\n\r\n"
            + description.encode("utf-8") + b"\r\n"
        )
        self.assertEqual(utf8_description(message), description)

    def test_description_rejects_malformed_utf8(self):
        message = BytesParser(policy=policy.default).parsebytes(b"Metadata-Version: 2.4\n\n\xff")
        with self.assertRaises(UnicodeDecodeError):
            utf8_description(message)
