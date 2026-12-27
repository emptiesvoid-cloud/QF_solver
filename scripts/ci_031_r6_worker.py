"""Inner workload for the signed, supervised serial reference only."""
from __future__ import annotations

import ast
import os
from pathlib import Path
import subprocess
import sys
import xml.etree.ElementTree as ET

# Spawn re-executes this file with pytest's inherited sys.path. At that
# point science/scripts may precede governance/scripts and export an older
# suite API. A child only needs its own target, never the CI entry point.
if __name__ != "__mp_main__":
    from ci_031_r6_contract import AUDITED_BASE, TESTS, contract, read, require, rev, save, selections, sha
    from ci_main_reviewed_suite import ExactSuite, PartitionEvidence, SCOPE


def commands(stage, scratch):
    if stage["stage"] == "mkdocs-strict":
        return [["-m", "mkdocs", "build", "--strict", "-f", ".github/pages/mkdocs.yml",
                 "--site-dir", str(scratch / "site")]]
    return [["-m", *x.split()] for x in stage["selection"]["checks"][:-1]] + [
        ["scripts/check_privacy_diff.py", "--base", AUDITED_BASE]]


def run_commands(stage, scratch):
    os.environ.update(RUFF_CACHE_DIR=str(scratch / "ruff"), MYPY_CACHE_DIR=str(scratch / "mypy"),
                      PYTHONPYCACHEPREFIX=str(scratch / "bytecode"), RAYON_NUM_THREADS="2")
    suite = ET.Element("testsuite", name=stage["stage"])
    for args in commands(stage, scratch):
        status = subprocess.run([sys.executable, "-B", *args], check=False).returncode
        case = ET.SubElement(suite, "testcase", name=" ".join(args))
        if status:
            ET.SubElement(case, "failure", message=f"exit {status}")
        ET.ElementTree(suite).write(scratch / "junit.xml", encoding="utf-8")
        if status:
            return status
    return 0


def ordinary_assertion(item, call, report):
    """Fail closed on fixture, library, command or contractual numerical stops."""
    info = call.excinfo
    if (call.when != "call" or info is None or info.type is not AssertionError
            or info.value.__cause__ is not None or info.value.__context__ is not None
            or hasattr(report, "wasxfail")):
        return False
    frame = info.traceback[-1]
    if Path(frame.path).resolve() != item.path.resolve() or frame.name != getattr(item, "originalname", None):
        return False
    # Match the actual assert statement, including multi-line expressions.
    tree = ast.parse(item.path.read_bytes(), filename=str(item.path))
    statements = [n for n in ast.walk(tree) if isinstance(n, ast.Assert)
                  and n.lineno <= frame.lineno + 1 <= n.end_lineno]
    if len(statements) != 1:
        return False
    expression = statements[0].test
    if any(isinstance(n, (ast.Lt, ast.LtE, ast.Gt, ast.GtE)) for n in ast.walk(expression)):
        return False
    text = ast.unparse(expression).lower()
    return not any(word in text for word in (
        "returncode", "exit_code", "isfinite", "isnan", "isinf", "residual", "energy_balance",
        "converg", "tolerance", "threshold", "stop_reason", "status", "inconclusive", "certified",
        "timeout", "budget", "identity", "digest", "sha256", "signature",
    ))


def run_tests(nodes, omissions, name, scratch):
    import pytest
    from coverage import Coverage

    class CallFailures:
        @pytest.hookimpl(hookwrapper=True)
        def pytest_runtest_makereport(self, item, call):
            result = yield
            report = result.get_result()
            report.qf_call_assertion = report.failed and ordinary_assertion(item, call, report)

    # Collection takes place in the frozen checkout, with no external pytest plugins.
    args = ["-q", "--tb=short", "--durations=20", "-p", "no:cacheprovider",
            f"--junitxml={scratch / 'junit.xml'}"]
    if name in {"software", "local-numerical", "tet4", "examples", "approved-fem", "remaining-software"}:
        args += ["-p", "pytest_cov", "--cov=solveur", "--cov-branch", "--cov-config=pyproject.toml",
                 "--cov-report=", "--cov-fail-under=0"]
    p0 = Coverage(config_file=".coveragerc-p0", data_file=str(scratch / ".coverage")) if name == "quality-p0" else None
    observers = []
    if name == "approved-fem" and sys.platform == "linux":
        from ci_031_ipc import SpawnEvidence
        observers.append(SpawnEvidence(scratch))
    if p0:
        p0.start()
    try:
        # Passing the nodeids within Python also avoids the OS argument length limit.
        return int(pytest.main([*nodes, *args], plugins=[CallFailures(), ExactSuite(nodes, omissions),
                                                     PartitionEvidence(scratch), *observers]))
    finally:
        if p0:
            p0.stop()
            p0.save()


def main(name):
    source = Path.cwd()
    scratch = Path(os.environ["QF_RELEASE_EVIDENCE"]).resolve(strict=True)
    require(rev(source, "HEAD") == TESTS and os.environ.get("PYTEST_DISABLE_PLUGIN_AUTOLOAD") == "1"
            and Path(os.environ["TEMP"]).resolve() == scratch, "supervised worker context")
    plan = contract()
    stage = next(s for s in plan["stages"] if s["stage"] == name)
    require(stage["python"] == f"{sys.version_info.major}.{sys.version_info.minor}", "runtime version")
    os.environ.update(HYPOTHESIS_STORAGE_DIRECTORY=str(scratch / "hypothesis"), MKL_NUM_THREADS="1")
    if name == "audit-supplemental":
        # Reconciliation is supervised like the other stages. No test is repeated.
        evidence = read(source.parent / "previous" / "ledger.json")["audit"]
        ids = stage["selection"]["nodeids"]
        require(set(ids) == set(evidence) and all(evidence[n] == "PASS" for n in ids), "audit reconciliation")
        save(scratch / "audit.json", evidence)
        return 0
    if name in ("static-quality", "mkdocs-strict"):
        if name == "mkdocs-strict":
            require(sha(source / ".github/pages/mkdocs.yml") == stage["selection"]["config_sha256"], "MkDocs config")
        return run_commands(stage, scratch)
    sys.path.insert(0, str(source))
    sys.path.insert(0, str(source / "src"))
    from importlib.util import find_spec
    require(Path(find_spec("solveur").origin).resolve() == (source / "src/solveur/__init__.py").resolve(), "solver origin")
    profile = stage["selection"].get("profile")
    omissions = read(source / SCOPE)["profiles"][profile].get("optional_skips", {}) if profile else {}
    return run_tests(selections(source, plan)[name], omissions, name, scratch)


if __name__ == "__main__":
    raise SystemExit(main(*sys.argv[1:]))
