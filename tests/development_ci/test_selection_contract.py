"""Check selected node names without collecting or executing scientific tests."""

import ast
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import run_development_checks as checks  # noqa: E402


class SelectionContractTests(unittest.TestCase):
    def test_selected_functions_exist_in_source(self):
        nodes = (
            *checks.DOC_TESTS, *checks.SOFTWARE_TESTS, *checks.WITNESSES,
            *(node for group in checks.NUMERICAL_TESTS.values() for node in group),
        )
        self.assertEqual(len(nodes), len(set(nodes)))
        for node in nodes:
            with self.subTest(node=node):
                path, *parts = node.split("::")
                tree = ast.parse((ROOT / path).read_text(encoding="utf-8-sig"))
                body = tree.body
                for part in parts[:-1]:
                    classes = [item for item in body if isinstance(item, ast.ClassDef) and item.name == part]
                    self.assertEqual(len(classes), 1)
                    body = classes[0].body
                self.assertIn(parts[-1].split("[", 1)[0], {
                    item.name for item in body if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef))
                })

    def test_junit_rejects_substituted_and_duplicate_cases(self):
        nodes = ("tests/unit/test_example.py::TestExample::test_value[a.b]",)
        with tempfile.TemporaryDirectory() as directory:
            report = Path(directory) / "report.xml"
            suite = ET.Element("testsuite")
            case = ET.SubElement(suite, "testcase", classname="tests.unit.test_example.TestExample", name="test_value[a.b]")
            ET.ElementTree(suite).write(report)
            checks.verify_junit(nodes, report)
            case.set("name", "test_value[a.c]")
            ET.ElementTree(suite).write(report)
            with self.assertRaises(ValueError):
                checks.verify_junit(nodes, report)
            case.set("name", "test_value[a.b]")
            ET.SubElement(case, "skipped")
            ET.ElementTree(suite).write(report)
            with self.assertRaises(ValueError):
                checks.verify_junit(nodes, report)
            case.remove(case.find("skipped"))
            ET.SubElement(suite, "testcase", classname=case.get("classname"), name=case.get("name"))
            ET.ElementTree(suite).write(report)
            with self.assertRaises(ValueError):
                checks.verify_junit(nodes, report)
