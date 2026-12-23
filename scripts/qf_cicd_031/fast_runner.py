"""Run one closed software-only CI catalogue and emit a bounded receipt."""
from __future__ import annotations

import argparse
import ast
import hashlib
import importlib.util
import io
import json
import sys
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from scripts.qf_cicd_031 import identity  # noqa: E402

CATALOG = ROOT / ".github/release-data/0.3.1/fast-catalog.json"
BLOCKED_IMPORTS = {"solveur", "qf_solver", "mitc4_solver", "numpy", "scipy", "petsc4py", "slepc4py"}


def source_guard(path: Path) -> None:
    node = ast.parse(path.read_text(encoding="utf-8-sig"), filename=str(path))
    for item in ast.walk(node):
        names = []
        if isinstance(item, ast.Import):
            names = [name.name for name in item.names]
        elif isinstance(item, ast.ImportFrom) and item.module:
            names = [item.module]
        if any(name.split(".")[0] in BLOCKED_IMPORTS for name in names):
            raise ValueError("fast catalogue imports a solver or numerical package: " + str(path))


def load_catalog() -> dict:
    catalog = json.loads(CATALOG.read_text(encoding="utf-8-sig"))
    if catalog.get("schema_version") != "qf-fast-catalog/1":
        raise ValueError("invalid fast catalogue")
    files, tests = catalog.get("files"), catalog.get("tests")
    if not isinstance(files, dict) or not isinstance(tests, list) or not tests or len(tests) != len(set(tests)):
        raise ValueError("invalid fast catalogue inventory")
    expected = {p.relative_to(ROOT).as_posix() for folder in (ROOT / "scripts/qf_cicd_031", ROOT / "tests/qf_cicd_031")
                for p in folder.iterdir() if p.is_file()}
    expected.update({".github/workflows/qf-031-fast.yml", ".github/release-data/0.3.1/release-intent.json",
                     ".github/release-data/0.3.1/release-snapshot.schema.json",
                     ".github/release-data/0.3.1/release-snapshot.example.json"})
    if set(files) != expected:
        raise ValueError("fast catalogue does not bind every checker and test file")
    for name, expected in files.items():
        path = (ROOT / name).resolve(strict=True)
        if ROOT not in path.parents or not path.is_file():
            raise ValueError("fast catalogue path is outside checkout")
        actual = hashlib.sha256(path.read_bytes()).hexdigest()
        if actual != expected:
            raise ValueError("fast catalogue digest mismatch: " + name)
        if name.endswith(".py"):
            source_guard(path)
    return catalog


class TimedResult(unittest.TextTestResult):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.timings = []
        self._start = 0.0

    def startTest(self, test):
        self._start = time.monotonic()
        super().startTest(test)

    def stopTest(self, test):
        self.timings.append({"test": test.id(), "seconds": round(time.monotonic() - self._start, 6)})
        super().stopTest(test)


def audit_guard(event: str, args: tuple) -> None:
    if event == "import" and args and str(args[0]).split(".")[0] in BLOCKED_IMPORTS:
        raise RuntimeError("fast CI refused solver/numerical module import")
    if event in {"subprocess.Popen", "os.system", "os.posix_spawn", "os.spawn"}:
        raise RuntimeError("fast CI test catalogue refused a child process")


def run(receipt: Path | None, identity_only: bool) -> int:
    event = identity.current_identity(ROOT)
    if identity_only:
        print(json.dumps({"status": "PASS", "identity": event, "scope": "identity only"}))
        return 0
    catalog = load_catalog()
    sys.addaudithook(audit_guard)
    test_path = ROOT / "tests/qf_cicd_031/test_fast.py"
    spec = importlib.util.spec_from_file_location("qf_cicd_031_fast_tests", test_path)
    if spec is None or spec.loader is None:
        raise ValueError("fast test module is unavailable")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    suite = unittest.TestLoader().loadTestsFromNames(catalog["tests"], module)
    if suite.countTestCases() != len(catalog["tests"]):
        raise ValueError("fast test count differs from the closed catalogue")
    output = io.StringIO()
    start = time.monotonic()
    result = unittest.TextTestRunner(stream=output, verbosity=2, resultclass=TimedResult).run(suite)
    elapsed = time.monotonic() - start
    print(output.getvalue(), end="")
    passed = result.wasSuccessful() and not result.skipped and result.testsRun == len(catalog["tests"])
    record = {"schema": "qf-031-fast-receipt/1", "status": "PASS" if passed else "FAIL",
              "identity": event, "catalogue_sha256": hashlib.sha256(CATALOG.read_bytes()).hexdigest(),
              "tests_expected": len(catalog["tests"]), "tests_run": result.testsRun,
              "failures": len(result.failures), "errors": len(result.errors), "skipped": len(result.skipped),
              "elapsed_seconds": round(elapsed, 6), "tests": result.timings,
              "no_fem_scope": "closed code catalogue, blocked solver imports and child processes; not an OS sandbox",
              "qualification": "NOT_CLAIMED", "publication": "NOT_AUTHORIZED"}
    if receipt is not None:
        receipt.write_text(json.dumps(record, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(record, ensure_ascii=False))
    return 0 if passed else 1


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--identity-only", action="store_true")
    parser.add_argument("--receipt", type=Path)
    args = parser.parse_args()
    try:
        return run(args.receipt, args.identity_only)
    except (identity.IdentityError, ValueError, OSError, json.JSONDecodeError) as exc:
        print(json.dumps({"status": "FAIL", "reason": str(exc)}), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
