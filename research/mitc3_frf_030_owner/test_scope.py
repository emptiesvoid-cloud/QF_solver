"""Negative controls on eligibility for the archived witness."""
import json
import unittest
from copy import deepcopy
from zipfile import ZipFile

from replay import BANK, ZIP, scope


class WitnessScope(unittest.TestCase):
    def setUp(self):
        with ZipFile(ZIP) as archive:
            self.data = archive.read("native/model.json")
        self.model = json.loads(self.data)

    def test_scientific_identity_and_guard(self):
        scope(self.data, BANK, True)
        for sha, guard in ((BANK, False), ("aa5678f23d969465d2b89956a462fb8041a1f5b0", True)):
            with self.subTest(sha=sha, guard=guard), self.assertRaisesRegex(ValueError, "route"):
                scope(self.data, sha, guard)

    def test_variants(self):
        def encode(model):
            return (json.dumps(model, separators=(",", ":")) + "\n").encode()

        self.assertEqual(encode(self.model), self.data)
        variants = [
            ("curvature", ("nodes", 10, 2), 0.001),
            ("connectivity", ("elements", 0, "nodes", 1), 9),
            ("family", ("elements", 0, "type"), "MITC4"),
            ("layup", ("materials", "skin", "type"), "shell_laminate"),
            ("thickness", ("materials", "skin", "t"), 0.02),
            ("support", ("fixed_dofs", 0, "dofs"), ["UZ"]),
            ("load", ("loads", 0, "value"), 1.0),
            ("damping", ("analysis", "parameters", "rayleigh_beta"), 0.01),
            ("grid", ("analysis", "parameters", "frequencies_hz", 0), 0.8),
            ("method", ("analysis", "method"), "modal_superposition"),
        ]
        for name, keys, value in variants:
            model = deepcopy(self.model)
            field = model
            for key in keys[:-1]:
                field = field[key]
            field[keys[-1]] = value
            with self.subTest(variant=name), self.assertRaisesRegex(ValueError, "model"):
                scope(encode(model), BANK, True)


if __name__ == "__main__":
    unittest.main()
