"""Verify the frozen prefix reader on synthetic checkpoint metadata."""

import base64
import hashlib
from io import BytesIO
import json
from pathlib import Path
import tempfile
import unittest

import numpy as np

from research.f36_archive.inspect_prefix import _archive_path, _checkpoint, _verified_bytes


def make_checkpoint(status):
    def item(key, kind, value):
        return [{"type": "str", "value": key}, {"type": kind, "value": value}]

    values = np.zeros(10731, dtype="<f8")
    metadata = {
        "schema_version": 2,
        "completed_step": 62,
        "state_topology": {"dof_count": 10731},
        "accepted_state": {"entries": [
            item("load_factor", "float", (62 / 6).hex()),
            [{"value": "displacement"}, {"dtype": "<f8", "shape": [10731],
                                          "data_base64": base64.b64encode(values.tobytes()).decode()}],
            [{"value": "accepted_increment_metadata"}, {"entries": [
                item("__qf_checkpoint_acceptance_status", "str", status),
                item("load_control", "str", "geometric_fixed"),
            ]}],
        ]},
    }
    raw = BytesIO()
    np.savez(raw, metadata_json=json.dumps(metadata))
    return raw.getvalue()


class FrozenPrefixTests(unittest.TestCase):
    def test_reads_accepted_state_and_refuses_wrong_step_or_load(self):
        blob = make_checkpoint("ACCEPTED")
        metadata, positions = _checkpoint(blob, 62, 62 / 6)
        self.assertEqual(metadata["completed_step"], 62)
        self.assertEqual(positions.shape, (10731,))
        for step, load in ((78, 62 / 6), (62, 13.0)):
            with self.subTest(step=step, load=load):
                with self.assertRaisesRegex(ValueError, "metadata differs"):
                    _checkpoint(blob, step, load)

    def test_rejects_unaccepted_checkpoint(self):
        with self.assertRaisesRegex(ValueError, "metadata differs"):
            _checkpoint(make_checkpoint("REJECTED"), 62, 62 / 6)

    def test_tampering_missing_file_and_escape_are_refused(self):
        with tempfile.TemporaryDirectory() as work:
            root = Path(work).resolve()
            data = root / "state.npz"
            raw = make_checkpoint("ACCEPTED")
            data.write_bytes(raw + b"altered")
            with self.assertRaisesRegex(ValueError, "SHA-256 mismatch"):
                _verified_bytes(data, hashlib.sha256(raw).hexdigest())
            for path in ("missing.npz", "../missing.npz"):
                with self.subTest(path=path):
                    with self.assertRaisesRegex(ValueError, "Missing file or path outside"):
                        _archive_path(root, path)
