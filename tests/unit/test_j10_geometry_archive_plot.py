"""Archive-only tests for the J10 geometry section."""

import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import numpy as np

from research.j10_hex8 import plot_distortion_section as plot


class GeometryArchivePlotTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.state = self.root / "state.npz"
        self.result = self.root / "result.json"

    def write_fixture(self, cells=16):
        coordinates = np.zeros((45, 3))
        coordinates[:4] = [[0, 0.5, 0], [1, 0.5, 0], [1, 0.5, 1], [0, 0.5, 1]]
        np.savez(
            self.state,
            connectivity_hex8=np.tile(np.arange(8), (cells, 1)),
            **{f"coordinates_alpha_{i}": coordinates for i in range(4)},
        )
        state_hash = hashlib.sha256(self.state.read_bytes()).hexdigest()
        body = {"state_npz": {"sha256": state_hash}, "levels": [{"alpha": i / 20} for i in range(4)]}
        self.result.write_text(json.dumps(body), encoding="utf-8")
        result_hash = hashlib.sha256(self.result.read_bytes()).hexdigest()
        return patch.multiple(plot, STATE_SHA256=state_hash, RESULT_SHA256=result_hash)

    def test_renders_png_and_preserves_existing_output(self):
        out = self.root / "out"
        with self.write_fixture():
            manifest = plot.create_figure(self.result, self.state, out)
            png = (out / manifest["output_figure"]).read_bytes()
            self.assertTrue(png.startswith(b"\x89PNG\r\n\x1a\n"))
            self.assertEqual(hashlib.sha256(png).hexdigest(), manifest["output_figure_sha256"])
            self.assertEqual(manifest["vertical_display_scale"], 200)
            with self.assertRaises(FileExistsError):
                plot.create_figure(self.result, self.state, out)
            self.assertEqual((out / manifest["output_figure"]).read_bytes(), png)

    def test_rejects_altered_json_and_npz_before_output(self):
        with self.write_fixture():
            for source in (self.result, self.state):
                with self.subTest(source=source.name):
                    original = source.read_bytes()
                    source.write_bytes(original + b"x")
                    out = self.root / "out"
                    with self.assertRaisesRegex(ValueError, "authenticated J10 archive"):
                        plot.create_figure(self.result, self.state, out)
                    self.assertFalse(out.exists())
                    source.write_bytes(original)

    def test_rejects_unexpected_cell_count(self):
        with self.write_fixture(cells=15):
            with self.assertRaisesRegex(ValueError, "expected 16 HEX8 cells"):
                plot.create_figure(self.result, self.state, self.root / "out")
